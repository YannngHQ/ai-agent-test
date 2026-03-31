"""
使用 langchain.agents 快速创建和调用智能体
==========================================

智能体 (Agent) = LLM + 工具 + 推理循环
LLM 自己决定「要不要调工具」「调哪个工具」「怎么用工具返回的结果」。


一、Agent 的核心组成
═══════════════════════════════════════════════════════════════════════
  LLM (大脑)            负责推理、决策
  Tools (工具箱)        Agent 可以调用的外部能力
  Prompt (指令)         告诉 Agent 角色和行为规则
  AgentExecutor (执行器) 驱动 LLM → 工具 → LLM 的循环
═══════════════════════════════════════════════════════════════════════


二、创建 Agent 的两种方式
═══════════════════════════════════════════════════════════════════════
  方式 1：create_react_agent + AgentExecutor（经典，灵活可控）
    prompt  = hub.pull("hwchase17/react")
    agent   = create_react_agent(llm, tools, prompt)
    executor = AgentExecutor(agent=agent, tools=tools)

  方式 2：create_tool_calling_agent（推荐，更简洁）
    prompt  = ChatPromptTemplate.from_messages([...])
    agent   = create_tool_calling_agent(llm, tools, prompt)
    executor = AgentExecutor(agent=agent, tools=tools)
═══════════════════════════════════════════════════════════════════════


三、Agent 执行流程（ReAct 循环）
═══════════════════════════════════════════════════════════════════════
  用户提问 → LLM 思考 → 决定调工具 → 执行工具 → 结果喂回 LLM
           → LLM 再思考 → 可能再调工具 → ... → 最终回答用户
═══════════════════════════════════════════════════════════════════════


四、生产使用建议
═══════════════════════════════════════════════════════════════════════
  场景                   推荐方式
  ─────────────────────────────────────────────────────────────
  简单工具调用            create_tool_calling_agent（最简洁）
  需要自定义推理流程      create_react_agent（可控制 prompt）
  复杂多步骤工作流        LangGraph（更灵活，下一阶段学习）
═══════════════════════════════════════════════════════════════════════


五、Q&A
═══════════════════════════════════════════════════════════════════════
  Q: Agent 和 Chain 有什么区别？
  A: Chain 是固定流水线（prompt→llm→parser），顺序写死。
     Agent 有自主决策能力，LLM 自己判断调不调工具、调哪个。

  Q: AgentExecutor 的 verbose=True 有什么用？
  A: 打印完整的推理过程（思考→行动→观察），调试必备。
═══════════════════════════════════════════════════════════════════════


运行：uv run python practice/02_tools_agent/09_agent_create_test.py
"""

from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.tools import tool
from config import get_gateway_llm

llm = get_gateway_llm()


# ============================================================
# 工具定义：给 Agent 准备能力
# ============================================================

@tool
def search_weather(city: str) -> str:
    """查询指定城市的天气情况"""
    weather_db = {
        "北京": "晴天，28°C，东北风3级",
        "上海": "多云，26°C，东南风2级",
        "深圳": "雷阵雨，30°C，南风4级",
    }
    return weather_db.get(city, f"{city}：暂无天气数据")


@tool
def calculate(expression: str) -> str:
    """计算数学表达式，如 '2+3*4'"""
    try:
        result = eval(expression)
        return f"{expression} = {result}"
    except Exception as e:
        return f"计算出错：{e}"


@tool
def search_knowledge(query: str) -> str:
    """搜索内部知识库，返回相关信息"""
    knowledge = {
        "年假": "员工入职满1年可享受5天年假，满10年享10天，满20年享15天。",
        "报销": "差旅费需在出差结束后7个工作日内提交，附发票原件。",
        "请假": "请假需提前1天在OA系统提交申请，3天以上需部门经理审批。",
    }
    for key, value in knowledge.items():
        if key in query:
            return value
    return f"未找到与'{query}'相关的信息"


tools = [search_weather, calculate, search_knowledge]


# ============================================================
# 示例 1：create_tool_calling_agent（推荐方式）
# ============================================================

def demo_tool_calling_agent():
    """
    create_tool_calling_agent：让支持 function calling 的模型自动选择工具。
    这是最推荐的方式，代码最简洁。

    核心三步：
      1. 定义 prompt（必须包含 MessagesPlaceholder("agent_scratchpad")）
      2. create_tool_calling_agent(llm, tools, prompt) 创建 agent
      3. AgentExecutor(agent, tools) 创建执行器并 invoke
    """
    print("=== 1. create_tool_calling_agent（推荐）===\n")

    prompt = ChatPromptTemplate.from_messages([
        ("system", "你是一个智能助手，可以查天气、做计算、搜知识库。"
                   "回答要简洁专业。"),
        ("human", "{input}"),
        MessagesPlaceholder("agent_scratchpad"),
    ])
    # 预期输出 ↓
    # （无输出，这里只是定义 prompt）

    agent = create_tool_calling_agent(llm, tools, prompt)
    executor = AgentExecutor(agent=agent, tools=tools, verbose=True)

    # --- 测试 1：需要调工具 ---
    print("[测试1] 需要调工具的问题：")
    result = executor.invoke({"input": "北京今天天气怎么样？"})
    print(f"最终回答: {result['output']}")
    # 预期输出（verbose=True 会打印推理过程，大模型生成，每次不同）↓
    #   > Entering new AgentExecutor chain...
    #   Invoking: `search_weather` with `{'city': '北京'}`
    #   晴天，28°C，东北风3级
    #   最终回答: 北京今天晴天，气温28°C，东北风3级。

    # --- 测试 2：需要计算 ---
    print("\n[测试2] 需要计算的问题：")
    result = executor.invoke({"input": "帮我算一下 (15 * 32 + 180) / 5"})
    print(f"最终回答: {result['output']}")
    # 预期输出（大模型生成，每次不同）↓
    #   Invoking: `calculate` with `{'expression': '(15 * 32 + 180) / 5'}`
    #   (15 * 32 + 180) / 5 = 132.0
    #   最终回答: 计算结果是 132.0。

    # --- 测试 3：不需要工具，直接回答 ---
    print("\n[测试3] 不需要工具的问题：")
    result = executor.invoke({"input": "你好，介绍一下你自己"})
    print(f"最终回答: {result['output']}")
    # 预期输出（大模型生成，每次不同）↓
    #   （LLM 判断不需要调工具，直接回答）
    #   最终回答: 你好！我是智能助手，可以帮你查天气、做计算、搜索知识库...

    # --- 测试 4：搜索知识库 ---
    print("\n[测试4] 搜索知识库：")
    result = executor.invoke({"input": "公司年假制度是怎样的？"})
    print(f"最终回答: {result['output']}")
    # 预期输出（大模型生成，每次不同）↓
    #   Invoking: `search_knowledge` with `{'query': '年假'}`
    #   员工入职满1年可享受5天年假，满10年享10天，满20年享15天。
    #   最终回答: 根据公司制度，入职满1年享5天年假，满10年享10天，满20年享15天。


# ============================================================
# 示例 2：自定义 Agent Prompt（增强版）
# ============================================================

def demo_custom_prompt_agent():
    """
    通过自定义 prompt 让 Agent 具有特定角色和行为约束。
    """
    print("=== 2. 自定义角色的 Agent ===\n")

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是某科技公司的 IT 运维助手，名叫小维。\n"
         "行为规则：\n"
         "1. 用中文回答，语气友好专业\n"
         "2. 涉及计算时必须使用计算工具，不要心算\n"
         "3. 回答末尾加上'——小维'签名\n"
         "4. 如果问题超出你的能力范围，建议用户联系 IT 部门"),
        ("human", "{input}"),
        MessagesPlaceholder("agent_scratchpad"),
    ])

    agent = create_tool_calling_agent(llm, tools, prompt)
    executor = AgentExecutor(agent=agent, tools=tools, verbose=True)

    print("[自定义角色测试]")
    result = executor.invoke({
        "input": "帮我算一下：如果团队有12人，每人每天需要2个工位，租3个月，"
                 "每个工位每月800元，总费用是多少？"
    })
    print(f"最终回答:\n{result['output']}")
    # 预期输出（大模型生成，每次不同）↓
    #   Invoking: `calculate` with `{'expression': '12 * 2 * 3 * 800'}`
    #   12 * 2 * 3 * 800 = 57600
    #   最终回答:
    #   团队12人，每人2个工位，3个月，每工位800元/月，
    #   总费用 = 12 × 2 × 3 × 800 = 57,600 元。——小维


# ============================================================
# 示例 3：Agent 多轮对话（带历史记录）
# ============================================================

def demo_agent_with_history():
    """
    Agent 也支持多轮对话，通过 MessagesPlaceholder 传入历史消息。
    """
    print("=== 3. Agent 多轮对话 ===\n")

    prompt = ChatPromptTemplate.from_messages([
        ("system", "你是一个智能助手，记住用户之前说过的话。"),
        MessagesPlaceholder("chat_history"),
        ("human", "{input}"),
        MessagesPlaceholder("agent_scratchpad"),
    ])

    agent = create_tool_calling_agent(llm, tools, prompt)
    executor = AgentExecutor(agent=agent, tools=tools, verbose=False)

    chat_history = []

    questions = [
        "我叫张三，在北京工作",
        "帮我查一下我所在城市的天气",
        "公司请假流程是什么？",
    ]

    from langchain_core.messages import HumanMessage, AIMessage

    for q in questions:
        print(f"用户: {q}")
        result = executor.invoke({
            "input": q,
            "chat_history": chat_history,
        })
        answer = result["output"]
        print(f"助手: {answer}\n")
        chat_history.append(HumanMessage(content=q))
        chat_history.append(AIMessage(content=answer))
    # 预期输出（大模型生成，每次不同）↓
    #   用户: 我叫张三，在北京工作
    #   助手: 你好张三！很高兴认识你。
    #
    #   用户: 帮我查一下我所在城市的天气
    #   助手: 北京今天晴天，28°C，东北风3级。（Agent 记住了用户在北京）
    #
    #   用户: 公司请假流程是什么？
    #   助手: 请假需提前1天在OA系统提交申请，3天以上需部门经理审批。


# ============================================================
# 示例 4：控制 Agent 最大迭代次数
# ============================================================

def demo_agent_max_iterations():
    """
    防止 Agent 陷入无限循环，设置 max_iterations。
    """
    print("=== 4. Agent 最大迭代次数 ===\n")

    prompt = ChatPromptTemplate.from_messages([
        ("system", "你是一个助手。"),
        ("human", "{input}"),
        MessagesPlaceholder("agent_scratchpad"),
    ])

    agent = create_tool_calling_agent(llm, tools, prompt)

    executor = AgentExecutor(
        agent=agent,
        tools=tools,
        verbose=True,
        max_iterations=3,
        handle_parsing_errors=True,
    )
    # max_iterations=3  → 最多调 3 轮工具就停
    # handle_parsing_errors=True → 解析出错时不崩溃，继续运行

    result = executor.invoke({"input": "深圳天气如何？"})
    print(f"最终回答: {result['output']}")
    # 预期输出（大模型生成，每次不同）↓
    #   Invoking: `search_weather` with `{'city': '深圳'}`
    #   雷阵雨，30°C，南风4级
    #   最终回答: 深圳目前雷阵雨，气温30°C，南风4级，出门记得带伞。


if __name__ == "__main__":
    demo_tool_calling_agent()
    # demo_custom_prompt_agent()
    # demo_agent_with_history()
    # demo_agent_max_iterations()
