"""
多智能体 Supervisor 架构（教材 Ch 17-5～17-7）

中心调度节点根据任务把状态路由到专家子图（或 ReAct Agent），专家完成后回到 Supervisor，直到 FINISH。

═══════════════════════════════════════════════════════════════════════
知识点速览
═══════════════════════════════════════════════════════════════════════
  模式              说明
  ───────────────────────────────────────────────────────────────────
  Supervisor        一个路由节点 + add_conditional_edges(next → 专家或 END)
  专家节点          函数或 compile 后的子图；结束边回到 supervisor
  工具型专家        create_react_agent(llm, tools) 作为节点接入同一 messages 通道
  可观测性          记录 name/tool_calls/content，终端分层缩进展示
═══════════════════════════════════════════════════════════════════════

运行：uv run python practice/04_workflow/03_multi_agent_supervisor_test.py
"""

from __future__ import annotations

import sys
import warnings
from operator import add
from pathlib import Path
from typing import Annotated, Literal, TypedDict

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

warnings.filterwarnings(
    "ignore",
    message=r".*create_react_agent has been moved.*",
    category=DeprecationWarning,
)

from config import get_bailian_llm
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import create_react_agent


def _safe_llm_route(prompt: str) -> str:
    try:
        llm = get_bailian_llm()
        r = llm.invoke([HumanMessage(prompt)])
        c = getattr(r, "content", "") or ""
        return c.strip() if isinstance(c, str) else str(c).strip()
    except Exception:
        return ""


def demo_supervisor_concept() -> None:
    """说明 Supervisor：中心路由器 + 多专家 + 回到调度循环。"""
    print("=== demo_supervisor_concept ===\n")
    # 预期输出 ↓
    # === demo_supervisor_concept ===
    text = """
    Supervisor 模式：Supervisor 节点读取任务与上下文，输出 next ∈ {专家名, FINISH}。
    条件边把流程导向对应专家；专家更新 state（如 messages）后固定连回 Supervisor。
    与单 Agent 多工具的区别：专家可有独立子图、独立工具集与提示，边界清晰、易扩展。
    """.strip()
    print(text)
    # 预期输出 ↓
    # Supervisor 模式：Supervisor 节点读取任务...
    print()
    # 预期输出 ↓
    #


class TeamState(TypedDict, total=False):
    """多智能体共享：对话 + 下一跳 + 执行日志。"""

    messages: Annotated[list[BaseMessage], add_messages]
    next: str
    exec_log: Annotated[list[str], add]
    supervisor_hops: int


def demo_simple_supervisor() -> None:
    """Supervisor + researcher / writer / reviewer 三个专家（纯函数节点）。"""

    def _task_text(state: TeamState) -> str:
        for m in state["messages"]:
            if isinstance(m, HumanMessage):
                c = m.content
                if isinstance(c, str):
                    return c
        return ""

    def supervisor_node(state: TeamState) -> dict:
        task = _task_text(state)
        done_names = {
            getattr(m, "name", "")
            for m in state["messages"]
            if isinstance(m, AIMessage) and getattr(m, "name", None)
        }
        if done_names & {"researcher", "writer", "reviewer"}:
            return {
                "next": "FINISH",
                "exec_log": ["Supervisor → FINISH（已有专家产出，结束循环）"],
            }

        hint = _safe_llm_route(
            "只输出一个词：researcher / writer / reviewer / FINISH。"
            "researcher=查资料，writer=写稿，reviewer=审稿。任务："
            + task[:200]
        )
        nxt: Literal["researcher", "writer", "reviewer", "FINISH"]
        if "researcher" in hint.lower():
            nxt = "researcher"
        elif "writer" in hint.lower():
            nxt = "writer"
        elif "reviewer" in hint.lower():
            nxt = "reviewer"
        elif "finish" in hint.lower() or "结束" in hint:
            nxt = "FINISH"
        else:
            if any(k in task for k in ("查", "搜", "资料", "检索")):
                nxt = "researcher"
            elif any(k in task for k in ("写", "稿", "文章")):
                nxt = "writer"
            elif any(k in task for k in ("审", "评", "改错")):
                nxt = "reviewer"
            else:
                nxt = "FINISH"

        log = [f"Supervisor → next={nxt}"]
        return {"next": nxt, "exec_log": log}

    def researcher_node(state: TeamState) -> dict:
        task = _task_text(state)
        body = f"[研究员] 已检索关键词：{task[:24]} → 摘要要点（mock）。"
        return {
            "messages": [AIMessage(content=body, name="researcher")],
            "exec_log": ["  researcher: 产出摘要"],
        }

    def writer_node(state: TeamState) -> dict:
        task = _task_text(state)
        body = f"[撰稿人] 根据任务撰写草稿：{task[:24]}...（mock）"
        return {
            "messages": [AIMessage(content=body, name="writer")],
            "exec_log": ["  writer: 产出草稿"],
        }

    def reviewer_node(state: TeamState) -> dict:
        body = "[审稿人] 建议：结构清晰，补充结论段。（mock）"
        return {
            "messages": [AIMessage(content=body, name="reviewer")],
            "exec_log": ["  reviewer: 审稿意见"],
        }

    def route_supervisor(state: TeamState) -> str:
        return state.get("next", "FINISH")

    graph = StateGraph(TeamState)
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("researcher", researcher_node)
    graph.add_node("writer", writer_node)
    graph.add_node("reviewer", reviewer_node)
    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges(
        "supervisor",
        route_supervisor,
        {
            "researcher": "researcher",
            "writer": "writer",
            "reviewer": "reviewer",
            "FINISH": END,
        },
    )
    graph.add_edge("researcher", "supervisor")
    graph.add_edge("writer", "supervisor")
    graph.add_edge("reviewer", "supervisor")
    app = graph.compile()

    print("=== demo_simple_supervisor ===\n")
    # 预期输出 ↓
    # === demo_simple_supervisor ===
    out = app.invoke(
        {
            "messages": [HumanMessage("先查资料再写短文：LangGraph 简介")],
            "exec_log": [],
        }
    )
    print("next 最终:", out.get("next"))
    # 预期输出（路由依赖 LLM/关键词，多为 FINISH）↓
    # next 最终: FINISH
    for line in out.get("exec_log", [])[-8:]:
        print(line)
    # 预期输出 ↓
    # Supervisor → next=researcher
    #   researcher: 产出摘要
    # Supervisor → FINISH（已有专家产出，结束循环）
    print()
    # 预期输出 ↓
    #


def demo_supervisor_with_tools() -> None:
    """Supervisor + 两名 create_react_agent 专家（检索工具 / 代码工具），失败则打印 mock 流程。"""

    @tool
    def mock_search_tool(query: str) -> str:
        """根据查询返回模拟搜索结果（无网络）。"""
        return f"search_hit:{query.strip()[:40]}"

    @tool
    def mock_python_tool(snippet: str) -> str:
        """假装执行一小段 Python，返回固定输出（不真实 exec）。"""
        return f"mock_exec: len={len(snippet)}"

    def run_with_agents() -> None:
        llm = get_bailian_llm()
        research_agent = create_react_agent(llm, [mock_search_tool])
        code_agent = create_react_agent(llm, [mock_python_tool])

        def run_research(state: TeamState) -> dict:
            before = len(state["messages"])
            try:
                sub = research_agent.invoke({"messages": list(state["messages"])})
                full = sub.get("messages", [])
            except Exception:
                full = list(state["messages"])
            delta = full[before:] if len(full) >= before else []
            if not delta:
                delta = [
                    AIMessage(
                        content="[mock] 检索摘要：LangGraph 是状态机式多步编排框架。",
                        name="research",
                    )
                ]
            return {
                "messages": delta,
                "exec_log": ["  [research] ReAct 子图已执行（无增量则 mock）"],
            }

        def run_code(state: TeamState) -> dict:
            before = len(state["messages"])
            try:
                sub = code_agent.invoke({"messages": list(state["messages"])})
                full = sub.get("messages", [])
            except Exception:
                full = list(state["messages"])
            delta = full[before:] if len(full) >= before else []
            if not delta:
                delta = [
                    AIMessage(
                        content="[mock] 代码执行结果：print(len('hi')) → 2",
                        name="code",
                    )
                ]
            return {
                "messages": delta,
                "exec_log": ["  [code] ReAct 子图已执行（无增量则 mock）"],
            }

        def sup(state: TeamState) -> dict:
            hops = state.get("supervisor_hops", 0)
            if hops >= 4:
                return {
                    "next": "FINISH",
                    "supervisor_hops": hops + 1,
                    "exec_log": ["Supervisor(tool版) → FINISH（达到最大调度次数）"],
                }
            if any(isinstance(m, ToolMessage) for m in state["messages"]):
                return {
                    "next": "FINISH",
                    "supervisor_hops": hops + 1,
                    "exec_log": ["Supervisor(tool版) → FINISH（已出现工具结果）"],
                }
            if any(
                isinstance(m, AIMessage) and getattr(m, "name", "") in ("research", "code")
                for m in state["messages"]
            ):
                return {
                    "next": "FINISH",
                    "supervisor_hops": hops + 1,
                    "exec_log": ["Supervisor(tool版) → FINISH（专家已回复）"],
                }

            msgs = state["messages"]
            last_human = ""
            for m in reversed(msgs):
                if isinstance(m, HumanMessage):
                    lc = m.content
                    last_human = lc if isinstance(lc, str) else str(lc)
                    break
            hint = _safe_llm_route(
                "只输出一个词：research / code / FINISH。用户："
                + last_human[:180]
            )
            if "research" in hint.lower() or "搜" in last_human or "检索" in last_human:
                nxt = "research"
            elif "code" in hint.lower() or "代码" in last_human or "python" in last_human.lower():
                nxt = "code"
            else:
                nxt = "FINISH"
            return {
                "next": nxt,
                "supervisor_hops": hops + 1,
                "exec_log": [f"Supervisor(tool版) → {nxt}"],
            }

        def route(s: TeamState) -> str:
            return s.get("next", "FINISH")

        g = StateGraph(TeamState)
        g.add_node("supervisor", sup)
        g.add_node("research", run_research)
        g.add_node("code", run_code)
        g.add_edge(START, "supervisor")
        g.add_conditional_edges(
            "supervisor",
            route,
            {"research": "research", "code": "code", "FINISH": END},
        )
        g.add_edge("research", "supervisor")
        g.add_edge("code", "supervisor")
        app = g.compile()
        final = app.invoke(
            {
                "messages": [HumanMessage("请用工具检索 LangGraph 文档要点")],
                "exec_log": [],
                "supervisor_hops": 0,
            }
        )
        print("工具版 supervisor 完成，消息条数:", len(final["messages"]))
        # 预期输出（LLM 正常时条数更多；失败时 mock 至少 +1）↓
        # 工具版 supervisor 完成，消息条数: 2 或更多
        for row in final.get("exec_log", []):
            print(row)
        # 预期输出 ↓
        # Supervisor(tool版) → research
        #   [research] ReAct 子图已执行（无增量则 mock）
        # Supervisor(tool版) → FINISH（已出现工具结果）

    print("=== demo_supervisor_with_tools ===\n")
    # 预期输出 ↓
    # === demo_supervisor_with_tools ===
    try:
        run_with_agents()
    except Exception as e:
        print("（mock）ReAct 子图未运行:", type(e).__name__, str(e)[:80])
        # 预期输出 ↓
        # （mock）ReAct 子图未运行: ...
    print()
    # 预期输出 ↓
    #


def demo_structured_output() -> None:
    """格式化打印：活跃智能体、工具调用与返回摘要（缩进 + 简单 ANSI 颜色）。"""

    CYAN = "\033[36m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    RESET = "\033[0m"

    def supervisor_node(state: TeamState) -> dict:
        return {"next": "worker", "exec_log": ["[supervisor] 委派 worker"]}

    def worker_node(state: TeamState) -> dict:
        tc = AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "mock_search_tool",
                    "args": {"query": "test"},
                    "id": "call-1",
                    "type": "tool_call",
                }
            ],
            name="worker",
        )
        tm = ToolMessage(content="命中:mock", tool_call_id="call-1", name="mock_search_tool")
        summary = AIMessage(content="最终答复：基于工具结果。（mock）", name="worker")
        return {
            "messages": [tc, tm, summary],
            "exec_log": ["[worker] tool_calls → ToolMessage → 最终 AIMessage"],
        }

    def route(s: TeamState) -> str:
        return s.get("next", "FINISH")

    g = StateGraph(TeamState)
    g.add_node("supervisor", supervisor_node)
    g.add_node("worker", worker_node)
    g.add_edge(START, "supervisor")
    g.add_conditional_edges(
        "supervisor",
        route,
        {"worker": "worker", "FINISH": END},
    )
    g.add_edge("worker", END)
    app = g.compile()

    print("=== demo_structured_output ===\n")
    # 预期输出 ↓
    # === demo_structured_output ===
    print(f"{CYAN}执行轨迹（结构化）{RESET}")
    # 预期输出 ↓
    # 执行轨迹（结构化）（终端可能显示 ANSI 颜色）

    def fmt_message(m: BaseMessage, indent: str) -> None:
        name = getattr(m, "name", None) or type(m).__name__
        if isinstance(m, AIMessage) and m.tool_calls:
            print(f"{indent}{YELLOW}[{name}] tool_calls:{RESET}", len(m.tool_calls))
            # 预期输出 ↓
            #   [worker] tool_calls: 1
            for tc in m.tool_calls:
                if isinstance(tc, dict):
                    d = tc
                else:
                    d = {
                        "name": getattr(tc, "name", ""),
                        "args": getattr(tc, "args", {}),
                    }
                print(f"{indent}  · {d.get('name', '')} args={d.get('args', {})}")
                # 预期输出 ↓
                #   · mock_search_tool args={'query': 'test'}
        elif isinstance(m, ToolMessage):
            print(f"{indent}{GREEN}[tool]{RESET} {m.name} → {str(m.content)[:40]}")
            # 预期输出 ↓
            # [tool] mock_search_tool → 命中:mock
        else:
            c = getattr(m, "content", "")
            c = c if isinstance(c, str) else str(c)
            print(f"{indent}{GREEN}[{name}]{RESET} {c[:60]}")
            # 预期输出 ↓
            # [worker] 最终答复：...

    final = app.invoke({"messages": [HumanMessage("结构化日志演示")], "exec_log": []})
    for m in final["messages"]:
        fmt_message(m, "  ")
    print()
    # 预期输出 ↓
    #


def main() -> None:
    demo_supervisor_concept()
    demo_simple_supervisor()
    demo_supervisor_with_tools()
    demo_structured_output()


if __name__ == "__main__":
    main()
