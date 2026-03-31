"""
第 9 章 · 自定义 FileSaver 检查点（9-5～9-8）
======================================

理解 BaseCheckpointSaver 接口，并实现基于 JSON 文件的简化持久化（教学向），
再与 create_react_agent 组合验证多轮对话可落盘。

═══════════════════════════════════════════════════════════════════════
知识点速览
═══════════════════════════════════════════════════════════════════════
| 主题 | 要点 |
|------|------|
| BaseCheckpointSaver | 需实现 get_tuple / list / put / put_writes 等（异步有 a* 对应） |
| put | 写入 checkpoint + metadata + new_versions，返回带 checkpoint_id 的 config |
| get_tuple | 取 CheckpointTuple（含 checkpoint、metadata、pending_writes 等） |
| list | 按 thread 等条件迭代历史检查点 |
| 生产实现 | 官方有 Redis/Mongo/Postgres 等包；本文件用「继承 MemorySaver + 落盘」演示思路 |
═══════════════════════════════════════════════════════════════════════

运行：uv run python practice/08_memory/02_file_saver_test.py

Q&A：若 LLM 调用报 UnicodeEncodeError，参见 01_memory_overview_test.py 头注释 Q&A（API Key ASCII）。
"""

from __future__ import annotations

import base64
import inspect
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.prebuilt import create_react_agent

from config import get_bailian_llm


def demo_checkpoint_interface() -> None:
    """用文字说明 BaseCheckpointSaver 核心方法与职责（对照源码签名）。"""
    print("=== demo_checkpoint_interface：BaseCheckpointSaver 接口 ===\n")
    # 预期输出 ↓
    # === demo_checkpoint_interface：BaseCheckpointSaver 接口 ===
    # （空行）

    print("核心同步方法（摘自 langgraph.checkpoint.base.BaseCheckpointSaver）：")
    print("  · put(config, checkpoint, metadata, new_versions) -> RunnableConfig")
    print("  · get_tuple(config) -> CheckpointTuple | None")
    print("  · list(config, *, filter, before, limit) -> Iterator[CheckpointTuple]")
    print("  · put_writes(config, writes, task_id, task_path='') -> None")
    print("  · （可选）delete_thread / get_next_version 等按场景实现")
    # 预期输出 ↓
    # 核心同步方法（摘自 langgraph.checkpoint.base.BaseCheckpointSaver）：
    #   · put(config, checkpoint, metadata, new_versions) -> RunnableConfig
    #   · get_tuple(config) -> CheckpointTuple | None
    #   · list(config, *, filter, before, limit) -> Iterator[CheckpointTuple]
    #   · put_writes(config, writes, task_id, task_path='') -> None
    #   · （可选）delete_thread / get_next_version 等按场景实现

    sigs = []
    for name in ("put", "get_tuple", "list"):
        m = getattr(BaseCheckpointSaver, name)
        sigs.append(f"{name}{inspect.signature(m)}")
    print("\n当前环境可 introspect 的方法签名示例：")
    for s in sigs:
        print(" ", s)
    # 预期输出 ↓
    # 当前环境可 introspect 的方法签名示例：
    #   put(self, config: 'RunnableConfig', checkpoint: 'Checkpoint', metadata: 'CheckpointMetadata', new_versions: 'ChannelVersions') -> 'RunnableConfig'
    #   get_tuple(self, config: 'RunnableConfig') -> 'CheckpointTuple | None'
    #   list(self, config: 'RunnableConfig | None', *, filter: 'dict[str, Any] | None' = None, before: 'RunnableConfig | None' = None, limit: 'int | None' = None) -> 'Iterator[CheckpointTuple]'
    print()


class JsonFileCheckpointSaver(InMemorySaver):
    """
    在 InMemorySaver 基础上，每次变更后将 storage / writes / blobs 序列化到单个 JSON 文件。

    教学目的：展示「检查点数据结构可落盘」；生产请使用官方 Redis/Mongo/Postgres 等实现。
    """

    def __init__(self, filepath: str | Path, **kwargs: Any) -> None:
        self._filepath = Path(filepath)
        super().__init__(**kwargs)
        if self._filepath.exists():
            self._load_from_json()

    @staticmethod
    def _enc_pair(pair: tuple[str, bytes]) -> dict[str, str]:
        tag, data = pair
        return {"type": tag, "b64": base64.standard_b64encode(data).decode("ascii")}

    @staticmethod
    def _dec_pair(d: dict[str, str]) -> tuple[str, bytes]:
        return d["type"], base64.standard_b64decode(d["b64"])

    def _to_jsonable(self) -> dict[str, Any]:
        storage_out: dict[str, Any] = {}
        for tid, nsmap in self.storage.items():
            storage_out[tid] = {}
            for ns, ckmap in nsmap.items():
                storage_out[tid][ns] = {}
                for cid, triple in ckmap.items():
                    c_t, m_t, parent = triple
                    storage_out[tid][ns][cid] = [
                        self._enc_pair(c_t),
                        self._enc_pair(m_t),
                        parent,
                    ]

        writes_out: list[dict[str, Any]] = []
        for (tid, ns, cid), wmap in self.writes.items():
            entries = []
            for (task_id, widx), (tid2, c, v_t, path) in wmap.items():
                entries.append(
                    {
                        "inner": [task_id, widx],
                        "val": [tid2, c, self._enc_pair(v_t), path],
                    }
                )
            writes_out.append({"outer": [tid, ns, cid], "entries": entries})

        blobs_out = []
        for key, val in self.blobs.items():
            tid, ns, ch, ver = key
            blobs_out.append(
                {"key": [tid, ns, ch, ver], "val": self._enc_pair(val)}
            )

        return {"storage": storage_out, "writes": writes_out, "blobs": blobs_out}

    def _load_from_json(self) -> None:
        raw = json.loads(self._filepath.read_text(encoding="utf-8"))
        self.storage.clear()
        self.writes.clear()
        self.blobs.clear()

        for tid, nsmap in raw["storage"].items():
            for ns, ckmap in nsmap.items():
                for cid, triple in ckmap.items():
                    self.storage[tid][ns][cid] = (
                        self._dec_pair(triple[0]),
                        self._dec_pair(triple[1]),
                        triple[2],
                    )

        for block in raw["writes"]:
            otid, ons, ocid = block["outer"]
            outer_key = (otid, ons, ocid)
            for ent in block["entries"]:
                task_id, widx = ent["inner"]
                inner_key = (task_id, widx)
                v = ent["val"]
                self.writes[outer_key][inner_key] = (
                    v[0],
                    v[1],
                    self._dec_pair(v[2]),
                    v[3],
                )

        for b in raw["blobs"]:
            key_t = tuple(b["key"])
            self.blobs[key_t] = self._dec_pair(b["val"])

    def _persist(self) -> None:
        self._filepath.parent.mkdir(parents=True, exist_ok=True)
        self._filepath.write_text(
            json.dumps(self._to_jsonable(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def put(
        self,
        config: RunnableConfig,
        checkpoint,
        metadata,
        new_versions,
    ) -> RunnableConfig:
        out = super().put(config, checkpoint, metadata, new_versions)
        self._persist()
        return out

    def put_writes(self, config, writes, task_id, task_path: str = "") -> None:
        super().put_writes(config, writes, task_id, task_path)
        self._persist()

    def delete_thread(self, thread_id: str) -> None:
        super().delete_thread(thread_id)
        self._persist()


def demo_file_saver() -> None:
    """演示 JsonFileCheckpointSaver：put 后落盘，新实例 get_tuple/list 可读。"""
    print("=== demo_file_saver：JSON 文件检查点 ===\n")
    # 预期输出 ↓
    # === demo_file_saver：JSON 文件检查点 ===
    # （空行）

    tmp = Path(tempfile.mkdtemp(prefix="lg_ckpt_demo_"))
    fp = tmp / "checkpoints.json"
    print("临时目录:", tmp)
    # 预期输出 ↓
    # 临时目录: /tmp/lg_ckpt_demo_xxxxx

    saver = JsonFileCheckpointSaver(fp)
    # 构造最小 RunnableConfig（与 LangGraph 注入字段一致）
    cfg: RunnableConfig = {
        "configurable": {
            "thread_id": "t_demo",
            "checkpoint_ns": "",
            "checkpoint_id": None,
        }
    }

    from langgraph.checkpoint.base import Checkpoint, CheckpointMetadata, empty_checkpoint

    cp: Checkpoint = empty_checkpoint()
    cp["channel_values"] = {"__mock__": {"note": "教学用占位通道"}}
    cp["channel_versions"] = {"__mock__": 1}
    meta: CheckpointMetadata = {"source": "input", "step": -1}

    new_cfg = saver.put(cfg, cp, meta, {"__mock__": 1})
    print("put 返回 configurable.checkpoint_id 存在:", "checkpoint_id" in new_cfg["configurable"])
    # 预期输出 ↓
    # put 返回 configurable.checkpoint_id 存在: True

    tup = saver.get_tuple(new_cfg)
    print("get_tuple 非空:", tup is not None)
    # 预期输出 ↓
    # get_tuple 非空: True

    listed = list(saver.list({"configurable": {"thread_id": "t_demo"}}, limit=5))
    print("list 条数:", len(listed))
    # 预期输出 ↓
    # list 条数: 1

    # 新进程视角：重新打开同一文件
    saver2 = JsonFileCheckpointSaver(fp)
    tup2 = saver2.get_tuple({"configurable": {"thread_id": "t_demo"}})
    print("重新加载后 get_tuple 非空:", tup2 is not None)
    # 预期输出 ↓
    # 重新加载后 get_tuple 非空: True
    print("JSON 文件路径:", fp)
    # 预期输出 ↓
    # JSON 文件路径: .../checkpoints.json
    print()


def demo_file_saver_agent() -> None:
    """同一 thread_id 下多轮对话；检查点写入 JSON，可再次实例化 Saver 验证持久化。"""
    print("=== demo_file_saver_agent：FileSaver + create_react_agent ===\n")
    # 预期输出 ↓
    # === demo_file_saver_agent：FileSaver + create_react_agent ===
    # （空行）

    tmp = Path(tempfile.mkdtemp(prefix="lg_ckpt_agent_"))
    fp = tmp / "agent_ckpt.json"

    llm = get_bailian_llm()
    memory = JsonFileCheckpointSaver(fp)
    agent = create_react_agent(llm, [], checkpointer=memory)
    cfg = {"configurable": {"thread_id": "persist_user_01"}}

    try:
        agent.invoke({"messages": [("user", "你好，叫我小图。")]}, cfg)
        agent.invoke({"messages": [("user", "我怎么称呼自己？")]}, cfg)
        print("首轮对话已写入:", fp.exists())
        # 预期输出 ↓
        # 首轮对话已写入: True
    except Exception as e:
        print(f"[Agent 调用失败] {type(e).__name__}: {e}")
        # 预期输出（无 Key / 网络错误时）↓
        # [Agent 调用失败] ...

    # 模拟重启：新 Saver 从磁盘恢复
    memory2 = JsonFileCheckpointSaver(fp)
    agent2 = create_react_agent(llm, [], checkpointer=memory2)
    try:
        r = agent2.invoke({"messages": [("user", "之前让我怎么叫你？")]}, cfg)
        last = r["messages"][-1]
        print("恢复后模型回答片段:", getattr(last, "content", "")[:100])
        # 预期输出（大模型生成，每次不同）↓
        # 恢复后模型回答片段: 你之前让我叫你小图。...
    except Exception as e:
        print(f"[恢复后调用失败] {type(e).__name__}: {e}")
        # 预期输出 ↓
        # [恢复后调用失败] ...
    print()


if __name__ == "__main__":
    demo_checkpoint_interface()
    demo_file_saver()
    demo_file_saver_agent()
