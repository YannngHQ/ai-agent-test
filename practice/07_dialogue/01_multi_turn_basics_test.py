"""
第 8 章 · 多轮对话基础（8-1～8-6）
================================

多轮对话原理、LCEL 链、内存历史与 RunnableWithMessageHistory。

═══════════════════════════════════════════════════════════════════════
知识点速览
═══════════════════════════════════════════════════════════════════════
| 主题 | 要点 |
|------|------|
| 为何要多轮 | 模型无状态；需把历史注入上下文（受 context window 限制） |
| LCEL | ChatPromptTemplate + MessagesPlaceholder + LLM + StrOutputParser |
| InMemoryChatMessageHistory | 内存中增删查消息 |
| RunnableWithMessageHistory | 按 session_id 自动读写历史、拼进链输入 |
| session_id | 多用户隔离记忆，通过 config["configurable"]["session_id"] 传入 |
| API Key | 须为 ASCII；中文占位符会致 Bearer 头 UnicodeEncodeError（换真实 Key） |
═══════════════════════════════════════════════════════════════════════

运行：uv run python practice/07_dialogue/01_multi_turn_basics_test.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from langchain_core.chat_history import InMemoryChatMessageHistory
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables.history import RunnableWithMessageHistory

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from config import get_bailian_llm


def _print_llm_error(exc: BaseException) -> None:
    """统一打印 LLM 失败原因（含中文占位 Key 导致 Bearer 头编码失败）。"""
    if isinstance(exc, UnicodeEncodeError):
        print(
            "[LLM 调用失败] HTTP 头需 ASCII：请把 .env 里 BAILIAN_API_KEY 换成真实 Key，"
            "勿使用中文占位符。"
        )
        print(f"  详情: {exc}")
        return
    print(f"[API 不可用或调用失败] {type(exc).__name__}: {exc}")


def demo_dialogue_principle() -> None:
    """
    说明：为什么需要「多轮」设计（上下文窗口 + 历史注入）。

    大模型单次调用互不关联；要让助手「记得」前文，必须把历史消息
    一并放进本轮 prompt（或摘要/检索替代），且总长不能超过模型的 context window。
    """
    print("=== demo_dialogue_principle：多轮对话在解决什么问题 ===\n")
    # 预期输出 ↓
    # === demo_dialogue_principle：多轮对话在解决什么问题 ===
    # （空行）

    points = [
        "无状态：每次 API 调用默认不知道上一轮用户说了什么。",
        "历史注入：把 Human/AI 消息列表插入模板（如 MessagesPlaceholder）。",
        "窗口限制：历史越长占用 token 越多，需截断、摘要或外部记忆。",
    ]
    for i, p in enumerate(points, 1):
        print(f"  {i}. {p}")
    # 预期输出 ↓
    #   1. 无状态：每次 API 调用默认不知道上一轮用户说了什么。
    #   2. 历史注入：把 Human/AI 消息列表插入模板（如 MessagesPlaceholder）。
    #   3. 窗口限制：历史越长占用 token 越多，需截断、摘要或外部记忆。
    print()
    print("结论：多轮 = 由应用侧维护 history，并在每轮调用时交给链/模型。")
    # 预期输出 ↓
    # 结论：多轮 = 由应用侧维护 history，并在每轮调用时交给链/模型。
    print()


def demo_lcel_dialogue() -> None:
    """ChatPromptTemplate + MessagesPlaceholder + LLM 管道，适合聊天格式。"""
    print("=== demo_lcel_dialogue：LCEL 对话链 ===\n")
    # 预期输出 ↓
    # === demo_lcel_dialogue：LCEL 对话链 ===
    # （空行）

    llm = get_bailian_llm()
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", "你是简洁的中文助手，回答控制在两三句话。"),
            MessagesPlaceholder(variable_name="history"),
            ("human", "{input}"),
        ]
    )
    chain = prompt | llm | StrOutputParser()

    history: list = [
        HumanMessage(content="我叫阿朗。"),
        AIMessage(content="你好阿朗，有什么可以帮你？"),
    ]
    try:
        out = chain.invoke({"input": "我刚才怎么称呼自己？", "history": history})
        print(f"模型回复: {out}")
        # 预期输出（大模型生成，每次不同）↓
        # 模型回复: 你刚才说自己叫阿朗。
    except Exception as e:
        _print_llm_error(e)
        # 预期输出（Key 为中文占位 → UnicodeEncodeError）↓
        # [LLM 调用失败] HTTP 头需 ASCII：请把 .env 里 BAILIAN_API_KEY 换成真实 Key，勿使用中文占位符。
        #   详情: 'ascii' codec can't encode characters ...
        # 预期输出（其他错误）↓
        # [API 不可用或调用失败] ... : ...
    print()


def demo_message_history() -> None:
    """用 InMemoryChatMessageHistory 管理消息（无需每次手写 list）。"""
    print("=== demo_message_history：InMemoryChatMessageHistory ===\n")
    # 预期输出 ↓
    # === demo_message_history：InMemoryChatMessageHistory ===
    # （空行）

    hist = InMemoryChatMessageHistory()
    hist.add_user_message("项目代号是 Phoenix。")
    hist.add_ai_message("已记录：代号 Phoenix。")
    print("messages 条数:", len(hist.messages))
    # 预期输出 ↓
    # messages 条数: 2
    for m in hist.messages:
        print(f"  - {m.__class__.__name__}: {m.content}")
    # 预期输出 ↓
    #   - HumanMessage: 项目代号是 Phoenix。
    #   - AIMessage: 已记录：代号 Phoenix。
    print()


def demo_runnable_with_history() -> None:
    """
    RunnableWithMessageHistory：按 session_id 自动注入 history、并写回新消息。

    与教程一致的键名：input_messages_key=\"input\"，history_messages_key=\"history\"。
    """
    print("=== demo_runnable_with_history：RunnableWithMessageHistory ===\n")
    # 预期输出 ↓
    # === demo_runnable_with_history：RunnableWithMessageHistory ===
    # （空行）

    llm = get_bailian_llm()
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", "你是中文助手，回答简短。"),
            MessagesPlaceholder(variable_name="history"),
            ("human", "{input}"),
        ]
    )
    chain = prompt | llm | StrOutputParser()

    store: dict[str, InMemoryChatMessageHistory] = {}

    def get_session_history(session_id: str) -> InMemoryChatMessageHistory:
        if session_id not in store:
            store[session_id] = InMemoryChatMessageHistory()
        return store[session_id]

    chain_with_history = RunnableWithMessageHistory(
        chain,
        get_session_history,
        input_messages_key="input",
        history_messages_key="history",
    )
    cfg = {"configurable": {"session_id": "user_001"}}
    try:
        r1 = chain_with_history.invoke({"input": "你好，我在学 LangChain。"}, config=cfg)
        print("第1轮:", r1)
        # 预期输出（大模型生成，每次不同）↓
        # 第1轮: 你好！LangChain 很适合做应用侧编排……
        r2 = chain_with_history.invoke({"input": "我上一条说了在学啥？"}, config=cfg)
        print("第2轮:", r2)
        # 预期输出（大模型生成，每次不同）↓
        # 第2轮: 你上一条说你在学 LangChain。
    except Exception as e:
        _print_llm_error(e)
        # 预期输出（无 Key / 网络错误时）↓
        # [API 不可用或调用失败] ...
    print()


def demo_interactive_loop() -> None:
    """模拟固定 3 轮对话循环（生产上可改为 input() 读终端）。"""
    print("=== demo_interactive_loop：3 轮模拟对话 ===\n")
    # 预期输出 ↓
    # === demo_interactive_loop：3 轮模拟对话 ===
    # （空行）

    llm = get_bailian_llm()
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", "记住用户昵称，用中文简短回复。"),
            MessagesPlaceholder(variable_name="history"),
            ("human", "{input}"),
        ]
    )
    chain = prompt | llm | StrOutputParser()

    store: dict[str, InMemoryChatMessageHistory] = {}

    def get_session_history(session_id: str) -> InMemoryChatMessageHistory:
        if session_id not in store:
            store[session_id] = InMemoryChatMessageHistory()
        return store[session_id]

    wrapped = RunnableWithMessageHistory(
        chain,
        get_session_history,
        input_messages_key="input",
        history_messages_key="history",
    )
    config = {"configurable": {"session_id": "sim_loop"}}
    turns = [
        "叫我小克就行。",
        "用两个字形容你现在的心情。",
        "我叫什么来着？",
    ]
    for i, text in enumerate(turns, 1):
        print(f"[轮次 {i}] 用户: {text}")
        # 预期输出 ↓
        # [轮次 1] 用户: 叫我小克就行。
        # （每轮一行，内容见下）
        try:
            reply = wrapped.invoke({"input": text}, config=config)
            print(f"[轮次 {i}] 助手: {reply}")
            # 预期输出（大模型生成，每次不同）↓
            # [轮次 1] 助手: 好的小克！……
        except Exception as e:
            print(f"[轮次 {i}] ", end="")
            _print_llm_error(e)
            # 预期输出（无 Key / 网络错误时）↓
            # [轮次 1] [API 不可用或调用失败] ...
        print()
    # 预期输出 ↓
    # （轮次 2、3 类似；第 3 轮模型应能利用历史提到「小克」）


if __name__ == "__main__":
    demo_dialogue_principle()
    demo_lcel_dialogue()
    demo_message_history()
    demo_runnable_with_history()
    demo_interactive_loop()
