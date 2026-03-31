"""
第 15 章 + 第 16-3：数据库 Agent（MCP 工具）

使用与 `01_database_mcp_tools_test.py` 相同的 FastMCP SQLite Server，通过 LangGraph
`create_react_agent` 驱动：建库建表、插入数据、自然语言问数、简单分析（聚合与连接）。

═══════════════════════════════════════════════════════════════════════
知识点速览
═══════════════════════════════════════════════════════════════════════
  主题              要点
  ───────────────────────────────────────────────────────────────────
  ReAct + DB        LLM 选择 list_tables / query_data / create_table 等组合完成任务
  NL → SQL          应用层仍须约束（仅 SELECT 走 query_data、DDL 走专用工具）
  分析型查询        GROUP BY、JOIN、COUNT/SUM/AVG 由 Agent 拼 SQL 并经工具执行
═══════════════════════════════════════════════════════════════════════

运行：uv run python practice/11_database/02_database_agent_test.py
"""

from __future__ import annotations

import asyncio
import importlib.util
import sys
import tempfile
import uuid
import warnings
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

warnings.filterwarnings(
    "ignore",
    message=r".*create_react_agent has been moved.*",
    category=DeprecationWarning,
)


def _load_server_source() -> str:
    """复用 01 中同一份 FastMCP Server 源码字符串。"""
    p = Path(__file__).resolve().parent / "01_database_mcp_tools_test.py"
    spec = importlib.util.spec_from_file_location("_db_mcp_mod01", p)
    if spec is None or spec.loader is None:
        raise RuntimeError("无法加载 01_database_mcp_tools_test.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.get_database_mcp_server_source()


def _write_server_script() -> str:
    path = Path(tempfile.gettempdir()) / f"_db_mcp_server_{uuid.uuid4().hex}.py"
    path.write_text(_load_server_source(), encoding="utf-8")
    return str(path)


def _stdio_env(db_root: str) -> dict[str, str]:
    import os

    e = dict(os.environ)
    e["DB_MCP_ROOT"] = db_root
    e.setdefault("PYTHONUTF8", "1")
    e.setdefault("PYTHONIOENCODING", "utf-8")
    return e


def _seed_bookstore(db_path: Path) -> None:
    import sqlite3

    con = sqlite3.connect(str(db_path))
    try:
        con.executescript(
            """
            DROP TABLE IF EXISTS orders;
            DROP TABLE IF EXISTS books;
            DROP TABLE IF EXISTS authors;
            CREATE TABLE authors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL
            );
            CREATE TABLE books (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                author_id INTEGER NOT NULL,
                price REAL NOT NULL,
                FOREIGN KEY(author_id) REFERENCES authors(id)
            );
            CREATE TABLE orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id INTEGER NOT NULL,
                qty INTEGER NOT NULL,
                FOREIGN KEY(book_id) REFERENCES books(id)
            );
            INSERT INTO authors (name) VALUES ('鲁迅'), ('海明威');
            INSERT INTO books (title, author_id, price) VALUES ('呐喊', 1, 39.0), ('老人与海', 2, 45.5);
            INSERT INTO orders (book_id, qty) VALUES (1, 2), (2, 1), (1, 1);
            """
        )
        con.commit()
    finally:
        con.close()


async def _run_agent_task(server_path: str, db_root: str, instruction: str, timeout: float = 180.0) -> None:
    from config import get_bailian_llm
    from langchain_core.messages import HumanMessage
    from langgraph.prebuilt import create_react_agent
    from langchain_mcp_adapters.tools import load_mcp_tools
    from mcp import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    try:
        llm = get_bailian_llm()
    except Exception as e:
        print("跳过：无法初始化 LLM：", e)
        # 预期输出 ↓
        # 跳过：无法初始化 LLM： ...
        return

    params = StdioServerParameters(
        command=sys.executable,
        args=[server_path],
        env=_stdio_env(db_root),
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await load_mcp_tools(session)
            agent = create_react_agent(llm, tools)
            try:
                out = await asyncio.wait_for(
                    agent.ainvoke({"messages": [HumanMessage(content=instruction)]}),
                    timeout=timeout,
                )
                msgs = out.get("messages", [])
                last = msgs[-1] if msgs else None
                content = getattr(last, "content", str(last)) if last else ""
                print("Agent 最终回复：")
                print((content[:1200] + "…") if len(str(content)) > 1200 else content)
            except TimeoutError:
                print("Agent 超时（", timeout, "s）")
            except Exception as e:
                err = str(e).lower()
                if "ascii" in err or isinstance(e, UnicodeEncodeError):
                    print("编码/API 头错误：请将 .env 中 BAILIAN_API_KEY 设为 ASCII 真实 Key（勿用中文占位符）")
                else:
                    print("Agent 失败：", e)
            # 预期输出（大模型生成，每次不同）↓
            # Agent 最终回复：
            # （中文总结或 SQL 结果说明）


def demo_database_agent(server_path: str) -> None:
    """任务：新建图书库、books/authors 表、插入样例并查询所有书。"""
    print("=== demo_database_agent：建库 + 表 + 数据 + 查询 ===\n")
    root = tempfile.mkdtemp(prefix="db_agent_empty_")
    print("[DB_MCP_ROOT]", root)
    # 预期输出 ↓
    # === demo_database_agent：...
    # [DB_MCP_ROOT] /tmp/db_agent_empty_...

    instruction = (
        "你是数据库助手，只能使用提供的 MCP 工具操作 SQLite。"
        "任务：1) 创建数据库 library（若工具提示已存在则继续用该库）。"
        "2) 在 library 上创建 authors 表：id INTEGER 主键自增，name TEXT；"
        "books 表：id INTEGER 主键自增，title TEXT，author_id INTEGER 引用 authors(id)。"
        "3) 向 authors 插入至少 2 条中文姓名，向 books 插入至少 2 本书并关联 author_id。"
        "4) 用 query_data 查询所有图书的 title 与 author_id，把结果用中文简要说明。"
    )
    asyncio.run(_run_agent_task(server_path, root, instruction))
    # 预期输出（大模型生成，每次不同）↓
    # Agent 最终回复：已创建 library...


def demo_nl_to_sql(server_path: str) -> None:
    """自然语言问数：在已有 bookstore 样例上提问并用 SELECT 回答。"""
    print("\n=== demo_nl_to_sql：中文问句 → SQL ===\n")
    root = tempfile.mkdtemp(prefix="db_agent_nl_")
    from pathlib import Path as P

    _seed_bookstore(P(root) / "bookstore.db")
    print("[DB_MCP_ROOT]", root)
    # 预期输出 ↓
    # === demo_nl_to_sql：...
    # [DB_MCP_ROOT] /tmp/db_agent_nl_...

    instruction = (
        "数据库 bookstore 已有表 authors、books、orders（orders 含 book_id, qty）。"
        "用户问题：「列出每本书的书名和库存销售总册数（orders 中 qty 之和），按总册数降序。」"
        "请用 describe_table 或 list_tables 确认列名，再用 query_data 仅执行 SELECT（或 WITH）完成查询，"
        "最后用中文回答用户。"
    )
    asyncio.run(_run_agent_task(server_path, root, instruction))
    # 预期输出（大模型生成，每次不同）↓
    # Agent 最终回复：呐喊 共售出...


def demo_data_analysis(server_path: str) -> None:
    """分析：聚合 + 连接统计。"""
    print("\n=== demo_data_analysis：聚合与 JOIN ===\n")
    root = tempfile.mkdtemp(prefix="db_agent_anl_")
    from pathlib import Path as P

    _seed_bookstore(P(root) / "bookstore.db")
    print("[DB_MCP_ROOT]", root)
    # 预期输出 ↓
    # === demo_data_analysis：...
    # [DB_MCP_ROOT] /tmp/db_agent_anl_...

    instruction = (
        "使用 bookstore 数据库。请用工具完成："
        "按作者姓名统计：每位作者有多少本书、图书均价（AVG(price)）是多少；"
        "只许使用 query_data 执行 SELECT。最后把结果用中文表格意描述。"
    )
    asyncio.run(_run_agent_task(server_path, root, instruction))
    # 预期输出（大模型生成，每次不同）↓
    # Agent 最终回复：鲁迅：1 本，均价...


def main() -> None:
    sp = _write_server_script()
    print("MCP Server 脚本:", sp)
    # 预期输出 ↓
    # MCP Server 脚本: /tmp/_db_mcp_server_....py
    demo_database_agent(sp)
    demo_nl_to_sql(sp)
    demo_data_analysis(sp)


if __name__ == "__main__":
    main()
