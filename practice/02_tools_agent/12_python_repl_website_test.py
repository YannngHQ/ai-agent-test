"""
利用 PythonREPLTool 自动编写企业官网
====================================

让 Agent 用 PythonREPLTool 自动生成企业官网的 HTML/CSS/JS 代码并保存为文件。
这是 PythonREPL 的实战应用：从自然语言需求 → 自动生成完整网页。


一、实现思路
═══════════════════════════════════════════════════════════════════════
  用户描述需求（自然语言）
       ↓ Agent + LLM
  理解需求，生成 Python 代码（代码内容是写文件）
       ↓ PythonREPLTool
  执行 Python 代码，生成 HTML/CSS/JS 文件
       ↓
  企业官网文件就绪，用浏览器打开即可
═══════════════════════════════════════════════════════════════════════


二、为什么用 PythonREPL 而不是直接让 LLM 输出 HTML？
═══════════════════════════════════════════════════════════════════════
  直接输出 HTML：
    - 只能输出一个文件
    - 需要手动复制保存
    - 无法自动创建目录结构

  PythonREPL 生成：
    - 可以同时生成多个文件（HTML + CSS + JS）
    - 自动创建目录结构
    - 代码里可以做变量替换、模板渲染等
    - 可以自动打开浏览器预览
═══════════════════════════════════════════════════════════════════════


运行：uv run python practice/02_tools_agent/12_python_repl_website_test.py
"""

import os
from langchain_experimental.tools import PythonREPLTool
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser
from config import get_gateway_llm

llm = get_gateway_llm()

OUTPUT_DIR = "/tmp/company_website"


# ============================================================
# 1. 单页企业官网（Agent 自动生成）
# ============================================================

def demo_single_page():
    """
    让 Agent 根据企业信息自动生成一个单页官网。
    Agent 会用 PythonREPLTool 执行写文件的代码。
    """
    print("=== 1. Agent 自动生成单页企业官网 ===\n")

    python_tool = PythonREPLTool()

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是一个前端开发专家。用户给你企业信息，你要：\n"
         "1. 用 Python 代码生成一个现代化的企业官网 HTML 文件\n"
         "2. HTML 内嵌 CSS 和 JS，一个文件搞定\n"
         "3. 设计要求：响应式布局、现代配色、有导航栏/主页/关于/服务/联系模块\n"
         f"4. 文件保存到 {OUTPUT_DIR}/index.html\n"
         f"5. 先用 os.makedirs('{OUTPUT_DIR}', exist_ok=True) 创建目录\n"
         "6. 代码最后 print('网页已生成: ' + 文件完整路径)"),
        ("human", "{input}"),
        MessagesPlaceholder("agent_scratchpad"),
    ])

    agent = create_tool_calling_agent(llm, [python_tool], prompt)
    executor = AgentExecutor(
        agent=agent,
        tools=[python_tool],
        verbose=True,
        max_iterations=5,
    )

    result = executor.invoke({
        "input": (
            "帮我生成一个企业官网，信息如下：\n"
            "- 公司名称：星辰科技有限公司\n"
            "- 英文名：StarTech Inc.\n"
            "- 主营业务：AI 解决方案、大数据分析、云计算服务\n"
            "- 成立年份：2020\n"
            "- 联系邮箱：contact@startech.com\n"
            "- 公司地址：北京市海淀区中关村科技园\n"
            "- 企业口号：用 AI 驱动未来\n"
            "- 配色风格：科技蓝 + 白色\n"
        )
    })
    print(f"\n结果: {result['output']}")
    # 预期输出（大模型生成，每次不同）↓
    #   Invoking: `Python_REPL` with code...
    #   （Agent 会生成包含 os.makedirs 和 open().write() 的 Python 代码）
    #   网页已生成: /tmp/company_website/index.html
    #   结果: 已成功生成星辰科技官网...

    if os.path.exists(f"{OUTPUT_DIR}/index.html"):
        size = os.path.getsize(f"{OUTPUT_DIR}/index.html")
        print(f"\n文件验证: {OUTPUT_DIR}/index.html ({size} bytes)")
        # 预期输出 ↓
        # 文件验证: /tmp/company_website/index.html (5234 bytes)
    else:
        print("\n文件未生成，可能需要重试")


# ============================================================
# 2. 多页网站（分步生成）
# ============================================================

def demo_multi_page():
    """
    让 Agent 分步生成多页网站：首页 + 关于页 + 服务页 + 联系页。
    用多次调用，每次生成一个页面。
    """
    print("=== 2. Agent 分步生成多页网站 ===\n")

    python_tool = PythonREPLTool()

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是前端专家。根据需求生成网页文件。\n"
         "用 Python 代码写文件，代码末尾 print 文件路径。\n"
         f"目录：{OUTPUT_DIR}/multi/\n"
         f"先 os.makedirs('{OUTPUT_DIR}/multi', exist_ok=True)"),
        ("human", "{input}"),
        MessagesPlaceholder("agent_scratchpad"),
    ])

    agent = create_tool_calling_agent(llm, [python_tool], prompt)
    executor = AgentExecutor(
        agent=agent,
        tools=[python_tool],
        verbose=True,
        max_iterations=5,
    )

    pages = [
        ("首页 index.html",
         "生成首页：导航栏(首页/关于/服务/联系)、大 Banner '星辰科技 - 用AI驱动未来'、"
         "三个核心服务卡片、底部版权信息。文件名 index.html"),
        ("关于页 about.html",
         "生成关于我们页面：公司简介、发展历程(2020成立/2022获融资/2024客户突破100家)、"
         "团队介绍(3位核心成员)。文件名 about.html"),
        ("服务页 services.html",
         "生成服务页面：三大服务详情(AI解决方案/大数据分析/云计算服务)，"
         "每个服务有图标、描述、价格方案。文件名 services.html"),
    ]

    for page_name, page_desc in pages:
        print(f"\n--- 生成: {page_name} ---")
        result = executor.invoke({"input": page_desc})
        print(f"结果: {result['output'][:100]}...")
    # 预期输出（大模型生成，每次不同）↓
    #   --- 生成: 首页 index.html ---
    #   Invoking: `Python_REPL` with code...
    #   结果: 首页已生成到 /tmp/company_website/multi/index.html...
    #
    #   --- 生成: 关于页 about.html ---
    #   结果: 关于页面已生成到 /tmp/company_website/multi/about.html...
    #
    #   --- 生成: 服务页 services.html ---
    #   结果: 服务页面已生成到 /tmp/company_website/multi/services.html...

    multi_dir = f"{OUTPUT_DIR}/multi"
    if os.path.exists(multi_dir):
        files = os.listdir(multi_dir)
        print(f"\n生成的文件: {files}")
        for f in files:
            size = os.path.getsize(os.path.join(multi_dir, f))
            print(f"  {f}: {size} bytes")
    # 预期输出 ↓
    # 生成的文件: ['index.html', 'about.html', 'services.html']
    #   index.html: 4521 bytes
    #   about.html: 3890 bytes
    #   services.html: 4102 bytes


# ============================================================
# 3. 不用 Agent，链式生成（更可控）
# ============================================================

def demo_chain_generate():
    """
    不用 Agent，用 Chain 让 LLM 直接生成 HTML 代码，
    然后手动用 PythonREPL 写文件。好处：对输出有完全控制权。
    """
    print("=== 3. Chain 生成 + 手动写文件 ===\n")

    from langchain_experimental.utilities import PythonREPL

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是前端专家。生成一个完整的企业官网 HTML 页面。\n"
         "要求：单文件、内嵌CSS/JS、响应式、现代设计。\n"
         "只返回 HTML 代码，不要解释，不要 markdown 代码块。"),
        ("human",
         "公司：{company}\n"
         "业务：{business}\n"
         "口号：{slogan}\n"
         "配色：{color_scheme}"),
    ])

    chain = prompt | llm | StrOutputParser()

    print("正在生成 HTML...")
    html_code = chain.invoke({
        "company": "云帆数据科技",
        "business": "数据中台、BI 报表、实时计算",
        "slogan": "让数据创造价值",
        "color_scheme": "深蓝渐变 + 白色",
    })
    # 预期输出（大模型生成，每次不同）↓
    # （会返回完整的 HTML 代码字符串）

    output_path = f"{OUTPUT_DIR}/chain_demo.html"
    repl = PythonREPL()
    save_code = f"""
import os
os.makedirs('{OUTPUT_DIR}', exist_ok=True)
html = '''{html_code}'''
with open('{output_path}', 'w', encoding='utf-8') as f:
    f.write(html)
print(f'文件已保存: {output_path}')
print(f'文件大小: {{os.path.getsize("{output_path}")}} bytes')
"""
    result = repl.run(save_code)
    print(result)
    # 预期输出 ↓
    # 文件已保存: /tmp/company_website/chain_demo.html
    # 文件大小: 4567 bytes

    if os.path.exists(output_path):
        with open(output_path, "r", encoding="utf-8") as f:
            content = f.read()
        print(f"HTML 预览（前200字符）:\n{content[:200]}...")
        # 预期输出 ↓
        # HTML 预览（前200字符）:
        # <!DOCTYPE html>
        # <html lang="zh-CN">
        # <head>
        #     <meta charset="UTF-8">
        #     <meta name="viewport" content="width=device-width, initial-scale=1.0">
        #     <title>云帆数据科技</title>...


if __name__ == "__main__":
    demo_single_page()
    # demo_multi_page()
    # demo_chain_generate()
