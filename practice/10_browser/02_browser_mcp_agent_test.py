"""
第 13 章（13-7～13-10）：浏览器 MCP、HTML 瘦身与 Agent

演示 HTML 清洗（减小送入 LLM 的上下文）、用 FastMCP 模拟「浏览器搜索」工具，以及
create_react_agent + MCP 工具完成「搜索并回答」。核心：原始 HTML 体积过大，必须先瘦身再喂模型。

═══════════════════════════════════════════════════════════════════════
知识点速览
═══════════════════════════════════════════════════════════════════════
  主题              要点
  ───────────────────────────────────────────────────────────────────
  HTML 清洗         去掉 script/style/noscript、注释、隐藏节点、冗余属性
  BeautifulSoup     结构解析优先；不可用时可退化为正则
  浏览器 MCP        将「打开页/提取文本」暴露为工具，由 Agent 编排
  FastMCP           @mcp.tool + mcp.run(transport="stdio") 快速暴露工具
═══════════════════════════════════════════════════════════════════════

运行：uv run python practice/10_browser/02_browser_mcp_agent_test.py
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import tempfile
import textwrap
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

# --- 模拟「网页」原始 HTML（含噪音）---
_SAMPLE_RAW_HTML = """
<!DOCTYPE html>
<html>
<head><style>body{{display:none}}</style><script>alert(1)</script></head>
<body>
<!-- useless comment -->
<div id="main" class="content" data-track="x" onclick="void(0)">
  <h1 class="title">Playwright 简介</h1>
  <p>用于端到端测试与自动化。</p>
  <a href="https://playwright.dev" src="">文档</a>
</div>
<div style="display:none">hidden</div>
<noscript>no js</noscript>
</body></html>
"""


def _clean_html_regex(html: str) -> str:
    """无 BeautifulSoup 时的轻量清洗：删 script/style/noscript、注释、display:none 块。"""
    s = html
    s = re.sub(r"(?is)<script[^>]*>.*?</script>", "", s)
    s = re.sub(r"(?is)<style[^>]*>.*?</style>", "", s)
    s = re.sub(r"(?is)<noscript[^>]*>.*?</noscript>", "", s)
    s = re.sub(r"<!--.*?-->", "", s, flags=re.DOTALL)
    s = re.sub(r'(?is)<[^>]+style\s*=\s*["\'][^"\']*display\s*:\s*none[^"\']*["\'][^>]*>.*?</[^>]+>', "", s)
    keep_attrs = re.compile(
        r'\s(id|class|href|src)\s*=\s*("|\')(.*?)\2',
        re.IGNORECASE,
    )

    def _strip_attrs(tag_inner: str) -> str:
        name_end = tag_inner.find(" ")
        if name_end == -1:
            return tag_inner
        tag_name = tag_inner[:name_end].strip()
        rest = tag_inner[name_end:]
        parts = [f"<{tag_name}"]
        for m in keep_attrs.finditer(rest):
            parts.append(f' {m.group(1)}={m.group(2)}{m.group(3)}{m.group(2)}')
        if tag_inner.strip().endswith("/"):
            parts.append(" /")
        parts.append(">")
        return "".join(parts)

    def _repl_tag(m: re.Match[str]) -> str:
        full = m.group(0)
        inner = m.group(1)
        if inner.startswith("!") or inner.startswith("?"):
            return full
        if inner.startswith("/"):
            return full
        return _strip_attrs(inner)

    s = re.sub(r"<([^>]+)>", _repl_tag, s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _clean_html_bs4(html: str) -> str:
    """BeautifulSoup：删标签、注释、隐藏元素，并只保留 id/class/href/src。"""
    from bs4 import BeautifulSoup, Comment

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all(["script", "style", "noscript"]):
        tag.decompose()
    for c in soup.find_all(string=lambda t: isinstance(t, Comment)):
        c.extract()
    for tag in soup.find_all(True):
        style = tag.get("style") or ""
        if "display:none" in style.replace(" ", "").lower():
            tag.decompose()
            continue
        allowed = {"id", "class", "href", "src"}
        attrs = dict(tag.attrs)
        for a in list(attrs):
            if a not in allowed:
                del tag.attrs[a]
    text = soup.decode()
    return re.sub(r"\s+", " ", text).strip()


def demo_html_cleaning() -> None:
    """HTML 瘦身：去 script/style/noscript、注释、display:none、冗余属性；对比体积。"""
    print("=== demo_html_cleaning：HTML 瘦身 ===\n")
    raw = _SAMPLE_RAW_HTML.strip()
    print("清洗前字节数:", len(raw.encode("utf-8")))
    # 预期输出 ↓
    # 清洗前字节数: 3xx（约值，随样本变化）

    try:
        slim = _clean_html_bs4(raw)
        print("使用: BeautifulSoup(html.parser)")
    except ImportError:
        slim = _clean_html_regex(raw)
        print("BeautifulSoup 不可用，使用正则退化方案。可选安装：uv add beautifulsoup4")
        # 预期输出 ↓
        # BeautifulSoup 不可用，使用正则退化方案。可选安装：uv add beautifulsoup4
    except Exception as e:
        slim = _clean_html_regex(raw)
        print("BeautifulSoup 解析异常，已回退正则：", e)
        # 预期输出 ↓
        # BeautifulSoup 解析异常，已回退正则： ...（极少见）

    print("清洗后字节数:", len(slim.encode("utf-8")))
    print("清洗后片段:", slim[:200] + ("…" if len(slim) > 200 else ""))
    print("\n结论：送入 LLM 前应做 DOM 级裁剪，否则 token 暴涨且噪声干扰推理。\n")
    # 预期输出 ↓
    # 清洗后字节数: ...
    # 清洗后片段: <html>...
    #
    # 结论：送入 LLM 前应做 DOM 级裁剪...


def _browser_mcp_server_source() -> str:
    return textwrap.dedent(
        r'''
        import json
        import re
        from mcp.server.fastmcp import FastMCP

        mcp = FastMCP("mock-browser")

        _FAKE_PAGES = {
            "playwright": {
                "title": "Playwright",
                "html": "<html><body><h1>Playwright</h1><p>跨浏览器自动化。</p></body></html>",
            },
            "selenium": {
                "title": "Selenium",
                "html": "<html><body><h1>Selenium</h1><p>WebDriver 标准。</p></body></html>",
            },
        }

        def _slim(html: str) -> str:
            s = re.sub(r"(?is)<script[^>]*>.*?</script>", "", html)
            s = re.sub(r"(?is)<style[^>]*>.*?</style>", "", s)
            s = re.sub(r"\s+", " ", s).strip()
            return s


        @mcp.tool()
        def browser_search(query: str) -> str:
            """模拟浏览器搜索：根据关键词返回瘦身后的伪页面文本（仅供教学）。"""
            q = (query or "").lower()
            hit = None
            for k, v in _FAKE_PAGES.items():
                if k in q:
                    hit = v
                    break
            if not hit:
                hit = {"title": "Unknown", "html": "<html><body><p>无匹配结果</p></body></html>"}
            slim = _slim(hit["html"])
            return json.dumps(
                {"title": hit["title"], "content": slim, "bytes": len(slim.encode("utf-8"))},
                ensure_ascii=False,
            )


        if __name__ == "__main__":
            mcp.run(transport="stdio")
        '''
    ).lstrip()


def demo_browser_search_tool() -> str:
    """创建临时 FastMCP「浏览器搜索」工具并 stdio 调用一次。"""
    print("=== demo_browser_search_tool：Mock 浏览器 MCP ===\n")
    path = Path(tempfile.gettempdir()) / f"_browser_mcp_{uuid.uuid4().hex}.py"
    path.write_text(_browser_mcp_server_source(), encoding="utf-8")
    print("Server 脚本:", path)
    # 预期输出 ↓
    # === demo_browser_search_tool：Mock 浏览器 MCP ===
    #
    # Server 脚本: /tmp/_browser_mcp_....py

    from mcp import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    async def _call() -> None:
        params = StdioServerParameters(command=sys.executable, args=[str(path)])
        env = dict(os.environ)
        env.setdefault("PYTHONUTF8", "1")
        env.setdefault("PYTHONIOENCODING", "utf-8")
        params = StdioServerParameters(command=sys.executable, args=[str(path)], env=env)
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                print("工具列表:", [t.name for t in tools.tools])
                # 预期输出 ↓
                # 工具列表: ['browser_search']
                res = await session.call_tool("browser_search", {"query": "playwright 自动化"})
                text = res.content[0].text if res.content else str(res)
                print("browser_search 返回:", text[:300])
                # 预期输出 ↓
                # browser_search 返回: {"title": "Playwright", "content": "...", ...

    asyncio.run(_call())
    return str(path)


def demo_browser_agent(_server_path: str | None = None) -> None:
    """Agent：通过 MCP 的 browser_search 检索并回答（依赖百炼 Key）。"""
    print("\n=== demo_browser_agent：ReAct + 浏览器 MCP ===\n")

    from config import get_bailian_llm
    from langchain_core.messages import HumanMessage
    from langgraph.prebuilt import create_react_agent
    from langchain_mcp_adapters.tools import load_mcp_tools
    from mcp import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    server_path = _server_path or demo_browser_search_tool()

    try:
        llm = get_bailian_llm()
    except Exception as e:
        print("跳过 Agent：无法初始化 LLM：", e)
        # 预期输出 ↓
        # 跳过 Agent：无法初始化 LLM： ...
        return

    async def _run() -> None:
        env = dict(os.environ)
        env.setdefault("PYTHONUTF8", "1")
        env.setdefault("PYTHONIOENCODING", "utf-8")
        params = StdioServerParameters(command=sys.executable, args=[server_path], env=env)
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await load_mcp_tools(session)
                agent = create_react_agent(llm, tools)
                prompt = (
                    "你是助手。必须用工具 browser_search 查询后再回答。"
                    "任务：搜索与「playwright」相关说明，用一两句中文概括要点。"
                )
                try:
                    out = await asyncio.wait_for(
                        agent.ainvoke({"messages": [HumanMessage(content=prompt)]}),
                        timeout=120.0,
                    )
                    msgs = out.get("messages", [])
                    last = msgs[-1] if msgs else None
                    content = getattr(last, "content", str(last)) if last else ""
                    print("Agent 最终回复：")
                    print((content[:800] + "…") if len(str(content)) > 800 else content)
                except TimeoutError:
                    print("Agent 超时（120s）")
                except Exception as e:
                    err = str(e).lower()
                    if "ascii" in err or isinstance(e, UnicodeEncodeError):
                        print("编码/API 头错误：请确保 .env 中 BAILIAN_API_KEY 为 ASCII（勿用中文占位符）")
                    else:
                        print("Agent 调用失败：", e)
                # 预期输出（大模型生成，每次不同）↓
                # Agent 最终回复：
                # Playwright 是微软开源的跨浏览器自动化框架...

    asyncio.run(_run())


def main() -> None:
    demo_html_cleaning()
    sp = demo_browser_search_tool()
    demo_browser_agent(sp)


if __name__ == "__main__":
    main()
