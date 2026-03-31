"""
第 11 章（11-4～11-6）：RAG 封装为工具 / MCP Server / ReAct Agent

演示：用 @tool 暴露检索、FastMCP stdio 暴露 search_knowledge + list_documents、create_react_agent 接 MCP 工具回答虚构公司产品问题。

═══════════════════════════════════════════════════════════════════════
知识点速览
═══════════════════════════════════════════════════════════════════════
  模式                    作用
  ───────────────────────────────────────────────────────────────────
  RAG as LangChain Tool   同一检索逻辑可被 Agent 与其它链复用
  FastMCP + stdio         将检索能力以 MCP 工具形式给任意 Host 使用
  load_mcp_tools          MCP 工具 → LangChain Tool 列表
  create_react_agent      自动「思考 → 选工具 → 执行 → 再思考」循环
═══════════════════════════════════════════════════════════════════════

虚构知识库：星尘科技（Stardust Labs）与产品 NebulaPod 睡眠舱。

运行：uv run python practice/03_rag/02_rag_mcp_tool_test.py

Q&A：`BAILIAN_API_KEY` 若含非 ASCII，百炼 HTTP 头会触发 ascii 编码错误；工具 Schema 已用英文描述以降低部分栈的编码问题。
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

warnings.filterwarnings(
    "ignore",
    message=r".*create_react_agent has been moved.*",
    category=DeprecationWarning,
)

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent

from config import get_bailian_llm


class SimpleHashEmbeddings(Embeddings):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._hash_text(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._hash_text(text)

    def _hash_text(self, text: str) -> list[float]:
        h = hashlib.md5(text.encode()).hexdigest()
        return [int(h[i : i + 2], 16) / 255.0 for i in range(0, 32, 2)]


# 虚构公司与产品文档（自洽小语料）
STARDUST_DOCS: list[Document] = [
    Document(
        page_content="星尘科技（Stardust Labs）2024 年成立于成都，专注智能家居与健康监测。",
        metadata={"source": "company_profile"},
    ),
    Document(
        page_content="旗舰产品 NebulaPod（星云舱）是一款智能睡眠舱，内置心率与体动传感器，支持 APP 查看睡眠报告。",
        metadata={"source": "product_nebulapod"},
    ),
    Document(
        page_content="NebulaPod 标准版保修期为 2 年；延保套餐可延长至 5 年，需在购机 30 天内激活。",
        metadata={"source": "warranty"},
    ),
    Document(
        page_content="客服热线 400-000-7788，工作日 9:00-18:00；紧急硬件故障请通过 APP 提交工单。",
        metadata={"source": "support"},
    ),
]


def _stdio_utf8_env() -> dict[str, str]:
    e = dict(os.environ)
    e.setdefault("PYTHONUTF8", "1")
    e.setdefault("PYTHONIOENCODING", "utf-8")
    e.setdefault("LC_ALL", "C.UTF-8")
    return e


def _build_sample_vectorstore() -> FAISS:
    return FAISS.from_documents(STARDUST_DOCS, SimpleHashEmbeddings())


def demo_rag_as_tool() -> None:
    """将 RAG 检索封装为 @tool，供 ReAct Agent 调用。"""
    print("=== demo_rag_as_tool：RAG → @tool + Agent ===\n")

    store = _build_sample_vectorstore()
    retriever = store.as_retriever(search_kwargs={"k": 2})

    @tool
    def search_company_knowledge(query: str) -> str:
        """Search Stardust Labs / NebulaPod snippets (Chinese corpus). Args: query."""
        docs = retriever.invoke(query)
        return "\n\n".join(
            f"[{d.metadata.get('source', '')}] {d.page_content}" for d in docs
        )

    print("工具描述（摘要）:", search_company_knowledge.name, "-", (search_company_knowledge.description or "")[:50])
    # 预期输出 ↓
    # 工具描述（摘要）: search_company_knowledge - Search Stardust Labs / NebulaPod snippets...

    raw = search_company_knowledge.invoke({"query": "保修几年"})
    print("直接 invoke 工具结果片段:")
    print(raw[:200] + ("..." if len(raw) > 200 else ""))
    # 预期输出 ↓
    # 直接 invoke 工具结果片段:
    # [warranty] NebulaPod 标准版保修期为 2 年；延保套餐可延长至 5 年...

    try:
        llm = get_bailian_llm()
    except Exception as e:
        print("跳过 Agent：无法初始化 LLM：", e)
        # 预期输出 ↓
        # 跳过 Agent：无法初始化 LLM： ...
        print()
        return

    agent = create_react_agent(llm, [search_company_knowledge])

    async def run() -> None:
        # 任务描述用英文，避免部分环境下 MCP/HTTP 头对非 ASCII 敏感（与 shell_mcp 练习一致）
        prompt = (
            "You must call search_company_knowledge. Question: How many years is the "
            "standard warranty for NebulaPod? Reply in brief Chinese after using the tool."
        )
        try:
            out = await asyncio.wait_for(
                agent.ainvoke({"messages": [HumanMessage(content=prompt)]}),
                timeout=120.0,
            )
            msgs = out.get("messages", [])
            last = msgs[-1] if msgs else None
            content = getattr(last, "content", str(last)) if last else ""
            print("Agent 最后回复（摘要）:")
            print((str(content)[:400] + "…") if len(str(content)) > 400 else content)
        except Exception as e:
            print("Agent 调用失败:", e)
        # 预期输出（大模型生成，每次不同）↓
        # Agent 最后回复（摘要）:
        # 标准保修为 2 年……

    asyncio.run(run())
    print()


def _rag_mcp_server_source() -> str:
    """生成独立子进程运行的 FastMCP RAG Server（内嵌文档与 SimpleHashEmbeddings）。"""
    docs_literal = repr(
        [
            (
                "星尘科技（Stardust Labs）2024 年成立于成都，专注智能家居与健康监测。",
                "company_profile",
            ),
            (
                "旗舰产品 NebulaPod（星云舱）是一款智能睡眠舱，内置心率与体动传感器，支持 APP 查看睡眠报告。",
                "product_nebulapod",
            ),
            (
                "NebulaPod 标准版保修期为 2 年；延保套餐可延长至 5 年，需在购机 30 天内激活。",
                "warranty",
            ),
            (
                "客服热线 400-000-7788，工作日 9:00-18:00；紧急硬件故障请通过 APP 提交工单。",
                "support",
            ),
        ]
    )
    # 子进程里需要源码 return "\n\n".join —— f-string 内须写 \\\\n 才能在生成文件中留下 \\n 转义
    return f'''import hashlib
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from mcp.server.fastmcp import FastMCP

_RAW_DOCS = {docs_literal}

class SimpleHashEmbeddings(Embeddings):
    def embed_documents(self, texts):
        return [self._hash_text(t) for t in texts]
    def embed_query(self, text):
        return self._hash_text(text)
    def _hash_text(self, text):
        h = hashlib.md5(text.encode()).hexdigest()
        return [int(h[i:i+2], 16) / 255.0 for i in range(0, 32, 2)]

_docs = [Document(page_content=c, metadata={{"source": s}}) for c, s in _RAW_DOCS]
_vs = FAISS.from_documents(_docs, SimpleHashEmbeddings())
_retriever = _vs.as_retriever(search_kwargs={{"k": 2}})

mcp = FastMCP("stardust-rag-kb")

@mcp.tool()
def search_knowledge(query: str) -> str:
    """Search Stardust Labs and NebulaPod knowledge base. Use for factual product questions."""
    q = (query or "").strip()
    if not q:
        return "请提供非空查询。"
    docs = _retriever.invoke(q)
    return "\\\\n\\\\n".join(
        f"[{{d.metadata.get('source', '')}}] {{d.page_content}}" for d in docs
    )

@mcp.tool()
def list_documents() -> str:
    """List logical document source ids in the knowledge base."""
    seen = []
    for d in _docs:
        s = d.metadata.get("source", "")
        if s not in seen:
            seen.append(s)
    return "sources: " + ", ".join(seen)

if __name__ == "__main__":
    mcp.run(transport="stdio")
'''


def demo_rag_mcp_server() -> str:
    """写入临时 FastMCP Server，stdio 会话调用 search_knowledge / list_documents。"""
    print("=== demo_rag_mcp_server：FastMCP RAG ===\n")

    from mcp import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    tmp = Path(__file__).resolve().parent / "_tmp_rag_mcp_server.py"
    tmp.write_text(_rag_mcp_server_source(), encoding="utf-8")
    print("已生成临时 Server:", tmp)
    # 预期输出 ↓
    # === demo_rag_mcp_server：FastMCP RAG ===
    #
    # 已生成临时 Server: .../_tmp_rag_mcp_server.py

    async def run() -> None:
        params = StdioServerParameters(
            command=sys.executable,
            args=[str(tmp)],
            env=_stdio_utf8_env(),
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                print("MCP 工具名:", [t.name for t in tools.tools])
                # 预期输出 ↓
                # MCP 工具名: ['search_knowledge', 'list_documents']

                r1 = await session.call_tool("list_documents", {})
                t1 = r1.content[0].text if r1.content else str(r1)
                print("list_documents:", t1)
                # 预期输出 ↓
                # list_documents: sources: company_profile, product_nebulapod, warranty, support

                r2 = await session.call_tool(
                    "search_knowledge", {"query": "客服电话是多少"}
                )
                t2 = r2.content[0].text if r2.content else str(r2)
                print("search_knowledge 片段:", t2[:180].replace("\n", " ") + "...")
                # 预期输出 ↓
                # search_knowledge 片段: [support] 客服热线 400-000-7788...

    asyncio.run(run())
    print()
    return str(tmp)


def demo_rag_agent(server_path: str) -> None:
    """load_mcp_tools + create_react_agent：用 MCP 检索工具回答域内问题。"""
    print("=== demo_rag_agent：MCP RAG + ReAct ===\n")

    from mcp import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client
    from langchain_mcp_adapters.tools import load_mcp_tools

    try:
        llm = get_bailian_llm()
    except Exception as e:
        print("跳过 Agent：", e)
        # 预期输出 ↓
        # 跳过 Agent： ...
        return

    async def run() -> None:
        params = StdioServerParameters(
            command=sys.executable,
            args=[server_path],
            env=_stdio_utf8_env(),
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await load_mcp_tools(session)
                print("已加载 LangChain 工具:", [t.name for t in tools])
                # 预期输出 ↓
                # 已加载 LangChain 工具: ['search_knowledge', 'list_documents']

                agent = create_react_agent(llm, tools)
                prompt = (
                    "Use MCP tools for facts. Then answer in Chinese briefly. "
                    "Question: NebulaPod 有哪些传感器？保修政策要点？"
                )
                try:
                    out = await asyncio.wait_for(
                        agent.ainvoke({"messages": [HumanMessage(content=prompt)]}),
                        timeout=120.0,
                    )
                    msgs = out.get("messages", [])
                    last = msgs[-1] if msgs else None
                    c = getattr(last, "content", str(last)) if last else ""
                    print("Agent 最终回答（摘要）:")
                    print((str(c)[:500] + "…") if len(str(c)) > 500 else c)
                except Exception as e:
                    print("Agent 失败:", e)
                # 预期输出（大模型生成，每次不同）↓
                # Agent 最终回答（摘要）:
                # 有心率与体动传感器；标准保修 2 年……

    asyncio.run(run())
    print()


if __name__ == "__main__":
    demo_rag_as_tool()
    sp: str | None = None
    try:
        sp = demo_rag_mcp_server()
        demo_rag_agent(sp)
    finally:
        if sp:
            Path(sp).unlink(missing_ok=True)
