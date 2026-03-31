"""
=============================================================
练习：代码助手 Agent（工具：生成 / 审查 / 解释 / 修 Bug）
=============================================================

| 要点 | 说明 |
|------|------|
| Agent | create_react_agent + 多工具 |
| LLM | 百炼 `get_bailian_llm()` |

【运行命令】
    uv run python practice/12_real_world/05_code_assistant_test.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from config import get_bailian_llm
from langchain_core.messages import HumanMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent

llm = get_bailian_llm()


@tool
def generate_code(description: str, language: str = "python") -> str:
    """根据功能描述生成代码。
    参数 description: 需要实现的功能描述
    参数 language: 编程语言，默认 python
    """
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "你是一个高级 {language} 开发者。根据需求生成高质量代码。"
                "要求：代码简洁、有类型注解（如适用）、有 docstring、遵循最佳实践。"
                "只输出代码，不要多余解释。",
            ),
            ("human", "{description}"),
        ]
    )
    chain = prompt | llm | StrOutputParser()
    try:
        return chain.invoke({"language": language, "description": description})
    except Exception as e:
        return f"生成失败（模型不可用：{e}）"


@tool
def review_code(code: str) -> str:
    """审查代码，找出潜在问题并给出改进建议。
    参数 code: 需要审查的代码
    """
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "你是一个资深代码审查员。请从以下角度审查代码：\n"
                "1. 🐛 Bug 和潜在问题\n"
                "2. ⚡ 性能优化建议\n"
                "3. 🔒 安全风险\n"
                "4. 📖 可读性和最佳实践\n"
                "5. 🧪 可测试性\n"
                "给出具体、可操作的改进建议。",
            ),
            ("human", "请审查以下代码:\n```\n{code}\n```"),
        ]
    )
    chain = prompt | llm | StrOutputParser()
    try:
        return chain.invoke({"code": code})
    except Exception as e:
        return f"审查失败（模型不可用：{e}）"


@tool
def explain_code(code: str) -> str:
    """用通俗的语言解释代码的功能和逻辑。
    参数 code: 需要解释的代码
    """
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "你是一个编程教师。用通俗易懂的中文解释代码。"
                "要求：\n"
                "1. 先用一句话概括代码的整体功能\n"
                "2. 逐块解释核心逻辑\n"
                "3. 标注关键的设计模式或算法\n"
                "4. 适合初学者理解",
            ),
            ("human", "请解释以下代码:\n```\n{code}\n```"),
        ]
    )
    chain = prompt | llm | StrOutputParser()
    try:
        return chain.invoke({"code": code})
    except Exception as e:
        return f"解释失败（模型不可用：{e}）"


@tool
def fix_bug(code: str, error_description: str) -> str:
    """修复代码中的 Bug。
    参数 code: 有 Bug 的代码
    参数 error_description: 错误描述或报错信息
    """
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "你是一个 Bug 修复专家。分析代码问题并给出修复方案。"
                "输出格式：\n"
                "1. 问题分析：Bug 的原因\n"
                "2. 修复方案：具体怎么改\n"
                "3. 修复后的完整代码",
            ),
            ("human", "代码:\n```\n{code}\n```\n\n错误描述: {error}"),
        ]
    )
    chain = prompt | llm | StrOutputParser()
    try:
        return chain.invoke({"code": code, "error": error_description})
    except Exception as e:
        return f"修复建议生成失败（模型不可用：{e}）"


SYSTEM_PROMPT = """你是一个专业的编程助手，名叫 CodeBot。

你有以下能力（通过工具实现）：
1. generate_code - 根据描述生成代码
2. review_code - 审查代码质量
3. explain_code - 解释代码逻辑
4. fix_bug - 修复代码 Bug

工作规则：
- 根据用户需求选择合适的工具
- 如果用户给了代码请你检查，使用 review_code
- 如果用户描述了一个功能需求，使用 generate_code
- 如果用户说代码有 Bug，使用 fix_bug
- 用中文回答
"""

tools = [generate_code, review_code, explain_code, fix_bug]
agent = create_react_agent(model=llm, tools=tools, prompt=SYSTEM_PROMPT)


def ask(question: str):
    print(f"\n{'=' * 60}")
    print(f"👤 {question}")
    print(f"{'=' * 60}")

    try:
        result = agent.invoke({"messages": [HumanMessage(content=question)]})
    except Exception as e:
        print(f"\n❌ Agent 调用失败: {e}\n")
        return

    for msg in result["messages"]:
        if hasattr(msg, "tool_calls") and msg.tool_calls:
            for tc in msg.tool_calls:
                args_preview = str(tc["args"])[:60]
                print(f"  🔧 调用: {tc['name']}({args_preview}...)")

    final = result["messages"][-1]
    print(f"\n🤖 CodeBot:\n{final.content}")


def main():
    print("💻 代码助手 Agent (CodeBot) 启动\n")

    ask("帮我写一个 Python 函数，实现 LRU 缓存，支持 get 和 put 操作")

    ask("""请审查这段代码:
def get_user_data(user_id):
    import sqlite3
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    result = cursor.execute(f"SELECT * FROM users WHERE id = {user_id}")
    return result.fetchone()""")

    ask("""解释这段代码在做什么:
def fibonacci():
    a, b = 0, 1
    while True:
        yield a
        a, b = b, a + b""")

    ask("""这段代码运行报错 IndexError，帮我修复:
def get_first_and_last(items):
    first = items[0]
    last = items[-1]
    return first, last

result = get_first_and_last([])""")

    print()


if __name__ == "__main__":
    main()
