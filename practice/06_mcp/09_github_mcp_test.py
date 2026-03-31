"""
6-9 GitHub MCP 服务集成 + Cursor MCP 配置汇总
=============================================================

本文件演示 GitHub MCP Server 的接入方式，以及如何在 Cursor 中统一配置
多个 MCP 服务（高德、Playwright、GitHub）。

对应课程：第7章 7-6 ~ 7-10
  7-6 Cursor+高德MCP服务制定旅行计划
  7-7 Cursor+Github MCP服务集成
  7-8 小项目：Cursor+Github MCP 二次开发 vue-element-admin 项目
  7-9 LangGraph agent 接入 Github MCP 服务


一、GitHub MCP Server 是什么
═══════════════════════════════════════════════════════════════════════
  GitHub 官方提供的 MCP Server，让 AI 能操作 GitHub：
    - 搜索仓库（search_repositories）
    - 获取文件内容（get_file_contents）
    - 创建/更新文件（create_or_update_file）
    - 管理 Issue（create_issue / list_issues）
    - 管理 PR（create_pull_request）
    - 创建分支（create_branch）

  启动方式：
    npx -y @modelcontextprotocol/server-github

  需要设置环境变量：
    GITHUB_PERSONAL_ACCESS_TOKEN=ghp_xxxxxxxxxxxx
═══════════════════════════════════════════════════════════════════════


二、Cursor 多 MCP 服务统一配置
═══════════════════════════════════════════════════════════════════════
  项目级配置：.cursor/mcp.json

  {
    "mcpServers": {
      "amap": {
        "url": "https://mcp.amap.com/sse?key=YOUR_KEY",
        "transport": "sse"
      },
      "playwright": {
        "command": "npx",
        "args": ["@playwright/mcp@latest"],
        "transport": "stdio"
      },
      "github": {
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-github"],
        "transport": "stdio",
        "env": {
          "GITHUB_PERSONAL_ACCESS_TOKEN": "ghp_xxxxxxxxxxxx"
        }
      }
    }
  }
═══════════════════════════════════════════════════════════════════════


三、Python 代码中接入 GitHub MCP
═══════════════════════════════════════════════════════════════════════
  from langchain_mcp_adapters.client import MultiServerMCPClient
  from langgraph.prebuilt import create_react_agent

  client = MultiServerMCPClient({
      "github": {
          "command": "npx",
          "args": ["-y", "@modelcontextprotocol/server-github"],
          "transport": "stdio",
          "env": {"GITHUB_PERSONAL_ACCESS_TOKEN": os.getenv("GITHUB_TOKEN")},
      }
  })
  tools = await client.get_tools()
  agent = create_react_agent(llm, tools)
═══════════════════════════════════════════════════════════════════════


运行：uv run python practice/06_mcp/09_github_mcp_test.py
"""

import asyncio
import json
import os
import shutil
import sys

from config import get_bailian_llm

llm = get_bailian_llm()


# ============================================================
# 1. GitHub MCP 工具 Schema
# ============================================================

def demo_github_tool_schema():
    """
    展示 GitHub MCP Server 提供的核心工具 Schema。
    """
    print("=== 1. GitHub MCP 工具 Schema ===\n")

    github_tools = [
        {"name": "search_repositories", "description": "Search for GitHub repositories",
         "params": "query(str), page(int), perPage(int)"},
        {"name": "get_file_contents", "description": "Get contents of a file or directory",
         "params": "owner(str), repo(str), path(str), branch(str)"},
        {"name": "create_or_update_file", "description": "Create or update a single file",
         "params": "owner(str), repo(str), path(str), content(str), message(str), branch(str)"},
        {"name": "create_issue", "description": "Create a new issue in a repository",
         "params": "owner(str), repo(str), title(str), body(str), labels(list)"},
        {"name": "list_issues", "description": "List issues in a repository",
         "params": "owner(str), repo(str), state(str), labels(list)"},
        {"name": "create_pull_request", "description": "Create a new pull request",
         "params": "owner(str), repo(str), title(str), body(str), head(str), base(str)"},
        {"name": "create_branch", "description": "Create a new branch",
         "params": "owner(str), repo(str), branch(str), from_branch(str)"},
        {"name": "search_code", "description": "Search for code across repositories",
         "params": "q(str), page(int), perPage(int)"},
        {"name": "push_files", "description": "Push multiple files in a single commit",
         "params": "owner(str), repo(str), branch(str), files(list), message(str)"},
        {"name": "fork_repository", "description": "Fork a repository",
         "params": "owner(str), repo(str), organization(str)"},
    ]

    print("GitHub MCP Server 核心工具（共 ~30 个，以下为常用）：\n")
    for tool in github_tools:
        print(f"  🔧 {tool['name']}")
        print(f"     {tool['description']}")
        print(f"     参数: {tool['params']}")
    # 预期输出 ↓
    # 🔧 search_repositories
    #    Search for GitHub repositories
    #    参数: query(str), page(int), perPage(int)
    # ...


# ============================================================
# 2. 模拟 GitHub MCP Agent 执行流程
# ============================================================

def demo_github_agent_flow():
    """
    用模拟工具演示 LangGraph Agent 使用 GitHub MCP 的完整流程。
    场景：让 Agent 搜索仓库 → 查看文件 → 创建 Issue。
    """
    print("\n=== 2. LangGraph Agent + GitHub MCP 执行流程 ===\n")

    from langchain_core.tools import tool

    @tool
    def search_repositories(query: str) -> str:
        """Search for GitHub repositories"""
        mock_results = {
            "langchain": [
                {"full_name": "langchain-ai/langchain", "stars": 95000, "description": "Building applications with LLMs"},
                {"full_name": "langchain-ai/langgraph", "stars": 8500, "description": "Build stateful agents"},
            ],
            "mcp": [
                {"full_name": "modelcontextprotocol/servers", "stars": 5000, "description": "MCP Servers"},
                {"full_name": "anthropics/mcp-python-sdk", "stars": 3000, "description": "Python SDK for MCP"},
            ]
        }
        key = next((k for k in mock_results if k in query.lower()), None)
        repos = mock_results.get(key, [{"full_name": "example/repo", "stars": 100, "description": "Example"}])
        return json.dumps(repos, ensure_ascii=False, indent=2)

    @tool
    def get_file_contents(owner: str, repo: str, path: str) -> str:
        """Get contents of a file from a GitHub repository"""
        return f"# {repo}\n\nThis is the content of {path} from {owner}/{repo}"

    @tool
    def create_issue(owner: str, repo: str, title: str, body: str) -> str:
        """Create a new issue in a GitHub repository"""
        return json.dumps({
            "number": 42,
            "title": title,
            "html_url": f"https://github.com/{owner}/{repo}/issues/42",
            "state": "open"
        }, ensure_ascii=False)

    tools = [search_repositories, get_file_contents, create_issue]

    print("任务: '搜索 LangChain 相关仓库，查看 README，然后创建一个 Issue'\n")

    print("[Step 1] Agent 搜索仓库")
    result = search_repositories.invoke({"query": "langchain"})
    print(f"  搜索结果: {result[:100]}...")

    print("\n[Step 2] Agent 查看文件")
    content = get_file_contents.invoke({"owner": "langchain-ai", "repo": "langchain", "path": "README.md"})
    print(f"  文件内容: {content[:80]}...")

    print("\n[Step 3] Agent 创建 Issue")
    issue = create_issue.invoke({
        "owner": "langchain-ai", "repo": "langchain",
        "title": "Feature: Add MCP transport auto-detection",
        "body": "It would be great if langchain-mcp-adapters could auto-detect the transport type."
    })
    print(f"  Issue 创建结果: {issue}")
    # 预期输出 ↓
    # {"number": 42, "title": "Feature: ...", "html_url": "https://github.com/...", "state": "open"}

    print("\n完整 create_react_agent 代码：")
    print("""
    from langgraph.prebuilt import create_react_agent

    agent = create_react_agent(llm, tools)
    result = await agent.ainvoke({
        "messages": [{
            "role": "user",
            "content": "搜索 LangChain 相关仓库，看看 README，然后提一个 feature request Issue"
        }]
    })
    """)


# ============================================================
# 3. 真实连接 GitHub MCP Server
# ============================================================

def demo_real_github_mcp():
    """
    真实连接 GitHub MCP Server。
    需要：Node.js + GITHUB_PERSONAL_ACCESS_TOKEN 环境变量。
    """
    print("\n=== 3. 真实 GitHub MCP 连接 ===\n")

    npx_path = shutil.which("npx")
    github_token = os.getenv("GITHUB_PERSONAL_ACCESS_TOKEN") or os.getenv("GITHUB_TOKEN")

    if not npx_path:
        print("  ⚠️  未检测到 npx（需要 Node.js）")
        print("  安装方法: brew install node")
        _print_connection_code()
        return

    if not github_token:
        print("  ⚠️  未设置 GITHUB_PERSONAL_ACCESS_TOKEN 或 GITHUB_TOKEN")
        print("  获取方式: GitHub → Settings → Developer settings → Personal access tokens")
        print("  设置到 .env: GITHUB_TOKEN=ghp_xxxxxxxxxxxx")
        _print_connection_code()
        return

    print(f"  ✅ npx 路径: {npx_path}")
    print(f"  ✅ GitHub Token: {github_token[:10]}...")

    async def run():
        from langchain_mcp_adapters.client import MultiServerMCPClient

        client = MultiServerMCPClient({
            "github": {
                "command": "npx",
                "args": ["-y", "@modelcontextprotocol/server-github"],
                "transport": "stdio",
                "env": {"GITHUB_PERSONAL_ACCESS_TOKEN": github_token},
            }
        })

        tools = await client.get_tools()
        print(f"\n  获取到 {len(tools)} 个 GitHub 工具：")
        for t in tools[:10]:
            print(f"    🔧 {t.name}: {t.description[:50]}...")

        from langgraph.prebuilt import create_react_agent
        agent = create_react_agent(llm, tools)

        result = await agent.ainvoke({
            "messages": [{"role": "user", "content": "搜索 langchain-mcp-adapters 仓库的基本信息"}]
        })
        last_msg = result["messages"][-1]
        print(f"\n  Agent 回复: {last_msg.content[:300]}")

    asyncio.run(run())


def _print_connection_code():
    print("\n  连接代码（环境就绪后可运行）：")
    print("""
    from langchain_mcp_adapters.client import MultiServerMCPClient
    from langgraph.prebuilt import create_react_agent

    client = MultiServerMCPClient({
        "github": {
            "command": "npx",
            "args": ["-y", "@modelcontextprotocol/server-github"],
            "transport": "stdio",
            "env": {"GITHUB_PERSONAL_ACCESS_TOKEN": os.getenv("GITHUB_TOKEN")},
        }
    })
    tools = await client.get_tools()
    agent = create_react_agent(llm, tools)
    result = await agent.ainvoke({
        "messages": [{"role": "user", "content": "搜索 Python MCP 仓库"}]
    })
    """)


# ============================================================
# 4. Cursor MCP 配置方法汇总
# ============================================================

def demo_cursor_mcp_config():
    """
    汇总课程中涉及的所有 MCP 服务在 Cursor 中的配置方式。
    """
    print("\n=== 4. Cursor MCP 配置汇总 ===\n")

    config = {
        "mcpServers": {
            "amap-sse": {
                "_comment": "高德地图（SSE 远程连接）",
                "url": "https://mcp.amap.com/sse?key=YOUR_AMAP_KEY",
                "transport": "sse"
            },
            "amap-http": {
                "_comment": "高德地图（Streamable HTTP 远程连接，推荐）",
                "url": "https://mcp.amap.com/mcp?key=YOUR_AMAP_KEY",
                "transport": "streamable-http"
            },
            "playwright": {
                "_comment": "Playwright 浏览器自动化（本地 stdio）",
                "command": "npx",
                "args": ["@playwright/mcp@latest"],
                "transport": "stdio"
            },
            "github": {
                "_comment": "GitHub 代码管理（本地 stdio）",
                "command": "npx",
                "args": ["-y", "@modelcontextprotocol/server-github"],
                "transport": "stdio",
                "env": {
                    "GITHUB_PERSONAL_ACCESS_TOKEN": "ghp_xxxxxxxxxxxx"
                }
            },
            "filesystem": {
                "_comment": "文件系统操作（本地 stdio）",
                "command": "npx",
                "args": ["-y", "@modelcontextprotocol/server-filesystem", "/path/to/allowed/dir"],
                "transport": "stdio"
            }
        }
    }

    print("配置文件位置: .cursor/mcp.json（项目级）\n")
    print(json.dumps(config, indent=2, ensure_ascii=False))

    print("\n\n各 MCP 服务对比：")
    print("=" * 75)
    print(f"{'服务':<15} {'传输方式':<18} {'是否需要 Key':<12} {'说明'}")
    print("-" * 75)
    services = [
        ("高德地图", "SSE / HTTP", "是 (AMAP_KEY)", "地理位置、路线、天气"),
        ("Playwright", "stdio (本地)", "否", "浏览器自动化"),
        ("GitHub", "stdio (本地)", "是 (GitHub Token)", "代码仓库管理"),
        ("Filesystem", "stdio (本地)", "否", "本地文件读写"),
    ]
    for name, transport, key, desc in services:
        print(f"{name:<15} {transport:<18} {key:<12} {desc}")
    # 预期输出 ↓
    # 高德地图         SSE / HTTP         是 (AMAP_KEY) 地理位置、路线、天气
    # Playwright      stdio (本地)        否            浏览器自动化
    # ...

    print(f"\n\n在 Python 代码中统一接入（MultiServerMCPClient）：")
    print("-" * 75)
    print("""
  from langchain_mcp_adapters.client import MultiServerMCPClient
  from langgraph.prebuilt import create_react_agent

  client = MultiServerMCPClient({
      "amap": {
          "url": "https://mcp.amap.com/sse?key=YOUR_KEY",
          "transport": "sse",
      },
      "github": {
          "command": "npx",
          "args": ["-y", "@modelcontextprotocol/server-github"],
          "transport": "stdio",
          "env": {"GITHUB_PERSONAL_ACCESS_TOKEN": "ghp_xxx"},
      },
  })

  tools = await client.get_tools()   # 所有 MCP 服务的工具合并
  agent = create_react_agent(llm, tools)
  """)


if __name__ == "__main__":
    demo_github_tool_schema()
    demo_github_agent_flow()
    demo_real_github_mcp()
    demo_cursor_mcp_config()
