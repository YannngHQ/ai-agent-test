"""
6-1 本章内容概览 —— 走近 MCP
==============================

MCP（Model Context Protocol）是 Anthropic 提出的开放协议，
标准化 AI 模型与外部工具/数据的交互方式。

教程参考：learn/phase3_advanced/10_mcp_concepts.py


一、MCP 是什么？
═══════════════════════════════════════════════════════════════════════
  MCP = AI 世界的 USB 接口

  之前：N 个 AI 应用 × M 个工具 = N×M 个对接实现
        （每个应用都要自己写适配代码）

  MCP后：N 个 AI 应用 + M 个工具 = N+M 个实现
        （统一协议，即插即用）

  类比 Java：
    MCP 协议  ≈  JDBC 规范
    MCP Server ≈  数据库驱动（MySQL Driver / PostgreSQL Driver）
    MCP Client ≈  你的应用代码（只写一套，切换驱动就能换数据库）
═══════════════════════════════════════════════════════════════════════


二、MCP 的三个核心概念
═══════════════════════════════════════════════════════════════════════
  概念        说明                          Java 类比
  ────────────────────────────────────────────────────────────────
  Server      提供 Tool 和 Resource 的进程   微服务/SpringBoot 应用
  Tool        可调用的操作（有副作用）        Controller 的 POST 接口
  Resource    只读的数据（无副作用）          Controller 的 GET 接口
═══════════════════════════════════════════════════════════════════════

  举例：
    文件系统 MCP Server:
      Tool:     write_file(path, content)   → 写文件（有副作用）
      Resource: read_file(path)             → 读文件（无副作用）

    数据库 MCP Server:
      Tool:     execute_sql(sql)            → 执行增删改（有副作用）
      Resource: get_schema(table)           → 获取表结构（无副作用）


三、MCP 与 LangChain Tool 的关系
═══════════════════════════════════════════════════════════════════════
  LangChain Tool       MCP Tool
  ────────────────────────────────────────────────────────────────
  代码级别定义          协议级别标准接口
  同进程调用            跨进程/跨网络调用
  @tool 装饰器          JSON Schema 描述
  只能 Python 用        任何语言都能实现/调用
  ────────────────────────────────────────────────────────────────
  关系：LangChain 可以把 MCP Tool 转换为 LangChain Tool 来使用
  即：MCP 是通信协议，LangChain 是上层框架，两者可以协作
═══════════════════════════════════════════════════════════════════════


四、实际应用场景
═══════════════════════════════════════════════════════════════════════
  场景 1 - IDE 集成（Cursor/VSCode）：
    AI 助手通过 MCP 读写文件、执行 Git、运行终端命令

  场景 2 - 企业内部系统：
    公司开发 MCP Server 连接 OA/CRM/ERP，AI 助手统一调用

  场景 3 - SaaS 平台：
    第三方提供 MCP Server（如 Notion、Slack、GitHub），
    任何 AI 应用都能即插即用

  场景 4 - 你的项目（本课程目标）：
    学会开发 MCP Server → 让 AI Agent 调用你的业务系统
═══════════════════════════════════════════════════════════════════════


五、本章学习路线
═══════════════════════════════════════════════════════════════════════
  01_mcp_overview（本文件）   MCP 是什么 + 核心概念 + 模拟 Server
  后续待添加：
    02_mcp_server_dev         开发一个真实的 MCP Server
    03_mcp_client             用 MCP Client 调用 Server
    04_mcp_with_langchain     MCP + LangChain Agent 集成
    05_mcp_production         生产环境 MCP 部署与调试
═══════════════════════════════════════════════════════════════════════


六、Q&A
═══════════════════════════════════════════════════════════════════════
  Q: MCP 和 REST API 有什么区别？
  A: REST API 是通用网络协议，MCP 是专为 AI 设计的协议。
     MCP 多了"工具描述"（JSON Schema），让 AI 能理解工具的用途和参数。

  Q: MCP Server 必须用 Python 写吗？
  A: 不是。MCP 是协议，任何语言都能实现（Python/TypeScript/Go/Java）。
     官方 SDK 有 Python 和 TypeScript 版本。

  Q: 现有的 LangChain @tool 要迁移到 MCP 吗？
  A: 不一定。如果只在一个项目里用，@tool 够了。
     如果要跨项目/跨语言复用，就值得包装成 MCP Server。
═══════════════════════════════════════════════════════════════════════


运行：uv run python practice/06_mcp/01_mcp_overview_test.py
"""

from langchain_core.tools import tool
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain.agents import AgentExecutor, create_tool_calling_agent
from config import get_gateway_llm

llm = get_gateway_llm()


# ============================================================
# 1. 模拟 MCP Server 的 Tool 和 Resource
#
#    真实的 MCP 是跨进程通信（JSON-RPC），
#    这里用 @tool 模拟 MCP 的概念，先理解流程。
# ============================================================

# --- MCP 风格的 Tool（有副作用）---

@tool
def file_write(path: str, content: str) -> str:
    """[MCP Tool] 写入文件内容（模拟 MCP FileSystem Server）"""
    print(f"  [MCP] 模拟写入文件: {path} ({len(content)} 字符)")
    return f"✅ 文件已写入: {path}"


@tool
def send_email(to: str, subject: str, body: str) -> str:
    """[MCP Tool] 发送邮件（模拟 MCP Email Server）"""
    print(f"  [MCP] 模拟发送邮件: → {to}, 主题: {subject}")
    return f"✅ 邮件已发送给 {to}"


@tool
def create_task(title: str, assignee: str, priority: str) -> str:
    """[MCP Tool] 创建任务（模拟 MCP ProjectManager Server）"""
    print(f"  [MCP] 模拟创建任务: {title} → {assignee} [{priority}]")
    return f"✅ 任务已创建: {title}，指派给 {assignee}"


# --- MCP 风格的 Resource（只读，无副作用）---

@tool
def file_read(path: str) -> str:
    """[MCP Resource] 读取文件内容（模拟 MCP FileSystem Server）"""
    fake_files = {
        "/config/app.yaml": "app:\n  name: my-app\n  port: 8080\n  debug: true",
        "/logs/error.log": (
            "[ERROR] 2024-01-01 10:30 DB connection timeout\n"
            "[ERROR] 2024-01-02 15:45 API rate limit exceeded\n"
            "[WARN]  2024-01-03 09:00 Memory usage at 85%"
        ),
        "/docs/api.md": "# API 文档\n\n## GET /users\n返回用户列表\n\n## POST /tasks\n创建任务",
    }
    return fake_files.get(path, f"文件不存在: {path}")


@tool
def db_query(sql: str) -> str:
    """[MCP Resource] 查询数据库（模拟 MCP Database Server）"""
    fake_results = {
        "users": "| id | name | role |\n| 1 | 张三 | 开发 |\n| 2 | 李四 | 测试 |\n| 3 | 王五 | 运维 |",
        "tasks": "| id | title | status |\n| 1 | 修Bug | 进行中 |\n| 2 | 写文档 | 待开始 |",
        "count": "共 1,234 条记录",
    }
    for key, value in fake_results.items():
        if key in sql.lower():
            return value
    return "查询完成，返回 0 条结果"


@tool
def get_server_status(server_name: str) -> str:
    """[MCP Resource] 获取服务器状态（模拟 MCP Monitor Server）"""
    statuses = {
        "web-01": "CPU: 45%, 内存: 62%, 磁盘: 78%, 状态: 正常",
        "db-master": "CPU: 82%, 内存: 91%, 磁盘: 55%, 状态: 高负载",
        "cache-01": "CPU: 12%, 内存: 35%, 磁盘: 20%, 状态: 正常",
    }
    return statuses.get(server_name, f"服务器 {server_name} 未找到")


# --- 工具分组 ---
mcp_tools = [file_write, send_email, create_task, file_read, db_query, get_server_status]
mcp_tool_names = [t.name for t in mcp_tools]
mcp_resource_names = ["file_read", "db_query", "get_server_status"]


# ============================================================
# 示例 1：MCP 概念演示 —— Tool vs Resource 的区别
# ============================================================

def demo_tool_vs_resource():
    """
    演示 MCP 中 Tool 和 Resource 的区别：
    Tool = 有副作用（写文件/发邮件/创建任务）
    Resource = 只读（读文件/查数据库/查状态）
    """
    print("=== 1. MCP 概念：Tool vs Resource ===\n")

    print("已注册的 MCP 工具:")
    for t in mcp_tools:
        is_resource = t.name in mcp_resource_names
        label = "Resource(只读)" if is_resource else "Tool(有副作用)"
        print(f"  [{label}] {t.name}: {t.description[:50]}")
    # 预期输出 ↓
    # 已注册的 MCP 工具:
    #   [Tool(有副作用)] file_write: [MCP Tool] 写入文件内容（模拟 MCP FileSys...
    #   [Tool(有副作用)] send_email: [MCP Tool] 发送邮件（模拟 MCP Email Serve...
    #   [Tool(有副作用)] create_task: [MCP Tool] 创建任务（模拟 MCP ProjectMana...
    #   [Resource(只读)] file_read: [MCP Resource] 读取文件内容（模拟 MCP File...
    #   [Resource(只读)] db_query: [MCP Resource] 查询数据库（模拟 MCP Databa...
    #   [Resource(只读)] get_server_status: [MCP Resource] 获取服务器状态（模...

    # --- 直接调用 Resource ---
    print("\n直接调用 Resource:")
    print(f"  读文件: {file_read.invoke({'path': '/config/app.yaml'})}")
    # 预期输出 ↓
    # 读文件: app:
    #   name: my-app
    #   port: 8080
    #   debug: true

    print(f"  查数据库: {db_query.invoke({'sql': 'SELECT * FROM users'})}")
    # 预期输出 ↓
    # 查数据库: | id | name | role |
    #           | 1 | 张三 | 开发 |...

    print(f"  查服务器: {get_server_status.invoke({'server_name': 'db-master'})}")
    # 预期输出 ↓
    # 查服务器: CPU: 82%, 内存: 91%, 磁盘: 55%, 状态: 高负载


# ============================================================
# 示例 2：Agent + MCP 工具 —— 模拟 AI 助手调用企业内部系统
# ============================================================

def demo_mcp_agent():
    """
    用 Agent + MCP 工具模拟一个企业 AI 助手。
    AI 助手可以：读文件、查数据库、查服务器、发邮件、创建任务。
    """
    print("=== 2. Agent + MCP 工具 ===\n")

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是企业 AI 助手，名叫小智。\n"
         "你可以通过 MCP 协议访问以下系统：\n"
         "- 文件系统：读写文件\n"
         "- 数据库：查询员工和任务数据\n"
         "- 监控系统：查看服务器状态\n"
         "- 邮件系统：发送邮件\n"
         "- 项目管理：创建和分配任务\n\n"
         "回答要简洁专业，调用工具时说明原因。"),
        ("human", "{input}"),
        MessagesPlaceholder("agent_scratchpad"),
    ])

    agent = create_tool_calling_agent(llm, mcp_tools, prompt)
    executor = AgentExecutor(agent=agent, tools=mcp_tools, verbose=True)

    # --- 场景 1：查看服务器状态 ---
    print("[场景1] 查看服务器状态")
    result = executor.invoke({"input": "帮我看看 db-master 服务器的状态"})
    print(f"回答: {result['output']}\n")
    # 预期输出（大模型生成，每次不同）↓
    #   Invoking: `get_server_status` with `{'server_name': 'db-master'}`
    #   CPU: 82%, 内存: 91%, 磁盘: 55%, 状态: 高负载
    #   回答: db-master 当前高负载，CPU 82%，内存 91%，建议关注内存使用情况。

    # --- 场景 2：查文件 + 分析 ---
    print("[场景2] 读取错误日志并分析")
    result = executor.invoke({"input": "读一下 /logs/error.log 的内容，帮我分析有什么问题"})
    print(f"回答: {result['output']}\n")
    # 预期输出（大模型生成，每次不同）↓
    #   Invoking: `file_read` with `{'path': '/logs/error.log'}`
    #   回答: 日志显示两个问题：1) 数据库连接超时 2) API 限流。建议检查...

    # --- 场景 3：组合操作（查状态 → 创建任务 → 发邮件）---
    print("[场景3] 发现问题 → 创建任务 → 通知负责人")
    result = executor.invoke({
        "input": "db-master 服务器负载很高，帮我创建一个紧急运维任务给王五，"
                 "然后发邮件通知他"
    })
    print(f"回答: {result['output']}")
    # 预期输出（大模型生成，每次不同）↓
    #   Invoking: `create_task` with `{'title': 'db-master紧急运维', 'assignee': '王五', 'priority': '紧急'}`
    #   Invoking: `send_email` with `{'to': '王五', 'subject': 'db-master紧急运维任务', 'body': '...'}`
    #   回答: 已完成：1) 创建紧急运维任务并指派给王五 2) 邮件通知已发送


# ============================================================
# 示例 3：MCP 工具描述的 JSON Schema（理解协议格式）
# ============================================================

def demo_mcp_schema():
    """
    展示 MCP 工具的 JSON Schema 描述。
    真实 MCP 协议用 JSON Schema 描述工具参数，
    这里展示 LangChain @tool 自动生成的 Schema（和 MCP 格式类似）。
    """
    print("=== 3. MCP 工具的 JSON Schema ===\n")

    import json

    for t in mcp_tools[:3]:
        schema = t.args_schema.model_json_schema() if t.args_schema else {}
        print(f"[{t.name}]")
        print(f"  描述: {t.description[:60]}")
        print(f"  参数 Schema:")
        print(f"  {json.dumps(schema, ensure_ascii=False, indent=4)}")
        print()
    # 预期输出 ↓
    # [file_write]
    #   描述: [MCP Tool] 写入文件内容（模拟 MCP FileSystem Server）
    #   参数 Schema:
    #   {
    #       "properties": {
    #           "path": {"title": "Path", "type": "string"},
    #           "content": {"title": "Content", "type": "string"}
    #       },
    #       "required": ["path", "content"],
    #       "title": "file_writeSchema",
    #       "type": "object"
    #   }
    #
    # [send_email]
    #   ...
    #
    # [create_task]
    #   ...

    print("说明：")
    print("  这就是 MCP 协议里工具描述的核心 —— JSON Schema。")
    print("  AI 模型通过读 Schema 来理解工具的用途和参数。")
    print("  LangChain 的 @tool 自动生成 Schema，和 MCP 的格式本质相同。")


# ============================================================
# 示例 4：对比 LangChain Tool vs MCP Tool
# ============================================================

def demo_langchain_vs_mcp():
    """
    不调大模型，纯对比两种工具定义方式。
    帮助理解 MCP 在工具生态中的定位。
    """
    print("=== 4. LangChain Tool vs MCP Tool 对比 ===\n")

    comparison = [
        ("定义方式", "Python @tool 装饰器", "JSON Schema + 协议"),
        ("调用方式", "同进程函数调用", "跨进程 JSON-RPC"),
        ("语言限制", "只能 Python", "任何语言（Python/TS/Go/Java）"),
        ("共享方式", "import 模块", "启动 Server，任何 Client 调用"),
        ("描述格式", "docstring + type hints", "标准 JSON Schema"),
        ("适合场景", "单项目内部工具", "跨项目/跨团队复用"),
        ("生态", "LangChain 生态", "开放协议，IDE/框架通用"),
    ]

    print(f"  {'维度':<12} {'LangChain @tool':<25} {'MCP Tool'}")
    print("  " + "─" * 70)
    for dim, lc, mcp in comparison:
        print(f"  {dim:<12} {lc:<25} {mcp}")
    # 预期输出 ↓
    #   维度           LangChain @tool            MCP Tool
    #   ──────────────────────────────────────────────────────────────────────
    #   定义方式       Python @tool 装饰器          JSON Schema + 协议
    #   调用方式       同进程函数调用               跨进程 JSON-RPC
    #   语言限制       只能 Python                  任何语言（Python/TS/Go/Java）
    #   共享方式       import 模块                  启动 Server，任何 Client 调用
    #   描述格式       docstring + type hints       标准 JSON Schema
    #   适合场景       单项目内部工具               跨项目/跨团队复用
    #   生态          LangChain 生态               开放协议，IDE/框架通用

    print("\n选型建议：")
    print("  只在一个 Python 项目用 → @tool 够了")
    print("  多项目/多语言/多团队复用 → 包装成 MCP Server")
    print("  在 Cursor/VSCode 中用 → MCP Server")


if __name__ == "__main__":
    demo_tool_vs_resource()
    # demo_mcp_agent()
    # demo_mcp_schema()
    # demo_langchain_vs_mcp()
