"""
6-6 MCP 通信协议之 stdio：本地 Server + Client 实战
=====================================================

承接 02（协议原理）和 03（高德接入），
本文件深入 MCP 的 stdio 传输层，手把手实现 Server + Client。


一、MCP 三种通信方式对比
═══════════════════════════════════════════════════════════════════════
  方式              底层协议        通信模型               场景
  ────────────────────────────────────────────────────────────────
  stdio             stdin/stdout    管道（同步双向）       IDE 集成、本地工具
  SSE               HTTP GET+POST   长连接（服务端推送）   远程 Server
  Streamable HTTP   HTTP POST       请求-响应（可流式）    Web/云端
  ────────────────────────────────────────────────────────────────

  本文件聚焦 stdio —— 最简单、最常用的本地传输方式。
═══════════════════════════════════════════════════════════════════════


二、stdio 工作原理
═══════════════════════════════════════════════════════════════════════
  Host 进程                           Server 子进程
  ┌─────────┐                        ┌─────────────┐
  │ Cursor  │ ── stdin 管道 ──→     │ MCP Server   │
  │ (Client)│ ←── stdout 管道 ──    │ (子进程)      │
  └─────────┘                        └─────────────┘

  流程：
    1. Host 启动 Server 子进程（如：python my_server.py）
    2. Host 通过 stdin 写入 JSON-RPC 请求
    3. Server 从 stdin 读取、处理、通过 stdout 返回响应
    4. Host 从 stdout 读取响应
    5. 连接断开时 Server 子进程退出

  类比：
    Java:  ProcessBuilder → Process.getInputStream()/getOutputStream()
    Shell: echo '{"method":"..."}' | python server.py
    Go:    exec.Command("python", "server.py").StdinPipe/StdoutPipe

  为什么 IDE 用 stdio：
    - 无需网络端口（不占端口、不存在端口冲突）
    - 进程级隔离（Server 崩溃不影响 Host）
    - 零网络延迟（管道通信是纳秒级）
    - 简单可靠（操作系统原生支持管道）
═══════════════════════════════════════════════════════════════════════


三、SSE 工作原理
═══════════════════════════════════════════════════════════════════════
  Client                               Server（HTTP 服务）
  ┌─────────┐   GET /sse（长连接）   ┌─────────────┐
  │         │ ←─────────────────── │ SSE Server   │
  │ Client  │                        │ (HTTP 端口)  │
  │         │ ── POST /message ──→ │              │
  └─────────┘                        └─────────────┘

  两个 HTTP 端点：
    GET  /sse      → 建立 SSE 长连接，Server 推送消息
    POST /message  → Client 发送请求（工具调用等）

  高德 MCP 的 SSE 地址：
    https://mcp.amap.com/sse?key=xxx
═══════════════════════════════════════════════════════════════════════


四、Streamable HTTP 工作原理
═══════════════════════════════════════════════════════════════════════
  Client                               Server（HTTP 服务）
  ┌─────────┐   POST /mcp            ┌─────────────┐
  │ Client  │ ────────────────────→ │ HTTP Server  │
  │         │ ←──── 普通/流式响应 ── │              │
  └─────────┘                        └─────────────┘

  单一 HTTP 端点：
    POST /mcp → 请求+响应（可以是普通 JSON 或流式 SSE）

  高德 MCP 的 HTTP 地址：
    https://mcp.amap.com/mcp?key=xxx

  比 SSE 更新更简单，推荐新项目使用。
═══════════════════════════════════════════════════════════════════════


运行：uv run python practice/06_mcp/06_mcp_stdio_transport_test.py
"""

import asyncio
import json
import os
import sys
import tempfile


# ============================================================
# 1. 用 FastMCP 创建本地 MCP Server（stdio 传输）
#
#    展示如何从零开始写一个 MCP Server
# ============================================================

def demo_create_mcp_server():
    """
    用 FastMCP 框架创建一个本地 MCP Server。

    FastMCP 是 MCP 官方 Python SDK 提供的快速 Server 框架：
      from mcp.server.fastmcp import FastMCP
      mcp = FastMCP("server-name")

      @mcp.tool()        — 注册工具
      @mcp.resource()    — 注册资源
      @mcp.prompt()      — 注册提示词

      mcp.run(transport="stdio")  — 启动（stdio 模式）
    """
    print("=== 1. 创建本地 MCP Server ===\n")

    # 这就是一个完整的 MCP Server 源码
    server_source = '''
from mcp.server.fastmcp import FastMCP

# 创建 Server 实例
mcp = FastMCP("demo-calculator")


# ---- 注册工具（Tool）----
# 工具 = 有副作用的操作，LLM 可以调用

@mcp.tool()
def add(a: float, b: float) -> float:
    """两数相加"""
    return a + b

@mcp.tool()
def multiply(a: float, b: float) -> float:
    """两数相乘"""
    return a * b

@mcp.tool()
def calculate(expression: str) -> str:
    """计算数学表达式。输入如 '2+3*4'，返回结果。"""
    try:
        result = eval(expression)
        return f"{expression} = {result}"
    except Exception as e:
        return f"计算错误: {e}"

@mcp.tool()
def get_system_info() -> str:
    """获取系统信息（演示无参工具）"""
    import platform
    return f"OS: {platform.system()} {platform.release()}, Python: {platform.python_version()}"


# ---- 注册资源（Resource）----
# 资源 = 只读数据，LLM 可以读取

@mcp.resource("config://app")
def get_app_config() -> str:
    """应用配置信息"""
    return "app_name: demo-calculator\\nversion: 1.0.0\\nmax_precision: 15"


# 启动 Server（stdio 传输）
if __name__ == "__main__":
    mcp.run(transport="stdio")
'''

    print("Server 源码关键部分：")
    print("-" * 50)
    print("  from mcp.server.fastmcp import FastMCP")
    print("  mcp = FastMCP('demo-calculator')")
    print()
    print("  @mcp.tool()")
    print("  def add(a: float, b: float) -> float:")
    print("      '''两数相加'''")
    print("      return a + b")
    print()
    print("  @mcp.tool()")
    print("  def calculate(expression: str) -> str:")
    print("      '''计算数学表达式'''")
    print("      return f'{expression} = {eval(expression)}'")
    print()
    print("  mcp.run(transport='stdio')  # 关键：stdio 传输")
    print("-" * 50)
    # 预期输出 ↓
    # （展示上面的代码片段）

    print(f"\n要点：")
    print("  ① FastMCP 一行代码创建 Server")
    print("  ② @mcp.tool() 装饰器注册工具（类似 LangChain 的 @tool）")
    print("  ③ 函数签名自动转为 JSON Schema（参数类型→inputSchema）")
    print("  ④ docstring 自动变成工具描述（LLM 看到的描述）")
    print("  ⑤ mcp.run(transport='stdio') 启动 stdio 传输")

    server_file = os.path.join(tempfile.gettempdir(), "_mcp_calc_server.py")
    with open(server_file, "w") as f:
        f.write(server_source)
    print(f"\n  Server 文件已保存: {server_file}")

    return server_file


# ============================================================
# 2. 用 MCP SDK 创建 Client 连接 Server（stdio）
#
#    展示 Client 侧如何通过 stdio 连接 Server
# ============================================================

def demo_stdio_client(server_file: str = None):
    """
    创建 MCP Client，通过 stdio 连接到本地 Server。

    核心 API：
      StdioServerParameters(command, args)  — 配置如何启动 Server
      stdio_client(params)                  — 建立 stdio 连接
      ClientSession(read, write)            — 创建会话

    通信流程（stdin/stdout 管道）：
      Client 写 stdin → Server 读 stdin → Server 处理 → Server 写 stdout → Client 读 stdout
    """
    print("\n=== 2. stdio Client 连接 Server ===\n")

    if not server_file:
        server_file = demo_create_mcp_server()

    from mcp import ClientSession
    from mcp.client.stdio import stdio_client, StdioServerParameters

    async def run():
        # ---- 配置 Server 启动参数 ----
        # 类比 Cursor 的 MCP 配置中的 "command" 和 "args"
        server_params = StdioServerParameters(
            command=sys.executable,  # python 解释器
            args=[server_file],      # Server 脚本路径
        )
        print(f"[Config] 启动命令: {server_params.command} {' '.join(server_params.args)}")
        print(f"  等同于 Cursor 配置:")
        print(f'  {{"command": "python", "args": ["{server_file}"]}}')
        # 预期输出 ↓
        # [Config] 启动命令: /path/to/python /tmp/_mcp_calc_server.py
        #   等同于 Cursor 配置:
        #   {"command": "python", "args": ["/tmp/_mcp_calc_server.py"]}

        # ---- 建立 stdio 连接 ----
        # stdio_client 会启动 Server 子进程，返回读写流
        print(f"\n[Step 1] 建立 stdio 连接")
        async with stdio_client(server_params) as (read, write):
            # read  = 从 Server stdout 读取
            # write = 向 Server stdin 写入
            print("  ✅ Server 子进程已启动，stdin/stdout 管道已建立")

            # ---- 创建 ClientSession ----
            async with ClientSession(read, write) as session:

                # ---- Step 2: 初始化（握手）----
                print(f"\n[Step 2] 初始化握手（initialize）")
                await session.initialize()
                print("  ✅ 握手成功")
                print(f"  Client → stdin: {{jsonrpc:'2.0', method:'initialize', ...}}")
                print(f"  Server → stdout: {{jsonrpc:'2.0', result:{{protocolVersion:'2024-11-05',...}}}}")
                # 预期输出 ↓
                # [Step 2] 初始化握手（initialize）
                #   ✅ 握手成功

                # ---- Step 3: 工具发现（tools/list）----
                print(f"\n[Step 3] 工具发现（tools/list）")
                tools = await session.list_tools()
                print(f"  发现 {len(tools.tools)} 个工具:")
                for t in tools.tools:
                    params = list(t.inputSchema.get("properties", {}).keys()) if t.inputSchema else []
                    print(f"    🔧 {t.name}({', '.join(params)}): {t.description}")
                # 预期输出 ↓
                # [Step 3] 工具发现（tools/list）
                #   发现 4 个工具:
                #     🔧 add(a, b): 两数相加
                #     🔧 multiply(a, b): 两数相乘
                #     🔧 calculate(expression): 计算数学表达式...
                #     🔧 get_system_info(): 获取系统信息...

                # ---- Step 4: 调用工具（tools/call）----
                print(f"\n[Step 4] 调用工具（tools/call）")

                # 调用 add
                result = await session.call_tool("add", {"a": 3, "b": 5})
                print(f"  add(3, 5) = {result.content[0].text}")
                # 预期输出 ↓
                #   add(3, 5) = 8.0

                # 调用 multiply
                result = await session.call_tool("multiply", {"a": 7, "b": 8})
                print(f"  multiply(7, 8) = {result.content[0].text}")
                # 预期输出 ↓
                #   multiply(7, 8) = 56.0

                # 调用 calculate
                result = await session.call_tool("calculate", {"expression": "2**10 + 3*7"})
                print(f"  calculate('2**10 + 3*7') = {result.content[0].text}")
                # 预期输出 ↓
                #   calculate('2**10 + 3*7') = 2**10 + 3*7 = 1045

                # 调用无参工具
                result = await session.call_tool("get_system_info", {})
                print(f"  get_system_info() = {result.content[0].text}")
                # 预期输出 ↓
                #   get_system_info() = OS: Darwin 23.3.0, Python: 3.13.3

                # ---- Step 5: 读取资源（resources/read）----
                print(f"\n[Step 5] 读取资源（resources/read）")
                resources = await session.list_resources()
                for r in resources.resources:
                    print(f"  资源: {r.uri} ({r.name})")
                    content = await session.read_resource(r.uri)
                    print(f"  内容: {content.contents[0].text}")
                # 预期输出 ↓
                # [Step 5] 读取资源（resources/read）
                #   资源: config://app (应用配置信息)
                #   内容: app_name: demo-calculator ...

                print(f"\n[完成] stdio 会话结束")
                print("  Session 关闭 → Client 停止写 stdin → Server 检测到 EOF → 子进程退出")

    asyncio.run(run())


# ============================================================
# 3. langchain_mcp_adapters 接入本地 stdio Server
#
#    展示如何用 load_mcp_tools 把 MCP 工具转为 LangChain 工具
# ============================================================

def demo_langchain_integration(server_file: str = None):
    """
    用 langchain_mcp_adapters 连接 stdio Server，
    把 MCP 工具转为 LangChain 工具，配合 LLM 使用。
    """
    print("\n=== 3. langchain_mcp_adapters + stdio ===\n")

    if not server_file:
        server_file = demo_create_mcp_server()

    from mcp import ClientSession
    from mcp.client.stdio import stdio_client, StdioServerParameters
    from langchain_mcp_adapters.tools import load_mcp_tools
    from config import get_gateway_llm
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_core.output_parsers import StrOutputParser

    llm = get_gateway_llm()

    async def run():
        server_params = StdioServerParameters(command=sys.executable, args=[server_file])

        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                # MCP 工具 → LangChain 工具
                print("[Step 1] load_mcp_tools: MCP → LangChain")
                tools = await load_mcp_tools(session)
                print(f"  转换了 {len(tools)} 个工具:")
                for t in tools:
                    print(f"    {t.name} → LangChain Tool (可用 .ainvoke() 调用)")
                # 预期输出 ↓
                # [Step 1] load_mcp_tools: MCP → LangChain
                #   转换了 4 个工具:
                #     add → LangChain Tool (可用 .ainvoke() 调用)
                #     multiply → LangChain Tool (可用 .ainvoke() 调用)
                #     ...

                # 直接调用
                print(f"\n[Step 2] 直接调用 LangChain 工具")
                r1 = await tools[0].ainvoke({"a": 10, "b": 20})
                print(f"  add(10, 20) → {r1}")
                # 预期输出 ↓
                #   add(10, 20) → 30.0

                # 配合 LLM 使用
                print(f"\n[Step 3] LLM + MCP 工具")
                tool_desc = "\n".join(f"- {t.name}: {t.description}" for t in tools)

                prompt = ChatPromptTemplate.from_messages([
                    ("system",
                     f"你是计算助手，有以下工具:\n{tool_desc}\n\n"
                     "用户给你数学题，返回需要调用的工具和参数。\n"
                     "格式: {{\"tool\": \"工具名\", \"args\": {{参数}}}}"),
                    ("human", "{question}"),
                ])
                chain = prompt | llm | StrOutputParser()

                questions = [
                    "计算 123 + 456",
                    "7 的 8 次方加上 99 等于多少？",
                ]

                tool_map = {t.name: t for t in tools}
                for q in questions:
                    print(f"\n  用户: {q}")
                    raw = chain.invoke({"question": q})
                    try:
                        clean = raw.strip()
                        if clean.startswith("```"):
                            clean = clean.split("\n", 1)[1].rsplit("```", 1)[0]
                        decision = json.loads(clean)
                        tool_name = decision["tool"]
                        args = decision["args"]
                        if tool_name in tool_map:
                            result = await tool_map[tool_name].ainvoke(args)
                            r_text = result[0]["text"] if isinstance(result, list) else str(result)
                            print(f"  → {tool_name}({args}) = {r_text}")
                        else:
                            print(f"  → LLM 选了未知工具: {tool_name}")
                    except Exception as e:
                        print(f"  → LLM 原始输出: {raw[:100]}")
                # 预期输出（大模型生成，每次不同）↓
                # 用户: 计算 123 + 456
                #   → add({'a': 123, 'b': 456}) = 579.0
                #
                # 用户: 7 的 8 次方加上 99 等于多少？
                #   → calculate({'expression': '7**8 + 99'}) = 7**8 + 99 = 5764900

    asyncio.run(run())

    print(f"\n{'='*60}")
    print("stdio 传输层总结：")
    print("  ① Server: FastMCP('name') + @mcp.tool() + mcp.run(transport='stdio')")
    print("  ② Client: StdioServerParameters → stdio_client → ClientSession")
    print("  ③ 通信: Client stdin → Server 处理 → Server stdout → Client")
    print("  ④ 集成: load_mcp_tools(session) → LangChain 工具 → Agent")
    print("  ⑤ 配置: 等同于 Cursor 的 {\"command\":\"python\", \"args\":[\"server.py\"]}")


if __name__ == "__main__":
    server_file = demo_create_mcp_server()
    demo_stdio_client(server_file)
    # demo_langchain_integration(server_file)
