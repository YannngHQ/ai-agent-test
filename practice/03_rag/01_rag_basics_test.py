"""
第 11 章（11-1～11-3）：RAG 知识库基础 —— 本地 FAISS 全链路

演示：RAG 概念、文档切分、哈希伪向量 + FAISS 建库、检索增强生成链、检索侧提示词优化要点。

═══════════════════════════════════════════════════════════════════════
知识点速览
═══════════════════════════════════════════════════════════════════════
  概念/组件              作用
  ───────────────────────────────────────────────────────────────────
  RAG                    检索增强生成：先检索相关片段再生成，缓解幻觉与知识截止
  RecursiveCharacterTextSplitter  按层级分隔符递归切分，控制 chunk 大小与重叠
  FAISS                  本地向量索引，无需外部向量服务即可练习全链路
  SimpleHashEmbeddings   教学用确定性伪嵌入（无 API、无本地模型），仅用于跑通流程
  Retriever + LCEL       查询 → top-k 文档 → 拼 context → LLM 回答
═══════════════════════════════════════════════════════════════════════

运行：uv run python practice/03_rag/01_rag_basics_test.py

Q&A：若 LLM 报 `ascii codec can't encode characters` 且指向 HTTP 头，
多为 `.env` 中 `BAILIAN_API_KEY` 含中文占位符；请改为控制台真实 Key（仅 ASCII）。
"""

from __future__ import annotations

import hashlib
import sys
import warnings
from pathlib import Path

# 练习脚本直接 uv run 时，确保能 import 项目根目录的 config
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

warnings.filterwarnings(
    "ignore",
    message=r".*create_react_agent has been moved.*",
    category=DeprecationWarning,
)

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_text_splitters import RecursiveCharacterTextSplitter

from config import get_bailian_llm


class SimpleHashEmbeddings(Embeddings):
    """确定性伪嵌入：同一文本向量固定，无需任何外部模型（仅教学演示检索形状）。"""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._hash_text(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._hash_text(text)

    def _hash_text(self, text: str) -> list[float]:
        h = hashlib.md5(text.encode()).hexdigest()
        return [int(h[i : i + 2], 16) / 255.0 for i in range(0, 32, 2)]


def _make_embeddings() -> Embeddings:
    """优先尝试 OllamaEmbeddings（需本机 Ollama 与模型）；失败则退回哈希嵌入。"""
    try:
        from langchain_ollama import OllamaEmbeddings

        emb = OllamaEmbeddings(model="nomic-embed-text")
        emb.embed_query("ping")
        return emb
    except Exception:
        return SimpleHashEmbeddings()


def demo_rag_concept() -> None:
    """说明 RAG 是什么、为何需要（幻觉、私有数据、知识截止日期）。"""
    print("=== demo_rag_concept：RAG 概念 ===\n")
    lines = [
        "RAG（Retrieval-Augmented Generation）= 检索 + 增强 + 生成。",
        "纯 LLM 局限：可能幻觉；训练数据有截止日期；通常未见企业私有文档。",
        "RAG 流程：用户问题 → 从知识库检索相关文本 → 将文本与问题一并交给 LLM → 基于证据回答。",
    ]
    for line in lines:
        print(line)
    # 预期输出 ↓
    # === demo_rag_concept：RAG 概念 ===
    #
    # RAG（Retrieval-Augmented Generation）= 检索 + 增强 + 生成。
    # 纯 LLM 局限：可能幻觉；训练数据有截止日期；通常未见企业私有文档。
    # RAG 流程：用户问题 → 从知识库检索相关文本 → 将文本与问题一并交给 LLM → 基于证据回答。
    print()


def demo_text_splitting() -> None:
    """RecursiveCharacterTextSplitter：按字符块大小与重叠切分长文。"""
    print("=== demo_text_splitting：递归字符切分 ===\n")

    long_text = (
        "第一章 引言。RAG 将外部知识注入对话。\n\n"
        "第二章 方法。先切分文档，再向量化入库。\n\n"
        "第三章 总结。检索质量决定上限。\n\n"
        "附录：参考文献与术语表。"
    )
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=80,
        chunk_overlap=10,
        separators=["\n\n", "\n", "。", "，", " ", ""],
    )
    chunks = splitter.split_text(long_text)
    print(f"原文长度: {len(long_text)} 字符，切为 {len(chunks)} 段：")
    for i, c in enumerate(chunks, 1):
        print(f"  [{i}] ({len(c)} 字) {c[:60]!r}...")
    # 预期输出 ↓
    # === demo_text_splitting：递归字符切分 ===
    #
    # 原文长度: ... 字符，切为 ... 段：
    #   [1] (...) '第一章 引言。RAG 将外部知识注入对话。...'...
    #   [2] (...) ...
    print()


def demo_embedding_and_store() -> FAISS:
    """建嵌入模型 + FAISS 向量库（默认可完全离线）。"""
    print("=== demo_embedding_and_store：嵌入与 FAISS ===\n")

    embeddings = _make_embeddings()
    print(f"使用嵌入类型: {type(embeddings).__name__}")
    # 预期输出 ↓
    # 使用嵌入类型: SimpleHashEmbeddings
    # （若本机 Ollama 可用且 nomic-embed-text 就绪，可能为 OllamaEmbeddings）

    docs = [
        Document(
            page_content="向量数据库用于存储文本嵌入并做相似度检索，常见有 FAISS、Chroma 等。",
            metadata={"source": "kb_vectors"},
        ),
        Document(
            page_content="RAG 通过检索把与用户问题相关的文档片段交给大模型，以减少胡编乱造。",
            metadata={"source": "kb_rag"},
        ),
        Document(
            page_content="文档切分过小会丢上下文，过大则噪声多；需按业务调节 chunk_size 与 overlap。",
            metadata={"source": "kb_chunk"},
        ),
    ]
    vectorstore = FAISS.from_documents(docs, embeddings)
    print(f"已向量化并写入 FAISS，文档数: {len(docs)}")
    # 预期输出 ↓
    # === demo_embedding_and_store：嵌入与 FAISS ===
    #
    # 使用嵌入类型: ...
    # 已向量化并写入 FAISS，文档数: 3
    print()
    return vectorstore


def demo_rag_chain(vectorstore: FAISS) -> None:
    """完整 RAG：query → retrieve → format context → LLM。"""
    print("=== demo_rag_chain：RAG 链（检索 + 生成）===\n")

    try:
        llm = get_bailian_llm()
    except Exception as e:
        print(f"跳过 RAG 链：无法初始化 LLM：{e}")
        # 预期输出 ↓
        # 跳过 RAG 链：无法初始化 LLM：...
        print()
        return

    retriever = vectorstore.as_retriever(search_kwargs={"k": 2})

    rag_prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "你是知识库助手。请仅根据参考资料作答；若资料不足请明确说不知道。\n\n参考资料:\n{context}",
            ),
            ("human", "{question}"),
        ]
    )

    def format_docs(docs: list[Document]) -> str:
        return "\n\n".join(
            f"[{d.metadata.get('source', '?')}] {d.page_content}" for d in docs
        )

    rag_chain = (
        {
            "context": retriever | format_docs,
            "question": RunnablePassthrough(),
        }
        | rag_prompt
        | llm
        | StrOutputParser()
    )

    q = "RAG 如何帮助减少模型胡编？"
    print(f"问题: {q}")
    try:
        ans = rag_chain.invoke(q)
        print(f"回答: {ans}")
    except Exception as e:
        print(f"LLM 调用失败（检查 BAILIAN_API_KEY 等）: {e}")
    # 预期输出（大模型生成，每次不同）↓
    # 问题: RAG 如何帮助减少模型胡编？
    # 回答: 通过检索相关文档片段作为依据……
    # （无 Key 时）LLM 调用失败（检查 BAILIAN_API_KEY 等）: ...
    print()


def demo_prompt_optimization() -> None:
    """检索侧与生成侧提示词优化要点（概念清单）。"""
    print("=== demo_prompt_optimization：RAG 提示词要点 ===\n")
    tips = [
        "检索：查询改写（HyDE、多查询扩展）可提升召回。",
        "检索：metadata 过滤（来源/时间/租户）减少噪声。",
        "生成：明确要求「仅依据 context 引用，禁止编造」并给出「无则答不知道」的退路。",
        "生成：在 system 中要求分点、引用来源标签，便于人工核对。",
        "评估：固定测试集 + 人工抽检检索片段是否真正支撑答案。",
    ]
    for t in tips:
        print(f"- {t}")
    # 预期输出 ↓
    # === demo_prompt_optimization：RAG 提示词要点 ===
    #
    # - 检索：查询改写（HyDE、多查询扩展）可提升召回。
    # - 检索：metadata 过滤（来源/时间/租户）减少噪声。
    # - 生成：明确要求「仅依据 context 引用，禁止编造」并给出「无则答不知道」的退路。
    # - 生成：在 system 中要求分点、引用来源标签，便于人工核对。
    # - 评估：固定测试集 + 人工抽检检索片段是否真正支撑答案。
    print()


if __name__ == "__main__":
    demo_rag_concept()
    demo_text_splitting()
    vs = demo_embedding_and_store()
    demo_rag_chain(vs)
    demo_prompt_optimization()
