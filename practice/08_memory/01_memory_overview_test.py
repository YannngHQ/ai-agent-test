"""
第 9 章 · Agent 记忆概览与 MemorySaver（9-1）
==========================================

LangGraph 检查点（checkpointer）、内存型 MemorySaver，以及与第 8 章
RunnableWithMessageHistory（链式历史）的对比。

═══════════════════════════════════════════════════════════════════════
知识点速览
═══════════════════════════════════════════════════════════════════════
| 主题 | 要点 |
|------|------|
| 短期记忆 | 当前会话内的多轮消息，通常随 thread_id 累积在图状态里 |
| 长期记忆 | 向量库/文档库等外部知识，不等同于 checkpointer |
| 工作记忆 | 当前任务中间状态（工具结果、规划变量等），存在 checkpoint 通道中 |
| MemorySaver | 进程内内存保存检查点；重启即丢失，适合开发与单测 |
| thread_id | 同一 ID 多次 invoke 可恢复状态；不同 ID 彼此隔离 |
| 链 vs 图 | RunnableWithMessageHistory 包装链；LangGraph 用 checkpointer 持久图状态 |
═══════════════════════════════════════════════════════════════════════

运行：uv run python practice/08_memory/01_memory_overview_test.py

五、Q&A
═══════════════════════════════════════════════════════════════════════
  Q: 调用百炼 API 时出现 UnicodeEncodeError（ascii codec）？
  A: 多为 HTTP 头对 API Key 仅接受 ASCII；请检查 .env 中 BAILIAN_API_KEY 是否含非 ASCII
     字符或异常空格，或换用仅 ASCII 的 Key。演示代码已 try/except，脚本仍可跑通。
═══════════════════════════════════════════════════════════════════════
"""

from __future__ import annotations

import sys
from pathlib import Path

# 支持：cd 项目根目录后执行 uv run python practice/08_memory/xxx.py
_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables.history import RunnableWithMessageHistory
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import create_react_agent

from config import get_bailian_llm


def demo_memory_concepts() -> None:
    """说明：短期 / 长期 / 工作记忆三类常见划分（与课程口径对齐）。"""
    print("=== demo_memory_concepts：Agent 记忆类型 ===\n")
    # 预期输出 ↓
    # === demo_memory_concepts：Agent 记忆类型 ===
    # （空行）

    rows = [
        ("短期（会话）", "多轮对话上下文；LangGraph 中常随 checkpoint 的 messages 通道累积"),
        ("长期（知识）", "RAG、企业知识库、用户画像库等，需单独读写 API，不是 checkpoint 替代品"),
        ("工作（任务）", "本轮推理中的临时状态：工具输出、子目标、结构化草稿等"),
    ]
    for name, desc in rows:
        print(f"  · {name}\n    {desc}\n")
    # 预期输出 ↓
    #   · 短期（会话）
    #     多轮对话上下文；LangGraph 中常随 checkpoint 的 messages 通道累积
    #   · 长期（知识）
    #     RAG、企业知识库、用户画像库等，需单独读写 API，不是 checkpoint 替代品
    #   · 工作（任务）
    #     本轮推理中的临时状态：工具输出、子目标、结构化草稿等
    print("要点：checkpointer 解决的是「图执行状态」的存取；长期知识仍要配合向量库等。")
    # 预期输出 ↓
    # 要点：checkpointer 解决的是「图执行状态」的存取；长期知识仍要配合向量库等。
    print()


def demo_memory_saver() -> None:
    """
    MemorySaver + create_react_agent：同一 thread_id 记住上文，不同 thread 隔离。

    说明：LangGraph 1.x 可能提示 create_react_agent 迁移到 langchain.agents；
    本练习仍使用课程指定 import 以保持与讲义一致。
    """
    print("=== demo_memory_saver：MemorySaver 与 thread_id ===\n")
    # 预期输出 ↓
    # === demo_memory_saver：MemorySaver 与 thread_id ===
    # （空行）

    llm = get_bailian_llm()
    memory = MemorySaver()
    agent = create_react_agent(llm, [], checkpointer=memory)

    cfg_a = {"configurable": {"thread_id": "user_001"}}
    cfg_b = {"configurable": {"thread_id": "user_002"}}

    try:
        r1 = agent.invoke({"messages": [("user", "你好，我的代号是北极星。")]}, cfg_a)
        last_a1 = r1["messages"][-1]
        print("thread user_001 第1轮最后一条:", type(last_a1).__name__, getattr(last_a1, "content", "")[:80])
        # 预期输出（大模型生成，每次不同）↓
        # thread user_001 第1轮最后一条: AIMessage ...

        r2 = agent.invoke({"messages": [("user", "我刚才说的代号是什么？")]}, cfg_a)
        last_a2 = r2["messages"][-1]
        print("thread user_001 第2轮（应能回忆）:", getattr(last_a2, "content", "")[:120])
        # 预期输出（大模型生成，每次不同）↓
        # thread user_001 第2轮（应能回忆）: 你刚才说的代号是北极星。...

        r_other = agent.invoke({"messages": [("user", "我的代号是什么？")]}, cfg_b)
        last_b = r_other["messages"][-1]
        print("thread user_002（新会话，不应知道北极星）:", getattr(last_b, "content", "")[:120])
        # 预期输出（大模型生成，每次不同）↓
        # thread user_002（新会话，不应知道北极星）: 你没有告诉我……
    except Exception as e:
        print(f"[Agent 调用失败] {type(e).__name__}: {e}")
        # 预期输出（无 Key / 网络错误时）↓
        # [Agent 调用失败] ...
    print()


def demo_chain_vs_graph_memory() -> None:
    """
    对比：RunnableWithMessageHistory（session_id）与 LangGraph checkpointer（thread_id）。

    两者都解决「多轮上下文」，但挂载点不同：前者包一层链；后者由图编译时注入。
    """
    print("=== demo_chain_vs_graph_memory：链历史 vs 图检查点 ===\n")
    # 预期输出 ↓
    # === demo_chain_vs_graph_memory：链历史 vs 图检查点 ===
    # （空行）

    print(
        "| 维度 | RunnableWithMessageHistory（Ch8） | LangGraph + checkpointer（Ch9） |\n"
        "|------|-------------------------------------|----------------------------------|\n"
        "| 记忆挂载 | 包装 Runnable，get_session_history 按 session_id 取历史 | compile(..., checkpointer=...) |\n"
        "| 配置键 | configurable.session_id（与课程一致） | configurable.thread_id |\n"
        "| 典型用途 | 单链对话、LCEL | Agent 图、多节点、断点续跑、时间旅行调试 |\n"
        "| 持久化 | 取决于你传入的 history 实现（内存/Redis 等） | 取决于 Saver（Memory/File/Redis/...） |"
    )
    # 预期输出 ↓
    # | 维度 | RunnableWithMessageHistory（Ch8） | LangGraph + checkpointer（Ch9） |
    # |------|-------------------------------------|----------------------------------|
    # （表格后续行）

    llm = get_bailian_llm()

    # --- 链：RunnableWithMessageHistory ---
    from langchain_core.chat_history import InMemoryChatMessageHistory

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", "用中文极简回答。"),
            MessagesPlaceholder("history"),
            ("human", "{input}"),
        ]
    )
    chain = prompt | llm | StrOutputParser()
    store: dict[str, InMemoryChatMessageHistory] = {}

    def get_session_history(sid: str) -> InMemoryChatMessageHistory:
        if sid not in store:
            store[sid] = InMemoryChatMessageHistory()
        return store[sid]

    rwmh = RunnableWithMessageHistory(
        chain,
        get_session_history,
        input_messages_key="input",
        history_messages_key="history",
    )
    chain_cfg = {"configurable": {"session_id": "demo_session"}}

    # --- 图：create_react_agent + MemorySaver ---
    mem = MemorySaver()
    agent = create_react_agent(llm, [], checkpointer=mem)
    graph_cfg = {"configurable": {"thread_id": "demo_thread"}}

    try:
        c1 = rwmh.invoke({"input": "记住数字 42。"}, config=chain_cfg)
        print("链 第1轮:", c1[:60])
        # 预期输出（大模型生成，每次不同）↓
        # 链 第1轮: 好的，我记住数字 42。
        c2 = rwmh.invoke({"input": "刚才让你记的数字是？"}, config=chain_cfg)
        print("链 第2轮:", c2[:60])
        # 预期输出（大模型生成，每次不同）↓
        # 链 第2轮: 是 42。

        g1 = agent.invoke({"messages": [("user", "记住数字 7。")]}, graph_cfg)
        g1_last = g1["messages"][-1]
        print("图 第1轮:", getattr(g1_last, "content", "")[:60])
        # 预期输出（大模型生成，每次不同）↓
        # 图 第1轮: ...
        g2 = agent.invoke({"messages": [("user", "刚才的数字？")]}, graph_cfg)
        g2_last = g2["messages"][-1]
        print("图 第2轮:", getattr(g2_last, "content", "")[:60])
        # 预期输出（大模型生成，每次不同）↓
        # 图 第2轮: ...
    except Exception as e:
        print(f"[对比演示调用失败] {type(e).__name__}: {e}")
        # 预期输出（无 Key / 网络错误时）↓
        # [对比演示调用失败] ...
    print()


if __name__ == "__main__":
    demo_memory_concepts()
    demo_memory_saver()
    demo_chain_vs_graph_memory()
