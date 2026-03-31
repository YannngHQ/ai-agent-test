"""
6-7 MCP 通信协议之 SSE & Streamable HTTP：远程 Server 实战
=============================================================

承接 06（stdio 本地通信），本文件实现 SSE 和 Streamable HTTP 远程 MCP Server。


一、stdio vs SSE vs Streamable HTTP 对比
═══════════════════════════════════════════════════════════════════════
  维度            stdio               SSE                 Streamable HTTP
  ────────────────────────────────────────────────────────────────────
  传输层          stdin/stdout 管道    HTTP GET + POST     HTTP POST
  通信模型        同步双向             长连接+单向推送       请求-响应（可流式）
  网络            不需要              需要                 需要
  并发客户端      1（独占进程）        多个                 多个
  部署方式        本地子进程           HTTP 服务            HTTP 服务
  Server 端点     无                  /sse                 /mcp
  推荐场景        IDE 集成             旧版兼容             新项目推荐
  高德 MCP        npx 本地            /sse?key=xxx         /mcp?key=xxx
  ────────────────────────────────────────────────────────────────────
═══════════════════════════════════════════════════════════════════════


二、Streamable HTTP 工作原理（推荐）
═══════════════════════════════════════════════════════════════════════
  Client                               Server (HTTP 服务)
  ┌──────────┐   POST /mcp            ┌──────────────────┐
  │          │ ─────────────────────→ │ FastMCP Server    │
  │ MCP      │                         │   port: 8000     │
  │ Client   │ ←──── JSON-RPC 响应 ── │   endpoint: /mcp │
  │          │     （可以是流式 SSE）   │                  │
  └──────────┘                         └──────────────────┘

  单一端点 POST /mcp：
    Client 发 JSON-RPC 请求 → Server 处理 → 返回响应
    响应可以是普通 JSON 或 SSE 流式

  Server 代码：
    mcp = FastMCP("server", host="0.0.0.0", port=8000)
    mcp.run(transport="streamable-http")

  Client 连接：
    url: "http://localhost:8000/mcp"
    transport: "streamable-http"
═══════════════════════════════════════════════════════════════════════


三、SSE 工作原理（旧版，兼容用）
═══════════════════════════════════════════════════════════════════════
  Client                               Server (HTTP 服务)
  ┌──────────┐   GET /sse（长连接）   ┌──────────────────┐
  │          │ ←────────────────── │ FastMCP Server    │
  │ MCP      │   Server 推送事件     │   port: 8000     │
  │ Client   │                       │   endpoint: /sse │
  │          │ ─── POST /message ──→ │                  │
  └──────────┘   Client 发送请求     └──────────────────┘

  两个端点：
    GET  /sse      → 建立长连接，Server 向 Client 推送
    POST /message  → Client 向 Server 发请求

  Server 代码：
    mcp = FastMCP("server", host="0.0.0.0", port=8000)
    mcp.run(transport="sse")

  Client 连接：
    url: "http://localhost:8000/sse"
    transport: "sse"
═══════════════════════════════════════════════════════════════════════


运行：uv run python practice/06_mcp/07_mcp_sse_http_transport_test.py
"""

import asyncio
import json
import os
import sys
import tempfile
import time
import subprocess
import signal

from config import get_gateway_llm
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

llm = get_gateway_llm()


# ============================================================
# MCP Server 源码（同时支持 http 和 sse）
# ============================================================

SERVER_CODE = '''
import sys
from mcp.server.fastmcp import FastMCP

transport = sys.argv[1] if len(sys.argv) > 1 else "streamable-http"
port = int(sys.argv[2]) if len(sys.argv) > 2 else 8000

# host 和 port 在构造函数中设置，run() 只接受 transport 参数
mcp = FastMCP("remote-tools-server", host="127.0.0.1", port=port)


@mcp.tool()
def greet(name: str, language: str = "zh") -> str:
    """用指定语言打招呼。language: zh=中文, en=英文, ja=日文"""
    greetings = {"zh": f"你好，{name}！", "en": f"Hello, {name}!", "ja": f"こんにちは、{name}！"}
    return greetings.get(language, f"Hi, {name}!")

@mcp.tool()
def calculate(expression: str) -> str:
    """计算数学表达式。输入如 '2+3*4'，返回计算结果。"""
    try:
        result = eval(expression)
        return f"{expression} = {result}"
    except Exception as e:
        return f"错误: {e}"

@mcp.tool()
def get_server_info() -> str:
    """获取 Server 运行信息（传输方式、端口等）"""
    import platform
    return (f"Server: remote-tools-server\\n"
            f"Transport: {transport}\\n"
            f"Port: {port}\\n"
            f"Python: {platform.python_version()}\\n"
            f"OS: {platform.system()}")

@mcp.tool()
def word_count(text: str) -> str:
    """统计文本的字数和字符数"""
    chars = len(text)
    words = len(text.split())
    return f"字符数: {chars}, 词数: {words}"


@mcp.resource("status://server")
def server_status() -> str:
    """Server 运行状态"""
    return f"running | transport={transport} | port={port}"


if __name__ == "__main__":
    print(f"Starting MCP Server with transport={transport} on port={port}", file=sys.stderr)
    mcp.run(transport=transport)
'''


# ============================================================
# 1. Streamable HTTP Server + Client
# ============================================================

def demo_http_transport():
    """
    用 Streamable HTTP 传输启动远程 MCP Server 并连接。

    流程：
      ① 启动 FastMCP Server（transport="streamable-http", port=8001）
      ② 用 streamablehttp_client 连接 http://localhost:8001/mcp
      ③ 执行完整 MCP 操作（握手→发现→调用）
      ④ 关闭
    """
    print("=== 1. Streamable HTTP 远程 MCP Server ===\n")

    server_file = os.path.join(tempfile.gettempdir(), "_mcp_remote_server.py")
    with open(server_file, "w") as f:
        f.write(SERVER_CODE)

    # ---- 启动 HTTP Server（后台进程）----
    print("[Step 1] 启动 HTTP Server")
    print(f"  命令: python {server_file} streamable-http 8001")
    print(f"  端点: http://localhost:8001/mcp")

    server_proc = subprocess.Popen(
        [sys.executable, server_file, "streamable-http", "8001"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    time.sleep(3)

    if server_proc.poll() is not None:
        stderr = server_proc.stderr.read().decode()
        print(f"  ❌ Server 启动失败: {stderr[:200]}")
        return
    print(f"  ✅ Server 已启动 (PID: {server_proc.pid})")
    # 预期输出 ↓
    # [Step 1] 启动 HTTP Server
    #   命令: python /tmp/_mcp_remote_server.py streamable-http 8001
    #   端点: http://localhost:8001/mcp
    #   ✅ Server 已启动 (PID: 12345)

    try:
        from mcp import ClientSession
        from mcp.client.streamable_http import streamablehttp_client

        async def run():
            # ---- 连接 HTTP Server ----
            print(f"\n[Step 2] 连接 Streamable HTTP Server")
            print(f"  url: http://localhost:8001/mcp")

            async with streamablehttp_client("http://localhost:8001/mcp") as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    print("  ✅ 连接成功，握手完成")

                    # 工具发现
                    print(f"\n[Step 3] 工具发现")
                    tools = await session.list_tools()
                    for t in tools.tools:
                        print(f"  🔧 {t.name}: {t.description[:40]}...")
                    # 预期输出 ↓
                    # 🔧 greet: 用指定语言打招呼...
                    # 🔧 calculate: 计算数学表达式...
                    # 🔧 get_server_info: 获取 Server 运行信息...
                    # 🔧 word_count: 统计文本的字数和字符数...

                    # 调用工具
                    print(f"\n[Step 4] 调用工具")
                    r1 = await session.call_tool("greet", {"name": "MCP", "language": "zh"})
                    print(f"  greet('MCP', 'zh') → {r1.content[0].text}")
                    # 预期输出 ↓
                    #   greet('MCP', 'zh') → 你好，MCP！

                    r2 = await session.call_tool("calculate", {"expression": "2**20"})
                    print(f"  calculate('2**20') → {r2.content[0].text}")
                    # 预期输出 ↓
                    #   calculate('2**20') → 2**20 = 1048576

                    r3 = await session.call_tool("get_server_info", {})
                    print(f"  get_server_info() →")
                    for line in r3.content[0].text.split("\n"):
                        print(f"    {line}")
                    # 预期输出 ↓
                    #   get_server_info() →
                    #     Server: remote-tools-server
                    #     Transport: streamable-http
                    #     Port: 8001
                    #     ...

                    # 读取资源
                    print(f"\n[Step 5] 读取资源")
                    resources = await session.list_resources()
                    for r in resources.resources:
                        content = await session.read_resource(r.uri)
                        print(f"  {r.uri} → {content.contents[0].text}")

                    print(f"\n  ✅ Streamable HTTP 全流程完成")

        asyncio.run(run())

    finally:
        server_proc.terminate()
        server_proc.wait(timeout=5)
        print(f"\n[清理] Server 进程已终止")


# ============================================================
# 2. SSE Server + Client
# ============================================================

def demo_sse_transport():
    """
    用 SSE 传输启动远程 MCP Server 并连接。

    SSE = Server-Sent Events，旧版 HTTP 传输方式。
    高德 MCP 的 /sse 端点就是这种方式。
    """
    print("\n=== 2. SSE 远程 MCP Server ===\n")

    server_file = os.path.join(tempfile.gettempdir(), "_mcp_remote_server.py")
    with open(server_file, "w") as f:
        f.write(SERVER_CODE)

    # 启动 SSE Server
    print("[Step 1] 启动 SSE Server")
    print(f"  命令: python {server_file} sse 8002")
    print(f"  端点: http://localhost:8002/sse")

    server_proc = subprocess.Popen(
        [sys.executable, server_file, "sse", "8002"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    time.sleep(3)

    if server_proc.poll() is not None:
        stderr = server_proc.stderr.read().decode()
        print(f"  ❌ Server 启动失败: {stderr[:200]}")
        return
    print(f"  ✅ Server 已启动 (PID: {server_proc.pid})")

    try:
        from mcp import ClientSession
        from mcp.client.sse import sse_client

        async def run():
            print(f"\n[Step 2] 连接 SSE Server")
            print(f"  url: http://localhost:8002/sse")
            print(f"  协议: GET /sse 建立长连接，POST /message 发请求")

            async with sse_client("http://localhost:8002/sse") as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    print("  ✅ 连接成功")

                    # 工具发现
                    print(f"\n[Step 3] 工具发现 + 调用")
                    tools = await session.list_tools()
                    print(f"  发现 {len(tools.tools)} 个工具")

                    r1 = await session.call_tool("greet", {"name": "SSE", "language": "en"})
                    print(f"  greet('SSE', 'en') → {r1.content[0].text}")
                    # 预期输出 ↓
                    #   greet('SSE', 'en') → Hello, SSE!

                    r2 = await session.call_tool("get_server_info", {})
                    info = r2.content[0].text
                    print(f"  Server 信息: {info.split(chr(10))[1]}")
                    # 预期输出 ↓
                    #   Server 信息: Transport: sse

                    print(f"\n  ✅ SSE 全流程完成")

        asyncio.run(run())

    finally:
        server_proc.terminate()
        server_proc.wait(timeout=5)
        print(f"\n[清理] Server 进程已终止")


# ============================================================
# 3. MultiServerMCPClient 连接远程 Server
# ============================================================

def demo_multi_server_remote():
    """
    用 MultiServerMCPClient 连接远程 HTTP Server。
    等同于 Cursor 配置中的 url + transport。
    """
    print("\n=== 3. MultiServerMCPClient 连接远程 Server ===\n")

    server_file = os.path.join(tempfile.gettempdir(), "_mcp_remote_server.py")
    with open(server_file, "w") as f:
        f.write(SERVER_CODE)

    # 启动 HTTP Server
    server_proc = subprocess.Popen(
        [sys.executable, server_file, "streamable-http", "8003"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    time.sleep(3)

    if server_proc.poll() is not None:
        stderr = server_proc.stderr.read().decode()
        print(f"Server 启动失败: {stderr[:200]}")
        return

    print(f"HTTP Server 已启动 (port=8003, PID={server_proc.pid})")

    try:
        from langchain_mcp_adapters.client import MultiServerMCPClient
        from langchain_mcp_adapters.tools import load_mcp_tools

        async def run():
            print(f"\n等同于 Cursor 配置:")
            print(f'  {{"mcpServers": {{"tools": {{"url": "http://localhost:8003/mcp", "transport": "http"}}}}}}')

            # v0.1.0+ 不再用 async with，直接实例化后 get_tools()
            client = MultiServerMCPClient({
                "tools": {
                    "url": "http://localhost:8003/mcp",
                    "transport": "http",
                }
            })
            tools = await client.get_tools()
            print(f"\n✅ 连接成功，获取 {len(tools)} 个 LangChain 工具:")
            for t in tools:
                print(f"  - {t.name}: {t.description[:40]}...")
            # 预期输出 ↓
            # ✅ 连接成功，获取 4 个 LangChain 工具:
            #   - greet: 用指定语言打招呼...
            #   - calculate: 计算数学表达式...
            #   ...

            print(f"\n调用工具:")
            r1 = await tools[0].ainvoke({"name": "远程Server", "language": "zh"})
            print(f"  greet → {r1}")

            r2 = await tools[1].ainvoke({"expression": "100**3"})
            print(f"  calculate → {r2}")
            # 预期输出 ↓
            #   greet → 你好，远程Server！
            #   calculate → 100**3 = 1000000

        asyncio.run(run())

    finally:
        server_proc.terminate()
        server_proc.wait(timeout=5)
        print(f"\n[清理] Server 进程已终止")


# ============================================================
# 4. 三种传输方式完整对比总结
# ============================================================

def demo_transport_summary():
    """展示三种传输方式的代码对比。"""
    print("\n=== 4. 三种传输方式代码对比 ===\n")

    print("Server 端（只改一个参数）:")
    print("-" * 50)
    print("""
  from mcp.server.fastmcp import FastMCP

  @mcp.tool()
  def hello(name: str) -> str:
      return f"Hello, {name}!"

  # 三种启动方式（host/port 在构造函数中设置）：
  mcp = FastMCP("my-server")
  mcp.run()                                          # stdio（默认）

  mcp = FastMCP("my-server", host="0.0.0.0", port=8000)
  mcp.run(transport="streamable-http")               # Streamable HTTP

  mcp = FastMCP("my-server", host="0.0.0.0", port=8000)
  mcp.run(transport="sse")                           # SSE（旧版）
""")

    print("Client 端（三种连接方式）:")
    print("-" * 50)
    print("""
  # 方式 1: stdio（本地子进程）
  from mcp.client.stdio import stdio_client, StdioServerParameters
  params = StdioServerParameters(command="python", args=["server.py"])
  async with stdio_client(params) as (read, write):
      async with ClientSession(read, write) as session: ...

  # 方式 2: Streamable HTTP（推荐远程）
  from mcp.client.streamable_http import streamablehttp_client
  async with streamablehttp_client("http://host:8000/mcp") as (read, write, _):
      async with ClientSession(read, write) as session: ...

  # 方式 3: SSE（旧版远程）
  from mcp.client.sse import sse_client
  async with sse_client("http://host:8000/sse") as (read, write):
      async with ClientSession(read, write) as session: ...
""")

    print("MultiServerMCPClient（统一接口，v0.1.0+ 不再用 async with）:")
    print("-" * 50)
    print("""
  from langchain_mcp_adapters.client import MultiServerMCPClient

  client = MultiServerMCPClient({
      "local": {                                   # stdio
          "command": "python", "args": ["server.py"],
          "transport": "stdio",
      },
      "remote_http": {                             # Streamable HTTP（http/streamable-http 均可）
          "url": "http://host:8000/mcp",
          "transport": "http",
      },
      "remote_sse": {                              # SSE
          "url": "http://host:8000/sse",
          "transport": "sse",
      },
  })
  tools = await client.get_tools()  # 三个 Server 的工具合并到一个列表
""")

    print("核心洞察：")
    print("=" * 50)
    print("  ① Server 端改一个参数就能切换传输方式")
    print("  ② Client 端用不同的 client 类连接不同传输")
    print("  ③ MultiServerMCPClient 统一了三种方式的接口")
    print("  ④ 上层 JSON-RPC 协议完全相同，换传输对业务透明")
    print("  ⑤ 新项目推荐 Streamable HTTP，SSE 仅作兼容")


if __name__ == "__main__":
    demo_http_transport()
    demo_sse_transport()
    demo_multi_server_remote()
    demo_transport_summary()
