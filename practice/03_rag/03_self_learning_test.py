"""
第 12 章（12-1～12-10）：RAG 自学习 —— 知识库随时间增长

演示：目录增量入库、对话摘要写入知识库、带「检索 + 写入」工具的闭环 Agent（ tempfile 沙箱）。

═══════════════════════════════════════════════════════════════════════
知识点速览
═══════════════════════════════════════════════════════════════════════
  模式                    作用
  ───────────────────────────────────────────────────────────────────
  自动入库                监控目录 → 新文件 → 切分 → merge 进 FAISS
  对话学习                多轮摘要成文档 → 向量化 → 后续检索可命中
  自学习 Agent            回答时检索；结束后写入可复用要点，形成知识复利
═══════════════════════════════════════════════════════════════════════

运行：uv run python practice/03_rag/03_self_learning_test.py

Q&A：摘要/Agent 步骤需有效百炼 Key（ASCII）；失败时对话学习会使用占位摘要，自学习 Agent 不会写入 learned_ 条目。
"""

from __future__ import annotations

import asyncio
import hashlib
import sys
import time
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

warnings.filterwarnings(
    "ignore",
    message=r".*create_react_agent has been moved.*",
    category=DeprecationWarning,
)

import tempfile

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langgraph.prebuilt import create_react_agent

from config import get_bailian_llm


class SimpleHashEmbeddings(Embeddings):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._hash_text(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._hash_text(text)

    def _hash_text(self, text: str) -> list[float]:
        h = hashlib.md5(text.encode()).hexdigest()
        return [int(h[i : i + 2], 16) / 255.0 for i in range(0, 32, 2)]


def _split_file_text(path: Path, splitter: RecursiveCharacterTextSplitter) -> list[Document]:
    raw = path.read_text(encoding="utf-8")
    chunks = splitter.split_text(raw)
    return [
        Document(
            page_content=c,
            metadata={"source": path.name, "ingested": path.name},
        )
        for c in chunks
    ]


def demo_auto_ingest() -> None:
    """轮询临时目录，发现新 .txt 后切分并 merge 进向量库（演示知识增长）。"""
    print("=== demo_auto_ingest：目录增量入库 ===\n")

    splitter = RecursiveCharacterTextSplitter(chunk_size=120, chunk_overlap=20)
    embeddings = SimpleHashEmbeddings()
    seed = [
        Document(page_content="初始知识：项目代号 Aurora，版本 v0。", metadata={"source": "seed"}),
    ]
    store = FAISS.from_documents(seed, embeddings)
    print(f"初始文档数: {len(seed)}")
    # 预期输出 ↓
    # === demo_auto_ingest：目录增量入库 ===
    #
    # 初始文档数: 1

    with tempfile.TemporaryDirectory(prefix="rag_watch_") as d:
        watch = Path(d)
        known: set[str] = set()

        def poll_ingest(max_rounds: int = 6, sleep_s: float = 0.15) -> None:
            nonlocal store
            for _ in range(max_rounds):
                for p in sorted(watch.glob("*.txt")):
                    key = f"{p.name}:{p.stat().st_mtime_ns}"
                    if key in known:
                        continue
                    known.add(key)
                    new_docs = _split_file_text(p, splitter)
                    if new_docs:
                        add_vs = FAISS.from_documents(new_docs, embeddings)
                        store.merge_from(add_vs)
                        print(f"  入库: {p.name} → {len(new_docs)} 段")
                time.sleep(sleep_s)

        # 模拟「稍后写入文件」
        (watch / "note1.txt").write_text(
            "补充：Aurora 在 2026 Q1 增加夜间模式。", encoding="utf-8"
        )
        poll_ingest(max_rounds=3)
        # 预期输出 ↓
        #   入库: note1.txt → ... 段

        (watch / "note2.txt").write_text(
            "补充：团队决定优先支持中文文档检索。", encoding="utf-8"
        )
        poll_ingest(max_rounds=3)
        # 预期输出 ↓
        #   入库: note2.txt → ... 段

        retriever = store.as_retriever(search_kwargs={"k": 2})
        hits = retriever.invoke("夜间模式")
        print(f"检索「夜间模式」命中 {len(hits)} 条，首条来源: {hits[0].metadata.get('source', '')}")
        # 预期输出 ↓
        # 检索「夜间模式」命中 2 条，首条来源: note1.txt（或 seed，依向量相似度而定）
    print()


def demo_conversation_learning() -> None:
    """将一段对话交给 LLM 摘要 → 落盘为文档 → 并入向量库。"""
    print("=== demo_conversation_learning：对话 → 文档 → 入库 ===\n")

    dialogue = [
        "用户：你们支持退款吗？",
        "客服：硬件未拆封 7 天内可退，软件订阅按当月比例退。",
        "用户：发票怎么开？",
        "客服：请在订单页申请电子发票，税号必填。",
    ]
    print("原始对话行数:", len(dialogue))
    # 预期输出 ↓
    # 原始对话行数: 4

    transcript = "\n".join(dialogue)
    embeddings = SimpleHashEmbeddings()
    base_docs = [
        Document(page_content="公司产品：智能台灯 Lite。", metadata={"source": "catalog"}),
    ]
    store = FAISS.from_documents(base_docs, embeddings)

    summary_text = (
        "[离线占位摘要] 退未拆封硬件7天内可退；订阅按比例退；电子发票在订单页申请需税号。"
    )
    try:
        from langchain_core.prompts import ChatPromptTemplate

        llm = get_bailian_llm()
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", "请将以下客服对话压缩为一条中文知识条目，无对话语气，便于检索。"),
                ("human", "{text}"),
            ]
        )
        summary_text = (prompt | llm).invoke({"text": transcript}).content
        print("LLM 摘要（前 120 字）:", str(summary_text)[:120])
    except Exception as e:
        print("LLM 摘要跳过，使用占位文本:", e)
    # 预期输出（大模型生成，每次不同）↓
    # LLM 摘要（前 120 字）: 硬件未拆封7天内可退……
    # 或 LLM 摘要跳过，使用占位文本: ...

    learn_doc = Document(
        page_content=str(summary_text).strip(),
        metadata={"source": "learned_from_chat", "kind": "faq_summary"},
    )
    store.merge_from(FAISS.from_documents([learn_doc], embeddings))

    retriever = store.as_retriever(search_kwargs={"k": 2})
    q = "发票在哪里申请"
    got = retriever.invoke(q)
    print(f"检索「{q}」命中数: {len(got)}")
    if got:
        print("首条片段:", got[0].page_content[:100].replace("\n", " ") + "...")
    # 预期输出 ↓
    # 检索「发票在哪里申请」命中数: 2
    # 首条片段: 依 SimpleHash 相似度排序，可能为 learned 摘要或 catalog（伪嵌入非语义）
    print()


def demo_self_learning_agent() -> None:
    """闭环：可检索 + 可写入要点，演示交互后知识库变大。"""
    print("=== demo_self_learning_agent：问答 + 写入学习要点 ===\n")

    embeddings = SimpleHashEmbeddings()
    starter = [
        Document(
            page_content="Zeta 编辑器 2.0 默认主题是深色；浅色主题在设置-外观中切换。",
            metadata={"source": "manual_v2"},
        ),
    ]
    store = FAISS.from_documents(starter, embeddings)
    state = {"ingest_count": 0}

    @tool
    def search_kb(query: str) -> str:
        """Retrieve Zeta editor product notes (Chinese content). Args: query text."""
        docs = store.as_retriever(search_kwargs={"k": 2}).invoke(query)
        return "\n\n".join(f"[{d.metadata.get('source')}] {d.page_content}" for d in docs)

    @tool
    def save_kb_note(note: str) -> str:
        """Persist one short reusable fact into the vector store. Args: note (Chinese ok)."""
        note = (note or "").strip()
        if not note:
            return "拒绝：空内容"
        d = Document(
            page_content=note,
            metadata={"source": f"learned_{state['ingest_count']}", "kind": "agent_learned"},
        )
        store.merge_from(FAISS.from_documents([d], embeddings))
        state["ingest_count"] += 1
        return f"已写入，累计自增条目: {state['ingest_count']}"

    print("写入前检索「快捷键」条数:", len(store.similarity_search("快捷键", k=2)))
    # 预期输出 ↓
    # 写入前检索「快捷键」条数: 1（或 2，依实现）

    try:
        llm = get_bailian_llm()
    except Exception as e:
        print("跳过 Agent：", e)
        # 预期输出 ↓
        # 跳过 Agent： ...
        print()
        return

    agent = create_react_agent(
        llm,
        [search_kb, save_kb_note],
    )

    async def run() -> None:
        prompt = (
            "Use tools only. Step 1: search_kb about default theme of Zeta editor. "
            "Answer briefly in Chinese. Step 2: save_kb_note with ONE Chinese sentence: "
            "user asked about theme; record that Ctrl+, opens settings (fictional tip for demo)."
        )
        try:
            out = await asyncio.wait_for(
                agent.ainvoke({"messages": [HumanMessage(content=prompt)]}),
                timeout=120.0,
            )
            msgs = out.get("messages", [])
            last = msgs[-1] if msgs else None
            c = getattr(last, "content", str(last)) if last else ""
            print("Agent 最后输出（摘要）:")
            print((str(c)[:450] + "…") if len(str(c)) > 450 else c)
        except Exception as e:
            print("Agent 失败:", e)
        # 预期输出（大模型生成，每次不同）↓
        # Agent 最后输出（摘要）：
        # 默认深色……已记录快捷键……

    asyncio.run(run())

    after = store.similarity_search("Ctrl", k=3)
    print(f"写入后含 learned_ 来源的片段数: {sum(1 for d in after if str(d.metadata.get('source','')).startswith('learned_'))}")
    # 预期输出 ↓
    # 写入后含 learned_ 来源的片段数: 1
    print()


if __name__ == "__main__":
    demo_auto_ingest()
    demo_conversation_learning()
    demo_self_learning_agent()
