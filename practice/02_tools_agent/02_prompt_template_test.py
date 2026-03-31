"""
ChatPromptTemplate 使用示例
============================

ChatPromptTemplate 的作用：把提示词模板化，运行时动态填入变量。
就像 Java 的 String.format() 或 MessageFormat，只不过是给大模型用的。


一、两种调用模式对比
═══════════════════════════════════════════════════════════════════════
                    管道模式                    手动格式化模式
                    chain = prompt | llm        msgs = prompt.format_xxx
───────────────────────────────────────────────────────────────────────
  格式化            Chain 自动做                你手动调 format
  invoke 传什么     变量字典 {"k": "v"}         消息列表 [Message, ...]
  灵活性            固定流水线                  可中途改消息、换模型
  可扩展性          后面可接 | parser            需要自己处理输出
  生产推荐          ✅ 标准做法(90%场景)         调试/对比/动态场景
═══════════════════════════════════════════════════════════════════════

  生产中一般用管道模式（简洁、可扩展）。
  手动格式化用于：调试看中间结果、对比多个模型、动态修改消息。


二、管道中每个组件的作用（数据流向）
═══════════════════════════════════════════════════════════════════════
  chain = prompt | llm | StrOutputParser()

  {"question": "你好"}                     ← 你传入的变量字典
       ↓  prompt
  [SystemMessage, HumanMessage]            ← prompt 格式化为消息列表
       ↓  llm
  AIMessage(content="你好，我是AI助手")     ← LLM 返回 AI 消息对象
       ↓  StrOutputParser()
  "你好，我是AI助手"                        ← 提取 .content 变成纯字符串
═══════════════════════════════════════════════════════════════════════

  不加 StrOutputParser:  result 是 AIMessage 对象，需要 result.content
  加了 StrOutputParser:  result 直接就是 str，后续处理更方便


三、常用输出解析器
═══════════════════════════════════════════════════════════════════════
  StrOutputParser       → str          提取纯文本，最常用
  JsonOutputParser      → dict         让模型输出 JSON 并自动解析
  PydanticOutputParser  → Pydantic对象  让模型输出结构化数据并校验
═══════════════════════════════════════════════════════════════════════


四、格式化方法一览（不调大模型，只看模板填充结果）
═══════════════════════════════════════════════════════════════════════
  prompt.format_messages(...)  → list[Message]     消息对象列表（最常用）
  prompt.format_prompt(...)    → ChatPromptValue   可转消息列表或字符串
  prompt.format(...)           → str               纯字符串
  prompt.invoke(...)           → ChatPromptValue   LCEL 风格，同 format_prompt
═══════════════════════════════════════════════════════════════════════


五、练习文件中的「预期输出」注释（Q&A）
═══════════════════════════════════════════════════════════════════════
  Q: print / 模板格式化 后面的「预期输出」怎么写？
  A: 一律用 # 注释。多行样例前写一行「# 预期输出 ↓」再逐行写终端里会出现的文字。
     不调 LLM、结果确定时（如 format_messages）应写与当前库版本一致的精确输出。
     经过 LLM 时写「# 预期输出（大模型生成，每次不同）↓」并给一条真实口吻的示例即可。
═══════════════════════════════════════════════════════════════════════


运行：uv run python practice/02_tools_agent/02_prompt_template_test.py
"""

from langchain_core.prompts import ChatPromptTemplate
from config import get_gateway_llm

llm = get_gateway_llm()



# ============================================================
# 1. 基础用法：简单的变量替换
# ============================================================
def demo_basic():
    print("=== 1. 基础模板 ===")
    # 预期输出 ↓
    # === 1. 基础模板 ===

    # 定义模板，{topic} 是占位符
    prompt = ChatPromptTemplate.from_template(
        "请用通俗易懂的语言，3 句话以内解释什么是 {topic}"
    )

    # 用 | 管道符连接 prompt 和 llm，组成一个 Chain
    chain = prompt | llm

    # 调用时传入变量
    response = chain.invoke({"topic": "MapReduce"})
    print(response.content)
    # 预期输出（大模型生成，每次不同）↓
    # MapReduce 是一种分布式计算框架，把大任务拆成 map/shuffle/reduce……
    print()
    # 预期输出 ↓
    # （空行）


# ============================================================
# 2. 带 System 角色的模板
# ============================================================
def demo_with_system():
    print("=== 2. System + User 模板 ===")
    # 预期输出 ↓
    # === 2. System + User 模板 ===

    prompt = ChatPromptTemplate.from_messages([
        ("system", "你是一个 {role}，回答时要 {style}。"),
        ("user", "{question}"),
    ])

    chain = prompt | llm

    # 一次传入所有变量
    response = chain.invoke({
        "role": "资深 Java 架构师",
        "style": "简洁明了，多用 Java 类比",
        "question": "Python 的装饰器相当于 Java 的什么？",
    })
    print(response.content)
    # 预期输出（大模型生成，每次不同）↓
    # 可类比为 AOP 注解、拦截器链或包装 InvocationHandler……（带 Java 类比的一句/多句说明）
    print()
    # 预期输出 ↓
    # （空行）


# ============================================================
# 3. 多轮对话模板（模拟 Few-Shot）
# ============================================================
def demo_few_shot():
    print("=== 3. Few-Shot 示例模板 ===")
    # 预期输出 ↓
    # === 3. Few-Shot 示例模板 ===

    prompt = ChatPromptTemplate.from_messages([
        ("system", "你是一个 SQL 翻译器，把自然语言转成 SQL。"),
        # 给几个示例，让模型学会格式
        ("user", "查询所有用户"),
        ("assistant", "SELECT * FROM users;"),
        ("user", "查询年龄大于 18 的用户数量"),
        ("assistant", "SELECT COUNT(*) FROM users WHERE age > 18;"),
        # 这是真正的问题
        ("user", "{question}"),
    ])

    chain = prompt | llm

    response = chain.invoke({"question": "查询每个部门的平均薪资，按薪资从高到低排列"})
    print(response.content)
    # 预期输出（大模型生成，每次不同）↓
    # SELECT dept_id, AVG(salary) AS avg_salary FROM employees GROUP BY dept_id ORDER BY avg_salary DESC;
    print()
    # 预期输出 ↓
    # （空行）


# ============================================================
# 4. 带输出解析的完整 Chain
#
#    数据流向：
#    {"language":"Python", "code":"..."} → prompt → [messages] → llm → AIMessage → StrOutputParser → str
#
#    不加 StrOutputParser: chain.invoke() 返回 AIMessage，要 .content 取文本
#    加了 StrOutputParser: chain.invoke() 直接返回 str
# ============================================================
def demo_with_parser():
    print("=== 4. 模板 + 输出解析 ===")
    # 预期输出 ↓
    # === 4. 模板 + 输出解析 ===

    from langchain_core.output_parsers import StrOutputParser

    prompt = ChatPromptTemplate.from_messages([
        ("system", "你是一个代码审查专家。针对用户的代码，给出改进建议。"
                   "回复格式：\n问题：xxx\n建议：xxx\n改进代码：xxx"),
        ("user", "请审查以下 {language} 代码：\n```\n{code}\n```"),
    ])

    chain = prompt | llm | StrOutputParser()

    result = chain.invoke({
        "language": "Python",
        "code": "def add(a,b):\n  return a+b\nresult = add('1', 2)",
    })
    print(type(result))  # <class 'str'>，不是 AIMessage
    # 预期输出 ↓
    # <class 'str'>
    print(result)
    # 预期输出（大模型生成，每次不同；格式按 system 要求分「问题/建议/改进代码」）↓
    # 问题：用 + 拼接 str 与 int …
    # 建议：改为 int(a)+int(b) 或 …
    # 改进代码：…
    print()
    # 预期输出 ↓
    # （空行）


# ============================================================
# 5. 流式输出
# ============================================================
def demo_stream():
    print("=== 5. 模板 + 流式输出 ===")
    # 预期输出 ↓
    # === 5. 模板 + 流式输出 ===

    prompt = ChatPromptTemplate.from_messages([
        ("system", "你是一个技术博客作者。"),
        ("user", "写一段关于 {topic} 的简短介绍，100 字以内。"),
    ])

    chain = prompt | llm

    # stream 也是直接用
    for chunk in chain.stream({"topic": "LangChain"}):
        print(chunk.content, end="", flush=True)
    print("\n")
    # 预期输出（大模型流式生成，每次不同）↓
    # LangChain 是用于构建 LLM 应用的框架……（多 chunk 拼成一段后换行）


def test_format_only():
    """只格式化模板、不调用大模型，查看填充后的内容"""
    print("=== 纯格式化（不调大模型）===\n")
    # 预期输出 ↓（与当前 langchain-core 行为一致，确定性）
    # === 纯格式化（不调大模型）===
    # （空行）

    # --- 1. format_messages() → 返回 Message 对象列表 ---
    prompt = ChatPromptTemplate.from_messages([
        ("system", "你是一个 {role}，回答时要 {style}。"),
        ("user", "{question}"),
    ])

    messages = prompt.format_messages(
        role="资深 Java 架构师",
        style="简洁明了",
        question="Python 的装饰器是什么？",
    )
    print("[format_messages] 返回 Message 列表:")
    # 预期输出 ↓
    # [format_messages] 返回 Message 列表:
    for msg in messages:
        print(f"  {msg.__class__.__name__}: {msg.content}")
    # 预期输出 ↓
    #   SystemMessage: 你是一个 资深 Java 架构师，回答时要 简洁明了。
    #   HumanMessage: Python 的装饰器是什么？

    # --- 2. format_prompt() → 返回 ChatPromptValue ---
    prompt_value = prompt.format_prompt(
        role="数据工程师",
        style="用大数据类比",
        question="什么是 Agent？",
    )
    print(f"\n[format_prompt] 返回 ChatPromptValue:")
    print(f"  类型: {type(prompt_value).__name__}")
    print(f"  消息列表: {prompt_value.to_messages()}")
    print(f"  纯字符串: {prompt_value.to_string()}")
    # 预期输出 ↓
    # （空行）[format_prompt] 返回 ChatPromptValue:
    #   类型: ChatPromptValue
    #   消息列表: [SystemMessage(content='你是一个 数据工程师，回答时要 用大数据类比。', additional_kwargs={}, response_metadata={}), HumanMessage(content='什么是 Agent？', additional_kwargs={}, response_metadata={})]
    #   纯字符串: System: 你是一个 数据工程师，回答时要 用大数据类比。
    # Human: 什么是 Agent？

    # --- 3. format() → 直接返回字符串 ---
    text = prompt.format(
        role="产品经理",
        style="通俗易懂",
        question="什么是 LLM？",
    )
    print(f"\n[format] 返回纯字符串:")
    print(text)
    # 预期输出 ↓
    # （空行）[format] 返回纯字符串:
    # System: 你是一个 产品经理，回答时要 通俗易懂。
    # Human: 什么是 LLM？

    # --- 4. 简单模板的格式化 ---
    from langchain_core.prompts import PromptTemplate
    simple = PromptTemplate.from_template(
        "请用 {language} 写一个 {function} 的函数"
    )
    result = simple.format(language="Python", function="快速排序")
    print(f"\n[PromptTemplate.format]:")
    print(f"  {result}")
    # 预期输出 ↓
    # （空行）[PromptTemplate.format]:
    #   请用 Python 写一个 快速排序 的函数

    # --- 5. invoke 只到 prompt 就停（不接 llm）---
    print(f"\n[prompt.invoke] 只跑模板，不调大模型:")
    output = prompt.invoke({
        "role": "AI 专家",
        "style": "严谨学术",
        "question": "Transformer 的注意力机制是什么？",
    })
    print(f"  类型: {type(output).__name__}")
    for msg in output.to_messages():
        print(f"  {msg.__class__.__name__}: {msg.content}")
    # 预期输出 ↓
    # （空行）[prompt.invoke] 只跑模板，不调大模型:
    #   类型: ChatPromptValue
    #   SystemMessage: 你是一个 AI 专家，回答时要 严谨学术。
    #   HumanMessage: Transformer 的注意力机制是什么？


def test():
    """
    两种调用方式对比

    写法 1 (手动格式化):
        messages = prompt.format_messages(roles=..., op=..., str=...)
        response = llm.invoke(messages)           ← 传消息列表
        print(response.content)                   ← AIMessage，要 .content

    写法 2 (管道，生产推荐):
        chain = prompt | llm
        response = chain.invoke({"roles": ..., "op": ..., "str": ...})  ← 传变量字典
        print(response.content)                   ← AIMessage，要 .content

    写法 3 (管道 + 解析器，生产最佳):
        chain = prompt | llm | StrOutputParser()
        result = chain.invoke({"roles": ..., "op": ..., "str": ...})    ← 传变量字典
        print(result)                             ← 直接是 str，不用 .content
    """

    chat = ChatPromptTemplate.from_messages([
        ("system", "你是一个{roles},你精通{op}"),
        ("user", "用户问的问题是：{str}"),
    ])

    variables = {"roles": "计算员", "op": "计算", "str": "1+1=?"}

    # ==============================
    # 写法 1：手动格式化 + llm.invoke
    # 你自己控制格式化过程，拿到消息列表后可以修改、转发
    # 适合：调试、对比多个模型、中途修改消息
    # ==============================
    newchat = chat.format_messages(**variables)
    print("[写法1] format_messages + llm.invoke")
    # 预期输出 ↓
    # [写法1] format_messages + llm.invoke
    print(f"  格式化后: {[f'{m.__class__.__name__}: {m.content}' for m in newchat]}")
    # 预期输出 ↓
    #   格式化后: ['SystemMessage: 你是一个计算员,你精通计算', 'HumanMessage: 用户问的问题是：1+1=?']
    response = llm.invoke(newchat)  # 传的是 list[Message]
    print(f"  返回类型: {type(response).__name__}")  # AIMessage
    # 预期输出 ↓
    #   返回类型: AIMessage
    print(f"  回复: {response.content}")  # 需要 .content
    # 预期输出（大模型生成，每次不同）↓
    #   回复: 1+1 等于 2。（示例）

    # ==============================
    # 写法 2：管道 prompt | llm
    # Chain 自动格式化，你只传变量字典
    # 适合：标准开发流程
    # ==============================
    chain = chat | llm
    print("\n[写法2] chain = prompt | llm")
    # 预期输出 ↓
    # （空行）
    # [写法2] chain = prompt | llm
    response = chain.invoke(variables)  # 传的是 dict
    print(f"  返回类型: {type(response).__name__}")  # AIMessage
    # 预期输出 ↓
    #   返回类型: AIMessage
    print(f"  回复: {response.content}")  # 需要 .content
    # 预期输出（大模型生成，每次不同）↓
    #   回复: 2（示例，与写法 1 措辞可能略有不同）

    # ==============================
    # 写法 3：管道 + StrOutputParser（生产最佳实践）
    # 加 StrOutputParser 后直接返回 str，不用再 .content
    # 适合：生产环境，后续直接用字符串
    # ==============================
    from langchain_core.output_parsers import StrOutputParser

    chain_with_parser = chat | llm | StrOutputParser()
    print("\n[写法3] chain = prompt | llm | StrOutputParser()")
    # 预期输出 ↓
    # （空行）
    # [写法3] chain = prompt | llm | StrOutputParser()
    result = chain_with_parser.invoke(variables)  # 传的是 dict
    print(f"  返回类型: {type(result).__name__}")  # str
    # 预期输出 ↓
    #   返回类型: str
    print(f"  回复: {result}")  # 直接是字符串
    # 预期输出（大模型生成，每次不同）↓
    #   回复: 1+1 等于 2。（示例，纯 str，无 AIMessage 包装）


# ============================================================
# 生产中的典型用法示例
# ============================================================

def test_production_patterns():
    """
    生产环境中 ChatPromptTemplate 的常见模式
    """
    from langchain_core.output_parsers import StrOutputParser

    # --------------------------------------------------
    # 模式 1：标准服务链（最常用）
    # prompt → llm → parser，一条管道解决
    # --------------------------------------------------
    print("=== 生产模式1：标准服务链 ===")
    # 预期输出 ↓
    # === 生产模式1：标准服务链 ===
    prompt = ChatPromptTemplate.from_messages([
        ("system", "你是办公软件客服助手，回答简洁专业。"),
        ("user", "{question}"),
    ])
    chain = prompt | llm | StrOutputParser()
    answer = chain.invoke({"question": "表格怎么冻结首行？"})
    print(f"  回复(str): {answer}\n")
    # 预期输出（大模型生成，每次不同）↓
    #   回复(str): 在「视图」中冻结首行……（示例）
    # （空行）

    # --------------------------------------------------
    # 模式 2：同一个 prompt，对比多个模型
    # 手动格式化 → 分别调不同 llm
    # --------------------------------------------------
    print("=== 生产模式2：手动格式化 + 多模型对比 ===")
    # 预期输出 ↓
    # === 生产模式2：手动格式化 + 多模型对比 ===
    messages = prompt.format_messages(question="什么是向量数据库？")
    print(f"  格式化后: {[m.content[:20] for m in messages]}")
    # 预期输出 ↓（截取每条消息 content 前 20 字符，确定性）
    #   格式化后: ['你是办公软件客服助手，回答简洁专', '什么是向量数据库？']

    # 可以传给不同模型对比效果
    response_gw = llm.invoke(messages)
    print(f"  Gateway 回复: {response_gw.content[:50]}...")
    # 预期输出（大模型生成，每次不同；仅打印前 50 字 + 「...」）↓
    #   Gateway 回复: 向量数据库是一种专门存储和检索向量嵌入的数据库……...
    # response_ds = deepseek_llm.invoke(messages)  # 另一个模型
    # response_ol = ollama_llm.invoke(messages)     # 本地模型

    # --------------------------------------------------
    # 模式 3：动态修改消息（手动格式化的优势）
    # --------------------------------------------------
    print("\n=== 生产模式3：动态修改消息 ===")
    # 预期输出 ↓
    # （空行）
    # === 生产模式3：动态修改消息 ===
    from langchain_core.messages import SystemMessage, HumanMessage

    messages = prompt.format_messages(question="帮我写个 SQL")

    # 格式化后还可以插入额外消息
    messages.insert(1, SystemMessage(content="注意：用户的数据库是 MySQL 8.0"))

    response = llm.invoke(messages)
    print(f"  插入额外上下文后的回复: {response.content[:80]}...")
    # 预期输出（大模型生成，每次不同；仅打印前 80 字）↓
    #   插入额外上下文后的回复: SELECT … FROM …（示例）...

    # --------------------------------------------------
    # 模式 4：批量处理（同一模板，不同输入）
    # --------------------------------------------------
    print("\n=== 生产模式4：批量处理 ===")
    # 预期输出 ↓
    # （空行）
    # === 生产模式4：批量处理 ===
    chain = prompt | llm | StrOutputParser()

    questions = ["什么是 HDFS？", "什么是 Spark？", "什么是 Kafka？"]
    # batch 一次性处理多个输入
    results = chain.batch([{"question": q} for q in questions])
    for q, r in zip(questions, results):
        print(f"  Q: {q} → A: {r[:30]}...")
    # 预期输出（大模型批量生成，每次不同；每行截取答案前 30 字）↓
    #   Q: 什么是 HDFS？ → A: HDFS 是 Hadoop 的分布式文件系统……...
    #   Q: 什么是 Spark？ → A: Spark 是大数据统一分析引擎……...
    #   Q: 什么是 Kafka？ → A: Kafka 是分布式流处理平台……...


if __name__ == "__main__":
    # --- 基础示例 ---
    # demo_basic()
    # demo_with_system()
    # demo_few_shot()
    # demo_with_parser()
    # demo_stream()

    # --- 格式化查看（不调大模型）---
    # test_format_only()

    # --- 两种调用方式对比 ---
    test()

    # --- 生产模式 ---
    # test_production_patterns()