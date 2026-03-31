"""
6-8 LangChain + Playwright MCP 工具集成
=============================================================

承接 06-07（MCP 传输协议），本文件演示如何用 LangChain + MCP 适配器
读取 Playwright MCP 工具，再用 LangGraph create_react_agent 运行。

对应课程：第7章 7-2 ~ 7-5
  7-2 LangChain+MCP 读取 Playwright 工具
  7-3 LangGraph+create_react_agent 创建智能体运行 Playwright 工具
  7-4 Playwright 工具执行流程分析+日志结构化输出
  7-5 Cursor 下载、安装并接入 Playwright MCP 服务


一、Playwright MCP Server 是什么
═══════════════════════════════════════════════════════════════════════
  Playwright MCP Server 提供浏览器自动化工具，让 AI 能操控浏览器：
    - 导航到 URL（browser_navigate）
    - 截图（browser_screenshot）
    - 点击元素（browser_click）
    - 填写表单（browser_type）
    - 获取页面文本（browser_get_text）
    - 管理标签页（browser_tab_*）

  启动方式（需要 Node.js）：
    npx @playwright/mcp@latest
═══════════════════════════════════════════════════════════════════════


二、Cursor 中配置 Playwright MCP
═══════════════════════════════════════════════════════════════════════
  在 .cursor/mcp.json（项目级）或全局配置中添加：

  {
    "mcpServers": {
      "playwright": {
        "command": "npx",
        "args": ["@playwright/mcp@latest"],
        "transport": "stdio"
      }
    }
  }

  配置后 Cursor Agent 就能直接使用浏览器操作工具。
═══════════════════════════════════════════════════════════════════════


三、Python 代码中接入 Playwright MCP
═══════════════════════════════════════════════════════════════════════
  方式 1：MultiServerMCPClient（推荐）
    client = MultiServerMCPClient({
        "playwright": {
            "command": "npx",
            "args": ["@playwright/mcp@latest"],
            "transport": "stdio",
        }
    })
    tools = await client.get_tools()

  方式 2：底层 stdio_client
    params = StdioServerParameters(command="npx", args=["@playwright/mcp@latest"])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools_result = await session.list_tools()
═══════════════════════════════════════════════════════════════════════


运行：uv run python practice/06_mcp/08_playwright_mcp_test.py
"""

import asyncio
import json
import os
import shutil
import sys

from config import get_bailian_llm

llm = get_bailian_llm()


# ============================================================
# 1. 模拟 Playwright MCP 工具（不需要 Node.js 也能演示原理）
# ============================================================

def demo_playwright_tool_schema():
    """
    展示 Playwright MCP Server 提供的工具 Schema。
    即使没安装 Node.js，也能理解 Playwright MCP 的工具结构。
    """
    print("=== 1. Playwright MCP 工具 Schema ===\n")

    playwright_tools = [
        {
            "name": "browser_navigate",
            "description": "Navigate to a URL in the browser",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "The URL to navigate to"}
                },
                "required": ["url"]
            }
        },
        {
            "name": "browser_screenshot",
            "description": "Take a screenshot of the current page or a specific element",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Name for the screenshot"},
                    "selector": {"type": "string", "description": "CSS selector for element screenshot"},
                    "fullPage": {"type": "boolean", "description": "Take full page screenshot"}
                },
                "required": ["name"]
            }
        },
        {
            "name": "browser_click",
            "description": "Click on an element in the page",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "element": {"type": "string", "description": "Human-readable element description"},
                    "ref": {"type": "string", "description": "Exact target element ref from page snapshot"}
                },
                "required": ["element", "ref"]
            }
        },
        {
            "name": "browser_type",
            "description": "Type text into an editable element",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "element": {"type": "string", "description": "Human-readable element description"},
                    "ref": {"type": "string", "description": "Exact target element ref"},
                    "text": {"type": "string", "description": "Text to type"},
                    "submit": {"type": "boolean", "description": "Whether to press Enter after typing"}
                },
                "required": ["element", "ref", "text"]
            }
        },
        {
            "name": "browser_tab_list",
            "description": "List all open browser tabs",
            "inputSchema": {"type": "object", "properties": {}}
        },
    ]

    print("Playwright MCP Server 提供的核心工具：\n")
    for tool in playwright_tools:
        params = tool["inputSchema"].get("properties", {})
        required = tool["inputSchema"].get("required", [])
        param_str = ", ".join(
            f"{'*' if p in required else ''}{p}: {info.get('type', '?')}"
            for p, info in params.items()
        )
        print(f"  🔧 {tool['name']}({param_str})")
        print(f"     {tool['description']}")
    # 预期输出 ↓
    # 🔧 browser_navigate(*url: string)
    #    Navigate to a URL in the browser
    # 🔧 browser_screenshot(*name: string, selector: string, fullPage: boolean)
    #    Take a screenshot of the current page or a specific element
    # ...

    print(f"\n工具 Schema（JSON-RPC tools/list 响应格式）：")
    print(json.dumps(playwright_tools[0], indent=2, ensure_ascii=False))
    # 预期输出 ↓
    # {
    #   "name": "browser_navigate",
    #   "description": "Navigate to a URL in the browser",
    #   "inputSchema": { ... }
    # }


# ============================================================
# 2. 模拟 Playwright MCP 工具 + Agent 执行流程
# ============================================================

def demo_playwright_agent_flow():
    """
    用模拟工具演示 Agent 使用 Playwright MCP 的完整执行流程。
    展示 LangGraph create_react_agent 如何驱动浏览器操作。
    """
    print("\n=== 2. Agent + Playwright MCP 执行流程 ===\n")

    from langchain_core.tools import tool

    browser_state = {"url": None, "title": None, "content": None}

    @tool
    def browser_navigate(url: str) -> str:
        """Navigate to a URL in the browser"""
        browser_state["url"] = url
        if "baidu" in url:
            browser_state["title"] = "百度一下，你就知道"
            browser_state["content"] = "搜索框、新闻热点、百度产品链接..."
        elif "github" in url:
            browser_state["title"] = "GitHub"
            browser_state["content"] = "代码仓库列表、搜索框、trending..."
        else:
            browser_state["title"] = f"Page: {url}"
            browser_state["content"] = "页面内容..."
        return f"已导航到 {url}\n标题: {browser_state['title']}\n内容概要: {browser_state['content']}"

    @tool
    def browser_screenshot(name: str) -> str:
        """Take a screenshot of the current page"""
        if not browser_state["url"]:
            return "错误: 尚未打开任何页面"
        return f"截图已保存: {name}.png (页面: {browser_state['url']})"

    @tool
    def browser_click(element: str, ref: str) -> str:
        """Click on an element in the page"""
        return f"已点击元素: {element} (ref={ref})"

    @tool
    def browser_type(element: str, ref: str, text: str, submit: bool = False) -> str:
        """Type text into an editable element"""
        action = f"已在 {element} 中输入: {text}"
        if submit:
            action += " → 按下 Enter"
            if "baidu" in (browser_state.get("url") or ""):
                return action + f"\n搜索结果: 找到约 1,234,567 条关于 '{text}' 的结果"
        return action

    tools = [browser_navigate, browser_screenshot, browser_click, browser_type]

    print("Agent 任务: '打开百度，搜索 LangChain MCP，截图保存'\n")
    print("Agent 执行流程（模拟 create_react_agent 的 ReAct 循环）：")
    print("=" * 60)

    steps = [
        ("思考", "用户要在百度搜索，我需要先打开百度"),
        ("行动", "browser_navigate", {"url": "https://www.baidu.com"}),
        ("思考", "页面已打开，现在需要在搜索框输入关键词"),
        ("行动", "browser_type", {"element": "搜索框", "ref": "input#kw", "text": "LangChain MCP", "submit": True}),
        ("思考", "搜索完成，现在截图保存结果"),
        ("行动", "browser_screenshot", {"name": "baidu_search_result"}),
        ("完成", "已完成：打开百度 → 搜索 'LangChain MCP' → 截图保存"),
    ]

    tool_map = {t.name: t for t in tools}
    for step in steps:
        if step[0] == "思考":
            print(f"\n  💭 思考: {step[1]}")
        elif step[0] == "行动":
            tool_name, args = step[1], step[2]
            print(f"  🔧 调用: {tool_name}({args})")
            result = tool_map[tool_name].invoke(args)
            print(f"  📋 结果: {result}")
        elif step[0] == "完成":
            print(f"\n  ✅ {step[1]}")
    # 预期输出 ↓
    # 💭 思考: 用户要在百度搜索，我需要先打开百度
    # 🔧 调用: browser_navigate(...)
    # 📋 结果: 已导航到 https://www.baidu.com ...
    # ...
    # ✅ 已完成：打开百度 → 搜索 → 截图保存


# ============================================================
# 3. 真实连接 Playwright MCP Server（需要 Node.js）
# ============================================================

def demo_real_playwright_mcp():
    """
    真实连接 Playwright MCP Server。
    需要 Node.js 环境：npm install -g @playwright/mcp 或直接 npx。

    流程：
      ① MultiServerMCPClient 连接 Playwright MCP (stdio)
      ② 获取所有浏览器工具
      ③ create_react_agent 创建 Agent
      ④ Agent 执行浏览器任务
    """
    print("\n=== 3. 真实 Playwright MCP 连接 ===\n")

    npx_path = shutil.which("npx")
    if not npx_path:
        print("  ⚠️  未检测到 npx（需要 Node.js）")
        print("  安装方法: brew install node")
        print("  安装后运行: npx @playwright/mcp@latest")
        print("\n  以下为连接代码（安装 Node.js 后可运行）：")
        print("""
    from langchain_mcp_adapters.client import MultiServerMCPClient
    from langgraph.prebuilt import create_react_agent

    # 连接 Playwright MCP Server
    client = MultiServerMCPClient({
        "playwright": {
            "command": "npx",
            "args": ["@playwright/mcp@latest"],
            "transport": "stdio",
        }
    })
    tools = await client.get_tools()
    print(f"获取到 {len(tools)} 个 Playwright 工具")

    # 创建 Agent
    agent = create_react_agent(llm, tools)

    # 执行任务
    result = await agent.ainvoke({
        "messages": [{"role": "user", "content": "打开百度首页并截图"}]
    })
    """)
        return

    print(f"  ✅ npx 路径: {npx_path}")
    print("  正在连接 Playwright MCP Server...\n")

    async def run():
        from langchain_mcp_adapters.client import MultiServerMCPClient

        client = MultiServerMCPClient({
            "playwright": {
                "command": "npx",
                "args": ["@playwright/mcp@latest"],
                "transport": "stdio",
            }
        })

        tools = await client.get_tools()
        print(f"  获取到 {len(tools)} 个 Playwright 工具：")
        for t in tools:
            print(f"    🔧 {t.name}: {t.description[:50]}...")
        # 预期输出（大模型生成，每次不同）↓
        # 获取到 ~20 个 Playwright 工具：
        #   🔧 browser_navigate: Navigate to a URL...
        #   🔧 browser_screenshot: Take a screenshot...
        #   ...

        from langgraph.prebuilt import create_react_agent

        agent = create_react_agent(llm, tools)
        print("\n  Agent 已创建，执行浏览器任务...")

        result = await agent.ainvoke({
            "messages": [{"role": "user", "content": "打开 https://example.com 并告诉我页面标题"}]
        })
        last_msg = result["messages"][-1]
        print(f"\n  Agent 回复: {last_msg.content[:200]}")

    asyncio.run(run())


# ============================================================
# 4. Playwright MCP 日志结构化输出
# ============================================================

def demo_structured_logging():
    """
    展示如何结构化输出 Agent + Playwright 的执行日志。
    对应课程 7-4: 执行流程分析+日志结构化输出。
    """
    print("\n=== 4. Agent 执行日志结构化 ===\n")

    log_entries = [
        {"step": 1, "type": "thought", "content": "需要打开目标网页"},
        {"step": 2, "type": "tool_call", "tool": "browser_navigate", "args": {"url": "https://example.com"}, "duration_ms": 1200},
        {"step": 2, "type": "tool_result", "tool": "browser_navigate", "result": "导航成功，标题: Example Domain"},
        {"step": 3, "type": "thought", "content": "页面已加载，需要截图"},
        {"step": 4, "type": "tool_call", "tool": "browser_screenshot", "args": {"name": "page"}, "duration_ms": 500},
        {"step": 4, "type": "tool_result", "tool": "browser_screenshot", "result": "截图已保存: page.png"},
        {"step": 5, "type": "final_answer", "content": "已打开页面并截图保存"},
    ]

    print("方式 1：表格格式")
    print("-" * 70)
    print(f"{'Step':>4} | {'Type':<12} | {'Detail'}")
    print("-" * 70)
    for entry in log_entries:
        if entry["type"] == "thought":
            print(f"{entry['step']:>4} | {'💭 思考':<12} | {entry['content']}")
        elif entry["type"] == "tool_call":
            print(f"{entry['step']:>4} | {'🔧 调用':<12} | {entry['tool']}({json.dumps(entry['args'], ensure_ascii=False)}) [{entry['duration_ms']}ms]")
        elif entry["type"] == "tool_result":
            print(f"{'':>4} | {'📋 结果':<12} | {entry['result']}")
        elif entry["type"] == "final_answer":
            print(f"{entry['step']:>4} | {'✅ 完成':<12} | {entry['content']}")
    # 预期输出 ↓
    #    1 | 💭 思考       | 需要打开目标网页
    #    2 | 🔧 调用       | browser_navigate(...) [1200ms]
    #      | 📋 结果       | 导航成功，标题: Example Domain
    #    ...

    print(f"\n\n方式 2：JSON 日志（便于程序解析）")
    print("-" * 70)
    for entry in log_entries:
        print(json.dumps(entry, ensure_ascii=False))

    print(f"\n\n方式 3：Markdown 时间线")
    print("-" * 70)
    for entry in log_entries:
        if entry["type"] == "thought":
            print(f"### Step {entry['step']}: 思考")
            print(f"> {entry['content']}\n")
        elif entry["type"] == "tool_call":
            print(f"### Step {entry['step']}: 调用 `{entry['tool']}`")
            print(f"```json\n{json.dumps(entry['args'], indent=2, ensure_ascii=False)}\n```")
        elif entry["type"] == "tool_result":
            print(f"**结果:** {entry['result']}\n")
        elif entry["type"] == "final_answer":
            print(f"### Step {entry['step']}: 完成")
            print(f"**{entry['content']}**")


if __name__ == "__main__":
    demo_playwright_tool_schema()
    demo_playwright_agent_flow()
    demo_real_playwright_mcp()
    demo_structured_logging()
