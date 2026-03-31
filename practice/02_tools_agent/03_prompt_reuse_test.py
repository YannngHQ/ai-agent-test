"""
提示词模板的复用与组合
=======================

核心思想：把 "消息模板" 和 "提示词编排" 分层抽象，实现复用。


一、消息类(Message) vs 消息模板类(MessagePromptTemplate)
═══════════════════════════════════════════════════════════════════════
  消息类（固定内容，直接发给模型）：
    SystemMessage         → system 角色    设定 AI 角色/规则
    HumanMessage          → user 角色      用户说的话
    AIMessage             → assistant 角色  AI 的回复

  消息模板类（带 {变量} 占位符，运行时填充）：
    SystemMessagePromptTemplate   → 生成 SystemMessage   角色/规则有动态变量
    HumanMessagePromptTemplate    → 生成 HumanMessage    用户输入有动态变量
    AIMessagePromptTemplate       → 生成 AIMessage       Few-Shot 里模拟回复
    ChatMessagePromptTemplate     → 自定义角色消息       自定义角色名（少用）
    MessagesPlaceholder           → 动态插入多条消息     插入历史对话/动态内容
═══════════════════════════════════════════════════════════════════════


二、为什么要用模板，不直接用 Message？
═══════════════════════════════════════════════════════════════════════
  不用模板：每次手写完整内容，不能复用
    messages = [SystemMessage(content="你是Java架构师"), HumanMessage(content="xxx")]

  用模板：定义一次结构，运行时填不同值（核心价值 = 复用 + 解耦）
    prompt = ChatPromptTemplate.from_messages([
        ("system", "你是一个{role}"),
        ("user", "{question}"),
    ])
    prompt.invoke({"role": "Java架构师", "question": "什么是装饰器？"})
    prompt.invoke({"role": "产品经理", "question": "什么是微服务？"})
═══════════════════════════════════════════════════════════════════════


三、层次关系（类比 Java）
═══════════════════════════════════════════════════════════════════════
  ChatMessagePromptTemplate  → 单条消息模板（像一个 DTO）
  ChatPromptTemplate         → 消息列表编排（像一个 Controller 组装多个 DTO）

  组装方式：
    SystemMessagePromptTemplate ─┐
    HumanMessagePromptTemplate  ─┼→ ChatPromptTemplate → prompt | llm | parser
    AIMessagePromptTemplate     ─┤
    MessagesPlaceholder         ─┘

  Java 类比：
    Message                      = new String("固定内容")
    MessagePromptTemplate        = String.format("你是%s", role)
    SystemMessagePromptTemplate  = @RequestHeader 系统配置
    HumanMessagePromptTemplate   = @RequestBody 用户输入
    AIMessagePromptTemplate      = 模拟响应（Few-Shot 示例）
    ChatPromptTemplate           = Controller 组装所有消息
═══════════════════════════════════════════════════════════════════════


四、本文件各模式在生产中的使用频率
═══════════════════════════════════════════════════════════════════════
  模式                        频率    生产场景
  ─────────────────────────────────────────────────────────────────
  可复用 System 模板           高频    多租户 SaaS：不同客户不同角色设定
                                      例：办公 SaaS 给文档客户和表格客户不同 system prompt
  不同场景组合                 高频    同一 AI 能力接不同业务线
                                      例：客服用一套 prompt、数据分析用另一套
  Few-Shot 工厂               中频    结构化输出：让模型输出固定 JSON/SQL
                                      不同业务用不同示例但共享工厂函数
  动态组装（Builder）          最高频  RAG 知识库 = 典型动态组装：
                                        有文档 → 插入 context；没有 → 不插入
                                      多轮对话 = 动态插入 history
  ─────────────────────────────────────────────────────────────────
  不常用：
  ChatMessagePromptTemplate   很少    99% 用 system/user/assistant 够了
  过度嵌套模板                 避免    生产追求简单可维护
═══════════════════════════════════════════════════════════════════════


五、Q&A
═══════════════════════════════════════════════════════════════════════
  Q: 这些模式实际开发中真的会用到吗？
  A: 核心两个（模板复用 + 动态组装）是生产必备。
     做 RAG 知识库问答、多轮对话、多租户系统都离不开。
     动态组装的本质就是：根据运行时条件决定给大模型看什么消息。

  Q: demo_dynamic_assembly 里的 if context / if history 是什么？
  A: 根据参数有无决定是否加消息。Python 的 if context: 等价于 Java 的
     if (context != null && !context.isEmpty())
     None、""、[] 在 Python 中都视为 False。
═══════════════════════════════════════════════════════════════════════


运行：uv run python practice/02_tools_agent/03_prompt_reuse_test.py
"""

from config import get_gateway_llm
from langchain_core.prompts import (
    ChatPromptTemplate,
    ChatMessagePromptTemplate,
    SystemMessagePromptTemplate,
    HumanMessagePromptTemplate,
    AIMessagePromptTemplate,
)
from langchain_core.output_parsers import StrOutputParser

llm = get_gateway_llm()


# ============================================================
# 1. ChatMessagePromptTemplate 基础：单条消息模板
# ============================================================
def demo_message_templates():
    """
    每种角色都有对应的 MessagePromptTemplate，
    它们本质上就是 "带变量的消息"。
    """
    print("=== 1. 单条消息模板 ===")
    # → === 1. 单条消息模板 ===

    # 方式一：用具体类型（推荐，语义清晰）
    system_tpl = SystemMessagePromptTemplate.from_template(
        "你是一个 {domain} 领域的专家，使用 {language} 回答。"
    )
    user_tpl = HumanMessagePromptTemplate.from_template(
        "请解释 {concept}"
    )

    # 方式二：用通用类（灵活，可自定义角色）
    custom_tpl = ChatMessagePromptTemplate.from_template(
        role="assistant",
        template="好的，我来用 {language} 解释 {concept}：",
    )

    # 看看填充后变成什么
    system_msg = system_tpl.format(domain="大数据", language="中文")
    user_msg = user_tpl.format(concept="Spark Shuffle")
    custom_msg = custom_tpl.format(language="中文", concept="Spark Shuffle")

    print(f"System: {system_msg}")
    print(f"User:   {user_msg}")
    print(f"Custom: {custom_msg}")
    # 预期输出 ↓
    # System: content='你是一个 大数据 领域的专家，使用 中文 回答。' additional_kwargs={} response_metadata={}
    # User:   content='请解释 Spark Shuffle' additional_kwargs={} response_metadata={}
    # Custom: content='好的，我来用 中文 解释 Spark Shuffle：' additional_kwargs={} response_metadata={} role='assistant'
    print()
    # → （空行）



def test(): 

    HumanMessagePromptTemplate.from_template(
        "请解释 {concept}",
    )

    SystemMessagePromptTemplate.from_template(
        "你是一个 {domain} 领域的专家，使用 {language} 回答。",
    )

    

    ChatMessagePromptTemplate.from_template(
        role="assistant",
        template="好的，我来用 {language} 解释 {concept}：",
    )

# ============================================================
# 2. 模板复用：同一套消息模板，不同场景组合
# ============================================================

# 定义可复用的消息模板（相当于公共组件）
EXPERT_SYSTEM = SystemMessagePromptTemplate.from_template(
    "你是一个 {domain} 领域的资深专家。\n"
    "回答要求：{requirements}"
)

EXPLAIN_REQUEST = HumanMessagePromptTemplate.from_template(
    "请解释以下概念：{concept}\n"
    "并给出一个实际应用场景。"
)

COMPARE_REQUEST = HumanMessagePromptTemplate.from_template(
    "请对比 {item_a} 和 {item_b} 的区别，用表格形式呈现。"
)

CODE_REVIEW_REQUEST = HumanMessagePromptTemplate.from_template(
    "请审查以下代码并给出改进建议：\n```{lang}\n{code}\n```"
)


def demo_reuse_explain():
    """场景 A：概念解释"""
    print("=== 2a. 复用模板 - 概念解释 ===")
    # → === 2a. 复用模板 - 概念解释 ===

    # 用相同的 EXPERT_SYSTEM + EXPLAIN_REQUEST 组合
    prompt = ChatPromptTemplate.from_messages([EXPERT_SYSTEM, EXPLAIN_REQUEST])
    chain = prompt | llm | StrOutputParser()

    result = chain.invoke({
        "domain": "大数据",
        "requirements": "简洁明了，多用类比",
        "concept": "Flink 的 Checkpoint 机制",
    })
    print(result)
    # 预期输出（大模型生成，每次不同）↓
    # Flink 的 Checkpoint 是一种分布式快照机制，周期性把算子状态持久化到外部存储，故障时从快照恢复，保证精确一次语义……
    print()
    # → （空行）


def demo_reuse_compare():
    """场景 B：技术对比（复用同一个 EXPERT_SYSTEM）"""
    print("=== 2b. 复用模板 - 技术对比 ===")
    # → === 2b. 复用模板 - 技术对比 ===

    prompt = ChatPromptTemplate.from_messages([EXPERT_SYSTEM, COMPARE_REQUEST])
    chain = prompt | llm | StrOutputParser()

    result = chain.invoke({
        "domain": "数据库",
        "requirements": "对比要全面，包括性能、适用场景",
        "item_a": "ClickHouse",
        "item_b": "Doris",
    })
    print(result)
    # 预期输出（大模型生成，每次不同）↓
    # | 维度 | ClickHouse | Doris | …（表格对比存储模型、适用场景、性能等）
    print()
    # → （空行）


def demo_reuse_code_review():
    """场景 C：代码审查（复用同一个 EXPERT_SYSTEM）"""
    print("=== 2c. 复用模板 - 代码审查 ===")
    # → === 2c. 复用模板 - 代码审查 ===

    prompt = ChatPromptTemplate.from_messages([EXPERT_SYSTEM, CODE_REVIEW_REQUEST])
    chain = prompt | llm | StrOutputParser()

    result = chain.invoke({
        "domain": "Python 开发",
        "requirements": "指出问题并给出修改后的代码",
        "lang": "python",
        "code": (
            "def get_user(id):\n"
            "    conn = sqlite3.connect('db.sqlite')\n"
            "    cursor = conn.cursor()\n"
            "    cursor.execute(f'SELECT * FROM users WHERE id = {id}')\n"
            "    return cursor.fetchone()"
        ),
    })
    print(result)
    # 预期输出（大模型生成，每次不同）↓
    # 问题：使用 f-string 拼接 SQL 存在注入风险。建议：……（附改写后的参数化示例代码）
    print()
    # → （空行）


# ============================================================
# 3. Few-Shot 模板复用：把示例也模板化
# ============================================================
def demo_few_shot_reuse():
    """
    把 "示例对" 抽象为可复用的消息模板列表，
    不同任务可以共享相同的 Few-Shot 格式。
    """
    print("=== 3. Few-Shot 模板复用 ===")
    # → === 3. Few-Shot 模板复用 ===

    def make_example_pair(user_text: str, assistant_text: str):
        """工厂函数：创建一对 (user, assistant) 消息模板"""
        return [
            HumanMessagePromptTemplate.from_template(user_text, template_format="f-string"),
            AIMessagePromptTemplate.from_template(assistant_text, template_format="f-string"),
        ]

    # 定义 SQL 翻译的示例（可复用）
    sql_examples = [
        *make_example_pair("查询所有用户", "SELECT * FROM users;"),
        *make_example_pair("统计订单总额", "SELECT SUM(amount) FROM orders;"),
    ]

    # 组装完整 Prompt
    system = SystemMessagePromptTemplate.from_template(
        "你是一个 {dialect} SQL 翻译器，把自然语言翻译为 SQL。"
        "只输出 SQL，不要解释。"
    )
    user_question = HumanMessagePromptTemplate.from_template("{question}")

    prompt = ChatPromptTemplate.from_messages([
        system,
        *sql_examples,  # 展开示例对
        user_question,
    ])

    chain = prompt | llm | StrOutputParser()

    # 用不同的 SQL 方言
    for dialect, question in [
        ("MySQL", "查询每个部门人数最多的前 3 个部门"),
        ("PostgreSQL", "查询最近 7 天注册的用户"),
        ("Hive SQL", "查询每天的 UV 和 PV"),
    ]:
        print(f"\n[{dialect}] {question}")
        # → （每轮一行，前缀换行）如：[MySQL] 查询每个部门人数最多的前 3 个部门
        result = chain.invoke({"dialect": dialect, "question": question})
        print(result)
        # 预期输出（大模型生成 SQL，每次不同）↓
        # SELECT department_id, COUNT(*) AS cnt FROM employees GROUP BY department_id ORDER BY cnt DESC LIMIT 3;

    print()
    # → （空行）


# ============================================================
# 4. 动态消息组装：运行时决定消息列表
# ============================================================
def demo_dynamic_assembly():
    """
    动态消息组装 —— 根据运行时条件决定消息列表的内容
    类似 Java 的 Builder 模式：按需拼装，不是写死的。

    组装逻辑：
      build_prompt(domain, question)                    → [system, user]
      build_prompt(domain, question, context="xxx")     → [system, 上下文, user]
      build_prompt(domain, question, history=[...])     → [system, 历史对话..., user]
      build_prompt(domain, question, context, history)  → [system, 上下文, 历史对话..., user]

    if 判断说明：
      if context:  → Python 中 None 和 "" 都是 False，等价于 Java 的
                     if (context != null && !context.isEmpty())
      if history:  → None 和 [] 都是 False，等价于 Java 的
                     if (history != null && !history.isEmpty())
    """
    print("=== 4. 动态消息组装 ===")
    # → === 4. 动态消息组装 ===

    def build_prompt(
        domain: str,
        question: str,
        context: str | None = None,
        history: list[tuple[str, str]] | None = None,
    ) -> ChatPromptTemplate:
        # ① 始终有：system 角色设定
        messages = [
            SystemMessagePromptTemplate.from_template(
                f"你是 {domain} 专家。简洁回答。"
            ),
        ]

        # ② 可选：传了 context 才加参考资料（None/"" 不加）
        if context:
            messages.append(
                SystemMessagePromptTemplate.from_template(
                    f"参考资料：\n{context}"
                )
            )

        # ③ 可选：传了 history 才加历史对话（None/[] 不加）
        if history:
            for user_msg, ai_msg in history:
                messages.append(HumanMessagePromptTemplate.from_template(user_msg, template_format="f-string"))
                messages.append(AIMessagePromptTemplate.from_template(ai_msg, template_format="f-string"))

        # ④ 始终有：当前用户问题
        messages.append(HumanMessagePromptTemplate.from_template("{question}"))
        return ChatPromptTemplate.from_messages(messages)

    # 无上下文、无历史
    prompt1 = build_prompt("大数据", "Kafka 的 ISR 是什么？")
    chain1 = prompt1 | llm | StrOutputParser()
    print("[无上下文] ", chain1.invoke({"question": "Kafka 的 ISR 是什么？"}))
    # 预期输出（大模型生成，每次不同）↓
    # [无上下文]  ISR 是 Kafka 中与 Leader 保持同步的副本集合，用于在 Leader 故障时参与选主……

    # 带上下文
    prompt2 = build_prompt(
        "大数据",
        "ISR 和 OSR 的区别？",
        context="ISR(In-Sync Replicas) 是与 Leader 保持同步的副本集合。"
                "OSR(Out-of-Sync Replicas) 是落后于 Leader 的副本。",
    )
    chain2 = prompt2 | llm | StrOutputParser()
    print("[带上下文] ", chain2.invoke({"question": "ISR 和 OSR 的区别？"}))
    # 预期输出（大模型生成，每次不同）↓
    # [带上下文]  根据参考资料：ISR 是同步副本集，OSR 是落后副本；ISR 可参与选举，OSR 需追赶……

    # 带历史对话
    prompt3 = build_prompt(
        "大数据",
        "那它的 Rebalance 呢？",
        history=[
            ("Kafka 是什么？", "Kafka 是一个分布式消息队列。"),
            ("它有什么特点？", "高吞吐、持久化、分区有序。"),
        ],
    )
    chain3 = prompt3 | llm | StrOutputParser()
    print("[带历史]  ", chain3.invoke({"question": "那它的 Rebalance 呢？"}))
    # 预期输出（大模型生成，每次不同）↓
    # [带历史]  Rebalance 指消费者组内分区重新分配，在成员增减或分区数变化时触发……
    print()
    # → （空行）


if __name__ == "__main__":
 #   demo_message_templates()
 #   demo_reuse_explain()
 #   demo_reuse_compare()
 #   demo_reuse_code_review()
 #   demo_few_shot_reuse()
    demo_dynamic_assembly()
