"""
第 8 章 · 文件持久化与 Agent 对话（8-7～8-8）
==========================================

FileChatMessageHistory 落盘、Tool Calling Agent + RunnableWithMessageHistory、多 session 隔离。

═══════════════════════════════════════════════════════════════════════
知识点速览
═══════════════════════════════════════════════════════════════════════
| 主题 | 要点 |
|------|------|
| FileChatMessageHistory | 将消息序列化到本地文件，进程重启仍可恢复 |
| Agent + 历史 | Prompt 中 MessagesPlaceholder(\"chat_history\") + scratchpad |
| RunnableWithMessageHistory | 对 AgentExecutor 需指定 output_messages_key=\"output\" |
| 多 session | 不同 session_id 对应不同文件或不同 history 实例 |
| API Key | 须为 ASCII；占位符含中文时 httpx 构建 Authorization 头会失败 |
═══════════════════════════════════════════════════════════════════════

说明：LangChain 1.2+ 中 `AgentExecutor` / `create_tool_calling_agent` 位于 `langchain_classic`。

运行：uv run python practice/07_dialogue/02_file_persistence_test.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from langchain_core.chat_history import BaseChatMessageHistory
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, messages_from_dict, messages_to_dict
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_core.tools import tool

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from config import get_bailian_llm


def _print_llm_error(exc: BaseException) -> None:
    if isinstance(exc, UnicodeEncodeError):
        print(
            "[LLM 调用失败] HTTP 头需 ASCII：请把 .env 里 BAILIAN_API_KEY 换成真实 Key，"
            "勿使用中文占位符。"
        )
        print(f"  详情: {exc}")
        return
    print(f"[API 不可用或调用失败] {type(exc).__name__}: {exc}")


# 官方文件历史（优先）
try:
    from langchain_community.chat_message_histories import FileChatMessageHistory as _FileChatMessageHistory

    HAS_FILE_HISTORY = True
except Exception:  # pragma: no cover
    _FileChatMessageHistory = None  # type: ignore[misc, assignment]
    HAS_FILE_HISTORY = False


class SimpleJsonFileChatHistory(BaseChatMessageHistory):
    """
    简易 JSON 文件版 ChatMessageHistory（当 community 的 FileChatMessageHistory 不可用时使用）。
    每条消息以 LangChain 标准 dict 结构读写。
    """

    def __init__(self, file_path: str | Path) -> None:
        self.file_path = Path(file_path)
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.file_path.exists():
            self.file_path.write_text("[]", encoding="utf-8")

    @property
    def messages(self) -> list[BaseMessage]:
        raw = json.loads(self.file_path.read_text(encoding="utf-8"))
        return messages_from_dict(raw)

    def add_messages(self, messages: list[BaseMessage]) -> None:
        cur = messages_to_dict(self.messages)
        cur.extend(messages_to_dict(messages))
        self.file_path.write_text(json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")

    def clear(self) -> None:
        self.file_path.write_text("[]", encoding="utf-8")


def _make_file_history(path: Path) -> BaseChatMessageHistory:
    if HAS_FILE_HISTORY and _FileChatMessageHistory is not None:
        return _FileChatMessageHistory(str(path))
    return SimpleJsonFileChatHistory(path)


def _history_dir() -> Path:
    # 用户指定目录：/tmp/chat_histories/
    return Path("/tmp/chat_histories")


def demo_file_chat_history() -> None:
    """FileChatMessageHistory（或回退实现）读写持久化历史。"""
    print("=== demo_file_chat_history：文件持久化 ===\n")
    # 预期输出 ↓
    # === demo_file_chat_history：文件持久化 ===
    # （空行）

    d = _history_dir()
    d.mkdir(parents=True, exist_ok=True)
    fp = d / "demo_persist.json"
    if fp.exists():
        fp.unlink()

    hist = _make_file_history(fp)
    hist.add_messages([HumanMessage(content="持久化测试：记住代号 Zeta。")])
    hist.add_messages([AIMessage(content="好的，已记住代号 Zeta。")])
    print("使用实现:", type(hist).__name__)
    # 预期输出 ↓
    # 使用实现: FileChatMessageHistory
    # （若回退则为 SimpleJsonFileChatHistory）
    print("文件是否存在:", fp.exists())
    # 预期输出 ↓
    # 文件是否存在: True
    # 重新打开同一路径应能读到消息
    hist2 = _make_file_history(fp)
    print("重新加载消息条数:", len(hist2.messages))
    # 预期输出 ↓
    # 重新加载消息条数: 2
    for m in hist2.messages:
        print(f"  - {m.__class__.__name__}: {m.content}")
    # 预期输出 ↓
    #   - HumanMessage: 持久化测试：记住代号 Zeta。
    #   - AIMessage: 好的，已记住代号 Zeta。
    print()


def demo_agent_with_dialogue() -> None:
    """create_tool_calling_agent + AgentExecutor，外包 RunnableWithMessageHistory。"""
    print("=== demo_agent_with_dialogue：Agent + 对话历史包装 ===\n")
    # 预期输出 ↓
    # === demo_agent_with_dialogue：Agent + 对话历史包装 ===
    # （空行）

    from langchain_classic.agents import AgentExecutor, create_tool_calling_agent

    llm = get_bailian_llm()

    @tool
    def city_alias_lookup(name: str) -> str:
        """根据用户说的昵称或城市名返回标准城市名（演示用）。"""
        m = {"魔都": "上海", "小名": "上海", "首都": "北京"}
        return m.get(name, name)

    tools = [city_alias_lookup]

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", "你是中文助手，需要查映射时调用工具，回答简短。"),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}"),
            MessagesPlaceholder("agent_scratchpad"),
        ]
    )
    agent = create_tool_calling_agent(llm, tools, prompt)
    executor = AgentExecutor(agent=agent, tools=tools, verbose=False, max_iterations=4)

    agent_hist_dir = _history_dir() / "agent_sessions"
    agent_hist_dir.mkdir(parents=True, exist_ok=True)

    def get_session_history(session_id: str) -> BaseChatMessageHistory:
        return _make_file_history(agent_hist_dir / f"{session_id}.json")

    agent_with_memory = RunnableWithMessageHistory(
        executor,
        get_session_history,
        input_messages_key="input",
        history_messages_key="chat_history",
        output_messages_key="output",
    )
    cfg = {"configurable": {"session_id": "agent_demo"}}
    try:
        r1 = agent_with_memory.invoke({"input": "帮我查「魔都」对应哪个城市"}, config=cfg)
        print("第1轮 output:", r1["output"][:120] if r1.get("output") else r1)
        # 预期输出（大模型生成，每次不同）↓
        # 第1轮 output: 魔都对应上海。...
        r2 = agent_with_memory.invoke({"input": "那「首都」呢？"}, config=cfg)
        print("第2轮 output:", r2["output"][:120] if r2.get("output") else r2)
        # 预期输出（大模型生成，每次不同）↓
        # 第2轮 output: 首都指的是北京。...
    except Exception as e:
        _print_llm_error(e)
        # 预期输出（中文占位 Key）↓
        # [LLM 调用失败] HTTP 头需 ASCII：...
        # 预期输出（其他）↓
        # [API 不可用或调用失败] ...
    print()


def demo_session_management() -> None:
    """多个 session，切换 session_id，验证历史隔离（文件路径按 session 分文件）。"""
    print("=== demo_session_management：多 session 隔离 ===\n")
    # 预期输出 ↓
    # === demo_session_management：多 session 隔离 ===
    # （空行）

    d = _history_dir()
    d.mkdir(parents=True, exist_ok=True)

    def factory(sid: str) -> BaseChatMessageHistory:
        return _make_file_history(d / f"session_{sid}.json")

    llm = get_bailian_llm()
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", "用中文极简回答；若用户让你记名字，记住并在下轮能复述。"),
            MessagesPlaceholder(variable_name="history"),
            ("human", "{input}"),
        ]
    )
    chain = prompt | llm | StrOutputParser()

    sessions: dict[str, BaseChatMessageHistory] = {}

    def get_session_history(session_id: str) -> BaseChatMessageHistory:
        if session_id not in sessions:
            sessions[session_id] = factory(session_id)
        return sessions[session_id]

    rw = RunnableWithMessageHistory(
        chain,
        get_session_history,
        input_messages_key="input",
        history_messages_key="history",
    )

    try:
        rw.invoke({"input": "我是用户甲，来自杭州。"}, config={"configurable": {"session_id": "A"}})
        rw.invoke({"input": "我是用户乙，来自成都。"}, config={"configurable": {"session_id": "B"}})
        ra = rw.invoke({"input": "我来自哪个城市？"}, config={"configurable": {"session_id": "A"}})
        rb = rw.invoke({"input": "我来自哪个城市？"}, config={"configurable": {"session_id": "B"}})
        print("[A] 回答片段:", ra[:80])
        # 预期输出（大模型生成，每次不同）↓
        # [A] 回答片段: 杭州...
        print("[B] 回答片段:", rb[:80])
        # 预期输出（大模型生成，每次不同）↓
        # [B] 回答片段: 成都...
    except Exception as e:
        _print_llm_error(e)
        # 预期输出（中文占位 Key）↓
        # [LLM 调用失败] HTTP 头需 ASCII：...
        # 预期输出（其他）↓
        # [API 不可用或调用失败] ...

    # 不依赖 LLM：两个 session 各写各的文件，内容互不串
    print("--- 确定性：文件级 session 隔离（无 LLM）---\n")
    # 预期输出 ↓
    # --- 确定性：文件级 session 隔离（无 LLM）---
    # （空行）

    ha = _make_file_history(d / "session_isol_1.json")
    hb = _make_file_history(d / "session_isol_2.json")
    ha.clear()
    hb.clear()
    ha.add_messages([HumanMessage(content="会话甲独有标记")])
    hb.add_messages([HumanMessage(content="会话乙独有标记")])
    ha_r = _make_file_history(d / "session_isol_1.json")
    hb_r = _make_file_history(d / "session_isol_2.json")
    print("isol_1 首条:", ha_r.messages[0].content)
    # 预期输出 ↓
    # isol_1 首条: 会话甲独有标记
    print("isol_2 首条:", hb_r.messages[0].content)
    # 预期输出 ↓
    # isol_2 首条: 会话乙独有标记
    p1, p2 = d / "session_isol_1.json", d / "session_isol_2.json"
    print("两文件路径相同?", p1.resolve() == p2.resolve())
    # 预期输出 ↓
    # 两文件路径相同? False
    print()


if __name__ == "__main__":
    demo_file_chat_history()
    demo_agent_with_dialogue()
    demo_session_management()
