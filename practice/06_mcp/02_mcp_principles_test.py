"""
6-2 彻底搞懂 MCP 的原理和发展现状
===================================

承接 01_mcp_overview：01 讲了 MCP 是什么、核心概念。
本文件深入协议原理、通信机制、生态现状。


一、MCP 协议架构
═══════════════════════════════════════════════════════════════════════
  ┌──────────┐   JSON-RPC 2.0    ┌──────────────┐
  │ MCP Host │ ←─────────────→   │  MCP Server  │
  │ (AI应用)  │   over stdio/SSE  │  (工具提供方)  │
  └──────────┘                   └──────────────┘
       │
       ├─ 初始化握手  → 交换能力信息
       ├─ 工具发现    → Server 告诉 Host 有哪些 Tool/Resource
       ├─ 工具调用    → Host 发 JSON-RPC 请求，Server 执行返回
       └─ 通知        → 双向异步消息

  三个角色：
    Host    = AI 应用（如 Cursor、Claude Desktop）
    Client  = Host 内部与 Server 通信的模块
    Server  = 提供工具和资源的进程
═══════════════════════════════════════════════════════════════════════


二、JSON-RPC 2.0 消息格式
═══════════════════════════════════════════════════════════════════════
  请求（Host → Server）:
  {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "tools/call",
    "params": {
      "name": "read_file",
      "arguments": {"path": "/config/app.yaml"}
    }
  }

  响应（Server → Host）:
  {
    "jsonrpc": "2.0",
    "id": 1,
    "result": {
      "content": [{"type": "text", "text": "app:\\n  name: my-app"}]
    }
  }
═══════════════════════════════════════════════════════════════════════


三、传输层（Transport）
═══════════════════════════════════════════════════════════════════════
  传输方式         说明                        适合场景
  ────────────────────────────────────────────────────────────────
  stdio           标准输入/输出管道            本地工具（IDE 集成）
  SSE             Server-Sent Events         远程 Server（网络）
  Streamable HTTP HTTP 流式响应               Web 场景（最新）
  ────────────────────────────────────────────────────────────────

  stdio 流程：
    Host 启动 Server 子进程 → 通过 stdin/stdout 通信
    类比：Java 的 ProcessBuilder 启动子进程

  SSE 流程：
    Server 运行在远程机器 → Host 通过 HTTP 连接
    类比：WebSocket 的单向版本
═══════════════════════════════════════════════════════════════════════


四、MCP 协议生命周期
═══════════════════════════════════════════════════════════════════════
  1. 初始化（initialize）
     Host → Server: 我支持 MCP v2024-11-05，能力如下
     Server → Host: 我也支持，我有这些 Tool 和 Resource

  2. 工具发现（tools/list）
     Host: 告诉我你有哪些工具
     Server: [{name: "read_file", schema: {...}}, ...]

  3. 工具调用（tools/call）
     Host: 请执行 read_file(path="/config/app.yaml")
     Server: 返回文件内容

  4. 资源读取（resources/read）
     Host: 请给我 resource://db/schema
     Server: 返回数据库表结构

  5. 关闭（shutdown）
     Host: 再见
     Server: 进程退出
═══════════════════════════════════════════════════════════════════════


五、MCP 发展历程
═══════════════════════════════════════════════════════════════════════
  时间            事件
  ────────────────────────────────────────────────────────────────
  2024-11       Anthropic 发布 MCP 协议 v1（开源）
  2024-12       Claude Desktop 率先支持 MCP
  2025-01       Cursor IDE 接入 MCP
  2025-02       社区 MCP Server 爆发（GitHub/Slack/Notion/数据库）
  2025-03       OpenAI 宣布支持 MCP（重大里程碑）
  2025-Q2       Google Gemini、微软 Copilot 跟进
  2025-H2       MCP 成为 AI 工具集成的事实标准
  2026-now      企业级 MCP 生态成熟，MCP Registry 上线
═══════════════════════════════════════════════════════════════════════


六、当前 MCP 生态现状（2026年）
═══════════════════════════════════════════════════════════════════════
  官方 SDK：
    - Python SDK：mcp（pip install mcp）
    - TypeScript SDK：@modelcontextprotocol/sdk

  主流 MCP Server：
    - 文件系统（filesystem）— 读写文件和目录
    - Git（git）— 仓库操作
    - 数据库（postgres/sqlite/mysql）— SQL 查询
    - 浏览器（puppeteer/playwright）— 网页操作
    - 搜索（brave-search/google）— 搜索引擎
    - 办公（slack/notion/github）— SaaS 工具集成

  主流 Host（支持 MCP 的 AI 应用）：
    - Claude Desktop / Claude.ai
    - Cursor IDE
    - Windsurf IDE
    - Continue (VS Code 插件)
    - OpenAI ChatGPT（2025年开始支持）
═══════════════════════════════════════════════════════════════════════


七、MCP vs 其他方案
═══════════════════════════════════════════════════════════════════════
  方案                  定位               开放程度
  ────────────────────────────────────────────────────────────────
  MCP                  通用协议            完全开源，跨厂商
  OpenAI Functions     OpenAI 专属         仅限 OpenAI 模型
  Google Tool Use      Google 专属         仅限 Gemini 模型
  LangChain @tool      Python 框架级       LangChain 生态内
  ────────────────────────────────────────────────────────────────
  趋势：各厂商都在向 MCP 靠拢，MCP 正在成为标准。
═══════════════════════════════════════════════════════════════════════


八、Q&A
═══════════════════════════════════════════════════════════════════════
  Q: MCP 协议复杂吗？学起来难不难？
  A: 协议本身不复杂（就是 JSON-RPC），难的是理解生态。
     用 Python SDK 写一个 MCP Server 只需要 30 行代码。

  Q: 现在企业用 MCP 多吗？
  A: 2026年开始有企业在用了。主要场景：
     - 内部工具集成（让 AI 调用 OA/CRM）
     - IDE 辅助开发（Cursor 的 MCP 就是典型）
     - 客服系统（AI 客服调用业务 API）

  Q: 学 MCP 需要先学什么？
  A: 你已经有了足够的基础：
     - LangChain Tool（07-08文件）→ 理解工具概念
     - Agent（09文件）→ 理解 AI 调用工具的流程
     - JSON Schema（08文件的 Pydantic）→ MCP 工具描述格式

  Q: MCP 和 API Gateway 有什么区别？
  A: API Gateway 是网络层面的流量入口（Nginx、Kong）。
     MCP 是应用层面的 AI-工具通信协议。
     两者不冲突，MCP Server 可以部署在 Gateway 后面。
═══════════════════════════════════════════════════════════════════════


运行：uv run python practice/06_mcp/02_mcp_principles_test.py
"""

import json
from config import get_gateway_llm
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

llm = get_gateway_llm()


# ============================================================
# 1. 模拟 MCP JSON-RPC 消息格式
#
#    展示 MCP 底层通信的数据结构
# ============================================================

def demo_jsonrpc_format():
    """
    模拟 MCP 的 JSON-RPC 消息格式。
    不调大模型，纯展示协议的请求/响应结构。
    """
    print("=== 1. MCP JSON-RPC 消息格式 ===\n")

    # --- 初始化请求 ---
    init_request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {
                "roots": {"listChanged": True},
                "sampling": {},
            },
            "clientInfo": {
                "name": "my-ai-app",
                "version": "1.0.0",
            },
        },
    }
    print("[初始化请求] Host → Server:")
    print(json.dumps(init_request, indent=2, ensure_ascii=False))
    # 预期输出 ↓
    # {
    #   "jsonrpc": "2.0",
    #   "id": 1,
    #   "method": "initialize",
    #   "params": {
    #     "protocolVersion": "2024-11-05",
    #     "capabilities": { "roots": {"listChanged": true}, "sampling": {} },
    #     "clientInfo": { "name": "my-ai-app", "version": "1.0.0" }
    #   }
    # }

    # --- 初始化响应 ---
    init_response = {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {
            "protocolVersion": "2024-11-05",
            "capabilities": {
                "tools": {"listChanged": True},
                "resources": {"subscribe": True},
            },
            "serverInfo": {
                "name": "filesystem-server",
                "version": "0.5.0",
            },
        },
    }
    print("\n[初始化响应] Server → Host:")
    print(json.dumps(init_response, indent=2, ensure_ascii=False))
    # 预期输出 ↓
    # { "jsonrpc": "2.0", "id": 1, "result": { "protocolVersion": "2024-11-05", ... } }

    # --- 工具发现 ---
    tools_list_response = {
        "jsonrpc": "2.0",
        "id": 2,
        "result": {
            "tools": [
                {
                    "name": "read_file",
                    "description": "读取指定路径的文件内容",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string", "description": "文件路径"},
                        },
                        "required": ["path"],
                    },
                },
                {
                    "name": "write_file",
                    "description": "写入内容到指定文件",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string", "description": "文件路径"},
                            "content": {"type": "string", "description": "文件内容"},
                        },
                        "required": ["path", "content"],
                    },
                },
            ]
        },
    }
    print("\n[工具发现] tools/list 响应:")
    print(json.dumps(tools_list_response, indent=2, ensure_ascii=False))
    # 预期输出 ↓
    # { "jsonrpc": "2.0", "id": 2, "result": { "tools": [...] } }

    # --- 工具调用 ---
    tool_call_request = {
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {
            "name": "read_file",
            "arguments": {"path": "/config/app.yaml"},
        },
    }
    tool_call_response = {
        "jsonrpc": "2.0",
        "id": 3,
        "result": {
            "content": [
                {"type": "text", "text": "app:\n  name: my-app\n  port: 8080"},
            ],
        },
    }
    print("\n[工具调用] 请求 + 响应:")
    print(f"  请求: tools/call read_file(path=/config/app.yaml)")
    print(f"  响应: {tool_call_response['result']['content'][0]['text']}")
    # 预期输出 ↓
    # 请求: tools/call read_file(path=/config/app.yaml)
    # 响应: app:
    #   name: my-app
    #   port: 8080


# ============================================================
# 2. 模拟 MCP 协议生命周期
#
#    完整模拟一个 MCP 会话：初始化 → 发现 → 调用 → 关闭
# ============================================================

def demo_lifecycle():
    """
    用 Python 类模拟一个 MCP Server 和 Client 的完整交互流程。
    不涉及网络，纯内存模拟，理解协议逻辑。
    """
    print("=== 2. MCP 协议生命周期模拟 ===\n")

    class MockMCPServer:
        """模拟 MCP Server"""

        def __init__(self, name: str):
            self.name = name
            self.version = "1.0.0"
            self.tools = {}
            self.resources = {}
            self.initialized = False

        def register_tool(self, name: str, description: str, schema: dict, handler):
            self.tools[name] = {
                "name": name,
                "description": description,
                "inputSchema": schema,
                "handler": handler,
            }

        def register_resource(self, uri: str, name: str, handler):
            self.resources[uri] = {"uri": uri, "name": name, "handler": handler}

        def handle_request(self, method: str, params: dict = None) -> dict:
            """处理 JSON-RPC 请求"""
            if method == "initialize":
                self.initialized = True
                return {
                    "protocolVersion": "2024-11-05",
                    "serverInfo": {"name": self.name, "version": self.version},
                    "capabilities": {"tools": {}, "resources": {}},
                }
            elif method == "tools/list":
                return {"tools": [
                    {"name": t["name"], "description": t["description"], "inputSchema": t["inputSchema"]}
                    for t in self.tools.values()
                ]}
            elif method == "tools/call":
                tool_name = params.get("name")
                args = params.get("arguments", {})
                if tool_name in self.tools:
                    result = self.tools[tool_name]["handler"](**args)
                    return {"content": [{"type": "text", "text": result}]}
                return {"error": f"Tool not found: {tool_name}"}
            elif method == "resources/read":
                uri = params.get("uri")
                if uri in self.resources:
                    result = self.resources[uri]["handler"]()
                    return {"contents": [{"uri": uri, "text": result}]}
                return {"error": f"Resource not found: {uri}"}

    class MockMCPClient:
        """模拟 MCP Client"""

        def __init__(self, server: MockMCPServer):
            self.server = server
            self.request_id = 0

        def send(self, method: str, params: dict = None) -> dict:
            self.request_id += 1
            request = {"jsonrpc": "2.0", "id": self.request_id, "method": method}
            if params:
                request["params"] = params
            print(f"  [{self.request_id}] Client → Server: {method}")
            result = self.server.handle_request(method, params or {})
            print(f"  [{self.request_id}] Server → Client: OK")
            return result

    # --- 创建 Server 并注册工具 ---
    server = MockMCPServer("demo-server")
    server.register_tool(
        name="get_weather",
        description="查询天气",
        schema={"type": "object", "properties": {"city": {"type": "string"}}},
        handler=lambda city: f"{city}: 晴天 28°C",
    )
    server.register_tool(
        name="calculate",
        description="数学计算",
        schema={"type": "object", "properties": {"expr": {"type": "string"}}},
        handler=lambda expr: f"{expr} = {eval(expr)}",
    )
    server.register_resource(
        uri="resource://system/info",
        name="系统信息",
        handler=lambda: "OS: Linux, Python: 3.12, Memory: 16GB",
    )

    # --- 完整生命周期 ---
    client = MockMCPClient(server)

    # Step 1: 初始化
    print("[Step 1] 初始化")
    init_result = client.send("initialize", {
        "protocolVersion": "2024-11-05",
        "clientInfo": {"name": "test-client", "version": "1.0"},
    })
    print(f"  Server: {init_result['serverInfo']['name']} v{init_result['serverInfo']['version']}")
    # 预期输出 ↓
    # [Step 1] 初始化
    #   [1] Client → Server: initialize
    #   [1] Server → Client: OK
    #   Server: demo-server v1.0.0

    # Step 2: 工具发现
    print("\n[Step 2] 工具发现")
    tools_result = client.send("tools/list")
    for t in tools_result["tools"]:
        print(f"  发现工具: {t['name']} - {t['description']}")
    # 预期输出 ↓
    # [Step 2] 工具发现
    #   [2] Client → Server: tools/list
    #   [2] Server → Client: OK
    #   发现工具: get_weather - 查询天气
    #   发现工具: calculate - 数学计算

    # Step 3: 调用工具
    print("\n[Step 3] 调用工具")
    weather = client.send("tools/call", {"name": "get_weather", "arguments": {"city": "北京"}})
    print(f"  天气: {weather['content'][0]['text']}")
    # 预期输出 ↓
    # [Step 3] 调用工具
    #   [3] Client → Server: tools/call
    #   [3] Server → Client: OK
    #   天气: 北京: 晴天 28°C

    calc = client.send("tools/call", {"name": "calculate", "arguments": {"expr": "2**10 + 3*7"}})
    print(f"  计算: {calc['content'][0]['text']}")
    # 预期输出 ↓
    #   [4] Client → Server: tools/call
    #   [4] Server → Client: OK
    #   计算: 2**10 + 3*7 = 1045

    # Step 4: 读取资源
    print("\n[Step 4] 读取资源")
    resource = client.send("resources/read", {"uri": "resource://system/info"})
    print(f"  系统信息: {resource['contents'][0]['text']}")
    # 预期输出 ↓
    # [Step 4] 读取资源
    #   [5] Client → Server: resources/read
    #   [5] Server → Client: OK
    #   系统信息: OS: Linux, Python: 3.12, Memory: 16GB

    print("\n[完成] MCP 会话结束")
    print("  生命周期：initialize → tools/list → tools/call × N → resources/read → shutdown")


# ============================================================
# 3. 传输层对比演示
# ============================================================

def demo_transport_comparison():
    """
    不调大模型，对比三种 MCP 传输方式。
    """
    print("=== 3. MCP 传输层对比 ===\n")

    transports = [
        {
            "name": "stdio",
            "how": "Host 启动 Server 子进程，通过 stdin/stdout 通信",
            "config_example": '{\n  "command": "python",\n  "args": ["my_server.py"]\n}',
            "pros": "简单、低延迟、无需网络",
            "cons": "只能本地、Server 随 Host 启停",
            "use_case": "IDE 集成（Cursor/VSCode）",
            "java_analogy": "ProcessBuilder + stdin/stdout",
        },
        {
            "name": "SSE (Server-Sent Events)",
            "how": "Server 运行为 HTTP 服务，Host 通过 HTTP 连接",
            "config_example": '{\n  "url": "http://mcp-server:8080/sse"\n}',
            "pros": "支持远程、Server 独立运行",
            "cons": "需要网络、稍高延迟",
            "use_case": "远程 Server、企业内部部署",
            "java_analogy": "WebSocket / Spring WebFlux",
        },
        {
            "name": "Streamable HTTP",
            "how": "基于 HTTP 的流式响应（最新）",
            "config_example": '{\n  "url": "http://mcp-server:8080/mcp"\n}',
            "pros": "兼容性好、支持流式、防火墙友好",
            "cons": "较新，生态还在完善",
            "use_case": "Web 场景、云端部署",
            "java_analogy": "Spring MVC + StreamingResponseBody",
        },
    ]

    for t in transports:
        print(f"[{t['name']}]")
        print(f"  原理: {t['how']}")
        print(f"  配置: {t['config_example']}")
        print(f"  优点: {t['pros']}")
        print(f"  缺点: {t['cons']}")
        print(f"  场景: {t['use_case']}")
        print(f"  Java类比: {t['java_analogy']}")
        print()
    # 预期输出 ↓
    # [stdio]
    #   原理: Host 启动 Server 子进程，通过 stdin/stdout 通信
    #   配置: { "command": "python", "args": ["my_server.py"] }
    #   ...
    # [SSE (Server-Sent Events)]
    #   ...
    # [Streamable HTTP]
    #   ...


# ============================================================
# 4. MCP 生态速览（主流 Server 和 Host）
# ============================================================

def demo_ecosystem():
    """
    展示当前 MCP 生态的主要玩家和 Server。
    """
    print("=== 4. MCP 生态速览 ===\n")

    hosts = [
        ("Claude Desktop", "Anthropic", "最早支持 MCP 的 AI 应用"),
        ("Cursor IDE", "Cursor", "开发者最常用的 MCP Host"),
        ("Windsurf IDE", "Codeium", "代码辅助IDE"),
        ("ChatGPT", "OpenAI", "2025年开始支持 MCP"),
        ("Continue", "Continue.dev", "VSCode AI 插件"),
    ]

    servers = [
        ("filesystem", "官方", "文件读写和目录操作"),
        ("git", "官方", "Git 仓库操作"),
        ("postgres", "官方", "PostgreSQL 查询"),
        ("sqlite", "官方", "SQLite 数据库"),
        ("puppeteer", "官方", "浏览器自动化"),
        ("brave-search", "社区", "Brave 搜索引擎"),
        ("slack", "社区", "Slack 消息和频道"),
        ("notion", "社区", "Notion 页面和数据库"),
        ("github", "社区", "GitHub 仓库/PR/Issue"),
        ("docker", "社区", "Docker 容器管理"),
    ]

    print("主流 MCP Host（AI 应用）:")
    print(f"  {'名称':<20} {'厂商':<15} {'说明'}")
    print("  " + "─" * 60)
    for name, vendor, desc in hosts:
        print(f"  {name:<20} {vendor:<15} {desc}")

    print(f"\n主流 MCP Server（工具）:")
    print(f"  {'名称':<20} {'来源':<8} {'功能'}")
    print("  " + "─" * 60)
    for name, source, desc in servers:
        print(f"  {name:<20} {source:<8} {desc}")
    # 预期输出 ↓
    # 主流 MCP Host（AI 应用）:
    #   名称                  厂商            说明
    #   ────────────────────────────────────────────────────────────
    #   Claude Desktop       Anthropic       最早支持 MCP 的 AI 应用
    #   Cursor IDE           Cursor          开发者最常用的 MCP Host
    #   ...
    #
    # 主流 MCP Server（工具）:
    #   名称                  来源     功能
    #   ────────────────────────────────────────────────────────────
    #   filesystem           官方     文件读写和目录操作
    #   ...

    print("\n在哪找 MCP Server？")
    print("  - https://github.com/modelcontextprotocol/servers （官方仓库）")
    print("  - https://mcp.so （社区索引，搜索可用的 MCP Server）")
    print("  - npm / PyPI 搜索 'mcp-server-' 前缀")


# ============================================================
# 5. 用 LLM 理解 MCP 协议（AI 辅助学习）
# ============================================================

def demo_llm_explain_mcp():
    """
    让大模型解释 MCP 概念，验证你对协议的理解。
    也展示了"用 AI 辅助学习 AI"的模式。
    """
    print("=== 5. LLM 解释 MCP ===\n")

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是 AI 协议专家，擅长用类比解释复杂概念。\n"
         "回答简洁，用列表格式，包含 Java/大数据的类比。"),
        ("human", "{question}"),
    ])

    chain = prompt | llm | StrOutputParser()

    questions = [
        "MCP 中的 Tool 和 Resource 有什么区别？用 Java Web 开发做类比",
        "为什么 MCP 选择 JSON-RPC 而不是 REST API？",
    ]

    for q in questions:
        print(f"Q: {q}")
        answer = chain.invoke({"question": q})
        print(f"A: {answer}\n")
    # 预期输出（大模型生成，每次不同）↓
    # Q: MCP 中的 Tool 和 Resource 有什么区别？用 Java Web 开发做类比
    # A: - Tool = Controller 的 POST 方法（有副作用，如写入数据）
    #    - Resource = Controller 的 GET 方法（只读，幂等）
    #    - 类比 Java：Tool ≈ @PostMapping，Resource ≈ @GetMapping
    #
    # Q: 为什么 MCP 选择 JSON-RPC 而不是 REST API？
    # A: - JSON-RPC 更轻量，只需 method + params
    #    - 支持双向通信（通知）
    #    - 类比：REST 像寄信（HTTP 方法+URL），RPC 像打电话（直接调方法）


if __name__ == "__main__":
    demo_jsonrpc_format()
    # demo_lifecycle()
    # demo_transport_comparison()
    # demo_ecosystem()
    # demo_llm_explain_mcp()
