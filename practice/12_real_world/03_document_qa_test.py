"""
=============================================================
练习：企业文档知识库问答（RAG + FAISS）
=============================================================

| 要点 | 说明 |
|------|------|
| 流水线 | 切分 → 向量库 → 检索 + LLM 生成 |
| Embedding | Ollama 不可用时 SimpleHashEmbeddings 兜底 |
| LLM | 百炼 `get_bailian_llm()` |

【运行命令】
    uv run python practice/12_real_world/03_document_qa_test.py

【完整 RAG 流水线】
离线：加载文档 → 切分 → 向量化 → FAISS
在线：提问 → 检索 → LLM → 带来源回答
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from config import get_bailian_llm
from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_community.vectorstores import FAISS
from langchain_text_splitters import RecursiveCharacterTextSplitter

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


RAW_DOCUMENTS = [
    Document(
        page_content="""
# 公司考勤制度 v3.0

## 一、工作时间
标准工作时间为每周一至周五，9:30-18:30。
实行弹性工作制，弹性时间为30分钟，即最早9:00可到岗，最晚10:00前须到岗。
午休时间为12:00-13:30。

## 二、打卡规则
1. 员工须每日上班、下班各打卡一次
2. 迟到定义：超过10:00未打卡视为迟到
3. 早退定义：18:00前打卡下班视为早退
4. 旷工定义：全天未打卡且未请假

## 三、迟到处罚
- 每月前2次迟到免罚
- 第3次起每次扣款50元
- 当月累计迟到超过5次，额外扣除1天工资
- 连续3个月存在迟到记录，影响季度绩效评级

## 四、加班规定
工作日加班须提前在 OA 系统申请，经主管审批后生效。
加班时长按实际打卡时间计算，最小单位为0.5小时。
加班补偿方式：调休或加班费（1.5倍工资/工作日，2倍/周末，3倍/法定假日）。
""",
        metadata={"source": "考勤制度v3.0.pdf", "department": "HR"},
    ),
    Document(
        page_content="""
# 年假与请假制度

## 一、年假
- 工作满1年不满10年：5天
- 工作满10年不满20年：10天
- 工作满20年：15天
年假可分次使用，最小单位为半天。当年未休完的年假可顺延至次年3月31日前使用。

## 二、请假类型
1. 事假：需提前1天申请，无薪
2. 病假：提供医院证明，前3天全薪，之后按60%发放
3. 婚假：3天（晚婚加3天，共6天）
4. 产假：女性158天，男性陪产假15天
5. 丧假：直系亲属3天，旁系亲属1天

## 三、请假审批流程
1. 3天以内：直属主管审批
2. 3-7天：部门经理审批
3. 7天以上：VP审批
4. 紧急请假可先口头请假，3天内补提 OA 申请
""",
        metadata={"source": "请假制度.pdf", "department": "HR"},
    ),
    Document(
        page_content="""
# 报销制度

## 一、报销范围
1. 差旅费：交通、住宿、餐饮
2. 办公用品：须从指定供应商采购
3. 业务招待费：单次上限2000元，需VP审批
4. 培训费：需提前报备HR

## 二、差旅标准
### 交通
- 飞机：经济舱（VP以上可商务舱）
- 高铁：二等座（总监以上可一等座）
- 出租车/网约车：单次50元以内无需审批

### 住宿（每晚上限）
- 一线城市：500元
- 二线城市：350元
- 其他城市：250元

### 餐饮补贴
- 出差期间：100元/天（无需发票）
- 非出差期间：不予报销

## 三、报销流程
1. 出差前在 OA 提交出差申请
2. 出差结束后7个工作日内提交报销
3. 附上所有发票原件（电子发票打印）
4. 审批流程：主管→财务→打款
5. 报销款在审批通过后5个工作日内到账
""",
        metadata={"source": "报销制度v2.0.pdf", "department": "财务"},
    ),
    Document(
        page_content="""
# 技术部开发规范

## 一、代码规范
1. Python 项目使用 Black 格式化，行宽88字符
2. Java 项目使用 Google Java Style
3. 所有代码必须通过 lint 检查才能合入
4. 提交信息使用 Conventional Commits 格式

## 二、分支管理
- main：生产分支，只接受 PR 合入
- develop：开发分支，日常开发基于此分支
- feature/*：功能分支
- hotfix/*：紧急修复分支

## 三、Code Review
1. 所有 PR 至少需要1个 Reviewer approve
2. 核心模块的 PR 需要2个 Reviewer approve
3. Review 要点：逻辑正确性、代码可读性、测试覆盖率
4. PR 描述须包含：改动说明、测试方案、影响范围

## 四、发布流程
1. 开发自测通过后合入 develop
2. QA 在 staging 环境验证
3. 验证通过后合入 main
4. 通过 CI/CD 自动部署到生产环境
5. 发布后进行线上验证
""",
        metadata={"source": "开发规范.md", "department": "技术部"},
    ),
]


def split_documents(docs: list[Document]) -> list[Document]:
    """将长文档切分为小段。"""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=300,
        chunk_overlap=50,
        separators=["\n## ", "\n### ", "\n\n", "\n", "。", ""],
    )

    chunks = splitter.split_documents(docs)
    print(f"  原始文档: {len(docs)} 篇")
    print(f"  切分结果: {len(chunks)} 个文本段")
    # 预期输出（当前 RAW_DOCUMENTS 与切分参数下为确定值；改 chunk_size 等会变）↓
    #   原始文档: 4 篇
    #   切分结果: 8 个文本段
    return chunks


def build_vectorstore(chunks: list[Document]) -> FAISS:
    """向量化并存入 FAISS"""
    print("  正在向量化并构建索引...")
    vectorstore = FAISS.from_documents(chunks, embeddings)
    print("  向量数据库构建完成")
    # 预期输出 ↓
    #   正在向量化并构建索引...
    #   向量数据库构建完成
    return vectorstore


def build_qa_chain(vectorstore: FAISS):
    """构建带来源引用的 RAG 问答链"""

    retriever = vectorstore.as_retriever(
        search_type="similarity",
        search_kwargs={"k": 3},
    )

    rag_prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                """你是一个企业内部知识库问答助手。

请根据以下参考资料回答用户问题。

回答规则：
1. 只基于参考资料回答，不要编造信息
2. 如果参考资料中没有相关信息，明确告知"根据现有资料未找到相关信息"
3. 回答要准确、简洁、有条理
4. 在回答末尾标注信息来源，格式：📄 来源: xxx

参考资料:
{context}""",
            ),
            ("human", "{question}"),
        ]
    )

    def format_docs(docs: list[Document]) -> str:
        formatted = []
        for i, doc in enumerate(docs, 1):
            source = doc.metadata.get("source", "未知")
            dept = doc.metadata.get("department", "")
            formatted.append(
                f"--- 资料{i} [来源: {source}, 部门: {dept}] ---\n{doc.page_content}"
            )
        return "\n\n".join(formatted)

    qa_chain = (
        {
            "context": retriever | format_docs,
            "question": RunnablePassthrough(),
        }
        | rag_prompt
        | llm
        | StrOutputParser()
    )

    return qa_chain


def main():
    print("📚 企业文档知识库问答系统")
    print("=" * 60)
    # 预期输出 ↓
    # 📚 企业文档知识库问答系统
    # ============================================================

    print("\n[1/3] 文档切分")
    chunks = split_documents(RAW_DOCUMENTS)

    print("\n[2/3] 构建向量数据库")
    vectorstore = build_vectorstore(chunks)

    print("\n[3/3] 构建问答系统")
    qa_chain = build_qa_chain(vectorstore)
    print("  问答系统就绪！\n")

    questions = [
        "公司的上班时间是几点到几点？迟到怎么罚？",
        "出差住酒店的标准是多少？",
        "年假有多少天？没休完怎么办？",
        "提交代码有什么规范要求？",
        "请假超过3天需要谁审批？",
        "公司有没有健身房？",
    ]

    for q in questions:
        print(f"\n{'=' * 60}")
        print(f"❓ {q}")
        print(f"{'=' * 60}")
        try:
            answer = qa_chain.invoke(q)
        except Exception as e:
            print(f"\n❌ 问答失败: {e}")
            continue
        print(f"\n💡 {answer}")

    print()
    # 预期输出（上述循环 6 次；答案由模型与检索片段决定，措辞每次可能不同）↓


if __name__ == "__main__":
    main()
