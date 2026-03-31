"""
JsonOutputParser 规范智能体返回值
==================================

让大模型返回结构化 JSON 而不是随意文本，方便后续程序处理。


一、为什么需要 JsonOutputParser？
═══════════════════════════════════════════════════════════════════════
  大模型默认返回自由文本 → 后续代码很难 parse
  用 JsonOutputParser    → 强制模型按 JSON Schema 输出 → 直接用 dict/对象

  类比 Java：
    自由文本 = 返回 String，前端自己猜格式
    JSON 规范 = 返回 ResponseEntity<T>，前后端约定格式
═══════════════════════════════════════════════════════════════════════


二、核心组件
═══════════════════════════════════════════════════════════════════════
  JsonOutputParser          → 输出 dict（无 schema 约束）
  JsonOutputParser(pydantic) → 输出 dict（按 Pydantic 模型校验）
  PydanticOutputParser      → 输出 Pydantic 对象（自动实例化）
═══════════════════════════════════════════════════════════════════════


三、管道中的位置
═══════════════════════════════════════════════════════════════════════
  prompt | llm | JsonOutputParser()

  {"topic": "xxx"}                    ← 你传入的变量
       ↓ prompt
  [SystemMessage, HumanMessage]       ← 包含 format_instructions
       ↓ llm
  AIMessage(content='{"key":"val"}')  ← 模型按 JSON 输出
       ↓ JsonOutputParser()
  {"key": "val"}                      ← 解析为 Python dict
═══════════════════════════════════════════════════════════════════════


四、Q&A
═══════════════════════════════════════════════════════════════════════
  Q: JsonOutputParser 和 StrOutputParser 什么区别？
  A: StrOutputParser 返回 str（纯文本），JsonOutputParser 返回 dict（结构化）。

  Q: 模型不按 JSON 格式输出怎么办？
  A: 1. prompt 里加 format_instructions（parser 自动生成的约束说明）
     2. system 里强调"必须返回 JSON"
     3. 用 OutputFixingParser 做容错（高级用法）
═══════════════════════════════════════════════════════════════════════


运行：uv run python practice/02_tools_agent/10_json_output_parser_test.py
"""

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from pydantic import BaseModel, Field
from config import get_gateway_llm

llm = get_gateway_llm()


# ============================================================
# 1. 基础用法：无 schema，让模型自由返回 JSON
# ============================================================

def demo_basic_json():
    """
    最简单的 JsonOutputParser，不指定 schema。
    模型自己决定 JSON 的 key/value，只要求格式是 JSON。
    """
    print("=== 1. 基础 JsonOutputParser（无 schema）===\n")

    parser = JsonOutputParser()

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是一个技术分析师。\n{format_instructions}"),
        ("human", "分析一下 {technology} 技术，给出结构化评估。"),
    ])

    chain = prompt | llm | parser

    result = chain.invoke({
        "technology": "LangChain",
        "format_instructions": parser.get_format_instructions(),
    })

    print(f"返回类型: {type(result)}")
    # 预期输出 ↓
    # 返回类型: <class 'dict'>

    print(f"返回内容: {result}")
    # 预期输出（大模型生成，每次不同）↓
    # 返回内容: {'name': 'LangChain', 'category': 'AI框架',
    #           'advantages': ['链式调用', '工具集成', '社区活跃'],
    #           'score': 8.5}

    import json
    print(f"\n格式化 JSON:\n{json.dumps(result, ensure_ascii=False, indent=2)}")
    # 预期输出（大模型生成，每次不同）↓
    # {
    #   "name": "LangChain",
    #   "category": "AI框架",
    #   "advantages": ["链式调用", "工具集成", "社区活跃"],
    #   "score": 8.5
    # }


# ============================================================
# 2. 带 Pydantic Schema：严格约束输出结构
# ============================================================

def demo_pydantic_json():
    """
    用 Pydantic 定义输出结构，JsonOutputParser 会把 schema 告诉模型。
    模型按 schema 输出，parser 验证并返回 dict。
    """
    print("=== 2. Pydantic Schema 约束输出 ===\n")

    class TechAnalysis(BaseModel):
        """技术分析报告"""
        name: str = Field(description="技术名称")
        category: str = Field(description="技术类别，如：框架/数据库/语言")
        maturity: str = Field(description="成熟度：萌芽期/成长期/成熟期/衰退期")
        learning_cost: str = Field(description="学习成本：低/中/高")
        score: float = Field(description="综合评分，1-10分")
        use_cases: list[str] = Field(description="典型应用场景，至少3个")
        summary: str = Field(description="一句话总结")

    parser = JsonOutputParser(pydantic_object=TechAnalysis)

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是一个资深技术分析师。\n"
         "严格按照以下格式返回 JSON：\n{format_instructions}"),
        ("human", "分析 {technology}"),
    ])

    chain = prompt | llm | parser

    result = chain.invoke({
        "technology": "Apache Kafka",
        "format_instructions": parser.get_format_instructions(),
    })

    print(f"返回类型: {type(result)}")
    # 预期输出 ↓
    # 返回类型: <class 'dict'>

    print(f"技术名称: {result.get('name')}")
    print(f"成熟度: {result.get('maturity')}")
    print(f"评分: {result.get('score')}")
    print(f"应用场景: {result.get('use_cases')}")
    print(f"总结: {result.get('summary')}")
    # 预期输出（大模型生成，每次不同）↓
    # 技术名称: Apache Kafka
    # 成熟度: 成熟期
    # 评分: 9.0
    # 应用场景: ['实时数据流', '日志收集', '事件驱动架构']
    # 总结: Kafka 是分布式流处理平台的事实标准。


# ============================================================
# 3. JsonOutputParser + Agent：规范智能体返回值
# ============================================================

def demo_agent_with_json():
    """
    把 JsonOutputParser 和 Agent 结合：
    Agent 完成推理后，输出结构化 JSON。
    """
    print("=== 3. Agent + JsonOutputParser ===\n")

    from langchain_core.tools import tool

    @tool
    def get_server_status(server_name: str) -> str:
        """查询服务器状态"""
        servers = {
            "web-01": "CPU 45%, 内存 62%, 磁盘 78%, 运行正常",
            "db-master": "CPU 82%, 内存 91%, 磁盘 55%, 负载较高",
            "cache-01": "CPU 12%, 内存 35%, 磁盘 20%, 运行正常",
        }
        return servers.get(server_name, f"服务器 {server_name} 未找到")

    class ServerReport(BaseModel):
        """服务器巡检报告"""
        server_name: str = Field(description="服务器名称")
        status: str = Field(description="状态：正常/警告/危险")
        cpu: str = Field(description="CPU 使用率")
        memory: str = Field(description="内存使用率")
        disk: str = Field(description="磁盘使用率")
        suggestion: str = Field(description="运维建议")

    parser = JsonOutputParser(pydantic_object=ServerReport)

    from langchain.agents import AgentExecutor, create_tool_calling_agent
    from langchain_core.prompts import MessagesPlaceholder

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是运维巡检助手。查询服务器状态后，"
         "严格按以下 JSON 格式返回巡检报告：\n{format_instructions}"),
        ("human", "{input}"),
        MessagesPlaceholder("agent_scratchpad"),
    ])

    agent = create_tool_calling_agent(llm, [get_server_status], prompt)
    executor = AgentExecutor(agent=agent, tools=[get_server_status], verbose=True)

    result = executor.invoke({
        "input": "检查 db-master 服务器状态",
        "format_instructions": parser.get_format_instructions(),
    })

    print(f"\nAgent 原始输出: {result['output']}")
    # 预期输出（大模型生成，每次不同）↓
    # Agent 原始输出: {"server_name": "db-master", "status": "警告",
    #                 "cpu": "82%", "memory": "91%", "disk": "55%",
    #                 "suggestion": "内存使用率过高，建议扩容或优化查询"}

    try:
        parsed = parser.parse(result["output"])
        print(f"解析后类型: {type(parsed)}")
        print(f"服务器: {parsed.get('server_name')}")
        print(f"状态: {parsed.get('status')}")
        print(f"建议: {parsed.get('suggestion')}")
    except Exception as e:
        print(f"JSON 解析失败（模型输出可能不是纯 JSON）: {e}")
    # 预期输出 ↓
    # 解析后类型: <class 'dict'>
    # 服务器: db-master
    # 状态: 警告
    # 建议: 内存使用率过高，建议扩容或优化查询


# ============================================================
# 4. 批量处理 + JSON 输出
# ============================================================

def demo_batch_json():
    """
    用 chain.batch 批量处理多个输入，每个都返回结构化 JSON。
    """
    print("=== 4. 批量 JSON 输出 ===\n")

    class BugReport(BaseModel):
        """Bug 分析报告"""
        error_type: str = Field(description="错误类型")
        severity: str = Field(description="严重程度：低/中/高/紧急")
        root_cause: str = Field(description="根本原因")
        fix_suggestion: str = Field(description="修复建议")

    parser = JsonOutputParser(pydantic_object=BugReport)

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是高级 Bug 分析师。分析以下错误日志并返回 JSON 报告。\n"
         "{format_instructions}"),
        ("human", "错误日志：{error_log}"),
    ])

    chain = prompt | llm | parser

    error_logs = [
        "java.lang.OutOfMemoryError: Java heap space at com.app.DataProcessor.process()",
        "ConnectionRefusedError: [Errno 111] Connection refused to redis:6379",
        "TypeError: Cannot read properties of undefined (reading 'map')",
    ]

    results = chain.batch([
        {"error_log": log, "format_instructions": parser.get_format_instructions()}
        for log in error_logs
    ])

    for log, result in zip(error_logs, results):
        print(f"错误: {log[:50]}...")
        print(f"  类型: {result.get('error_type')}")
        print(f"  严重度: {result.get('severity')}")
        print(f"  修复: {result.get('fix_suggestion')}")
        print()
    # 预期输出（大模型生成，每次不同）↓
    # 错误: java.lang.OutOfMemoryError: Java heap space at ...
    #   类型: 内存溢出
    #   严重度: 高
    #   修复: 增大 JVM 堆内存 (-Xmx) 或排查内存泄漏
    #
    # 错误: ConnectionRefusedError: [Errno 111] Connection r...
    #   类型: 连接拒绝
    #   严重度: 高
    #   修复: 检查 Redis 服务是否启动，确认网络和端口配置
    #
    # 错误: TypeError: Cannot read properties of undefined (...
    #   类型: 空指针引用
    #   严重度: 中
    #   修复: 添加空值判断，使用可选链操作符 (?.)


if __name__ == "__main__":
    demo_basic_json()
    # demo_pydantic_json()
    # demo_agent_with_json()
    # demo_batch_json()
