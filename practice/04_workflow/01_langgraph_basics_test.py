"""
LangGraph 基础（教材 Ch 16-4～16-6）

用 StateGraph 搭建有向图：节点、边、条件路由、循环与 MessagesState；并导出 Mermaid / ASCII 可视化。

═══════════════════════════════════════════════════════════════════════
知识点速览
═══════════════════════════════════════════════════════════════════════
  概念              说明
  ───────────────────────────────────────────────────────────────────
  StateGraph        状态模式 + 节点注册 + 边连接，编译后 invoke
  Node              接收 state，返回 dict（要合并/归约的字段更新）
  Edge              add_edge(a, b) 固定跳转；START / END 为入口出口
  条件边            add_conditional_edges(源, 路由函数, 路径映射表)
  TypedDict         用 Annotated[..., add] 做列表累加等 reducer
  MessagesState     内置 messages + add_messages，适合对话型图
═══════════════════════════════════════════════════════════════════════
Q&A：
  · add_conditional_edges 的路由函数参数不要注解为「定义在函数体内的 TypedDict」，
    LangGraph 会对路由函数 get_type_hints，易触发 ForwardRef / NameError；写成无类型注解的
    (state) 即可。
  · print_ascii() 依赖 grandalf；未安装时用 try/ImportError 提示 uv add grandalf。
═══════════════════════════════════════════════════════════════════════

运行：uv run python practice/04_workflow/01_langgraph_basics_test.py
"""

from __future__ import annotations

import sys
from operator import add
from pathlib import Path
from typing import Annotated, Literal, TypedDict

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import END, START, MessagesState, StateGraph


def demo_langgraph_concepts() -> None:
    """说明 LangGraph 核心术语（StateGraph / Node / Edge / 条件路由 / START·END）。"""
    print("=== demo_langgraph_concepts：核心概念 ===\n")
    # 预期输出 ↓
    # === demo_langgraph_concepts：核心概念 ===
    lines = [
        "StateGraph(StateSchema)：在 StateSchema 上注册节点与边，compile() 得到可执行应用。",
        "Node：普通 Python 可调用对象；入参为当前 state，返回要写入 state 的字段字典。",
        "Edge：add_edge('a','b') 表示 a 执行完后必定进入 b。",
        "条件路由：add_conditional_edges('router', fn, {键: 下一节点或 END})，fn 返回映射键。",
        "START：图入口；END：终止；通常 add_edge(START, 首个节点)。",
    ]
    for line in lines:
        print(line)
        # 预期输出 ↓
        # （与 lines 中对应行一致）
    print()
    # 预期输出 ↓
    #


def demo_linear_workflow() -> None:
    """线性图：input → process → output（TypedDict 状态）。"""

    class LineState(TypedDict, total=False):
        text: str
        upper: str
        summary: str

    def load_input(state: LineState) -> dict:
        return {"text": state.get("text", "hello langgraph")}

    def process_upper(state: LineState) -> dict:
        return {"upper": state["text"].upper()}

    def finalize(state: LineState) -> dict:
        return {"summary": f"LEN={len(state['upper'])}"}

    graph = StateGraph(LineState)
    graph.add_node("input", load_input)
    graph.add_node("process", process_upper)
    graph.add_node("output", finalize)
    graph.add_edge(START, "input")
    graph.add_edge("input", "process")
    graph.add_edge("process", "output")
    graph.add_edge("output", END)
    app = graph.compile()

    print("=== demo_linear_workflow：线性 ===\n")
    # 预期输出 ↓
    # === demo_linear_workflow：线性 ===
    result = app.invoke({})
    print(result)
    # 预期输出 ↓
    # {'text': 'hello langgraph', 'upper': 'HELLO LANGGRAPH', 'summary': 'LEN=15'}
    print()
    # 预期输出 ↓
    #


def demo_conditional_workflow() -> None:
    """条件路由：先分类，再进入不同处理节点。"""

    class RouteState(TypedDict, total=False):
        query: str
        category: Literal["tech", "chat", "other"]
        reply: str

    def classify_node(state: RouteState) -> dict:
        q = state.get("query", "")
        if any(k in q for k in ("代码", "Python", "bug")):
            cat: Literal["tech", "chat", "other"] = "tech"
        elif any(k in q for k in ("你好", "天气", "闲聊")):
            cat = "chat"
        else:
            cat = "other"
        return {"category": cat}

    def tech_handler(state: RouteState) -> dict:
        return {"reply": f"[技术] 已记录技术问题：{state['query']}"}

    def chat_handler(state: RouteState) -> dict:
        return {"reply": f"[闲聊] 友好回应：{state['query']}"}

    def other_handler(state: RouteState) -> dict:
        return {"reply": f"[通用] 转人工队列：{state['query']}"}

    def route_fn(state) -> str:
        return state["category"]

    graph = StateGraph(RouteState)
    graph.add_node("classify", classify_node)
    graph.add_node("tech", tech_handler)
    graph.add_node("chat", chat_handler)
    graph.add_node("other", other_handler)
    graph.add_edge(START, "classify")
    graph.add_conditional_edges(
        "classify",
        route_fn,
        {"tech": "tech", "chat": "chat", "other": "other"},
    )
    graph.add_edge("tech", END)
    graph.add_edge("chat", END)
    graph.add_edge("other", END)
    app = graph.compile()

    print("=== demo_conditional_workflow：条件分支 ===\n")
    # 预期输出 ↓
    # === demo_conditional_workflow：条件分支 ===
    r1 = app.invoke({"query": "Python 报错怎么查"})
    print(r1["category"], r1["reply"])
    # 预期输出 ↓
    # tech [技术] 已记录技术问题：Python 报错怎么查
    r2 = app.invoke({"query": "你好呀"})
    print(r2["category"], r2["reply"])
    # 预期输出 ↓
    # chat [闲聊] 友好回应：你好呀
    print()
    # 预期输出 ↓
    #


def demo_loop_workflow() -> None:
    """循环：草稿 → 审查 → 未通过则 refine，直到通过或达到最大轮数。"""

    class LoopState(TypedDict, total=False):
        draft: str
        round: int
        review_ok: bool
        review_note: str
        max_rounds: int

    def draft_node(state: LoopState) -> dict:
        r = state.get("round", 0)
        base = state.get("draft", "初稿：介绍 LangGraph。")
        if r == 0:
            return {"draft": base, "round": 0}
        return {"draft": base + "（已按意见压缩）", "round": r}

    def review_node(state: LoopState) -> dict:
        r = state.get("round", 0)
        max_r = state.get("max_rounds", 2)
        # 简单规则：第 1 轮不通过，第 2 轮起通过
        ok = r >= 1
        return {"review_ok": ok, "review_note": "通过" if ok else "请缩短"}

    def refine_node(state: LoopState) -> dict:
        return {"round": state.get("round", 0) + 1}

    def after_review(state) -> str:
        if state.get("review_ok"):
            return "done"
        if state.get("round", 0) >= state.get("max_rounds", 2):
            return "done"
        return "refine"

    graph = StateGraph(LoopState)
    graph.add_node("draft", draft_node)
    graph.add_node("review", review_node)
    graph.add_node("refine", refine_node)
    graph.add_edge(START, "draft")
    graph.add_edge("draft", "review")
    graph.add_conditional_edges(
        "review",
        after_review,
        {"refine": "refine", "done": END},
    )
    graph.add_edge("refine", "draft")
    app = graph.compile()

    print("=== demo_loop_workflow：循环精炼 ===\n")
    # 预期输出 ↓
    # === demo_loop_workflow：循环精炼 ===
    out = app.invoke({"max_rounds": 3})
    print(out["draft"], out["review_ok"], out["round"])
    # 预期输出 ↓
    # 初稿：介绍 LangGraph。（已按意见压缩） True 1
    print()
    # 预期输出 ↓
    #


def demo_messages_state() -> None:
    """MessagesState：多轮消息在节点间累加。"""

    def echo_assistant(state: MessagesState) -> dict:
        msgs = state["messages"]
        last = msgs[-1]
        text = getattr(last, "content", str(last))
        return {"messages": [AIMessage(content=f"助手收到：{text}")]}

    graph = StateGraph(MessagesState)
    graph.add_node("assistant", echo_assistant)
    graph.add_edge(START, "assistant")
    graph.add_edge("assistant", END)
    app = graph.compile()

    print("=== demo_messages_state：对话状态 ===\n")
    # 预期输出 ↓
    # === demo_messages_state：对话状态 ===
    res = app.invoke({"messages": [HumanMessage("用户第一条")]})
    for m in res["messages"]:
        print(type(m).__name__, getattr(m, "content", m))
    # 预期输出 ↓
    # HumanMessage 用户第一条
    # AIMessage 助手收到：用户第一条
    print()
    # 预期输出 ↓
    #


def demo_graph_visualization() -> None:
    """get_graph().draw_mermaid() / print_ascii() 可视化（ASCII 需 grandalf）。"""

    class VState(TypedDict, total=False):
        x: int

    def n_a(state: VState) -> dict:
        return {"x": state.get("x", 0) + 1}

    def n_b(state: VState) -> dict:
        return {"x": state["x"] * 2}

    graph = StateGraph(VState)
    graph.add_node("double_step", n_b)
    graph.add_node("inc", n_a)
    graph.add_edge(START, "inc")
    graph.add_edge("inc", "double_step")
    graph.add_edge("double_step", END)
    app = graph.compile()

    print("=== demo_graph_visualization：Mermaid / ASCII ===\n")
    # 预期输出 ↓
    # === demo_graph_visualization：Mermaid / ASCII ===
    mermaid = app.get_graph().draw_mermaid()
    print(mermaid[:120].replace("\n", " "), "...")
    # 预期输出 ↓
    # --- config: ... graph TD; __start__ ... （前缀与图结构有关，截断显示）
    print()
    # 预期输出 ↓
    #
    try:
        app.get_graph().print_ascii()
        # 预期输出 ↓
        # （依赖 grandalf：若已安装则打印 ASCII 拓扑；否则进入 except）
    except ImportError:
        print("print_ascii 需要安装 grandalf：uv add grandalf")
        # 预期输出 ↓
        # print_ascii 需要安装 grandalf：uv add grandalf
    print()
    # 预期输出 ↓
    #


def main() -> None:
    demo_langgraph_concepts()
    demo_linear_workflow()
    demo_conditional_workflow()
    demo_loop_workflow()
    demo_messages_state()
    demo_graph_visualization()


if __name__ == "__main__":
    main()
