"""
=============================================================
练习：智能客服系统（LangGraph + RAG）
=============================================================

| 要点 | 说明 |
|------|------|
| 工作流 | LangGraph 分类 → 检索 → 按类别路由 → 评估是否转人工 |
| RAG | FAISS + Embedding（Ollama 不可用时用 SimpleHashEmbeddings 兜底） |
| LLM | 百炼 `get_bailian_llm()` |

【运行命令】
    uv run python practice/12_real_world/01_customer_service_test.py

【业务背景】
公司需要一个 AI 客服系统，能够：
1. 自动识别用户问题类型（技术/账单/退换货/一般咨询）
2. 根据类型路由到不同处理模块
3. 结合知识库给出准确回答
4. 无法解决的问题自动转人工

【架构设计】
┌──────────┐     ┌──────────┐     ┌──────────────────────┐
│ 用户输入  │ ──→ │  分类器   │ ──→ │  路由分发             │
└──────────┘     └──────────┘     │  ├── 技术 → 技术Agent  │
                                   │  ├── 账单 → 账单Agent  │
                                   │  ├── 退换 → 退换Agent  │
                                   │  └── 其他 → 通用Agent  │
                                   └──────────┬───────────┘
                                              ↓
                                   ┌──────────────────────┐
                                   │  RAG 知识库检索       │
                                   │  (产品手册/FAQ/政策)  │
                                   └──────────┬───────────┘
                                              ↓
                                   ┌──────────────────────┐
                                   │  满意度评估           │
                                   │  ├── 已解决 → 结束    │
                                   │  └── 未解决 → 转人工  │
                                   └──────────────────────┘
"""

import operator
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from typing import Annotated

from config import get_bailian_llm
from langchain_core.documents import Document
from langchain_core.messages import BaseMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_community.vectorstores import FAISS
from langgraph.graph import END, StateGraph
from pydantic import BaseModel

# Replace OllamaEmbeddings with a simple fallback（import 成功不代表 Ollama 已启动，需探测 embed）
def _make_embeddings():
    try:
        from langchain_ollama import OllamaEmbeddings

        e = OllamaEmbeddings(model="qwen2.5:7b")
        e.embed_query("ping")
        return e
    except Exception:
        from langchain_core.embeddings import Embeddings
        import hashlib

        class SimpleHashEmbeddings(Embeddings):
            def embed_documents(self, texts):
                return [self._hash(t) for t in texts]

            def embed_query(self, text):
                return self._hash(text)

            def _hash(self, text):
                h = hashlib.md5(text.encode()).hexdigest()
                return [int(h[i : i + 2], 16) / 255.0 for i in range(0, 32, 2)]

        return SimpleHashEmbeddings()


embeddings = _make_embeddings()

llm = get_bailian_llm()


# ============================================================
# 1. 构建客服知识库（模拟真实的产品FAQ、政策文档）
# ============================================================
knowledge_docs = [
    Document(
        page_content="退货政策：商品签收后7天内可无理由退货。"
        "食品类、定制类商品不支持退货。"
        "退货需保持商品完好，不影响二次销售。",
        metadata={"category": "退换货", "source": "退货政策v2.1"},
    ),
    Document(
        page_content="换货流程：1.在APP提交换货申请 2.等待审核(1个工作日) "
        "3.寄回原商品 4.收到后3天内发出新商品。"
        "换货免运费，但仅限同款商品更换尺码/颜色。",
        metadata={"category": "退换货", "source": "换货流程说明"},
    ),
    Document(
        page_content="会员等级说明：普通会员(0-999积分)、银卡(1000-4999)、"
        "金卡(5000-19999)、钻石(20000+)。"
        "积分获取：消费1元=1积分，评价送10积分。"
        "积分可兑换优惠券，100积分=1元。",
        metadata={"category": "会员", "source": "会员体系说明"},
    ),
    Document(
        page_content="账单查询：登录APP → 我的 → 账单明细，可查看最近12个月的消费记录。"
        "如有疑问可致电400-123-4567。"
        "信用卡支付一般T+1到账，微信/支付宝实时到账。",
        metadata={"category": "账单", "source": "账单FAQ"},
    ),
    Document(
        page_content="产品保修：电子产品保修期1年，配件保修6个月。"
        "人为损坏不在保修范围内。"
        "保修期内免费维修，保修期外收取配件费和人工费。",
        metadata={"category": "技术支持", "source": "保修政策"},
    ),
    Document(
        page_content="常见故障排查：1.设备无法开机→长按电源键10秒强制重启 "
        "2.无法连接WiFi→重启路由器并重新连接 "
        "3.充电异常→更换官方充电器测试 "
        "4.屏幕闪烁→更新到最新固件版本",
        metadata={"category": "技术支持", "source": "故障排查手册"},
    ),
]


def build_knowledge_base():
    """构建客服知识库向量数据库"""
    return FAISS.from_documents(knowledge_docs, embeddings)


# ============================================================
# 2. 定义工作流状态
# ============================================================
class CustomerServiceState(BaseModel):
    """客服工作流状态"""

    messages: Annotated[list[BaseMessage], operator.add] = []
    user_input: str = ""
    category: str = ""  # 问题分类
    knowledge_context: str = ""  # 检索到的知识库内容
    response: str = ""  # 回复内容
    is_resolved: bool = False  # 是否解决
    transfer_to_human: bool = False  # 是否转人工


# ============================================================
# 3. 定义各个节点
# ============================================================


def classify_question(state: CustomerServiceState) -> dict:
    """AI 自动分类用户问题"""
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "你是一个客服问题分类器。将用户问题分为以下类别之一："
                "technical（技术/故障问题）、billing（账单/支付问题）、"
                "return（退换货问题）、general（一般咨询）。"
                "只输出类别英文名称，不要输出其他内容。",
            ),
            ("human", "{input}"),
        ]
    )
    chain = prompt | llm | StrOutputParser()
    try:
        category = chain.invoke({"input": state.user_input}).strip().lower()
    except Exception as e:
        print(f"  [分类器] 模型调用失败: {e}，已回退为 general")
        category = "general"

    valid_categories = ["technical", "billing", "return", "general"]
    if category not in valid_categories:
        category = "general"

    print(f"  [分类器] 类别: {category}")
    # 预期输出（依用户问题映射为 technical / billing / return / general，模型不稳时可能归到 general）↓
    #   [分类器] 类别: technical
    return {"category": category}


vectorstore = None  # 全局变量，延迟初始化


def retrieve_knowledge(state: CustomerServiceState) -> dict:
    """从知识库检索相关信息"""
    global vectorstore
    if vectorstore is None:
        print("  [知识库] 正在初始化向量数据库...")
        # 预期输出（仅首次检索时出现）↓
        #   [知识库] 正在初始化向量数据库...
        vectorstore = build_knowledge_base()

    retriever = vectorstore.as_retriever(search_kwargs={"k": 2})
    docs = retriever.invoke(state.user_input)

    context = "\n\n".join(
        f"[{doc.metadata['source']}] {doc.page_content}" for doc in docs
    )
    print(f"  [知识库] 检索到 {len(docs)} 篇相关文档")
    # 预期输出（k 恒为 2 时固定为 2；若改 search_kwargs 则数字会变）↓
    #   [知识库] 检索到 2 篇相关文档
    return {"knowledge_context": context}


def handle_technical(state: CustomerServiceState) -> dict:
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "你是一个专业的技术支持客服。根据知识库信息为用户解答技术问题。"
                "如果知识库信息不足以回答，建议用户联系技术支持热线。"
                "回答要专业、清晰、有步骤。"
                "\n\n知识库参考:\n{context}",
            ),
            ("human", "{input}"),
        ]
    )
    chain = prompt | llm | StrOutputParser()
    try:
        response = chain.invoke(
            {
                "context": state.knowledge_context,
                "input": state.user_input,
            }
        )
    except Exception as e:
        response = f"（模型暂时不可用：{e}）"
    return {"response": f"[技术支持] {response}"}


def handle_billing(state: CustomerServiceState) -> dict:
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "你是一个专业的账单客服。根据知识库信息解答账单和支付相关问题。"
                "涉及具体金额争议时，建议用户提供订单号以便进一步核实。"
                "\n\n知识库参考:\n{context}",
            ),
            ("human", "{input}"),
        ]
    )
    chain = prompt | llm | StrOutputParser()
    try:
        response = chain.invoke(
            {
                "context": state.knowledge_context,
                "input": state.user_input,
            }
        )
    except Exception as e:
        response = f"（模型暂时不可用：{e}）"
    return {"response": f"[账单客服] {response}"}


def handle_return(state: CustomerServiceState) -> dict:
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "你是一个退换货客服专员。根据知识库中的退换货政策为用户解答。"
                "要明确告知用户退换货条件、流程和时间。"
                "\n\n知识库参考:\n{context}",
            ),
            ("human", "{input}"),
        ]
    )
    chain = prompt | llm | StrOutputParser()
    try:
        response = chain.invoke(
            {
                "context": state.knowledge_context,
                "input": state.user_input,
            }
        )
    except Exception as e:
        response = f"（模型暂时不可用：{e}）"
    return {"response": f"[退换货] {response}"}


def handle_general(state: CustomerServiceState) -> dict:
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "你是一个友好的客服助手。根据知识库信息回答用户的一般咨询。"
                "\n\n知识库参考:\n{context}",
            ),
            ("human", "{input}"),
        ]
    )
    chain = prompt | llm | StrOutputParser()
    try:
        response = chain.invoke(
            {
                "context": state.knowledge_context,
                "input": state.user_input,
            }
        )
    except Exception as e:
        response = f"（模型暂时不可用：{e}）"
    return {"response": f"[客服] {response}"}


def evaluate_resolution(state: CustomerServiceState) -> dict:
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "判断以下客服回复是否能解决用户的问题。"
                "如果回复明确解答了用户问题，输出 RESOLVED。"
                "如果回复不够充分或建议联系人工，输出 UNRESOLVED。"
                "只输出一个词。",
            ),
            ("human", "用户问题: {question}\n客服回复: {response}"),
        ]
    )
    chain = prompt | llm | StrOutputParser()
    try:
        result = chain.invoke(
            {
                "question": state.user_input,
                "response": state.response,
            }
        )
    except Exception as e:
        print(f"  [评估] 模型调用失败: {e}，默认转人工")
        return {"is_resolved": False, "transfer_to_human": True}

    result_upper = result.strip().upper()
    is_resolved = result_upper == "RESOLVED" or result_upper.startswith("RESOLVED")
    print(f"  [评估] {'已解决 ✅' if is_resolved else '需转人工 ❌'}")
    # 预期输出（由模型输出 RESOLVED/UNRESOLVED 决定，两种之一）↓
    #   [评估] 已解决 ✅
    return {
        "is_resolved": is_resolved,
        "transfer_to_human": not is_resolved,
    }


# ============================================================
# 4. 路由函数
# ============================================================
def route_by_category(state: CustomerServiceState) -> str:
    category_map = {
        "technical": "handle_technical",
        "billing": "handle_billing",
        "return": "handle_return",
    }
    return category_map.get(state.category, "handle_general")


# ============================================================
# 5. 构建 LangGraph 工作流
# ============================================================
def build_customer_service_graph():
    graph = StateGraph(CustomerServiceState)

    graph.add_node("classify", classify_question)
    graph.add_node("retrieve", retrieve_knowledge)
    graph.add_node("handle_technical", handle_technical)
    graph.add_node("handle_billing", handle_billing)
    graph.add_node("handle_return", handle_return)
    graph.add_node("handle_general", handle_general)
    graph.add_node("evaluate", evaluate_resolution)

    graph.set_entry_point("classify")
    graph.add_edge("classify", "retrieve")
    graph.add_conditional_edges("retrieve", route_by_category)

    graph.add_edge("handle_technical", "evaluate")
    graph.add_edge("handle_billing", "evaluate")
    graph.add_edge("handle_return", "evaluate")
    graph.add_edge("handle_general", "evaluate")

    graph.add_edge("evaluate", END)

    return graph.compile()


# ============================================================
# 6. 测试客服系统
# ============================================================
def main():
    print("🤖 智能客服系统启动\n")
    # 预期输出 ↓
    # 🤖 智能客服系统启动
    #
    app = build_customer_service_graph()

    test_questions = [
        "我的设备突然无法开机了，怎么办？",
        "我买的衣服不合适，想退货，什么流程？",
        "上个月的账单好像多扣了钱",
        "你们的会员积分怎么用？",
    ]

    for q in test_questions:
        print(f"\n{'=' * 60}")
        print(f"👤 用户: {q}")
        print(f"{'=' * 60}")

        try:
            result = app.invoke(CustomerServiceState(user_input=q))
        except Exception as e:
            print(f"\n❌ 本轮工作流失败: {e}\n")
            continue

        print(f"\n💬 {result['response']}")
        if result["transfer_to_human"]:
            print("📞 [系统] 已为您转接人工客服，请稍候...")
        print()

    # 预期输出（以上 for 共 4 轮；分隔线为 60 个「=」，用户行随 q 变化；回复因模型与路由而异）↓
    #
    # ============================================================
    # 👤 用户: 我的设备突然无法开机了，怎么办？
    # ============================================================
    #
    # 💬 [技术支持] 可先尝试长按电源键 10 秒强制重启……（示例）
    # 📞 [系统] 已为您转接人工客服，请稍候...  （仅 transfer_to_human 为 True 时）
    #


if __name__ == "__main__":
    main()
