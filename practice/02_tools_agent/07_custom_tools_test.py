"""
大模型调用自定义工具 —— 全流程开发
=================================

工具调用(Tool Calling / Function Calling)的完整流程：

  用户提问
    ↓
  大模型分析，决定需要调用哪个工具、传什么参数
    ↓
  我们的代码执行工具，拿到结果
    ↓
  把结果喂回大模型，生成最终回答
    ↓
  返回给用户

类比 Java：
  - 工具 = Controller 里的方法
  - 大模型 = 一个智能路由器，根据用户输入决定调哪个方法
  - bind_tools = 把方法注册到路由器上

⚠️ 注意：tool calling 需要模型支持。
  - 本地 Ollama qwen2.5:7b 支持
  - 百炼 qwen-max / qwen-plus 支持
  - DeepSeek deepseek-chat 支持
  - 自建 HTTP 网关需确认模型是否支持 function calling

运行：uv run python practice/02_tools_agent/07_custom_tools_test.py
"""

import json
from datetime import datetime

from config import get_ollama_llm
from config import get_gateway_llm
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

# 用 Ollama 本地模型（支持 tool calling，免费；OLLAMA_MODEL / OLLAMA_BASE_URL 在 .env）
# 若没有 Ollama，可改用 config.get_bailian_llm() 或 get_gateway_llm()
# llm = get_ollama_llm()
llm = get_gateway_llm()


# ============================================================
# 第一步：定义自定义工具
# ============================================================
# @tool 装饰器把普通函数变成 LangChain 工具
# docstring 会被发送给大模型，帮它理解工具的用途

@tool
def get_current_time() -> str:
    """获取当前的日期和时间。当用户询问今天是几号、现在几点时调用。"""
    return datetime.now().strftime("%Y年%m月%d日 %H:%M:%S")


@tool
def calculate(expression: str) -> str:
    """计算数学表达式。比如 '2+3*4', '100/7', 'pow(2,10)'。
    参数 expression: 合法的数学表达式字符串。
    """
    try:
        allowed_names = {"pow": pow, "abs": abs, "round": round, "max": max, "min": min}
        result = eval(expression, {"__builtins__": {}}, allowed_names)
        return str(result)
    except Exception as e:
        return f"计算错误：{e}"


@tool
def query_weather(city: str) -> str:
    """查询指定城市的天气情况。
    参数 city: 城市名称，如 '北京', '上海', '杭州'。
    """
    # 模拟天气数据（实际项目中调用天气 API）
    mock_weather = {
        "北京": "晴，15°C，北风3级",
        "上海": "多云，18°C，东南风2级",
        "杭州": "小雨，16°C，东风1级",
        "深圳": "晴，25°C，南风2级",
    }
    return mock_weather.get(city, f"暂无{city}的天气数据")


@tool
def search_employee(name: str) -> str:
    """查询公司员工信息。
    参数 name: 员工姓名。
    """
    # 模拟员工数据
    employees = {
        "张三": {"部门": "大数据部", "职位": "高级工程师", "工号": "E001"},
        "李四": {"部门": "AI部", "职位": "算法工程师", "工号": "E002"},
        "王五": {"部门": "大数据部", "职位": "技术经理", "工号": "E003"},
    }
    info = employees.get(name)
    if info:
        return json.dumps(info, ensure_ascii=False)
    return f"未找到员工：{name}"


# 工具列表
tools = [get_current_time, calculate, query_weather, search_employee]


# ============================================================
# 第二步：bind_tools — 让大模型知道有哪些工具可用
# ============================================================
def demo_bind_tools():
    """
    bind_tools 做了什么？
    1. 把每个 @tool 的函数名、参数、docstring 打包成 JSON Schema
    2. 附加到发给大模型的请求里
    3. 大模型看到后就知道有哪些工具可调
    """
    print("=== 1. bind_tools 绑定工具 ===")
    # → === 1. bind_tools 绑定工具 ===

    # 绑定工具到 LLM
    llm_with_tools = llm.bind_tools(tools)

    # 查看工具描述（大模型看到的）
    # 每轮依次 print：工具名、描述、参数字典、空行（共 4 行）；四类工具合计见下方「预期输出」
    for t in tools:
        print(f"  工具: {t.name}")
        print(f"  描述: {t.description}")
        print(f"  参数: {t.args}")
        print()
    # 预期输出 ↓（由 @tool 与 docstring 导出；参数行为 print(t.args) 的 repr，确定性）
    #   工具: get_current_time
    #   描述: 获取当前的日期和时间。当用户询问今天是几号、现在几点时调用。
    #   参数: {}
    # （空行）
    #   工具: calculate
    #   描述: 计算数学表达式。比如 '2+3*4', '100/7', 'pow(2,10)'。 …（与 docstring 一致）
    #   参数: {'expression': {'title': 'Expression', 'type': 'string'}}
    # （空行）
    #   工具: query_weather
    #   描述: 查询指定城市的天气情况。 …
    #   参数: {'city': {'title': 'City', 'type': 'string'}}
    # （空行）
    #   工具: search_employee
    #   描述: 查询公司员工信息。 …
    #   参数: {'name': {'title': 'Name', 'type': 'string'}}
    # （空行）


# ============================================================
# 第三步：大模型决策 — 它会告诉你要调哪个工具
# ============================================================
def demo_llm_decides():
    """
    大模型返回的 AIMessage 里会包含 tool_calls 字段，
    告诉你它想调用哪个工具、传什么参数。
    """
    print("=== 2. 大模型决策：调哪个工具？ ===")
    # → === 2. 大模型决策：调哪个工具？ ===

    llm_with_tools = llm.bind_tools(tools)

    test_queries = [
        "现在几点了？",
        "帮我算一下 2 的 10 次方",
        "杭州今天天气怎么样？",
        "查一下张三是哪个部门的",
        "你好，介绍一下你自己",  # 不需要工具的情况
    ]

    # 是否出 tool_calls、参数内容随模型与温度变化；以下为典型形态示例
    # 预期输出（大模型决策，每次不同）↓
    #   问: 现在几点了？
    #   → 调用工具: get_current_time({})
    #   问: 你好，介绍一下你自己
    #   → 不需要工具，直接回答: 你好！我是……
    for query in test_queries:
        response = llm_with_tools.invoke(query)
        print(f"  问: {query}")
        # →   问: <与 test_queries 中当前项相同>
        if response.tool_calls:
            for tc in response.tool_calls:
                print(f"  → 调用工具: {tc['name']}({tc['args']})")
                # →   → 调用工具: get_current_time({})（示例，以模型为准）
        else:
            print(f"  → 不需要工具，直接回答: {response.content[:50]}")
            # →   → 不需要工具，直接回答: 你好！我是……（content 前 50 字，大模型每次不同）
        print()
        # → （空行）


# ============================================================
# 第四步：手动执行工具 — 完整闭环
# ============================================================
def demo_full_loop():
    """
    完整流程：
      1. 用户提问
      2. 大模型决定调工具
      3. 我们执行工具
      4. 把结果喂回大模型
      5. 大模型生成最终回答
    """
    print("=== 3. 完整工具调用闭环 ===")
    # → === 3. 完整工具调用闭环 ===
    # 每轮：[用户] → 可能 [工具调用]/[工具结果] → [AI]；工具返回串中时间为运行时当前时刻（get_current_time）

    llm_with_tools = llm.bind_tools(tools)

    # 工具映射：名字 → 函数
    tool_map = {t.name: t for t in tools}

    def ask(question: str) -> str:
        """完整的一次工具调用流程"""
        # ask() 内各 print 含义（工具串：时间=运行时 strftime；算式=eval；天气/员工= mock）：
        # 预期输出 ↓
        #   \n  [用户] <本行与 question 一致>
        #   分支 A 无 tool_calls: [AI] 直接回答: <大模型，每次不同>
        #   分支 B 有 tool_calls: 对每个 tc 打印 [工具调用] name(args)、[工具结果] str；最后 [AI] <大模型，每次不同>
        print(f"\n  [用户] {question}")
        # → \n  [用户] <与参数 question 相同>

        messages = [HumanMessage(content=question)]

        # 第 1 轮：大模型决策
        response = llm_with_tools.invoke(messages)
        messages.append(response)

        if not response.tool_calls:
            print(f"  [AI] 直接回答: {response.content}")
            # 预期输出（大模型生成，每次不同）↓
            #   [AI] 直接回答: 你好，我是……
            return response.content

        # 第 2 轮：执行工具 + 把结果喂回
        for tc in response.tool_calls:
            tool_name = tc["name"]
            tool_args = tc["args"]
            print(f"  [工具调用] {tool_name}({tool_args})")
            # →   [工具调用] calculate({'expression': '1024 * 768'})（示例随问题而变）

            if tool_name not in tool_map:
                result = f"未知工具: {tool_name}"
            else:
                result = tool_map[tool_name].invoke(tool_args)

            print(f"  [工具结果] {result}")
            # →   [工具结果] 786432 或 晴，15°C…… 或 JSON 串等（由工具实现决定）

            # 把工具结果以 ToolMessage 的形式添加
            messages.append(ToolMessage(content=str(result), tool_call_id=tc["id"]))

        # 第 3 轮：大模型根据工具结果生成最终回答
        final_response = llm_with_tools.invoke(messages)
        print(f"  [AI] {final_response.content}")
        # 预期输出（大模型生成，每次不同）↓
        #   [AI] 根据工具结果组织的自然语言答复
        return final_response.content

    ask("现在几点了？")
    ask("帮我算一下 1024 * 768 等于多少")
    ask("北京和上海的天气分别怎么样？")
    ask("查一下李四的信息")
    print()
    # → （空行）


# ============================================================
# 第五步：多轮工具调用 — 大模型连续调用多个工具
# ============================================================
def demo_multi_tool_call():
    """
    有些问题需要调用多个工具才能回答。
    比如 "帮我查张三的部门，顺便看看北京天气"
    大模型可能一次返回多个 tool_calls。
    """
    print("=== 4. 多工具连续调用 ===")
    # → === 4. 多工具连续调用 ===

    llm_with_tools = llm.bind_tools(tools)
    tool_map = {t.name: t for t in tools}

    question = "今天几号？顺便帮我算一下今年还剩多少天，再查下深圳天气"
    print(f"  [用户] {question}")
    # →   [用户] 今天几号？顺便帮我算一下今年还剩多少天，再查下深圳天气

    messages = [HumanMessage(content=question)]

    max_rounds = 5
    for round_num in range(max_rounds):
        # 本轮打印：若无 tool_calls → 仅 \n  [AI 最终回答] …；否则 → \n  --- 第 N 轮 --- 及若干 调用/结果 行
        response = llm_with_tools.invoke(messages)
        messages.append(response)

        if not response.tool_calls:
            print(f"\n  [AI 最终回答] {response.content}")
            # 预期输出（大模型生成，每次不同）↓
            #   [AI 最终回答] 今天是……还剩……深圳天气……
            break

        print(f"\n  --- 第 {round_num + 1} 轮工具调用 ---")
        # → \n  --- 第 1 轮工具调用 ---（round_num 从 0 起，显示为 +1）
        for tc in response.tool_calls:
            tool_name = tc["name"]
            tool_args = tc["args"]
            print(f"  调用: {tool_name}({tool_args})")
            # →   调用: get_current_time({})（示例）

            if tool_name not in tool_map:
                result = f"未知工具: {tool_name}"
            else:
                result = tool_map[tool_name].invoke(tool_args)

            print(f"  结果: {result}")
            # →   结果: <工具返回值，mock 天气等确定性>
            messages.append(ToolMessage(content=str(result), tool_call_id=tc["id"]))
    print()
    # → （空行）


# ============================================================
# 第六步：结合 Prompt 模板 — 给工具调用加角色设定
# ============================================================
def demo_tools_with_prompt():
    """
    在工具调用中加入 SystemMessage，让大模型按特定角色来决策。
    """
    print("=== 5. 工具 + 角色设定 ===")
    # → === 5. 工具 + 角色设定 ===

    llm_with_tools = llm.bind_tools(tools)
    tool_map = {t.name: t for t in tools}

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是某科技公司的智能助手。\n"
         "规则：\n"
         "1. 能用工具回答的问题一定要用工具\n"
         "2. 回答要简洁专业\n"
         "3. 查询员工信息时要注意保密，不要透露工号"),
        ("user", "{question}"),
    ])

    question = "帮我查一下王五是哪个部门的，做什么岗位"
    messages = prompt.format_messages(question=question)
    print(f"  [用户] {question}")
    # →   [用户] 帮我查一下王五是哪个部门的，做什么岗位

    response = llm_with_tools.invoke(messages)
    messages.append(response)

    if response.tool_calls:
        for tc in response.tool_calls:
            tool_name = tc["name"]
            print(f"  [工具] {tool_name}({tc['args']})")
            # →   [工具] search_employee({'name': '王五'})（示例，以模型解析为准）

            if tool_name in tool_map:
                result = tool_map[tool_name].invoke(tc["args"])
                print(f"  [结果] {result}")
                # →   [结果] {"部门": "大数据部", "职位": "技术经理", "工号": "E003"}
                messages.append(ToolMessage(content=str(result), tool_call_id=tc["id"]))

        final = llm_with_tools.invoke(messages)
        print(f"  [AI] {final.content}")
        # 预期输出（大模型生成，每次不同）↓
        #   [AI] 王五在大数据部，岗位为技术经理……
    else:
        print(f"  [AI] {response.content}")
        # 预期输出（大模型生成，每次不同）↓
        #   [AI] …


if __name__ == "__main__":
    #demo_bind_tools()
    demo_llm_decides()
    #demo_full_loop()
    #demo_multi_tool_call()
    #demo_tools_with_prompt()
