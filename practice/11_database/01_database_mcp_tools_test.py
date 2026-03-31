"""
第 15 章（15-1～15-9）+ 第 16 章（16-1～16-3）：SQLite 与数据库 MCP 工具

本地 SQLite（tempfile，无需 Docker）演示 CRUD；FastMCP 暴露数据库工具；stdio Client 列举工具并查询；
MySQL 扩展以「打印示例 + Docker 命令」呈现。生产环境应对 SQL 做白名单与权限隔离，本练习为教学用途。

═══════════════════════════════════════════════════════════════════════
知识点速览
═══════════════════════════════════════════════════════════════════════
  主题              要点
  ───────────────────────────────────────────────────────────────────
  SQLite            单文件库、标准库 sqlite3、适合原型与本地 Agent
  MCP 数据库工具    元数据发现（库/表/列）+ 安全查询 + 写入分层
  FastMCP           快速将 Python 函数暴露为 MCP Tool（stdio）
  MySQL             网络型 RDBMS；Docker 一键起实例，连接串与 SQLite 不同
═══════════════════════════════════════════════════════════════════════

运行：uv run python practice/11_database/01_database_mcp_tools_test.py
"""

from __future__ import annotations

import asyncio
import os
import sqlite3
import sys
import tempfile
import textwrap
import uuid
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def get_database_mcp_server_source() -> str:
    """供 02_database_agent_test.py 通过 importlib 复用同一 Server 源码。"""
    return DATABASE_MCP_SERVER_SRC


DATABASE_MCP_SERVER_SRC = textwrap.dedent(
    r'''
    import json
    import os
    import re
    import sqlite3
    from pathlib import Path

    from mcp.server.fastmcp import FastMCP

    ROOT = Path(os.environ["DB_MCP_ROOT"]).resolve()
    mcp = FastMCP("sqlite-database")

    _NAME_OK = re.compile(r"^[a-zA-Z0-9_]+$")


    def _safe_name(s: str, label: str) -> str:
        t = (s or "").strip()
        if not _NAME_OK.match(t):
            raise ValueError(f"非法{label}名（仅字母数字下划线）")
        return t


    def _db_path(db: str) -> Path:
        return ROOT / f"{_safe_name(db, '数据库')}.db"


    @mcp.tool()
    def list_databases() -> str:
        """列出 DB_MCP_ROOT 下可用 SQLite 库（不含 .db 后缀的名称）。"""
        names = sorted(p.stem for p in ROOT.glob("*.db") if p.is_file())
        return json.dumps(names, ensure_ascii=False)


    @mcp.tool()
    def create_database(name: str) -> str:
        """创建新的 SQLite 数据库文件（空库）。"""
        p = _db_path(name)
        if p.exists():
            return f"已存在: {p.name}"
        p.parent.mkdir(parents=True, exist_ok=True)
        sqlite3.connect(str(p)).close()
        return f"已创建: {p.stem}"


    @mcp.tool()
    def list_tables(database: str) -> str:
        """列出指定数据库中的表名。"""
        path = _db_path(database)
        if not path.exists():
            return json.dumps({"error": "数据库不存在"}, ensure_ascii=False)
        con = sqlite3.connect(str(path))
        try:
            rows = con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
            return json.dumps([r[0] for r in rows], ensure_ascii=False)
        finally:
            con.close()


    @mcp.tool()
    def describe_table(database: str, table: str) -> str:
        """返回表结构（PRAGMA table_info）。"""
        path = _db_path(database)
        if not path.exists():
            return json.dumps({"error": "数据库不存在"}, ensure_ascii=False)
        tn = _safe_name(table, "表")
        con = sqlite3.connect(str(path))
        try:
            cur = con.execute(f'PRAGMA table_info("{tn}")')
            cols = [
                {"cid": r[0], "name": r[1], "type": r[2], "notnull": r[3], "pk": r[5]}
                for r in cur.fetchall()
            ]
            return json.dumps(cols, ensure_ascii=False)
        finally:
            con.close()


    @mcp.tool()
    def query_data(database: str, sql: str) -> str:
        """仅允许 SELECT（或 WITH ... SELECT），返回 JSON 行列表。"""
        path = _db_path(database)
        if not path.exists():
            return json.dumps({"error": "数据库不存在"}, ensure_ascii=False)
        s = (sql or "").strip().rstrip(";")
        u = s.upper()
        if not (u.startswith("SELECT") or u.startswith("WITH")):
            return json.dumps({"error": "query_data 仅允许 SELECT / WITH ... SELECT"}, ensure_ascii=False)
        con = sqlite3.connect(str(path))
        try:
            con.row_factory = sqlite3.Row
            rows = con.execute(s).fetchall()
            return json.dumps([dict(r) for r in rows], ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
        finally:
            con.close()


    @mcp.tool()
    def insert_data(database: str, table: str, data: str) -> str:
        """将 JSON 对象插入表，如 {\"title\":\"x\",\"price\":9.9}"""
        path = _db_path(database)
        if not path.exists():
            return json.dumps({"error": "数据库不存在"}, ensure_ascii=False)
        tn = _safe_name(table, "表")
        try:
            obj = json.loads(data)
        except json.JSONDecodeError as e:
            return json.dumps({"error": f"JSON 无效: {e}"}, ensure_ascii=False)
        if not isinstance(obj, dict) or not obj:
            return json.dumps({"error": "data 须为非空 JSON 对象"}, ensure_ascii=False)
        for k in obj:
            _safe_name(k, "列")
        cols = list(obj.keys())
        placeholders = ",".join(["?"] * len(cols))
        quoted = ",".join(f'"{c}"' for c in cols)
        sql = f'INSERT INTO "{tn}" ({quoted}) VALUES ({placeholders})'
        con = sqlite3.connect(str(path))
        try:
            con.execute(sql, [obj[c] for c in cols])
            con.commit()
            return json.dumps({"ok": True, "lastrowid": con.execute("SELECT last_insert_rowid()").fetchone()[0]})
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
        finally:
            con.close()


    @mcp.tool()
    def update_data(database: str, sql: str) -> str:
        """执行 UPDATE 语句。"""
        return _exec_mutating(database, sql, "UPDATE")


    @mcp.tool()
    def delete_data(database: str, sql: str) -> str:
        """执行 DELETE 语句。"""
        return _exec_mutating(database, sql, "DELETE")


    def _exec_mutating(database: str, sql: str, kind: str) -> str:
        path = _db_path(database)
        if not path.exists():
            return json.dumps({"error": "数据库不存在"}, ensure_ascii=False)
        s = (sql or "").strip().rstrip(";")
        if not s.upper().startswith(kind):
            return json.dumps({"error": f"必须以 {kind} 开头"}, ensure_ascii=False)
        con = sqlite3.connect(str(path))
        try:
            cur = con.execute(s)
            con.commit()
            return json.dumps({"ok": True, "rowcount": cur.rowcount})
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
        finally:
            con.close()


    @mcp.tool()
    def create_table(database: str, sql: str) -> str:
        """执行 CREATE TABLE 等 DDL（单条语句）。"""
        path = _db_path(database)
        if not path.exists():
            return json.dumps({"error": "数据库不存在"}, ensure_ascii=False)
        s = (sql or "").strip().rstrip(";")
        if not s.upper().startswith("CREATE"):
            return json.dumps({"error": "create_table 须以 CREATE 开头"}, ensure_ascii=False)
        con = sqlite3.connect(str(path))
        try:
            con.execute(s)
            con.commit()
            return json.dumps({"ok": True})
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
        finally:
            con.close()


    @mcp.tool()
    def execute_sql(database: str, sql: str) -> str:
        """执行任意 SQL（教学用；生产应禁止或强审计）。"""
        path = _db_path(database)
        if not path.exists():
            return json.dumps({"error": "数据库不存在"}, ensure_ascii=False)
        s = (sql or "").strip().rstrip(";")
        con = sqlite3.connect(str(path))
        try:
            cur = con.execute(s)
            con.commit()
            if cur.description:
                rows = cur.fetchall()
                return json.dumps({"rows": rows, "rowcount": cur.rowcount})
            return json.dumps({"ok": True, "rowcount": cur.rowcount})
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
        finally:
            con.close()


    if __name__ == "__main__":
        mcp.run(transport="stdio")
    '''
).lstrip()


def _seed_bookstore(db_path: Path) -> None:
    """写入示例：书店 authors / books / orders。"""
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
            INSERT INTO orders (book_id, qty) VALUES (1, 2), (2, 1);
            """
        )
        con.commit()
    finally:
        con.close()


def demo_sqlite_basics() -> None:
    """SQLite：建库、建表、增删改查（标准库）。"""
    print("=== demo_sqlite_basics：SQLite 基础 ===\n")
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    p = Path(path)
    try:
        _seed_bookstore(p)
        con = sqlite3.connect(str(p))
        rows = con.execute(
            "SELECT b.title, a.name, b.price FROM books b JOIN authors a ON b.author_id=a.id"
        ).fetchall()
        print("联表查询样例:", rows)
        # 预期输出 ↓
        # 联表查询样例: [('呐喊', '鲁迅', 39.0), ('老人与海', '海明威', 45.5)]
        con.execute("UPDATE books SET price = 40 WHERE title = '呐喊'")
        con.commit()
        one = con.execute("SELECT price FROM books WHERE title = '呐喊'").fetchone()
        print("更新后价格:", one)
        # 预期输出 ↓
        # 更新后价格: (40.0,)
        con.execute("DELETE FROM orders WHERE qty > 1")
        con.commit()
        print("剩余订单数:", con.execute("SELECT COUNT(*) FROM orders").fetchone()[0])
        # 预期输出 ↓
        # 剩余订单数: 1
        con.close()
    finally:
        p.unlink(missing_ok=True)


def demo_database_mcp_server() -> str:
    """生成 FastMCP 数据库 Server 脚本路径（工具清单说明）。"""
    print("=== demo_database_mcp_server：FastMCP 数据库工具 ===\n")
    out = Path(tempfile.gettempdir()) / f"_db_mcp_server_{uuid.uuid4().hex}.py"
    out.write_text(get_database_mcp_server_source(), encoding="utf-8")
    print("Server 文件:", out)
    print("环境变量 DB_MCP_ROOT=存放 *.db 的目录（绝对路径）")
    print(
        "工具: list_databases, list_tables, describe_table, query_data, insert_data, "
        "update_data, delete_data, create_database, create_table, execute_sql"
    )
    # 预期输出 ↓
    # === demo_database_mcp_server：FastMCP 数据库工具 ===
    #
    # Server 文件: /tmp/_db_mcp_server_....py
    # 环境变量 DB_MCP_ROOT=...
    # 工具: list_databases, ...
    return str(out)


def _stdio_env(db_root: str) -> dict[str, str]:
    e = dict(os.environ)
    e["DB_MCP_ROOT"] = db_root
    e.setdefault("PYTHONUTF8", "1")
    e.setdefault("PYTHONIOENCODING", "utf-8")
    return e


def demo_database_mcp_client(server_path: str | None = None) -> tuple[str, str]:
    """stdio 连接 MCP Server：list_tools + query_data。"""
    print("\n=== demo_database_mcp_client：stdio Client ===\n")

    from mcp import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    root = tempfile.mkdtemp(prefix="db_mcp_")
    db_file = Path(root) / "bookstore.db"
    _seed_bookstore(db_file)

    sp = server_path or demo_database_mcp_server()
    params = StdioServerParameters(
        command=sys.executable,
        args=[sp],
        env=_stdio_env(root),
    )
    print("[DB_MCP_ROOT]", root)
    # 预期输出 ↓
    # [DB_MCP_ROOT] /tmp/db_mcp_xxxxx

    async def _run() -> None:
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                print("工具数量:", len(tools.tools))
                print("前 5 个工具名:", [t.name for t in tools.tools[:5]])
                # 预期输出 ↓
                # 工具数量: 10
                # 前 5 个工具名: ['list_databases', 'create_database', ...]

                res = await session.call_tool(
                    "query_data",
                    {"database": "bookstore", "sql": "SELECT title, price FROM books ORDER BY id"},
                )
                text = res.content[0].text if res.content else str(res)
                print("query_data 返回:", text[:400])
                # 预期输出 ↓
                # query_data 返回: [{"title": "呐喊", "price": 39.0}, {"title": "老人与海", "price": 45.5}]

    asyncio.run(_run())
    return sp, root


def demo_mysql_extension() -> None:
    """MySQL：连接示例（仅打印）+ Docker 启动命令。"""
    print("\n=== demo_mysql_extension：MySQL 扩展（print only）===\n")
    print(
        textwrap.dedent(
            """
            # Docker 快速启动 MySQL 8（一次性密码请自行替换）
            docker run -d --name practice-mysql -e MYSQL_ROOT_PASSWORD=secret -e MYSQL_DATABASE=demo -p 3306:3306 mysql:8

            # Python 连接示例（需: uv add pymysql）
            # import pymysql
            # conn = pymysql.connect(host="127.0.0.1", user="root", password="secret", database="demo")
            # with conn.cursor() as cur:
            #     cur.execute("SELECT 1")
            #     print(cur.fetchone())
            """
        ).strip()
    )
    # 预期输出 ↓
    # === demo_mysql_extension：MySQL 扩展（print only）===
    #
    # # Docker 快速启动 MySQL 8...
    # # Python 连接示例...


def main() -> None:
    demo_sqlite_basics()
    srv = demo_database_mcp_server()
    demo_database_mcp_client(server_path=srv)
    demo_mysql_extension()


if __name__ == "__main__":
    main()
