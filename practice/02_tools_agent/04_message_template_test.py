"""
每种 MessagePromptTemplate 的具体用法（实战示例）
=================================================

前置知识在 03_prompt_reuse_test.py 的头注释里（消息体系总览、为什么用模板、Java 类比）。
这个文件专注于每种模板的**具体写法和实战场景**：

  1. SystemMessagePromptTemplate  → 设定 AI 角色和行为规则
  2. HumanMessagePromptTemplate   → 用户消息格式化（简单 + 结构化）
  3. AIMessagePromptTemplate      → Few-Shot 里模拟 AI 回复（日志分析器）
  4. 三者组合                      → Prompt 工厂模式

运行：uv run python practice/02_tools_agent/04_message_template_test.py
"""

from config import get_gateway_llm
from langchain_core.prompts import (
    ChatPromptTemplate,
    SystemMessagePromptTemplate,
    HumanMessagePromptTemplate,
    AIMessagePromptTemplate,
)
from langchain_core.output_parsers import StrOutputParser

llm = get_gateway_llm()


# ============================================================
# 1. SystemMessagePromptTemplate：设定 AI 角色和行为规则
# ============================================================
def demo_system_template():
    """
    SystemMessage 是发给模型的"隐藏指令"，用户看不到，但会影响模型行为。
    用 SystemMessagePromptTemplate 可以把这个指令模板化。
    """
    print("=== 1. SystemMessagePromptTemplate ===")

    # 方式一：from_template（最常用）
    system_tpl = SystemMessagePromptTemplate.from_template(
        "你是 {company} 的 {role}。\n"
        "回答规则：\n"
        "1. 使用 {language} 回答\n"
        "2. 每次回答不超过 {max_words} 字\n"
        "3. {extra_rule}"
    )

    # 格式化看看效果（不调大模型，只看模板填充结果）
    formatted = system_tpl.format(
        company="示拓办公",
        role="技术支持专家",
        language="中文",
        max_words="100",
        extra_rule="遇到不确定的问题要说'我不确定'",
    )
    print(f"格式化后的 SystemMessage:\n{formatted}\n")
    # 预期输出 ↓
    # content='你是 示拓办公 的 技术支持专家。\n回答规则：\n1. 使用 中文 回答\n
    #          2. 每次回答不超过 100 字\n3. 遇到不确定的问题要说'我不确定''

    # 实际使用：组合成 ChatPromptTemplate → 调大模型
    prompt = ChatPromptTemplate.from_messages([
        system_tpl,
        HumanMessagePromptTemplate.from_template("{question}"),
    ])

    chain = prompt | llm | StrOutputParser()
    result = chain.invoke({
        "company": "示拓办公",
        "role": "技术支持专家",
        "language": "中文",
        "max_words": "100",
        "extra_rule": "遇到不确定的问题要说'我不确定'",
        "question": "电子表格怎么做数据透视表？",
    })
    print(f"AI 回复：{result}\n")
    # 预期输出（大模型生成，每次不同）↓
    # AI 回复：在电子表格中，选中数据区域，点击"插入"→"数据透视表"，
    #         选择放置位置后，将字段拖到行、列、值区域即可。


# ============================================================
# 2. HumanMessagePromptTemplate：用户消息模板化
# ============================================================
def demo_human_template():
    """
    HumanMessage 是用户发送的消息。
    模板化后可以统一格式、自动填充上下文。
    """
    print("=== 2. HumanMessagePromptTemplate ===")

    # 简单模板
    simple_tpl = HumanMessagePromptTemplate.from_template(
        "请翻译以下内容为 {target_lang}：\n{text}"
    )

    # 复杂模板：带结构化输入
    structured_tpl = HumanMessagePromptTemplate.from_template(
        "任务：{task}\n"
        "输入数据：\n{data}\n"
        "要求：\n{requirements}\n"
        "输出格式：{output_format}"
    )

    # 用简单模板
    prompt1 = ChatPromptTemplate.from_messages([
        ("system", "你是一个专业翻译。"),
        simple_tpl,
    ])
    chain1 = prompt1 | llm | StrOutputParser()
    print("[简单模板]")
    print(chain1.invoke({
        "target_lang": "英文",
        "text": "大数据技术在企业数字化转型中扮演着关键角色",
    }))
    # 预期输出 ↓
    # Big data technology plays a key role in enterprise digital transformation.

    # 用结构化模板
    prompt2 = ChatPromptTemplate.from_messages([
        ("system", "你是一个数据分析师。"),
        structured_tpl,
    ])
    chain2 = prompt2 | llm | StrOutputParser()
    print("\n[结构化模板]")
    print(chain2.invoke({
        "task": "分析销售数据趋势",
        "data": "1月: 100万, 2月: 120万, 3月: 95万, 4月: 150万",
        "requirements": "找出趋势和异常点",
        "output_format": "用表格 + 一段总结",
    }))
    # 预期输出 ↓
    # | 月份 | 销售额 | 环比变化 |
    # |------|--------|---------|
    # | 1月  | 100万  |   -     |
    # | 2月  | 120万  | +20%    |
    # | 3月  |  95万  | -20.8%  |
    # | 4月  | 150万  | +57.9%  |
    # 总结：整体呈上升趋势，3月出现异常下跌，4月强势反弹...
    print()


# ============================================================
# 3. AIMessagePromptTemplate：模拟 AI 回复（Few-Shot 核心）
# ============================================================
def demo_ai_template():
    """
    AIMessagePromptTemplate 模拟 AI 的历史回复。
    配合 HumanMessagePromptTemplate 形成"示例对"，教模型输出格式。
    """
    print("=== 3. AIMessagePromptTemplate (Few-Shot) ===")

    # 定义一个 "输入→输出" 的示例格式
    example_user = HumanMessagePromptTemplate.from_template(
        "{input}", template_format="f-string"
    )
    example_ai = AIMessagePromptTemplate.from_template(
        "{output}", template_format="f-string"
    )

    # 日志级别分类器
    prompt = ChatPromptTemplate.from_messages([
        ("system", "你是一个日志分析器。分析日志并返回 JSON 格式结果。"),
        # 示例 1
        HumanMessagePromptTemplate.from_template(
            "2024-01-15 10:30:22 ERROR: Connection timeout to db-master",
            template_format="f-string",
        ),
        AIMessagePromptTemplate.from_template(
            '{{"level": "ERROR", "category": "数据库", "action": "检查网络和数据库状态"}}',
            template_format="f-string",
        ),
        # 示例 2
        HumanMessagePromptTemplate.from_template(
            "2024-01-15 10:31:05 WARN: Memory usage at 85%",
            template_format="f-string",
        ),
        AIMessagePromptTemplate.from_template(
            '{{"level": "WARN", "category": "资源", "action": "监控内存，考虑扩容"}}',
            template_format="f-string",
        ),
        # 真正的问题
        HumanMessagePromptTemplate.from_template("{log_line}"),
    ])

    chain = prompt | llm | StrOutputParser()

    test_logs = [
        "2024-01-15 11:00:00 ERROR: OutOfMemoryError in TaskManager-3",
        "2024-01-15 11:05:00 INFO: Checkpoint completed in 2.3s",
        "2024-01-15 11:10:00 WARN: Kafka consumer lag > 10000 on topic orders",
    ]

    for log in test_logs:
        print(f"\n输入: {log}")
        result = chain.invoke({"log_line": log})
        print(f"输出: {result}")
    # 预期输出（模型会模仿示例的 JSON 格式）↓
    #   输入: 2024-01-15 11:00:00 ERROR: OutOfMemoryError in TaskManager-3
    #   输出: {"level": "ERROR", "category": "JVM", "action": "增大堆内存或排查内存泄漏"}
    #
    #   输入: 2024-01-15 11:05:00 INFO: Checkpoint completed in 2.3s
    #   输出: {"level": "INFO", "category": "系统", "action": "正常运行，无需处理"}
    #
    #   输入: 2024-01-15 11:10:00 WARN: Kafka consumer lag > 10000 on topic orders
    #   输出: {"level": "WARN", "category": "消息队列", "action": "检查消费者处理速度，考虑扩容"}

    print()


# ============================================================
# 4. 三者组合：完整的可复用 Prompt 工厂
# ============================================================
def demo_prompt_factory():
    """
    实际项目中，把常用的 Prompt 封装成工厂函数。
    类似 Java 的 Factory Pattern。
    """
    print("=== 4. Prompt 工厂模式 ===")

    def create_analysis_prompt(
        analyst_type: str,
        output_sections: list[str],
    ) -> ChatPromptTemplate:
        """
        创建分析类 Prompt 的工厂。
        analyst_type: 分析师角色
        output_sections: 要求输出哪些章节
        """
        sections_text = "\n".join(f"  - {s}" for s in output_sections)

        return ChatPromptTemplate.from_messages([
            SystemMessagePromptTemplate.from_template(
                f"你是一个{analyst_type}。\n"
                f"输出必须包含以下章节：\n{sections_text}"
            ),
            HumanMessagePromptTemplate.from_template(
                "请分析：{topic}"
            ),
        ])

    # 用工厂创建不同类型的分析 Prompt
    tech_prompt = create_analysis_prompt(
        analyst_type="技术分析师",
        output_sections=["技术概述", "优缺点", "适用场景", "学习建议"],
    )

    biz_prompt = create_analysis_prompt(
        analyst_type="业务分析师",
        output_sections=["业务价值", "成本估算", "风险评估", "实施建议"],
    )

    # 同一个问题，不同视角
    question = {"topic": "企业引入 AI Agent 技术"}

    print("[技术视角]")
    tech_chain = tech_prompt | llm | StrOutputParser()
    print(tech_chain.invoke(question))
    # 预期输出 ↓
    # ## 技术概述
    # AI Agent 是能够自主推理、使用工具完成任务的智能体...
    # ## 优缺点
    # 优点：自动化程度高...  缺点：调试困难...
    # ## 适用场景
    # 客服自动化、数据分析、代码生成...
    # ## 学习建议
    # 先学 LangChain 基础，再学 LangGraph...

    print("\n[业务视角]")
    biz_chain = biz_prompt | llm | StrOutputParser()
    print(biz_chain.invoke(question))
    # 预期输出 ↓
    # ## 业务价值
    # 降低人工成本 30-50%，提升响应速度...
    # ## 成本估算
    # API 调用费 + 开发人力 + 运维成本...
    # ## 风险评估
    # 模型幻觉、数据安全、合规性...
    # ## 实施建议
    # 从低风险场景试点，逐步推广...
    print()


if __name__ == "__main__":
    demo_system_template()
    demo_human_template()
    demo_ai_template()
    demo_prompt_factory()
