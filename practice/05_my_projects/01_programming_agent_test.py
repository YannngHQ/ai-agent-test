"""
5-1 编程智能体实战：LangGraph Supervisor 架构

将 Ch 18～19 编程智能体项目浓缩为可运行示例：Supervisor 根据任务在「终端 / 数据库 / 知识库」三名专家之间路由，
每名专家为带独立工具集的 ReAct 子图（create_react_agent）；沙盒目录隔离副作用。

═══════════════════════════════════════════════════════════════════════
知识点速览
═══════════════════════════════════════════════════════════════════════
  概念              说明
  ───────────────────────────────────────────────────────────────────
  Supervisor        中心节点用 LLM（或手写策略）输出 next_agent，条件边分发
  MessagesState 扩展 在 messages 之外增加 next_agent / task_plan / exec_log
  专家子图          create_react_agent(llm, tools, prompt) 在节点内 invoke，增量写回 messages
  沙盒              tempfile.mkdtemp() 作为 cwd 与 DB/KB 根目录，演示后 shutil.rmtree
  可观测性          exec_log 用 Annotated[list, add] 累积调度与工具级日志
═══════════════════════════════════════════════════════════════════════

Q&A
────────────────────────────────────────────────────────────────────────
  Q: invoke 时报 UnicodeEncodeError: ascii codec can't encode...（httpx Headers）？
  A: 多为 Authorization 等请求头含非 ASCII（如 Key 里误粘贴中文）。请保证 .env 中
     BAILIAN_API_KEY 等值为纯 ASCII；请求体中的中文用户消息不受影响。
────────────────────────────────────────────────────────────────────────

运行：uv run python practice/05_my_projects/01_programming_agent_test.py
"""

from __future__ import annotations

import json
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import warnings
from operator import add
from pathlib import Path
from typing import Annotated

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

warnings.filterwarnings(
    "ignore",
    message=r".*create_react_agent has been moved.*",
    category=DeprecationWarning,
)

from config import get_bailian_llm
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import tool
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import create_react_agent


class AgentState(MessagesState):
    """在对话状态上叠加 Supervisor 路由字段与执行日志。"""

    next_agent: str
    task_plan: list[str]
    exec_log: Annotated[list[str], add]


def _sandbox_resolve(sandbox: Path, rel_path: str) -> Path:
    """将相对路径解析到沙盒内，防止目录穿越。"""
    root = sandbox.resolve()
    p = (root / rel_path).resolve()
    if not str(p).startswith(str(root)):
        raise ValueError("路径超出沙盒范围")
    return p


def _rel_to_sandbox(path: Path, sandbox_root: Path) -> str:
    """在 macOS 等环境下用 resolve 再 relative_to，避免 /var 与 /private/var 不一致。"""
    try:
        return str(path.resolve().relative_to(sandbox_root.resolve()))
    except ValueError:
        return path.name


def demo_architecture_overview() -> None:
    """用文字 + ASCII 说明 Supervisor 与扩展状态字段。"""

    print("=== demo_architecture_overview ===\n")
    # 预期输出 ↓
    # === demo_architecture_overview ===
    diagram = r"""
    ┌─────────────────────────────────────────────────────────────────┐
    │                        Supervisor 节点                           │
    │   读取 messages + task_plan → 决定 next_agent                   │
    │   ∈ { terminal, database, knowledge, FINISH }                  │
    └───────────────────────────┬─────────────────────────────────────┘
                                │ 条件边（conditional edges）
          ┌─────────────────────┼─────────────────────┐
          ▼                     ▼                     ▼
    ┌──────────────┐    ┌──────────────┐    ┌──────────────┐
    │ Terminal     │    │ Database     │    │ Knowledge    │
    │ ReAct+工具   │    │ ReAct+SQLite │    │ ReAct+检索   │
    └──────┬───────┘    └──────┬───────┘    └──────┬───────┘
           │                   │                   │
           └───────────────────┴───────────────────┘
                               │ 均回到 Supervisor（除 FINISH → END）
    状态 AgentState: messages (MessagesState) + next_agent + task_plan + exec_log[add]
    """.strip()
    print(diagram)
    # 预期输出 ↓
    # ┌────────────────────────────────────────────────...
    print("\n要点：Supervisor 只做「下一步交给谁」；专家节点内跑完整 ReAct 闭环，再合并增量消息。\n")
    # 预期输出 ↓
    # 要点：Supervisor 只做「下一步交给谁」...


def _write_default_kb(sandbox: Path) -> None:
    """在沙盒写入简易知识 JSON，供 search_knowledge 使用。"""
    docs = [
        {"id": "t1", "text": "本项目编程智能体使用 LangGraph Supervisor 模式做任务分发。"},
        {"id": "t2", "text": "SQLite 可通过 sqlite3 模块执行 DDL 与 DML。"},
        {"id": "t3", "text": "终端专家使用 subprocess 在沙盒目录下执行命令。"},
    ]
    (sandbox / "kb.json").write_text(json.dumps(docs, ensure_ascii=False, indent=2), encoding="utf-8")


def make_specialist_tools(sandbox: str):
    """为三名专家构造绑定沙盒的工具（Terminal / Database / Knowledge）。"""
    root = Path(sandbox).resolve()

    @tool
    def run_command(cmd: str, cwd: str | None = None) -> str:
        """在沙盒内执行 shell 命令（尽量非交互）。cwd 默认沙盒根目录。"""
        work = root if cwd is None else _sandbox_resolve(root, cwd)
        work.mkdir(parents=True, exist_ok=True)
        try:
            cp = subprocess.run(
                cmd,
                shell=True,
                cwd=str(work),
                capture_output=True,
                text=True,
                timeout=60,
            )
            out = (cp.stdout or "") + (cp.stderr or "")
            return f"exit={cp.returncode}\n{out[:4000]}"
        except Exception as e:
            return f"run_command 异常: {type(e).__name__}: {e}"

    @tool
    def create_file(path: str, content: str) -> str:
        """在沙盒内创建或覆盖文本文件。"""
        p = _sandbox_resolve(root, path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return f"已写入 {_rel_to_sandbox(p, root)}，字节≈{len(content.encode('utf-8'))}"

    @tool
    def read_file(path: str) -> str:
        """读取沙盒内文本文件（截断显示）。"""
        p = _sandbox_resolve(root, path)
        t = p.read_text(encoding="utf-8")
        return t[:4000] + ("..." if len(t) > 4000 else "")

    db_path = root / "sandbox.db"

    def _conn():
        return sqlite3.connect(str(db_path))

    @tool
    def create_table(sql: str) -> str:
        """执行 DDL（如 CREATE TABLE）。sql 须为单条语句字符串。"""
        try:
            with _conn() as c:
                c.execute(sql)
                c.commit()
            return "DDL 执行成功"
        except Exception as e:
            return f"create_table 失败: {e}"

    @tool
    def insert_data(table: str, data_json: str) -> str:
        """向 table 插入数据。data_json 为对象数组，键为列名。"""
        try:
            rows = json.loads(data_json)
            if not rows:
                return "无数据"
            cols = list(rows[0].keys())
            placeholders = ",".join("?" * len(cols))
            col_sql = ",".join(cols)
            sql = f"INSERT INTO {table} ({col_sql}) VALUES ({placeholders})"
            with _conn() as c:
                for r in rows:
                    c.execute(sql, tuple(r[c] for c in cols))
                c.commit()
            return f"已插入 {len(rows)} 行"
        except Exception as e:
            return f"insert_data 失败: {e}"

    @tool
    def query_db(sql: str) -> str:
        """执行只读查询（SELECT），返回文本化结果。"""
        s = sql.strip().upper()
        if not s.startswith("SELECT"):
            return "仅允许 SELECT 查询"
        try:
            with _conn() as c:
                cur = c.execute(sql)
                fetched = cur.fetchall()
                names = [d[0] for d in cur.description] if cur.description else []
            lines = ["\t".join(names)]
            for row in fetched[:200]:
                lines.append("\t".join(str(x) for x in row))
            return "\n".join(lines) if lines else "(空结果)"
        except Exception as e:
            return f"query_db 失败: {e}"

    @tool
    def search_knowledge(query: str) -> str:
        """在沙盒 kb.json 中按关键词做简单检索（教学用 RAG 替身）。"""
        kb_file = root / "kb.json"
        if not kb_file.is_file():
            return "知识库文件不存在"
        try:
            docs = json.loads(kb_file.read_text(encoding="utf-8"))
        except Exception as e:
            return f"读取知识库失败: {e}"
        keys = [w for w in re.split(r"\W+", query) if len(w) > 1]
        hits = []
        for d in docs:
            text = d.get("text", "")
            if any(k.lower() in text.lower() for k in keys):
                hits.append(f"[{d.get('id')}] {text}")
        return "\n".join(hits) if hits else "未命中，可换关键词。"

    terminal_tools = [run_command, create_file, read_file]
    database_tools = [create_table, insert_data, query_db]
    knowledge_tools = [search_knowledge]
    return terminal_tools, database_tools, knowledge_tools


def demo_specialist_tools() -> None:
    """在临时沙盒上逐个验证三类工具行为。"""
    sandbox = tempfile.mkdtemp(prefix="prog_agent_tools_")
    try:
        root = Path(sandbox)
        _write_default_kb(root)
        tt, dt, kt = make_specialist_tools(sandbox)

        print("=== demo_specialist_tools ===\n")
        # 预期输出 ↓
        # === demo_specialist_tools ===
        r1 = tt[1].invoke({"path": "demo.txt", "content": "hello sandbox"})
        print("create_file:", r1)
        # 预期输出 ↓
        # create_file: 已写入 demo.txt，字节≈...

        r2 = tt[2].invoke({"path": "demo.txt"})
        print("read_file:", r2)
        # 预期输出 ↓
        # read_file: hello sandbox

        dt[0].invoke({"sql": "CREATE TABLE t_demo (id INTEGER PRIMARY KEY, name TEXT)"})
        r3 = dt[1].invoke({"table": "t_demo", "data_json": '[{"id": 1, "name": "Alice"}]'})
        print("insert_data:", r3)
        # 预期输出 ↓
        # insert_data: 已插入 1 行

        r4 = dt[2].invoke({"sql": "SELECT * FROM t_demo"})
        print("query_db:\n", r4)
        # 预期输出 ↓
        # query_db:
        #  id	name
        #  1	Alice

        r5 = kt[0].invoke({"query": "LangGraph Supervisor"})
        print("search_knowledge:\n", r5)
        # 预期输出 ↓
        # search_knowledge:
        # [t1] 本项目编程智能体使用 LangGraph...

        r6 = tt[0].invoke({"cmd": f"{sys.executable} -c \"print(123)\"", "cwd": None})
        print("run_command:", r6[:80], "...")
        # 预期输出 ↓
        # run_command: exit=0 ...123...
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)
    print()
    # 预期输出 ↓
    #


def _supervisor_route_label(state: AgentState) -> str:
    return state.get("next_agent") or "FINISH"


def _parse_supervisor_choice(text: str) -> str:
    """从模型输出中提取 specialist 名。"""
    t = (text or "").strip().lower()
    for key in ("terminal", "database", "knowledge", "finish"):
        if key in t:
            return key if key != "finish" else "FINISH"
    return "FINISH"


def _human_task_text(state: AgentState) -> str:
    for m in state["messages"]:
        if isinstance(m, HumanMessage):
            c = m.content
            return c if isinstance(c, str) else str(c)
    return ""


def build_programming_supervisor_graph(
    sandbox: str,
    *,
    supervisor_use_llm: bool,
):
    """编译 Supervisor + 三名 ReAct 专家的 StateGraph。"""
    terminal_tools, database_tools, knowledge_tools = make_specialist_tools(sandbox)

    try:
        llm = get_bailian_llm()
        term_agent = create_react_agent(
            llm,
            terminal_tools,
            prompt="你是终端与文件专家，只在沙盒内使用 run_command / create_file / read_file 完成任务，用中文简要说明步骤。",
            name="terminal_react",
        )
        db_agent = create_react_agent(
            llm,
            database_tools,
            prompt="你是 SQLite 专家，用 create_table / insert_data / query_db 完成任务；插入数据用 JSON 数组，查询用 SELECT。",
            name="database_react",
        )
        know_agent = create_react_agent(
            llm,
            knowledge_tools,
            prompt="你是知识库检索专家，只用 search_knowledge 回答用户，引用检索片段。",
            name="knowledge_react",
        )
    except Exception as e:
        raise RuntimeError(f"构建 ReAct 子图失败（检查百炼 Key 等）: {type(e).__name__}: {e}") from e

    def supervisor_node(state: AgentState) -> dict:
        logs: list[str] = []
        if any(
            "SPECIALIST_DONE:terminal" in x or "SPECIALIST_DONE:terminal_simple" in x
            for x in state.get("exec_log", [])
        ):
            return {"next_agent": "FINISH", "exec_log": ["Supervisor → FINISH（终端任务已完成）"]}
        if any("SPECIALIST_DONE:database" in x for x in state.get("exec_log", [])):
            return {"next_agent": "FINISH", "exec_log": ["Supervisor → FINISH（数据库专家已执行）"]}
        if any("SPECIALIST_DONE:knowledge" in x for x in state.get("exec_log", [])):
            return {"next_agent": "FINISH", "exec_log": ["Supervisor → FINISH（知识检索已完成）"]}

        task = _human_task_text(state)
        if supervisor_use_llm:
            prompt = (
                "你是 Supervisor，只输出一个词：terminal / database / knowledge / FINISH。\n"
                "terminal：执行命令、读写文件；database：SQLite；knowledge：检索 kb；"
                "FINISH：无需再调度。\n用户任务：\n"
                + task[:800]
            )
            try:
                llm_local = get_bailian_llm()
                resp = llm_local.invoke([HumanMessage(prompt)])
                raw = getattr(resp, "content", "") or ""
                choice = _parse_supervisor_choice(raw if isinstance(raw, str) else str(raw))
                if choice == "FINISH":
                    logs.append(f"Supervisor(LLM) → FINISH，模型原文片段: {str(raw)[:80]}")
                else:
                    logs.append(f"Supervisor(LLM) → {choice}")
                plan = [f"LLM 建议下一步: {choice}"]
                return {"next_agent": choice, "task_plan": plan, "exec_log": logs}
            except Exception as e:
                logs.append(f"Supervisor LLM 异常，默认 database：{type(e).__name__}: {e}")
                return {
                    "next_agent": "database",
                    "task_plan": ["异常回退：执行数据库子任务"],
                    "exec_log": logs,
                }

        # 无 LLM：由外层逻辑覆盖（简单任务手写路由）
        return {"next_agent": "FINISH", "exec_log": ["Supervisor（未启用 LLM 占位）→ FINISH"]}

    def run_terminal_react(state: AgentState) -> dict:
        before = len(state["messages"])
        try:
            sub = term_agent.invoke({"messages": list(state["messages"])})
            full = sub.get("messages", [])
        except Exception as e:
            return {
                "messages": [
                    AIMessage(content=f"[terminal] ReAct 失败: {type(e).__name__}: {e}", name="terminal")
                ],
                "exec_log": [f"SPECIALIST_DONE:terminal", f"  [terminal] 异常: {e}"],
            }
        delta = full[before:] if len(full) >= before else full
        return {
            "messages": delta,
            "exec_log": ["  [terminal] ReAct 子图完成", "SPECIALIST_DONE:terminal"],
        }

    def run_database_react(state: AgentState) -> dict:
        before = len(state["messages"])
        try:
            sub = db_agent.invoke({"messages": list(state["messages"])})
            full = sub.get("messages", [])
        except Exception as e:
            return {
                "messages": [
                    AIMessage(content=f"[database] ReAct 失败: {type(e).__name__}: {e}", name="database")
                ],
                "exec_log": ["SPECIALIST_DONE:database", f"  [database] 异常: {e}"],
            }
        delta = full[before:] if len(full) >= before else full
        return {
            "messages": delta,
            "exec_log": ["  [database] ReAct 子图完成", "SPECIALIST_DONE:database"],
        }

    def run_knowledge_react(state: AgentState) -> dict:
        before = len(state["messages"])
        try:
            sub = know_agent.invoke({"messages": list(state["messages"])})
            full = sub.get("messages", [])
        except Exception as e:
            return {
                "messages": [
                    AIMessage(
                        content=f"[knowledge] ReAct 失败: {type(e).__name__}: {e}",
                        name="knowledge",
                    )
                ],
                "exec_log": ["SPECIALIST_DONE:knowledge", f"  [knowledge] 异常: {e}"],
            }
        delta = full[before:] if len(full) >= before else full
        return {
            "messages": delta,
            "exec_log": ["  [knowledge] ReAct 子图完成", "SPECIALIST_DONE:knowledge"],
        }

    graph = StateGraph(AgentState)
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("terminal", run_terminal_react)
    graph.add_node("database", run_database_react)
    graph.add_node("knowledge", run_knowledge_react)
    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges(
        "supervisor",
        _supervisor_route_label,
        {
            "terminal": "terminal",
            "database": "database",
            "knowledge": "knowledge",
            "FINISH": END,
        },
    )
    graph.add_edge("terminal", "supervisor")
    graph.add_edge("database", "supervisor")
    graph.add_edge("knowledge", "supervisor")
    return graph


def demo_supervisor_graph() -> None:
    """构建完整 Supervisor 图并输出 Mermaid 片段（不发起真实任务）。"""
    sandbox = tempfile.mkdtemp(prefix="prog_agent_graph_")
    try:
        print("=== demo_supervisor_graph ===\n")
        # 预期输出 ↓
        # === demo_supervisor_graph ===
        try:
            app = build_programming_supervisor_graph(sandbox, supervisor_use_llm=True).compile()
        except Exception as e:
            print("图编译跳过:", str(e)[:200])
            # 预期输出 ↓
            # 图编译跳过: 构建 ReAct 子图失败...
            return
        print("节点: supervisor, terminal, database, knowledge；START→supervisor→条件边→专家→回 supervisor。")
        # 预期输出 ↓
        # 节点: supervisor, terminal...
        try:
            mermaid = app.get_graph().draw_mermaid()
            print("Mermaid 预览（截断）:\n", mermaid[:200].replace("\n", " "), "...")
            # 预期输出 ↓
            # Mermaid 预览（截断）: ...graph TD...
        except Exception as e:
            print("draw_mermaid 不可用:", type(e).__name__, e)
            # 预期输出 ↓
            # draw_mermaid 不可用: ...
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)
    print()
    # 预期输出 ↓
    #


def demo_simple_task() -> None:
    """
    全程不使用 LLM：Supervisor 节点用手写策略路由；terminal 节点直接调用工具（等同「无模型的终端专家」）。
    任务：创建 hello.py，写入 print('Hello, World!')，并运行。
    """
    sandbox = tempfile.mkdtemp(prefix="prog_agent_simple_")
    try:
        root = Path(sandbox)
        tt, _, _ = make_specialist_tools(sandbox)
        run_command, create_file, _read_file = tt[0], tt[1], tt[2]

        def supervisor_simple(state: AgentState) -> dict:
            if any("SPECIALIST_DONE:terminal_simple" in x for x in state.get("exec_log", [])):
                return {
                    "next_agent": "FINISH",
                    "exec_log": ["Supervisor → FINISH（终端专家已执行）"],
                }
            return {
                "next_agent": "terminal",
                "task_plan": ["创建 hello.py", "运行解释器输出 Hello"],
                "exec_log": ["Supervisor → terminal（无 LLM，mock 路由）"],
            }

        def terminal_simple_node(_state: AgentState) -> dict:
            c1 = create_file.invoke({"path": "hello.py", "content": "print('Hello, World!')\n"})
            c2 = run_command.invoke({"cmd": f"{sys.executable} hello.py", "cwd": None})
            body = f"create_file 结果: {c1}\nrun_command 摘要: {c2[:200]}"
            return {
                "messages": [AIMessage(content=body, name="terminal")],
                "exec_log": [
                    "  [terminal] 使用工具 create_file + run_command（无 LLM）",
                    f"  [terminal] {c1}",
                    f"  [terminal] {c2[:160]}...",
                    "SPECIALIST_DONE:terminal_simple",
                ],
            }

        graph = StateGraph(AgentState)
        graph.add_node("supervisor", supervisor_simple)
        graph.add_node("terminal", terminal_simple_node)
        graph.add_edge(START, "supervisor")
        graph.add_conditional_edges(
            "supervisor",
            _supervisor_route_label,
            {"terminal": "terminal", "FINISH": END},
        )
        graph.add_edge("terminal", "supervisor")
        app = graph.compile()

        print("=== demo_simple_task（Supervisor 图 + 确定性 terminal 节点，无 LLM）===\n")
        # 预期输出 ↓
        # === demo_simple_task（Supervisor 图 + 确定性 terminal 节点，无 LLM）===

        final = app.invoke(
            {
                "messages": [
                    HumanMessage(
                        "创建一个 hello.py 文件，写入 print('Hello, World!')，然后运行它"
                    )
                ],
                "next_agent": "",
                "task_plan": [],
                "exec_log": [],
            }
        )

        print("--- 结构化执行日志 ---")
        # 预期输出 ↓
        # --- 结构化执行日志 ---
        for line in final.get("exec_log", []):
            print(line)
        # 预期输出 ↓
        # Supervisor → terminal（无 LLM，mock 路由）
        #   [terminal] 使用工具 create_file + run_command（无 LLM）
        #   [terminal] 已写入 hello.py...
        #   [terminal] exit=0 ...Hello, World!...
        # SPECIALIST_DONE:terminal_simple
        # Supervisor → FINISH（终端专家已执行）

        p = root / "hello.py"
        print("\n沙盒内 hello.py 存在:", p.is_file())
        # 预期输出 ↓
        # 沙盒内 hello.py 存在: True
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)
    print()
    # 预期输出 ↓
    #


def demo_full_agent() -> None:
    """Supervisor + database 专家全程 LLM（含 try/except）；任务为 SQLite 建表插入查询。"""
    sandbox = tempfile.mkdtemp(prefix="prog_agent_full_")
    root = Path(sandbox)
    _write_default_kb(root)

    task = (
        "创建一个 SQLite 数据库，建一个 users 表，插入 3 条测试数据，查询所有数据并显示"
    )

    def supervisor_for_db_demo(state: AgentState) -> dict:
        if any("SPECIALIST_DONE:database" in x for x in state.get("exec_log", [])):
            return {"next_agent": "FINISH", "exec_log": ["Supervisor → FINISH（数据库专家已执行）"]}
        prompt = (
            "你是 Supervisor，只输出一个词：terminal / database / knowledge / FINISH。\n"
            "若任务涉及建表、插入、SQL、SQLite，优先输出 database。\n用户任务：\n"
            + task
        )
        try:
            llm_local = get_bailian_llm()
            resp = llm_local.invoke([HumanMessage(prompt)])
            raw = getattr(resp, "content", "") or ""
            choice = _parse_supervisor_choice(raw if isinstance(raw, str) else str(raw))
            if choice == "FINISH":
                choice = "database"
            return {
                "next_agent": choice,
                "task_plan": [f"路由: {choice}（Supervisor LLM）"],
                "exec_log": [f"Supervisor(LLM) → {choice}"],
            }
        except Exception as e:
            return {
                "next_agent": "database",
                "task_plan": ["Supervisor 异常回退 database"],
                "exec_log": [f"Supervisor LLM 异常: {type(e).__name__}: {e}；默认 → database"],
            }

    _, database_tools, _ = make_specialist_tools(sandbox)
    try:
        llm = get_bailian_llm()
    except Exception as e:
        print("=== demo_full_agent ===\n无法初始化 LLM:", type(e).__name__, e)
        # 预期输出 ↓
        # 无法初始化 LLM: ...
        shutil.rmtree(sandbox, ignore_errors=True)
        return

    db_agent = create_react_agent(
        llm,
        database_tools,
        prompt="你是 SQLite 专家，用 create_table / insert_data / query_db 完成任务；表名 users，含自增 id 与 name 字段示例即可。",
        name="database_react",
    )

    def run_database_react(state: AgentState) -> dict:
        before = len(state["messages"])
        try:
            sub = db_agent.invoke({"messages": list(state["messages"])})
            full = sub.get("messages", [])
        except Exception as e:
            return {
                "messages": [
                    AIMessage(content=f"[database] ReAct 失败: {type(e).__name__}: {e}", name="database")
                ],
                "exec_log": ["SPECIALIST_DONE:database", f"  [database] 异常: {e}"],
            }
        delta = full[before:] if len(full) >= before else full
        return {
            "messages": delta,
            "exec_log": ["  [database] ReAct 子图完成", "SPECIALIST_DONE:database"],
        }

    graph = StateGraph(AgentState)
    graph.add_node("supervisor", supervisor_for_db_demo)
    graph.add_node("database", run_database_react)
    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges(
        "supervisor",
        _supervisor_route_label,
        {
            "terminal": END,
            "database": "database",
            "knowledge": END,
            "FINISH": END,
        },
    )
    graph.add_edge("database", "supervisor")
    app = graph.compile()

    print("=== demo_full_agent（Supervisor + Database ReAct，全 LLM）===\n")
    # 预期输出 ↓
    # === demo_full_agent（Supervisor + Database ReAct...

    final = app.invoke(
        {
            "messages": [HumanMessage(task)],
            "next_agent": "",
            "task_plan": [],
            "exec_log": [],
        }
    )

    print("--- 执行日志 ---")
    # 预期输出 ↓
    # --- 执行日志 ---
    for row in final.get("exec_log", []):
        print(row)
    # 预期输出（大模型与工具调用路径不同，以下为结构参考）↓
    # Supervisor(LLM) → database
    #   [database] ReAct 子图完成
    # SPECIALIST_DONE:database
    # Supervisor → FINISH（数据库专家已执行）

    print("\n--- 末条助手消息（截断）---")
    # 预期输出 ↓
    # --- 末条助手消息（截断）---
    for m in reversed(final["messages"]):
        if isinstance(m, AIMessage) and not getattr(m, "tool_calls", None):
            c = getattr(m, "content", "")
            c = c if isinstance(c, str) else str(c)
            print(c[:500])
            # 预期输出（每次不同）↓
            # （自然语言总结或查询结果文本）
            break
    print("\nDB 文件存在:", (root / "sandbox.db").is_file())
    # 预期输出 ↓
    # DB 文件存在: True（LLM+工具成功时）；若全程异常则为 False
    shutil.rmtree(sandbox, ignore_errors=True)
    print()
    # 预期输出 ↓
    #


def main() -> None:
    demo_architecture_overview()
    demo_specialist_tools()
    demo_supervisor_graph()
    demo_simple_task()
    demo_full_agent()


if __name__ == "__main__":
    main()
