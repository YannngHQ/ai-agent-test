"""
第 10 章（10-3~10-4）：Shell MCP 工具开发 + Agent 集成

演示：用 FastMCP 暴露受限 shell 工具、stdio Client 会话、create_react_agent 调用、流式观察步骤。

═══════════════════════════════════════════════════════════════════════
知识点速览
═══════════════════════════════════════════════════════════════════════
  组件                    作用
  ───────────────────────────────────────────────────────────────────
  FastMCP                 快速注册 @mcp.tool()，mcp.run(transport="stdio")
  stdio_client            启动子进程 Server，拿到 read/write 管道
  ClientSession           initialize → list_tools → call_tool
  load_mcp_tools          MCP 工具 → LangChain Tool
  create_react_agent      LangGraph 预置 ReAct Agent
  stream_mode="updates"   按节点打印模型/工具消息
═══════════════════════════════════════════════════════════════════════
安全约束（本练习内置）：沙箱目录 + 命令白名单 + timeout + 输出截断

Q&A：
  · 若 Agent 报 ascii codec can't encode：多为 BAILIAN_API_KEY 填了中文占位符（如「你的百炼Key」），
    httpx 要求 Authorization 头为 ASCII；请换成百炼控制台真实 Key（仅英文字母数字等）。

运行：uv run python practice/09_mcp_dev/02_shell_mcp_tool_test.py
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import warnings
import tempfile
import textwrap
import uuid
from pathlib import Path

# 练习脚本直接 uv run 时，确保能 import 项目根目录的 config
_PRJ_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PRJ_ROOT) not in sys.path:
    sys.path.insert(0, str(_PRJ_ROOT))

warnings.filterwarnings(
    "ignore",
    message=r".*create_react_agent has been moved.*",
    category=DeprecationWarning,
)


def _stdio_mcp_env(sandbox: str) -> dict[str, str]:
    """为 MCP 子进程补齐 UTF-8，避免中文工具描述在 stdio JSON 里触发 ascii 编码错误。"""
    e = dict(os.environ)
    e["SHELL_MCP_SANDBOX"] = sandbox
    e.setdefault("PYTHONUTF8", "1")
    e.setdefault("PYTHONIOENCODING", "utf-8")
    e.setdefault("LC_ALL", "C.UTF-8")
    return e


def _shell_server_source() -> str:
    """生成写入临时文件的 Shell MCP Server 源码（含安全策略）。"""
    return textwrap.dedent(
        r'''
        import os
        import shlex
        import subprocess
        from pathlib import Path

        from mcp.server.fastmcp import FastMCP

        SANDBOX = Path(os.environ["SHELL_MCP_SANDBOX"]).resolve()
        MAX_OUT = 6000
        ALLOW = frozenset({"echo", "date", "pwd", "ls", "python", "python3", "wc", "grep", "head", "tail"})

        mcp = FastMCP("safe-shell")


        def _clip(s: str) -> str:
            if len(s) > MAX_OUT:
                return s[:MAX_OUT] + f"\n...[截断，共 {len(s)} 字符]"
            return s


        def _under_sandbox(p: Path) -> bool:
            try:
                rp = p.resolve()
                return str(rp).startswith(str(SANDBOX) + os.sep) or rp == SANDBOX
            except OSError:
                return False


        def _safe_run(argv: list[str], timeout: int, cwd: Path) -> str:
            if not argv:
                return "错误：空命令"
            base = Path(argv[0]).name
            if base not in ALLOW and argv[0] not in ALLOW:
                return f"错误：可执行文件不在白名单：{argv[0]}"
            try:
                cp = subprocess.run(
                    argv,
                    cwd=cwd,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    shell=False,
                )
                out = (cp.stdout or "") + (("\n[stderr]\n" + cp.stderr) if cp.stderr else "")
                return _clip(out) if out.strip() else f"(退出码 {cp.returncode}，无输出)"
            except subprocess.TimeoutExpired:
                return "错误：命令超时"
            except Exception as e:
                return f"错误：{e}"


        @mcp.tool()
        def run_command(command: str, timeout: int = 30) -> str:
            """Run a whitelisted argv command inside the sandbox (no shell, no chaining)."""
            cmd = (command or "").strip()
            if not cmd or "\n" in cmd or ";" in cmd or "&&" in cmd or "||" in cmd:
                return "错误：禁止空命令、换行或链式运算符"
            if any(c in cmd for c in "`$("):
                return "错误：禁止命令替换"
            try:
                parts = shlex.split(cmd)
            except ValueError as e:
                return f"错误：无法解析命令：{e}"
            return _safe_run(parts, min(timeout, 120), SANDBOX)


        @mcp.tool()
        def list_directory(path: str = ".") -> str:
            """List a directory under the sandbox (ls -la)."""
            target = (SANDBOX / path).resolve()
            if not _under_sandbox(target):
                return "错误：路径必须在沙箱内"
            if not target.is_dir():
                return "错误：不是目录"
            return _safe_run(["ls", "-la", str(target)], 30, SANDBOX)


        @mcp.tool()
        def read_file(path: str) -> str:
            """Read a UTF-8 text file under the sandbox (size-capped)."""
            target = (SANDBOX / path).resolve()
            if not _under_sandbox(target) or not target.is_file():
                return "错误：文件不存在或越权"
            try:
                raw = target.read_text(encoding="utf-8", errors="replace")
            except OSError as e:
                return f"错误：{e}"
            return _clip(raw)


        @mcp.tool()
        def write_file(path: str, content: str) -> str:
            """Write or overwrite a file under the sandbox."""
            target = (SANDBOX / path).resolve()
            if not _under_sandbox(target):
                return "错误：路径必须在沙箱内"
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content or "", encoding="utf-8")
            except OSError as e:
                return f"错误：{e}"
            return f"已写入 {target.relative_to(SANDBOX)}，字节≈{target.stat().st_size}"


        if __name__ == "__main__":
            mcp.run(transport="stdio")
        '''
    ).lstrip()


def demo_create_shell_server() -> str:
    """生成带安全策略的 Shell MCP Server 脚本路径，并打印要点。"""
    print("=== demo_create_shell_server：FastMCP Shell 工具 ===\n")
    path = Path(tempfile.gettempdir()) / f"_shell_mcp_server_{uuid.uuid4().hex}.py"
    path.write_text(_shell_server_source(), encoding="utf-8")
    print("Server 文件:", path)
    print("沙箱目录：由 Host 设置环境变量 SHELL_MCP_SANDBOX=绝对路径后启动本 Server")
    print("工具：run_command / list_directory / read_file / write_file")
    # 预期输出 ↓
    # === demo_create_shell_server：FastMCP Shell 工具 ===
    #
    # Server 文件: /tmp/_shell_mcp_server_<uuid>.py
    # 沙箱目录：由 Host 设置环境变量 SHELL_MCP_SANDBOX=绝对路径后启动本 Server
    # 工具：run_command / list_directory / read_file / write_file
    return str(path)


def demo_shell_mcp_client(server_path: str | None = None, sandbox: str | None = None) -> tuple[str, str]:
    """stdio_client + ClientSession：list_tools 与 run_command。"""
    print("\n=== demo_shell_mcp_client：stdio 会话 ===\n")

    from mcp import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    if not server_path:
        server_path = demo_create_shell_server()
    if not sandbox:
        sandbox = tempfile.mkdtemp(prefix="shell_mcp_")

    async def run() -> None:
        env = _stdio_mcp_env(sandbox)
        params = StdioServerParameters(command=sys.executable, args=[server_path], env=env)
        print("[Config]", params.command, params.args[0])
        # 预期输出 ↓
        # [Config] /path/to/python /tmp/_shell_mcp_server_....py

        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                print("\n工具数量:", len(tools.tools))
                for t in tools.tools:
                    print(" ", t.name)
                # 预期输出 ↓
                # 工具数量: 4
                #   run_command
                #   list_directory
                #   read_file
                #   write_file

                Path(sandbox, "hello.txt").write_text("demo\n", encoding="utf-8")
                res = await session.call_tool(
                    "run_command",
                    {"command": "ls -la", "timeout": 10},
                )
                text = res.content[0].text if res.content else str(res)
                print("\nrun_command('ls -la') 前几行：")
                for line in text.splitlines()[:5]:
                    print(" ", line)
                # 预期输出 ↓
                # run_command('ls -la') 前几行：
                #   total ...
                #   drwx... .
                #   drwx... ..
                #   -rw... hello.txt

    asyncio.run(run())
    return server_path, sandbox


def demo_shell_agent(server_path: str, sandbox: str) -> None:
    """create_react_agent + load_mcp_tools：让模型列出 /tmp 下文件并计数（通过沙箱内 ls）。"""
    print("\n=== demo_shell_agent：ReAct + Shell MCP ===\n")

    from config import get_bailian_llm
    from langchain_core.messages import HumanMessage
    from langgraph.prebuilt import create_react_agent
    from mcp import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client
    from langchain_mcp_adapters.tools import load_mcp_tools

    # 在沙箱内准备若干文件，模拟「目录列表+计数」任务（不直接访问真实 /tmp）
    for i in range(3):
        Path(sandbox, f"item_{i}.txt").write_text("x", encoding="utf-8")

    try:
        llm = get_bailian_llm()
    except Exception as e:
        print("跳过 Agent：无法初始化百炼 LLM：", e)
        # 预期输出 ↓
        # 跳过 Agent：无法初始化百炼 LLM： ...（无 Key 时）
        return

    async def run_agent() -> None:
        env = _stdio_mcp_env(sandbox)
        params = StdioServerParameters(command=sys.executable, args=[server_path], env=env)
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await load_mcp_tools(session)
                agent = create_react_agent(llm, tools)
                # 用户任务用英文，减少部分环境下 MCP stdio 与默认 ascii 编码的冲突
                prompt = (
                    "You are a terminal assistant. Use only the provided tools. "
                    "Task: list all .txt files in the sandbox and say how many there are. "
                    "Use list_directory or run_command with ls only, then answer in Chinese briefly."
                )
                try:
                    out = await asyncio.wait_for(
                        agent.ainvoke({"messages": [HumanMessage(content=prompt)]}),
                        timeout=120.0,
                    )
                    msgs = out.get("messages", [])
                    last = msgs[-1] if msgs else None
                    content = getattr(last, "content", str(last)) if last else ""
                    print("Agent 最后一条回复（摘要）：")
                    print((content[:500] + "…") if len(str(content)) > 500 else content)
                except TimeoutError:
                    print("Agent 调用超时（120s）")
                except UnicodeEncodeError:
                    print(
                        "Agent 跳过：API Key 等非 ASCII 字符无法放入 HTTP 头。"
                        "请将 .env 中 BAILIAN_API_KEY 设为百炼控制台真实 Key，勿使用中文占位符。"
                    )
                except Exception as e:
                    print("Agent 调用失败：", e)
                # 预期输出（大模型生成，每次不同）↓
                # Agent 最后一条回复（摘要）：
                # 沙箱中共有 4 个 .txt 文件……

    asyncio.run(run_agent())


def demo_streaming_output(server_path: str, sandbox: str) -> None:
    """stream_mode='updates'：逐步打印节点输出，标出 tool_calls。"""
    print("\n=== demo_streaming_output：结构化流式 ===\n")

    from config import get_bailian_llm
    from langchain_core.messages import HumanMessage
    from langgraph.prebuilt import create_react_agent
    from mcp import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client
    from langchain_mcp_adapters.tools import load_mcp_tools

    Path(sandbox, "note.txt").write_text("stream-demo", encoding="utf-8")

    try:
        llm = get_bailian_llm()
    except Exception as e:
        print("跳过流式演示：", e)
        # 预期输出 ↓
        # 跳过流式演示： ...
        return

    async def run_stream() -> None:
        env = _stdio_mcp_env(sandbox)
        params = StdioServerParameters(command=sys.executable, args=[server_path], env=env)
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await load_mcp_tools(session)
                agent = create_react_agent(llm, tools)

                def _print_update(node_name: str, node_out: dict) -> None:
                    print(f"\n-- node [{node_name}] --")
                    for msg in node_out.get("messages", []):
                        role = msg.__class__.__name__
                        if getattr(msg, "tool_calls", None):
                            print(
                                "  [TOOL]",
                                json.dumps(msg.tool_calls, ensure_ascii=True, default=str)[:400],
                            )
                        else:
                            c = msg.content or ""
                            c = c[:200] + "..." if len(str(c)) > 200 else c
                            print(f"  {role}:", c)

                try:
                    async def _stream() -> None:
                        for event in agent.stream(
                            {
                                "messages": [
                                    HumanMessage(
                                        content="Use read_file to read note.txt and quote its content."
                                    )
                                ]
                            },
                            stream_mode="updates",
                        ):
                            for node_name, node_output in event.items():
                                _print_update(node_name, node_output)

                    await asyncio.wait_for(_stream(), timeout=120.0)
                except TimeoutError:
                    print("流式执行超时（120s）")
                except UnicodeEncodeError:
                    print(
                        "流式演示跳过：BAILIAN_API_KEY 须为 ASCII。"
                        "若 .env 为中文占位符，请换成真实 Key 后重试。"
                    )
                except Exception as e:
                    print("流式执行失败：", e)
                # 预期输出（大模型生成，每次不同）↓
                # -- node [agent] --
                #   [TOOL] [{"name": "read_file", ...
                # -- node [tools] --
                #   ToolMessage: stream-demo

    asyncio.run(run_stream())


def main() -> None:
    server = demo_create_shell_server()
    sb = tempfile.mkdtemp(prefix="shell_mcp_main_")
    demo_shell_mcp_client(server_path=server, sandbox=sb)
    demo_shell_agent(server, sb)
    demo_streaming_output(server, sb)


if __name__ == "__main__":
    main()
