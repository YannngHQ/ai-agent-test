"""
LangGraph 实战工作流（教材 Ch 17-1～17-4）

关键词抽取 → 检索 → 生成；内容管线（大纲/成文/润色）；多字段 state 与 reducer 快照。

═══════════════════════════════════════════════════════════════════════
知识点速览
═══════════════════════════════════════════════════════════════════════
  模式                    要点
  ───────────────────────────────────────────────────────────────────
  检索增强流水线          多节点 + 条件边（无结果则换关键词重试）
  MessagesState 管线      各节点追加 AIMessage，保留“编辑痕迹”
  Reducer 状态            Annotated + add / add_messages 累加与快照打印
  健壮性                  LLM 失败时用正则/模板 mock，保证脚本可跑通
═══════════════════════════════════════════════════════════════════════
Q&A：
  · 条件边路由函数勿用函数内定义的 TypedDict 注解参数（同 01 文件 Q&A），避免 LangGraph
    推断分支输入类型时 NameError。
═══════════════════════════════════════════════════════════════════════

运行：uv run python practice/04_workflow/02_langgraph_workflow_test.py
"""

from __future__ import annotations

import re
import sys
from operator import add
from pathlib import Path
from typing import Annotated, Any, TypedDict

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from config import get_bailian_llm
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.message import add_messages


def _llm_invoke_text(prompt: str) -> str:
    """调用百炼 LLM，失败返回空串（由上层决定 mock）。"""
    try:
        llm = get_bailian_llm()
        msg = llm.invoke([HumanMessage(prompt)])
        content = getattr(msg, "content", str(msg))
        return content if isinstance(content, str) else str(content)
    except Exception:
        return ""


def demo_keyword_extraction_workflow() -> None:
    """节点：抽关键词 → mock 搜索 → 生成回答；无结果则换关键词重试。"""

    class KWState(TypedDict, total=False):
        query: str
        keywords: list[str]
        search_hits: list[str]
        answer: str
        attempt: int

    def extract_keywords(state: KWState) -> dict:
        q = state["query"]
        raw = _llm_invoke_text(f"从用户问题中提取1~3个中文关键词，逗号分隔，不要解释：{q}")
        if raw.strip():
            parts = [p.strip() for p in re.split(r"[，,、\s]+", raw) if p.strip()]
            kws = parts[:3] if parts else []
        else:
            kws = re.findall(r"[\u4e00-\u9fff]{2,}", q)[:3] or ["默认词"]
        return {"keywords": kws}

    def mock_search(state: KWState) -> dict:
        kws = state["keywords"]
        attempt = state.get("attempt", 0)
        # 第二轮故意放宽：命中库变大
        pool = ["LangGraph", "RAG", "Agent", "教程", "向量库"]
        hits = [f"文档:{w}" for w in kws if w in pool]
        if attempt >= 1 and not hits:
            hits = [f"泛化匹配:{kws[0]}"]
        return {"search_hits": hits}

    def generate_answer(state: KWState) -> dict:
        hits = state["search_hits"]
        blob = "\n".join(hits)
        text = _llm_invoke_text(f"根据要点写一句中文回答（50字内）：\n{blob}\n问题：{state['query']}")
        if not text.strip():
            text = f"（mock）根据检索：{blob[:40]}..."
        return {"answer": text.strip()}

    def route_after_search(state) -> str:
        if state["search_hits"]:
            return "answer"
        if state.get("attempt", 0) >= 2:
            return "answer"
        return "retry"

    def bump_attempt(state: KWState) -> dict:
        return {"attempt": state.get("attempt", 0) + 1}

    graph = StateGraph(KWState)
    graph.add_node("extract", extract_keywords)
    graph.add_node("search", mock_search)
    graph.add_node("answer", generate_answer)
    graph.add_node("retry_kw", bump_attempt)
    graph.add_edge(START, "extract")
    graph.add_edge("extract", "search")
    graph.add_conditional_edges(
        "search",
        route_after_search,
        {"answer": "answer", "retry": "retry_kw"},
    )
    graph.add_edge("retry_kw", "search")
    graph.add_edge("answer", END)
    app = graph.compile()

    print("=== demo_keyword_extraction_workflow ===\n")
    # 预期输出 ↓
    # === demo_keyword_extraction_workflow ===
    out = app.invoke({"query": "如何用 LangGraph 做 RAG？"})
    print(out.get("keywords"), out.get("search_hits"), out.get("answer", "")[:60])
    # 预期输出（关键词/命中随 LLM 与 mock 变化）↓
    # ['LangGraph', 'RAG', ...] ['文档:LangGraph', ...] （回答文本或 mock 前缀）
    print()
    # 预期输出 ↓
    #


def demo_content_pipeline() -> None:
    """大纲 → 分节撰写 → 润色（MessagesState 传递）。"""

    def outline_node(state: MessagesState) -> dict:
        topic = state["messages"][0].content
        assert isinstance(topic, str)
        text = _llm_invoke_text(f"为主题「{topic}」写3行markdown大纲，每行以- 开头。")
        if not text.strip():
            text = "- 背景\n- 要点\n- 总结"
        return {"messages": [AIMessage(content=f"[大纲]\n{text}")]}

    def sections_node(state: MessagesState) -> dict:
        outline = state["messages"][-1].content
        body = _llm_invoke_text(f"根据大纲写简短正文（100字内）：\n{outline}")
        if not body.strip():
            body = "（mock）正文：LangGraph 将节点连成状态机，适合可控的多步任务。"
        return {"messages": [AIMessage(content=f"[成文]\n{body}")]}

    def polish_node(state: MessagesState) -> dict:
        draft = state["messages"][-1].content
        polished = _llm_invoke_text(f"润色以下文字，保持简洁：\n{draft}")
        if not polished.strip():
            polished = str(draft) + "（mock润色）"
        return {"messages": [AIMessage(content=f"[定稿]\n{polished}")]}

    graph = StateGraph(MessagesState)
    graph.add_node("outline", outline_node)
    graph.add_node("sections", sections_node)
    graph.add_node("polish", polish_node)
    graph.add_edge(START, "outline")
    graph.add_edge("outline", "sections")
    graph.add_edge("sections", "polish")
    graph.add_edge("polish", END)
    app = graph.compile()

    print("=== demo_content_pipeline ===\n")
    # 预期输出 ↓
    # === demo_content_pipeline ===
    res = app.invoke({"messages": [HumanMessage("LangGraph 工作流入门")]})
    for m in res["messages"]:
        c = getattr(m, "content", "")
        print(type(m).__name__, str(c)[:50].replace("\n", "\\n"))
    # 预期输出（大模型生成，每次不同）↓
    # HumanMessage LangGraph 工作流入门
    # AIMessage [大纲]\n- 背景\n...
    # AIMessage [成文]\n...
    # AIMessage [定稿]\n...
    print()
    # 预期输出 ↓
    #


def demo_state_management() -> None:
    """多字段 TypedDict + 自定义 reducer + 节点快照。"""

    def snap(name: str, s: dict[str, Any]) -> None:
        print(f"--- 节点后 [{name}] ---", s.get("log", []), "counter=", s.get("counter"))
        # 预期输出 ↓
        # --- 节点后 [xxx] --- [...] counter= N

    class RichState(TypedDict, total=False):
        messages: Annotated[list[BaseMessage], add_messages]
        notes: Annotated[list[str], add]
        counter: int
        log: Annotated[list[str], add]

    def step_a(state: RichState) -> dict:
        return {
            "messages": [HumanMessage("stepA")],
            "notes": ["note-a"],
            "counter": state.get("counter", 0) + 1,
            "log": ["A"],
        }

    def step_b(state: RichState) -> dict:
        return {
            "messages": [AIMessage("reply-B")],
            "notes": ["note-b"],
            "counter": state.get("counter", 0) + 1,
            "log": ["B"],
        }

    def node_a(state: RichState) -> dict:
        upd = step_a(state)
        snap(
            "node_a",
            {
                "log": list(state.get("log", [])) + list(upd.get("log", [])),
                "counter": upd.get("counter", 0),
            },
        )
        return upd

    def node_b(state: RichState) -> dict:
        upd = step_b(state)
        snap(
            "node_b",
            {
                "log": list(state.get("log", [])) + list(upd.get("log", [])),
                "counter": upd.get("counter", 0),
            },
        )
        return upd

    graph = StateGraph(RichState)
    graph.add_node("a", node_a)
    graph.add_node("b", node_b)
    graph.add_edge(START, "a")
    graph.add_edge("a", "b")
    graph.add_edge("b", END)
    app = graph.compile()

    print("=== demo_state_management ===\n")
    # 预期输出 ↓
    # === demo_state_management ===
    final = app.invoke({"counter": 0})
    print("最终 messages 条数:", len(final["messages"]))
    # 预期输出 ↓
    # 最终 messages 条数: 2
    print("notes:", final["notes"])
    # 预期输出 ↓
    # notes: ['note-a', 'note-b']
    print("log:", final["log"])
    # 预期输出 ↓
    # log: ['A', 'B']
    print()
    # 预期输出 ↓
    #


def main() -> None:
    demo_keyword_extraction_workflow()
    demo_content_pipeline()
    demo_state_management()


if __name__ == "__main__":
    main()
