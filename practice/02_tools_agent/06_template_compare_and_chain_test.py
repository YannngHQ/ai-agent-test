"""
提示词模板对比 + 链式调用大模型 (LCEL)
======================================

Part A：对比所有 PromptTemplate 的区别和适用场景
Part B：LCEL 链式调用（LangChain Expression Language）

LCEL 的核心思想：
  用 "|" 管道符把多个组件串联，数据从左往右流过。
  类似 Java 的 Stream API：list.stream().filter().map().collect()

运行：uv run python practice/02_tools_agent/06_template_compare_and_chain_test.py
"""

from config import get_gateway_llm
from langchain_core.prompts import (
    PromptTemplate,
    ChatPromptTemplate,
    FewShotChatMessagePromptTemplate,
    SystemMessagePromptTemplate,
    HumanMessagePromptTemplate,
    MessagesPlaceholder,
)
from langchain_core.output_parsers import StrOutputParser, JsonOutputParser
from langchain_core.runnables import RunnableParallel, RunnablePassthrough, RunnableLambda
from langchain_core.messages import HumanMessage, SystemMessage

llm = get_gateway_llm()


# ============================================================
# Part A：提示词模板对比
# ============================================================

def demo_template_comparison():
    """
    LangChain 中有多种 PromptTemplate，这里对比它们的区别和适用场景。

    ┌─────────────────────────────┬──────────────────┬─────────────────────────┐
    │ 模板类型                     │ 输出格式          │ 适用场景                │
    ├─────────────────────────────┼──────────────────┼─────────────────────────┤
    │ PromptTemplate              │ 纯字符串          │ 简单文本补全            │
    │ ChatPromptTemplate          │ 消息列表          │ 聊天模型（最常用）      │
    │ SystemMessagePromptTemplate │ 单条System消息    │ 设定AI角色/规则         │
    │ HumanMessagePromptTemplate  │ 单条Human消息     │ 格式化用户输入          │
    │ FewShotChatMessage...       │ 示例消息对列表     │ 少样本学习             │
    │ MessagesPlaceholder         │ 动态消息列表       │ 插入历史对话/动态内容   │
    └─────────────────────────────┴──────────────────┴─────────────────────────┘
    """
    print("=== Part A: 提示词模板对比 ===\n")
    # 预期输出 ↓
    # === Part A: 提示词模板对比 ===
    # （空行）

    # ----- 1. PromptTemplate（最基础，输出纯字符串）-----
    print("[1] PromptTemplate - 纯文本模板")
    # → [1] PromptTemplate - 纯文本模板
    pt = PromptTemplate.from_template("翻译以下中文为英文：{text}")
    print(f"    格式化结果: {pt.format(text='你好世界')}")
    print(f"    输出类型: 纯字符串\n")
    # 预期输出 ↓
    #     格式化结果: 翻译以下中文为英文：你好世界
    #     输出类型: 纯字符串
    # （空行）

    # ----- 2. ChatPromptTemplate（最常用，输出消息列表）-----
    print("[2] ChatPromptTemplate - 聊天消息模板")
    # → [2] ChatPromptTemplate - 聊天消息模板
    cpt = ChatPromptTemplate.from_messages([
        ("system", "你是翻译专家"),
        ("user", "翻译：{text}"),
    ])
    messages = cpt.format_messages(text="你好世界")
    for msg in messages:
        print(f"    {msg.__class__.__name__}: {msg.content}")
    print(f"    输出类型: 消息列表\n")
    # 预期输出 ↓
    #     SystemMessage: 你是翻译专家
    #     HumanMessage: 翻译：你好世界
    #     输出类型: 消息列表
    # （空行）

    # ----- 3. MessagesPlaceholder（动态插入消息）-----
    print("[3] MessagesPlaceholder - 动态消息占位")
    # → [3] MessagesPlaceholder - 动态消息占位
    cpt_with_history = ChatPromptTemplate.from_messages([
        ("system", "你是一个助手"),
        MessagesPlaceholder(variable_name="history"),
        ("user", "{input}"),
    ])
    messages = cpt_with_history.format_messages(
        history=[
            HumanMessage(content="我叫小明"),
            SystemMessage(content="你好小明！有什么可以帮你的？"),
        ],
        input="你还记得我的名字吗？",
    )
    for msg in messages:
        print(f"    {msg.__class__.__name__}: {msg.content}")
    print(f"    场景: 多轮对话中插入历史记录\n")
    # 预期输出 ↓
    #     SystemMessage: 你是一个助手
    #     HumanMessage: 我叫小明
    #     SystemMessage: 你好小明！有什么可以帮你的？
    #     HumanMessage: 你还记得我的名字吗？
    #     场景: 多轮对话中插入历史记录
    # （空行）

    # ----- 4. FewShotChatMessagePromptTemplate -----
    print("[4] FewShotChatMessagePromptTemplate - 少样本")
    # → [4] FewShotChatMessagePromptTemplate - 少样本
    examples = [
        {"q": "1+1", "a": "2"},
        {"q": "2*3", "a": "6"},
    ]
    few_shot = FewShotChatMessagePromptTemplate(
        example_prompt=ChatPromptTemplate.from_messages([
            ("user", "{q}"),
            ("assistant", "{a}"),
        ]),
        examples=examples,
    )
    result_messages = few_shot.format_messages()
    for msg in result_messages:
        print(f"    {msg.__class__.__name__}: {msg.content}")
    print(f"    场景: 教模型输出特定格式\n")
    # 预期输出 ↓
    #     HumanMessage: 1+1
    #     AIMessage: 2
    #     HumanMessage: 2*3
    #     AIMessage: 6
    #     场景: 教模型输出特定格式
    # （空行）


# ============================================================
# Part B：LCEL 链式调用
# ============================================================

# ----- B1. 最简单的链 -----
def demo_simple_chain():
    """
    prompt | llm | parser

    数据流向：
      dict → prompt(格式化) → messages → llm(推理) → AIMessage → parser(提取) → str
    """
    print("=== B1. 简单链 ===")
    # → === B1. 简单链 ===
    chain = (
        ChatPromptTemplate.from_template("用一句话解释{concept}")
        | llm
        | StrOutputParser()
    )
    print(chain.invoke({"concept": "HDFS"}))
    # 预期输出（大模型生成，每次不同）↓
    # HDFS 是 Hadoop 的分布式文件系统，适合存海量数据并按块多副本容错。
    print()
    # → （空行）


# ----- B2. 多步链：第一个 LLM 的输出作为第二个的输入 -----
def demo_sequential_chain():
    """
    链 A 生成内容 → 链 B 翻译 → 链 C 优化

    类似 Java Stream：
      data.stream()
          .map(generateContent)
          .map(translate)
          .map(polish)
    """
    print("=== B2. 多步链（串行）===")
    # → === B2. 多步链（串行）===

    # 步骤1：生成技术概念解释
    step1 = (
        ChatPromptTemplate.from_template("用 3 句话解释什么是 {concept}，面向初学者。")
        | llm
        | StrOutputParser()
    )

    # 步骤2：翻译为英文
    step2 = (
        ChatPromptTemplate.from_template("把以下中文翻译为英文：\n{text}")
        | llm
        | StrOutputParser()
    )

    # 步骤3：润色
    step3 = (
        ChatPromptTemplate.from_template(
            "Polish the following English text to make it more professional:\n{text}"
        )
        | llm
        | StrOutputParser()
    )

    # 串联：手动传递
    result1 = step1.invoke({"concept": "Spark"})
    print(f"  步骤1(生成): {result1}")
    # 预期输出（大模型生成，每次不同）↓
    #   步骤1(生成): Spark 是分布式计算引擎……（约 3 句中文）

    result2 = step2.invoke({"text": result1})
    print(f"  步骤2(翻译): {result2}")
    # 预期输出（大模型生成，每次不同）↓
    #   步骤2(翻译): Spark is a distributed ...（对应步骤1的英文译文）

    result3 = step3.invoke({"text": result2})
    print(f"  步骤3(润色): {result3}")
    # 预期输出（大模型生成，每次不同）↓
    #   步骤3(润色): Spark is a unified analytics engine ...（更正式的英文）
    print()
    # → （空行）


# ----- B3. 用 RunnableLambda 在链中插入自定义逻辑 -----
def demo_chain_with_lambda():
    """
    在 LLM 调用之间插入 Python 函数处理中间结果。
    RunnableLambda 就是把普通函数变成可以放进链里的组件。
    """
    print("=== B3. 链中插入自定义逻辑 ===")
    # → === B3. 链中插入自定义逻辑 ===

    def add_context(input_dict: dict) -> dict:
        """自定义函数：根据 topic 自动添加上下文信息"""
        topic = input_dict["topic"]
        context_map = {
            "Kafka": "分布式消息队列，LinkedIn 开源",
            "Spark": "分布式计算引擎，UC Berkeley 开源",
            "Flink": "流批一体计算引擎，Apache 开源",
        }
        input_dict["context"] = context_map.get(topic, "无额外上下文")
        return input_dict

    def post_process(text: str) -> str:
        """自定义函数：后处理 LLM 输出"""
        return f"📝 {text.strip()}\n{'─' * 40}"

    chain = (
        RunnableLambda(add_context)  # 前处理
        | ChatPromptTemplate.from_template(
            "背景：{context}\n请用通俗语言解释 {topic} 的核心原理，50字以内。"
        )
        | llm
        | StrOutputParser()
        | RunnableLambda(post_process)  # 后处理
    )

    # 每轮一行；含 post_process 加的「📝」前缀与分隔线；正文为大模型生成，每次不同
    # 预期输出（大模型生成，每次不同）↓
    #   📝 Kafka 是分布式消息队列……
    #   ────────────────────────────────────────
    for topic in ["Kafka", "Spark", "Flink"]:
        result = chain.invoke({"topic": topic})
        print(f"  {result}")
        # →   📝 … \n   ────────────────────────────────────────（见循环前说明）
    print()
    # → （空行）


# ----- B4. 并行链：多个 LLM 调用同时执行 -----
def demo_parallel_chain():
    """
    RunnableParallel：多个链同时执行，结果合并。
    类似 Java 的 CompletableFuture.allOf()
    """
    print("=== B4. 并行链 ===")
    # → === B4. 并行链 ===

    topic = "Redis"

    # 三个不同视角的分析链
    analysis = RunnableParallel(
        definition=ChatPromptTemplate.from_template(
            "一句话定义 {topic}"
        ) | llm | StrOutputParser(),

        pros_cons=ChatPromptTemplate.from_template(
            "列出 {topic} 的 2 个优点和 2 个缺点，每项一句话"
        ) | llm | StrOutputParser(),

        use_case=ChatPromptTemplate.from_template(
            "给出 {topic} 在大数据场景的一个典型使用案例，50字以内"
        ) | llm | StrOutputParser(),
    )

    result = analysis.invoke({"topic": topic})
    print(f"  定义:     {result['definition']}")
    print(f"  优缺点:   {result['pros_cons']}")
    print(f"  使用场景: {result['use_case']}")
    # 预期输出（三路并行均为大模型生成，每次不同）↓
    #   定义:     Redis 是内存键值数据库……
    #   优缺点:   优点：…… 缺点：……
    #   使用场景: 常用作缓存与会话存储……
    print()
    # → （空行）


# ----- B5. 分支链：根据条件走不同路径 -----
def demo_branch_chain():
    """
    根据输入条件选择不同的处理链。
    类似 Java 的 if-else 或 Strategy 模式。
    """
    print("=== B5. 分支链 ===")
    # → === B5. 分支链 ===

    # 不同难度的解释链
    beginner_chain = (
        ChatPromptTemplate.from_template(
            "用最简单的语言，像给小学生讲一样解释 {topic}，30字以内"
        )
        | llm
        | StrOutputParser()
    )

    expert_chain = (
        ChatPromptTemplate.from_template(
            "从底层原理角度深入分析 {topic}，可以使用专业术语"
        )
        | llm
        | StrOutputParser()
    )

    def route(input_dict: dict) -> str:
        """根据 level 选择不同的链"""
        if input_dict.get("level") == "beginner":
            return beginner_chain.invoke(input_dict)
        else:
            return expert_chain.invoke(input_dict)

    routing_chain = RunnableLambda(route)

    print("  [初学者版]")
    # →   [初学者版]
    print(f"  {routing_chain.invoke({'topic': 'HashMap', 'level': 'beginner'})}")
    # 预期输出（大模型生成，每次不同）↓
    #   HashMap 像一本带目录的字典，按名字快速找到东西。
    print("  [专家版]")
    # →   [专家版]
    print(f"  {routing_chain.invoke({'topic': 'HashMap', 'level': 'expert'})}")
    # 预期输出（大模型生成，每次不同）↓
    #   基于数组+链表/红黑树，hash 定位桶，冲突时链地址法……
    print()
    # → （空行）


# ----- B6. 完整实战：多步链 + 并行 + 后处理 -----
def demo_full_chain():
    """
    实战场景：技术选型分析器

    输入一个技术名称 → 并行获取多个维度分析 → 汇总成最终报告
    """
    print("=== B6. 实战：技术选型分析器 ===")
    # → === B6. 实战：技术选型分析器 ===

    # 并行分析
    multi_analysis = RunnableParallel(
        overview=ChatPromptTemplate.from_template(
            "一句话概括 {tech} 是什么"
        ) | llm | StrOutputParser(),

        strengths=ChatPromptTemplate.from_template(
            "列出 {tech} 最突出的 3 个优势，每个一句话"
        ) | llm | StrOutputParser(),

        risks=ChatPromptTemplate.from_template(
            "列出使用 {tech} 的 2 个主要风险或注意事项"
        ) | llm | StrOutputParser(),

        alternatives=ChatPromptTemplate.from_template(
            "列出 {tech} 的 2 个主要替代方案，各一句话对比"
        ) | llm | StrOutputParser(),
    )

    # 汇总链：把并行结果整合成最终报告
    summary_chain = (
        ChatPromptTemplate.from_template(
            "请根据以下分析，生成一份简洁的技术选型报告：\n\n"
            "【概述】{overview}\n\n"
            "【优势】{strengths}\n\n"
            "【风险】{risks}\n\n"
            "【替代方案】{alternatives}\n\n"
            "请用 Markdown 格式输出，包含结论和建议。"
        )
        | llm
        | StrOutputParser()
    )

    # 执行
    tech = "ClickHouse"

    # 第一步：并行分析
    analysis_result = multi_analysis.invoke({"tech": tech})
    print(f"  ✓ 并行分析完成，获得 {len(analysis_result)} 个维度")
    # →   ✓ 并行分析完成，获得 4 个维度

    # 第二步：汇总
    report = summary_chain.invoke(analysis_result)
    print(f"\n{report}")
    # 预期输出（最终报告为大模型生成 Markdown，每次不同）↓
    # （空行）
    # ## ClickHouse 技术选型报告
    # ……


if __name__ == "__main__":
    # Part A
    demo_template_comparison()

    # Part B
    demo_simple_chain()
    demo_sequential_chain()
    demo_chain_with_lambda()
    demo_parallel_chain()
    demo_branch_chain()
    demo_full_chain()
