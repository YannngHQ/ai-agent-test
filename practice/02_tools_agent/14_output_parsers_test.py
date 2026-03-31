"""
LangChain 基础解析器讲解 —— 精准控制大模型响应结果
===================================================

承接关系：
  02 文件引入了 StrOutputParser（提到了管道 prompt|llm|parser）
  10 文件深入了 JsonOutputParser（结构化 JSON 输出）
  本文件全面讲解所有常用解析器，从简单到复杂。


一、为什么需要输出解析器？
═══════════════════════════════════════════════════════════════════════
  大模型返回的都是自由文本（str）。
  解析器 = 在管道末端加一个"翻译器"，把文本变成你要的格式。

  没有解析器：result = AIMessage(content="答案是42")  → 要手动 .content
  有解析器：  result = 42                              → 直接用
═══════════════════════════════════════════════════════════════════════


二、所有解析器一览
═══════════════════════════════════════════════════════════════════════
  解析器                          输出类型     说明
  ────────────────────────────────────────────────────────────────
  StrOutputParser                 str          提取纯文本（最常用）
  JsonOutputParser                dict         JSON 解析（见10文件）
  PydanticOutputParser            Pydantic对象  严格结构化 + 类型校验
  CommaSeparatedListOutputParser  list[str]    逗号分隔列表
  StructuredOutputParser          dict         自定义 key-value 结构
  EnumOutputParser                str          限定输出为枚举值之一
  OutputFixingParser              任意          自动修复解析失败的输出
  ────────────────────────────────────────────────────────────────
  管道位置：  prompt | llm | parser
  核心方法：  parser.get_format_instructions() → 生成约束提示词
             parser.parse(text) → 解析文本
═══════════════════════════════════════════════════════════════════════


三、format_instructions 的作用（核心概念）
═══════════════════════════════════════════════════════════════════════
  每个 parser 都能生成一段 "格式说明"，告诉模型应该怎么输出。
  这段说明会被插入到 prompt 里，模型看了就知道该按什么格式回答。

  例如 JsonOutputParser 生成的 format_instructions：
    "The output should be formatted as a JSON instance..."

  用法：在 prompt 的 system 消息里加 {format_instructions} 占位符，
       invoke 时传入 parser.get_format_instructions()。
═══════════════════════════════════════════════════════════════════════


四、Q&A
═══════════════════════════════════════════════════════════════════════
  Q: StrOutputParser 和不加 parser 有什么区别？
  A: 不加 parser → 返回 AIMessage 对象（要 .content 取文本）
     加 StrOutputParser → 直接返回 str（02文件的写法2 vs 写法3）

  Q: PydanticOutputParser 和 JsonOutputParser(pydantic) 有什么区别？
  A: JsonOutputParser(pydantic)  → 返回 dict（只校验结构，不实例化）
     PydanticOutputParser(pydantic) → 返回 Pydantic 对象（校验+实例化）

  Q: 解析失败了怎么办？
  A: 用 OutputFixingParser 包一层，它会自动让 LLM 修正格式后重试。
═══════════════════════════════════════════════════════════════════════


运行：uv run python practice/02_tools_agent/14_output_parsers_test.py
"""

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import (
    StrOutputParser,
    JsonOutputParser,
    CommaSeparatedListOutputParser,
)
from pydantic import BaseModel, Field
from config import get_gateway_llm

llm = get_gateway_llm()


# ============================================================
# 1. StrOutputParser：提取纯文本（最基础）
#
#    承接 02 文件：写法2 返回 AIMessage，写法3 加 StrOutputParser 返回 str
# ============================================================

def demo_str_parser():
    """
    StrOutputParser 是最简单的解析器：AIMessage → str。
    02 文件里已经用过，这里做完整对比。
    """
    print("=== 1. StrOutputParser ===\n")

    prompt = ChatPromptTemplate.from_messages([
        ("system", "你是一个翻译助手。"),
        ("human", "把以下内容翻译成英文：{text}"),
    ])

    # --- 不加 parser ---
    chain_no_parser = prompt | llm
    result1 = chain_no_parser.invoke({"text": "大数据改变世界"})
    print(f"[不加parser] 类型: {type(result1).__name__}, 取内容: result.content")
    print(f"  content: {result1.content}")
    # 预期输出 ↓
    # [不加parser] 类型: AIMessage, 取内容: result.content
    #   content: Big data changes the world.

    # --- 加 StrOutputParser ---
    chain_with_parser = prompt | llm | StrOutputParser()
    result2 = chain_with_parser.invoke({"text": "大数据改变世界"})
    print(f"\n[加parser] 类型: {type(result2).__name__}, 直接用")
    print(f"  结果: {result2}")
    # 预期输出 ↓
    # [加parser] 类型: str, 直接用
    #   结果: Big data changes the world.

    print("\n结论：加了 StrOutputParser 后可以直接用返回值，不用 .content")


# ============================================================
# 2. CommaSeparatedListOutputParser：逗号分隔列表
#
#    让模型返回逗号分隔的列表，自动解析成 list[str]
# ============================================================

def demo_list_parser():
    """
    CommaSeparatedListOutputParser 让模型返回逗号分隔内容，
    自动解析成 Python list。
    """
    print("=== 2. CommaSeparatedListOutputParser ===\n")

    parser = CommaSeparatedListOutputParser()

    print(f"format_instructions:\n  {parser.get_format_instructions()}")
    # 预期输出 ↓
    # format_instructions:
    #   Your response should be a list of comma separated values, eg: `foo, bar, baz` ...

    prompt = ChatPromptTemplate.from_messages([
        ("system", "你是技术顾问。{format_instructions}"),
        ("human", "列出 {topic} 的 {count} 个核心概念"),
    ])

    chain = prompt | llm | parser

    result = chain.invoke({
        "topic": "Apache Spark",
        "count": "5",
        "format_instructions": parser.get_format_instructions(),
    })

    print(f"返回类型: {type(result)}")
    print(f"返回内容: {result}")
    print(f"第一个: {result[0]}")
    print(f"长度: {len(result)}")
    # 预期输出（大模型生成，每次不同）↓
    # 返回类型: <class 'list'>
    # 返回内容: ['RDD', 'DataFrame', 'SparkSQL', 'Spark Streaming', 'MLlib']
    # 第一个: RDD
    # 长度: 5

    # --- 多个领域对比 ---
    print("\n[批量查询]")
    topics = ["机器学习", "Docker", "微服务"]
    results = chain.batch([
        {"topic": t, "count": "3", "format_instructions": parser.get_format_instructions()}
        for t in topics
    ])
    for topic, items in zip(topics, results):
        print(f"  {topic}: {items}")
    # 预期输出（大模型生成，每次不同）↓
    #   机器学习: ['监督学习', '无监督学习', '深度学习']
    #   Docker: ['容器', '镜像', 'Dockerfile']
    #   微服务: ['服务拆分', 'API网关', '服务注册']


# ============================================================
# 3. PydanticOutputParser：严格结构化 + 类型校验
#
#    承接 10 文件的 JsonOutputParser(pydantic)，
#    区别：这个直接返回 Pydantic 对象，可以调方法、做校验
# ============================================================

def demo_pydantic_parser():
    """
    PydanticOutputParser 返回的是 Pydantic 对象（不是 dict）。
    对象有类型校验、默认值、方法调用等能力。

    对比 10 文件的 JsonOutputParser(pydantic)：
      JsonOutputParser    → dict    只校验结构
      PydanticOutputParser → 对象    校验+实例化+方法
    """
    print("=== 3. PydanticOutputParser ===\n")

    from langchain_core.output_parsers import PydanticOutputParser

    class CodeReview(BaseModel):
        """代码审查报告"""
        language: str = Field(description="编程语言")
        quality_score: int = Field(description="代码质量评分 1-10")
        issues: list[str] = Field(description="发现的问题列表")
        suggestions: list[str] = Field(description="改进建议列表")
        refactored_code: str = Field(description="重构后的代码片段")

    parser = PydanticOutputParser(pydantic_object=CodeReview)

    print(f"format_instructions (前200字):\n  {parser.get_format_instructions()[:200]}...")
    # 预期输出 ↓
    # format_instructions (前200字):
    #   The output should be formatted as a JSON instance that conforms to the JSON schema below...

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是代码审查专家。审查用户的代码并给出结构化报告。\n"
         "{format_instructions}"),
        ("human", "审查以下 {language} 代码：\n```\n{code}\n```"),
    ])

    chain = prompt | llm | parser

    result = chain.invoke({
        "language": "Python",
        "code": (
            "def calc(l):\n"
            "  s = 0\n"
            "  for i in range(len(l)):\n"
            "    s = s + l[i]\n"
            "  return s / len(l)"
        ),
        "format_instructions": parser.get_format_instructions(),
    })

    print(f"\n返回类型: {type(result).__name__}")
    # 预期输出 ↓
    # 返回类型: CodeReview

    print(f"语言: {result.language}")
    print(f"评分: {result.quality_score}")
    print(f"问题: {result.issues}")
    print(f"建议: {result.suggestions}")
    print(f"重构代码:\n{result.refactored_code}")
    # 预期输出（大模型生成，每次不同）↓
    # 语言: Python
    # 评分: 4
    # 问题: ['变量名不具描述性', '未处理空列表', '用索引遍历不Pythonic']
    # 建议: ['使用有意义的变量名', '添加空列表校验', '用sum()/len()简化']
    # 重构代码:
    # def calculate_average(numbers: list[float]) -> float:
    #     if not numbers:
    #         raise ValueError("列表不能为空")
    #     return sum(numbers) / len(numbers)

    # --- PydanticOutputParser vs JsonOutputParser 关键区别 ---
    print(f"\n可以直接调 Pydantic 方法:")
    print(f"  model_dump(): {result.model_dump()}")      # 转 dict
    print(f"  model_dump_json(): {result.model_dump_json()[:80]}...")  # 转 JSON 字符串
    # 预期输出 ↓
    # 可以直接调 Pydantic 方法:
    #   model_dump(): {'language': 'Python', 'quality_score': 4, ...}
    #   model_dump_json(): {"language":"Python","quality_score":4,...}


# ============================================================
# 4. StructuredOutputParser：自定义 key-value 结构
#
#    不用 Pydantic，直接用 ResponseSchema 定义想要的字段
# ============================================================

def demo_structured_parser():
    """
    StructuredOutputParser 用 ResponseSchema 定义输出结构。
    比 Pydantic 更轻量，适合快速定义简单结构。
    """
    print("=== 4. StructuredOutputParser ===\n")

    from langchain.output_parsers import StructuredOutputParser, ResponseSchema

    schemas = [
        ResponseSchema(name="technology", description="技术名称"),
        ResponseSchema(name="difficulty", description="学习难度：简单/中等/困难"),
        ResponseSchema(name="time_needed", description="预计学习时间，如'2周'"),
        ResponseSchema(name="prerequisites", description="前置知识，逗号分隔"),
        ResponseSchema(name="one_sentence", description="一句话推荐理由"),
    ]

    parser = StructuredOutputParser.from_response_schemas(schemas)

    print(f"format_instructions:\n  {parser.get_format_instructions()[:200]}...")
    # 预期输出 ↓
    # format_instructions:
    #   The output should be a markdown code snippet formatted in the following schema...
    #   ```json
    #   { "technology": string, "difficulty": string, ...}
    #   ```

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是技术导师。评估用户询问的技术，按要求格式回答。\n"
         "{format_instructions}"),
        ("human", "评估一下 {tech} 这个技术"),
    ])

    chain = prompt | llm | parser

    techs = ["LangChain", "Kubernetes", "Rust"]
    for tech in techs:
        result = chain.invoke({
            "tech": tech,
            "format_instructions": parser.get_format_instructions(),
        })
        print(f"\n[{tech}]")
        print(f"  难度: {result['difficulty']}")
        print(f"  时间: {result['time_needed']}")
        print(f"  前置: {result['prerequisites']}")
        print(f"  推荐: {result['one_sentence']}")
    # 预期输出（大模型生成，每次不同）↓
    # [LangChain]
    #   难度: 中等
    #   时间: 2周
    #   前置: Python基础, LLM概念
    #   推荐: 最快上手 AI 应用开发的框架
    #
    # [Kubernetes]
    #   难度: 困难
    #   时间: 1-2个月
    #   前置: Docker, Linux, 网络基础
    #   推荐: 容器编排的事实标准，大厂必备
    #
    # [Rust]
    #   难度: 困难
    #   时间: 3个月
    #   前置: C/C++基础, 操作系统概念
    #   推荐: 性能与安全兼得的系统编程语言


# ============================================================
# 5. EnumOutputParser：限定输出为枚举值
#
#    让模型只能从预定义选项中选一个
# ============================================================

def demo_enum_parser():
    """
    EnumOutputParser 限制模型输出只能是枚举值之一。
    适合分类任务：情感分析、优先级判断、类别标注等。
    """
    print("=== 5. EnumOutputParser ===\n")

    from langchain.output_parsers import EnumOutputParser
    import enum

    class Priority(str, enum.Enum):
        URGENT = "urgent"
        HIGH = "high"
        MEDIUM = "medium"
        LOW = "low"

    parser = EnumOutputParser(enum=Priority)

    print(f"format_instructions:\n  {parser.get_format_instructions()}")
    # 预期输出 ↓
    # format_instructions:
    #   Select one of the following options: urgent, high, medium, low

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是工单分类助手。根据工单内容判断优先级。\n"
         "{format_instructions}\n"
         "只返回优先级，不要解释。"),
        ("human", "工单内容：{ticket}"),
    ])

    chain = prompt | llm | parser

    tickets = [
        "生产环境数据库宕机，所有服务不可用",
        "用户反馈登录页面加载偶尔较慢",
        "希望在报表页面增加导出 PDF 功能",
        "官网 Logo 颜色需要微调",
    ]

    for ticket in tickets:
        result = chain.invoke({
            "ticket": ticket,
            "format_instructions": parser.get_format_instructions(),
        })
        print(f"  [{result}] {ticket[:30]}")
    # 预期输出（大模型生成，每次不同）↓
    #   [urgent] 生产环境数据库宕机，所有服务不可用
    #   [medium] 用户反馈登录页面加载偶尔较慢
    #   [low] 希望在报表页面增加导出 PDF 功能
    #   [low] 官网 Logo 颜色需要微调


# ============================================================
# 6. OutputFixingParser：自动修复解析失败
#
#    当模型输出不符合格式时，自动让 LLM 修正后重试
# ============================================================

def demo_fixing_parser():
    """
    OutputFixingParser 包装另一个 parser。
    如果原始解析失败，它会把错误信息和原始输出发给 LLM，
    让 LLM 修正格式后重新解析。
    """
    print("=== 6. OutputFixingParser（容错）===\n")

    from langchain.output_parsers import OutputFixingParser
    from langchain_core.output_parsers import PydanticOutputParser

    class ServerInfo(BaseModel):
        hostname: str = Field(description="服务器名称")
        cpu_usage: float = Field(description="CPU使用率，0-100的数字")
        status: str = Field(description="状态：正常/告警/故障")

    base_parser = PydanticOutputParser(pydantic_object=ServerInfo)
    fixing_parser = OutputFixingParser.from_llm(parser=base_parser, llm=llm)

    # --- 模拟一个格式不对的 LLM 输出 ---
    bad_output = "服务器web-01，CPU使用率45%，状态正常"
    print(f"模拟的坏输出: {bad_output}")

    # 普通 parser 会失败
    try:
        base_parser.parse(bad_output)
        print("  普通parser: 解析成功（不太可能）")
    except Exception as e:
        print(f"  普通parser: ❌ 解析失败 - {str(e)[:80]}")
    # 预期输出 ↓
    # 普通parser: ❌ 解析失败 - Invalid json output: 服务器web-01，CPU使用率45%...

    # OutputFixingParser 会自动修复
    result = fixing_parser.parse(bad_output)
    print(f"  修复parser: ✅ 类型={type(result).__name__}")
    print(f"  hostname={result.hostname}, cpu={result.cpu_usage}, status={result.status}")
    # 预期输出（大模型生成，每次不同）↓
    # 修复parser: ✅ 类型=ServerInfo
    # hostname=web-01, cpu=45.0, status=正常

    print("\n结论：OutputFixingParser 适合生产环境做容错，"
          "解析失败时自动让 LLM 修正格式（多一次 LLM 调用）。")


# ============================================================
# 7. 解析器对比总结（实战选型指南）
# ============================================================

def demo_parser_comparison():
    """
    不调大模型，纯对比各解析器的特点，帮助选型。
    """
    print("=== 7. 解析器选型指南 ===\n")

    comparison = [
        ("StrOutputParser",     "str",       "最简单", "纯文本场景，90%通用"),
        ("JsonOutputParser",    "dict",      "中等",   "需要 JSON 结构但不需要对象"),
        ("PydanticOutputParser","Pydantic对象","严格",  "需要类型校验和对象方法"),
        ("CommaSeparated...",   "list[str]",  "简单",  "列表/标签/关键词提取"),
        ("StructuredOutput...", "dict",       "中等",  "快速定义 key-value 不想写 Pydantic"),
        ("EnumOutputParser",    "str(枚举)",  "简单",  "分类/选择题（只能选一个）"),
        ("OutputFixingParser",  "任意",       "高级",  "包装其他 parser 做容错"),
    ]

    print(f"{'解析器':<25} {'输出类型':<14} {'复杂度':<8} {'适用场景'}")
    print("─" * 80)
    for name, output, complexity, scene in comparison:
        print(f"  {name:<23} {output:<12} {complexity:<6} {scene}")
    # 预期输出 ↓
    # 解析器                    输出类型       复杂度   适用场景
    # ────────────────────────────────────────────────────────────────────────
    #   StrOutputParser         str          最简单   纯文本场景，90%通用
    #   JsonOutputParser        dict         中等     需要 JSON 结构但不需要对象
    #   PydanticOutputParser    Pydantic对象  严格     需要类型校验和对象方法
    #   CommaSeparated...       list[str]    简单     列表/标签/关键词提取
    #   StructuredOutput...     dict         中等     快速定义 key-value 不想写 Pydantic
    #   EnumOutputParser        str(枚举)    简单     分类/选择题（只能选一个）
    #   OutputFixingParser      任意          高级     包装其他 parser 做容错

    print("\n生产推荐路径：")
    print("  简单场景 → StrOutputParser")
    print("  需要结构 → JsonOutputParser 或 PydanticOutputParser")
    print("  需要容错 → OutputFixingParser 包装上面的 parser")


if __name__ == "__main__":
    # --- 基础 ---
    demo_str_parser()
    # demo_list_parser()

    # --- 结构化 ---
    # demo_pydantic_parser()
    # demo_structured_parser()
    # demo_enum_parser()

    # --- 高级 ---
    # demo_fixing_parser()

    # --- 总结 ---
    # demo_parser_comparison()
