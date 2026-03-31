"""
PythonREPL 基本用法
====================

PythonREPL（Read-Eval-Print Loop）：让大模型写 Python 代码并直接执行。
模型生成代码 → PythonREPL 执行 → 返回运行结果。


一、核心组件
═══════════════════════════════════════════════════════════════════════
  PythonREPL             底层工具，直接执行 Python 代码字符串
  PythonREPLTool         封装成 LangChain Tool，可以被 Agent 调用
═══════════════════════════════════════════════════════════════════════


二、执行流程
═══════════════════════════════════════════════════════════════════════
  用户提问（自然语言）
       ↓ LLM
  生成 Python 代码
       ↓ PythonREPLTool
  执行代码，捕获输出
       ↓ LLM
  用执行结果回答用户
═══════════════════════════════════════════════════════════════════════


三、安全注意事项
═══════════════════════════════════════════════════════════════════════
  ⚠️ PythonREPL 会真实执行代码，生产环境务必做好沙箱隔离！
  - 不要在有敏感数据的环境运行
  - 可以限制可用模块（自定义 globals/locals）
  - 生产推荐用 Docker 容器隔离执行
═══════════════════════════════════════════════════════════════════════


四、Q&A
═══════════════════════════════════════════════════════════════════════
  Q: PythonREPL 和 PythonREPLTool 什么区别？
  A: PythonREPL 是底层类，手动调 .run("code")。
     PythonREPLTool 封装成 Tool，可以被 Agent 自动调用。

  Q: 执行的代码出错了会怎样？
  A: PythonREPL 会捕获异常并返回错误信息，不会导致程序崩溃。
═══════════════════════════════════════════════════════════════════════


运行：uv run python practice/02_tools_agent/11_python_repl_test.py
"""

from langchain_experimental.utilities import PythonREPL
from langchain_experimental.tools import PythonREPLTool
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from config import get_gateway_llm

llm = get_gateway_llm()


# ============================================================
# 1. PythonREPL 底层用法：直接执行代码
# ============================================================

def demo_python_repl_basic():
    """
    PythonREPL.run() 直接执行 Python 代码字符串。
    注意：代码里的 print 输出会被捕获并返回。
    """
    print("=== 1. PythonREPL 底层用法 ===\n")

    repl = PythonREPL()

    # --- 简单计算 ---
    result = repl.run("print(2 ** 10)")
    print(f"[计算] 2^10 = {result.strip()}")
    # 预期输出 ↓
    # [计算] 2^10 = 1024

    # --- 执行多行代码 ---
    code = """
data = [3, 1, 4, 1, 5, 9, 2, 6, 5, 3]
print(f"原始数据: {data}")
print(f"排序后: {sorted(data)}")
print(f"去重后: {sorted(set(data))}")
print(f"平均值: {sum(data)/len(data):.2f}")
print(f"最大值: {max(data)}, 最小值: {min(data)}")
"""
    result = repl.run(code)
    print(f"[多行代码]\n{result}")
    # 预期输出 ↓
    # [多行代码]
    # 原始数据: [3, 1, 4, 1, 5, 9, 2, 6, 5, 3]
    # 排序后: [1, 1, 2, 3, 3, 4, 5, 5, 6, 9]
    # 去重后: [1, 2, 3, 4, 5, 6, 9]
    # 平均值: 3.90
    # 最大值: 9, 最小值: 1

    # --- 错误处理 ---
    result = repl.run("print(1/0)")
    print(f"[错误处理] {result.strip()}")
    # 预期输出 ↓
    # [错误处理] ZeroDivisionError: division by zero


# ============================================================
# 2. PythonREPLTool：封装为 Agent 可用的工具
# ============================================================

def demo_python_repl_tool():
    """
    PythonREPLTool 封装后可以被 Agent 调用。
    Agent 自主决定什么时候写代码、写什么代码。
    """
    print("=== 2. PythonREPLTool + Agent ===\n")

    python_tool = PythonREPLTool()

    print(f"工具名: {python_tool.name}")
    print(f"工具描述: {python_tool.description[:80]}...")
    # 预期输出 ↓
    # 工具名: Python_REPL
    # 工具描述: A Python shell. Use this to execute python commands...

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是一个 Python 编程助手。\n"
         "当用户提出计算或数据处理需求时，使用 Python 工具编写并执行代码。\n"
         "代码中必须使用 print() 输出结果。"),
        ("human", "{input}"),
        MessagesPlaceholder("agent_scratchpad"),
    ])

    agent = create_tool_calling_agent(llm, [python_tool], prompt)
    executor = AgentExecutor(agent=agent, tools=[python_tool], verbose=True)

    # --- 数学计算 ---
    print("[测试1] 数学计算：")
    result = executor.invoke({"input": "计算斐波那契数列的前20项"})
    print(f"结果: {result['output']}")
    # 预期输出（大模型生成，每次不同）↓
    #   Invoking: `Python_REPL` with code:
    #   a, b = 0, 1
    #   fib = []
    #   for _ in range(20):
    #       fib.append(a)
    #       a, b = b, a + b
    #   print(fib)
    #   → [0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233, 377, 610, 987, 1597, 2584, 4181]

    # --- 数据分析 ---
    print("\n[测试2] 数据分析：")
    result = executor.invoke({
        "input": "有一组销售数据：[120,95,180,210,165,140,200,185,160,195]，"
                 "帮我算出平均值、中位数、标准差，并找出高于平均值的数据"
    })
    print(f"结果: {result['output']}")
    # 预期输出（大模型生成，每次不同）↓
    #   Invoking: `Python_REPL` with code:
    #   import statistics
    #   data = [120,95,180,210,165,140,200,185,160,195]
    #   avg = statistics.mean(data)
    #   med = statistics.median(data)
    #   std = statistics.stdev(data)
    #   above = [x for x in data if x > avg]
    #   print(f"平均值: {avg}, 中位数: {med}, 标准差: {std:.2f}")
    #   print(f"高于平均值: {above}")
    #   → 平均值: 165.0, 中位数: 172.5, 标准差: 37.16
    #     高于平均值: [180, 210, 200, 185, 195]


# ============================================================
# 3. 让 LLM 生成代码 → 手动执行（不用 Agent）
# ============================================================

def demo_llm_generate_code():
    """
    不用 Agent，手动让 LLM 生成代码，然后用 PythonREPL 执行。
    好处：对生成的代码有完全控制权（可以审查后再执行）。
    """
    print("=== 3. LLM 生成代码 + 手动执行 ===\n")

    from langchain_core.output_parsers import StrOutputParser

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是 Python 专家。根据用户需求生成 Python 代码。\n"
         "只返回代码，不要解释。代码中用 print() 输出结果。"
         "不要用 markdown 代码块包裹。"),
        ("human", "{request}"),
    ])

    chain = prompt | llm | StrOutputParser()

    request = "生成一个函数，输入一个列表，返回其中所有质数，然后用 [2,3,4,5,6,7,8,9,10,11,12,13] 测试"
    print(f"需求: {request}")

    code = chain.invoke({"request": request})
    print(f"\n生成的代码:\n{code}")
    # 预期输出（大模型生成，每次不同）↓
    # def find_primes(numbers):
    #     def is_prime(n):
    #         if n < 2: return False
    #         for i in range(2, int(n**0.5)+1):
    #             if n % i == 0: return False
    #         return True
    #     return [n for n in numbers if is_prime(n)]
    #
    # test_data = [2,3,4,5,6,7,8,9,10,11,12,13]
    # print(find_primes(test_data))

    repl = PythonREPL()
    print(f"\n执行结果:")
    output = repl.run(code)
    print(output)
    # 预期输出 ↓
    # [2, 3, 5, 7, 11, 13]


# ============================================================
# 4. PythonREPL 生成图表（文件保存）
# ============================================================

def demo_chart_generation():
    """
    让 Agent 用 matplotlib 生成图表并保存为文件。
    """
    print("=== 4. PythonREPL 生成图表 ===\n")

    python_tool = PythonREPLTool()

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是数据可视化专家。用 matplotlib 生成图表。\n"
         "图表保存到 /tmp/chart.png，中文用 SimHei 字体。\n"
         "代码末尾 print('图表已保存')。"),
        ("human", "{input}"),
        MessagesPlaceholder("agent_scratchpad"),
    ])

    agent = create_tool_calling_agent(llm, [python_tool], prompt)
    executor = AgentExecutor(agent=agent, tools=[python_tool], verbose=True)

    result = executor.invoke({
        "input": "画一个柱状图，展示各编程语言流行度：Python 30%, Java 17%, "
                 "JavaScript 15%, C++ 10%, Go 8%, Rust 5%, 其他 15%"
    })
    print(f"结果: {result['output']}")
    # 预期输出（大模型生成，每次不同）↓
    #   Invoking: `Python_REPL` with matplotlib code...
    #   图表已保存
    #   结果: 图表已生成并保存到 /tmp/chart.png


if __name__ == "__main__":
    demo_python_repl_basic()
    # demo_python_repl_tool()
    # demo_llm_generate_code()
    # demo_chart_generation()
