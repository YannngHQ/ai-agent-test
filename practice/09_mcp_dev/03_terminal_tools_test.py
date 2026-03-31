"""
第 10 章（10-5~10-8）+ 第 14 章沙箱要点：终端管理、自建 MCP、隔离执行

演示：多路「逻辑终端」（每终端固定 cwd，每条命令 subprocess+shell 执行）、FastMCP 封装、临时目录沙箱、mcp.json 示例。

═══════════════════════════════════════════════════════════════════════
知识点速览
═══════════════════════════════════════════════════════════════════════
  TerminalManager     每终端一个工作目录；send 用 subprocess.run(shell=True, cwd=)（无状态，易跑通）
  FastMCP             把「终端能力」暴露给 MCP Host（Cursor / 自写 Client）
  沙箱                temp 目录 + cwd 限制 + 用完 shutil.rmtree
  Lima VM             更强隔离（Linux VM）；练习中仅文字对比，不启动 VM
  .cursor/mcp.json    声明 command/args/env，让 IDE 拉起你的 stdio Server
═══════════════════════════════════════════════════════════════════════

运行：uv run python practice/09_mcp_dev/03_terminal_tools_test.py
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import uuid
from pathlib import Path
from typing import Any


class TerminalManager:
    """多路逻辑终端：每个 name 绑定一个 cwd；每条命令单独 subprocess.run(shell=True)。

    说明：持久交互 bash + 管道在非 TTY 下易阻塞；教学文件采用「每令一行 shell」保证可复现。
    若需 cd/export 跨命令生效，可改为 pty + expect 或让 Agent 在一条命令里写全路径。
    """

    def __init__(self) -> None:
        self._terms: dict[str, dict[str, Any]] = {}

    def create_terminal(self, name: str, cwd: str) -> str:
        if name in self._terms:
            return f"终端已存在: {name}"
        path = Path(cwd)
        path.mkdir(parents=True, exist_ok=True)
        self._terms[name] = {"cwd": str(path.resolve()), "buf": []}
        return f"已创建终端 {name}，cwd={path.resolve()}"
        # 预期输出 ↓
        # 已创建终端 demo，cwd=/tmp/...

    def send_command(self, name: str, command: str, timeout: float = 30.0) -> str:
        t = self._terms.get(name)
        if not t:
            return f"错误：未知终端 {name}"
        cmd = (command or "").strip()
        if not cmd or "\n" in cmd:
            return "错误：空命令或含换行"
        try:
            cp = subprocess.run(
                cmd,
                shell=True,
                cwd=t["cwd"],
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            out = (cp.stdout or "") + ((cp.stderr or "") if cp.stderr else "")
            if cp.returncode != 0 and not out.strip():
                out = f"(exit {cp.returncode})\n"
            t["buf"].append(out)
            return out
        except subprocess.TimeoutExpired:
            msg = f"错误：命令超时（>{timeout}s）"
            t["buf"].append(msg + "\n")
            return msg
        except Exception as e:
            msg = f"错误：{e}"
            t["buf"].append(msg + "\n")
            return msg

    def get_output(self, name: str) -> str:
        t = self._terms.get(name)
        if not t:
            return f"错误：未知终端 {name}"
        return "".join(t["buf"])

    def close_terminal(self, name: str) -> str:
        if name not in self._terms:
            return f"错误：未知终端 {name}"
        self._terms.pop(name, None)
        return f"已关闭终端 {name}"


def demo_terminal_manager() -> None:
    print("=== demo_terminal_manager：TerminalManager ===\n")
    tm = TerminalManager()
    td = tempfile.mkdtemp(prefix="term_mgr_")
    print(tm.create_terminal("demo", td))
    # 预期输出 ↓
    # 已创建终端 demo，cwd=...

    out1 = tm.send_command("demo", "echo hello")
    print("send echo:", repr(out1.strip()))
    # 预期输出 ↓
    # send echo: 'hello'

    out2 = tm.send_command("demo", f"{sys.executable} -c \"print('py')\"")
    print("send python -c:", repr(out2.strip()))
    # 预期输出 ↓
    # send python -c: 'py'

    print("get_output 长度:", len(tm.get_output("demo")))
    # 预期输出 ↓
    # get_output 长度: （正整数，随输出变化）

    print(tm.close_terminal("demo"))
    # 预期输出 ↓
    # 已关闭终端 demo


def _terminal_mcp_server_source() -> str:
    # 写入独立 .py 文件，避免三引号嵌套；printf 用 '%s\\n' 在生成的脚本里表示换行
    return textwrap.dedent(
        """
        import os
        import tempfile
        from pathlib import Path

        from mcp.server.fastmcp import FastMCP

        ROOT = Path(os.environ.get("TERMINAL_MCP_ROOT", tempfile.gettempdir())).resolve()
        mcp = FastMCP("terminal-tools")
        _mgr = {}


        class _MiniTerm:
            def __init__(self, cwd: str) -> None:
                self.cwd = str(Path(cwd).resolve())
                Path(self.cwd).mkdir(parents=True, exist_ok=True)
                import subprocess as sp

                self._sp = sp
                self.buf = []

            def send(self, cmd: str, timeout: float = 20.0) -> str:
                c = (cmd or "").strip()
                if not c or "\\n" in c:
                    return "bad command"
                try:
                    cp = self._sp.run(
                        c,
                        shell=True,
                        cwd=self.cwd,
                        capture_output=True,
                        text=True,
                        timeout=timeout,
                    )
                    out = (cp.stdout or "") + (cp.stderr or "")
                    self.buf.append(out)
                    return out[:4000]
                except Exception as e:
                    return str(e)[:500]

            def close(self) -> None:
                return None


        @mcp.tool()
        def tm_create_terminal(name: str, cwd: str = ".") -> str:
            # 在 ROOT 下创建子目录作为 cwd，并启动 bash。
            safe = (ROOT / cwd.replace("..", "_")).resolve()
            if not str(safe).startswith(str(ROOT)):
                return "路径越权"
            if name in _mgr:
                return "终端已存在"
            _mgr[name] = _MiniTerm(str(safe))
            return f"ok name={name} cwd={safe}"

        @mcp.tool()
        def tm_send_command(name: str, command: str) -> str:
            # 向已存在终端发送一条命令（无换行）。
            t = _mgr.get(name)
            if not t:
                return "未知终端"
            if "\\n" in command:
                return "禁止换行"
            return t.send(command)[:4000]

        @mcp.tool()
        def tm_get_output(name: str) -> str:
            t = _mgr.get(name)
            if not t:
                return "未知终端"
            return "".join(t.buf)[-4000:]

        @mcp.tool()
        def tm_close_terminal(name: str) -> str:
            t = _mgr.pop(name, None)
            if not t:
                return "未知终端"
            t.close()
            return "closed"


        if __name__ == "__main__":
            mcp.run(transport="stdio")
        """
    ).lstrip()


def demo_terminal_mcp_server() -> None:
    print("\n=== demo_terminal_mcp_server：FastMCP 包装终端 ===\n")
    root = tempfile.mkdtemp(prefix="term_mcp_")
    srv = Path(tempfile.gettempdir()) / f"_terminal_mcp_{uuid.uuid4().hex}.py"
    srv.write_text(_terminal_mcp_server_source(), encoding="utf-8")
    print("已写入 Server:", srv)

    from mcp import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    async def run() -> None:
        env = {**os.environ, "TERMINAL_MCP_ROOT": root}
        params = StdioServerParameters(command=sys.executable, args=[str(srv)], env=env)
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                await session.call_tool("tm_create_terminal", {"name": "t1", "cwd": "s1"})
                r = await session.call_tool(
                    "tm_send_command",
                    {"name": "t1", "command": "echo mcp-terminal"},
                )
                text = r.content[0].text if r.content else str(r)
                print("工具返回摘要:", repr(text.strip()[:80]))
                await session.call_tool("tm_close_terminal", {"name": "t1"})
                # 预期输出 ↓
                # 工具返回摘要: 'mcp-terminal\n' 或含多余空行

    asyncio.run(run())


def demo_sandbox_concept() -> None:
    print("\n=== demo_sandbox_concept：临时目录隔离 ===\n")
    d = tempfile.mkdtemp(prefix="sandbox_demo_")
    try:
        p = Path(d, "a.txt")
        p.write_text("x", encoding="utf-8")
        r = subprocess.run(
            ["ls", "-la", d],
            capture_output=True,
            text=True,
            check=True,
        )
        print("仅在沙箱目录执行 ls：")
        print(r.stdout.splitlines()[0])
        # 预期输出 ↓
        # 仅在沙箱目录执行 ls：
        # total ...

        print("\n与 Lima/colima 等 Linux VM 沙箱对比（仅说明，不启动 VM）：")
        print("  - 本示例：同机 subprocess + 临时目录，隔离弱，适合练习与可信任务")
        print("  - Lima：独立 Linux 虚拟机，进程/网络/文件系统隔离更强，适合不可信代码")
        # 预期输出 ↓
        # 与 Lima/colima 等 Linux VM 沙箱对比（仅说明，不启动 VM）：
        #   - 本示例：同机 subprocess + 临时目录，隔离弱，适合练习与可信任务
        #   - Lima：独立 Linux 虚拟机，进程/网络/文件系统隔离更强，适合不可信代码
    finally:
        shutil.rmtree(d, ignore_errors=True)
        print("\n已 shutil.rmtree 清理临时目录")
        # 预期输出 ↓
        # 已 shutil.rmtree 清理临时目录


def demo_cursor_terminal_mcp() -> None:
    print("\n=== demo_cursor_terminal_mcp：.cursor/mcp.json 示例 ===\n")
    example = {
        "mcpServers": {
            "my-terminal-tools": {
                "command": sys.executable,
                "args": ["/absolute/path/to/your_terminal_mcp_server.py"],
                "env": {"TERMINAL_MCP_ROOT": "/absolute/path/to/sandbox_root"},
            }
        }
    }
    print(json.dumps(example, indent=2, ensure_ascii=False))
    # 预期输出 ↓
    # {
    #   "mcpServers": {
    #     "my-terminal-tools": {
    #       "command": ".../python",
    #       "args": ["/absolute/path/to/your_terminal_mcp_server.py"],
    #       "env": {"TERMINAL_MCP_ROOT": "/absolute/path/to/sandbox_root"}
    #     }
    #   }
    # }

    print(
        "\n说明：这是「自建 MCP Server」配置片段；路径需换成你机器上的绝对路径；"
        "重启 Cursor 或重载 MCP 后生效。"
    )
    # 预期输出 ↓
    # 说明：这是「自建 MCP Server」配置片段；路径需换成你机器上的绝对路径；重启 Cursor 或重载 MCP 后生效。


def main() -> None:
    demo_terminal_manager()
    demo_terminal_mcp_server()
    demo_sandbox_concept()
    demo_cursor_terminal_mcp()


if __name__ == "__main__":
    main()
