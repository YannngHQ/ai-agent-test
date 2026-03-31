"""使用 AI Gateway + LangGraph 构建一个带工具调用的 Agent 示例。"""

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from gateway_llm import ChatGateway

API_KEY = "xxxxxxxxxxxxx"  # 替换为你的真实 token


@tool
def get_weather(city: str) -> str:
    """查询指定城市的天气信息"""
    fake_data = {
        "北京": "晴，25°C，微风",
        "上海": "多云，22°C，东南风3级",
        "深圳": "阵雨，28°C，湿度85%",
    }
    return fake_data.get(city, f"{city}：暂无天气数据")


@tool
def calculate(expression: str) -> str:
    """计算数学表达式，如 '2+3*4'"""
    try:
        return str(eval(expression))
    except Exception as e:
        return f"计算错误: {e}"


def demo_basic_chat():
    """最基本的对话"""
    print("=== 基本对话 ===")
    llm = ChatGateway(api_key=API_KEY)
    response = llm.invoke("你好，用一句话介绍你自己")
    print(response.content)
    print()


def demo_stream():
    """流式对话"""
    print("=== 流式对话 ===")
    llm = ChatGateway(api_key=API_KEY)
    for chunk in llm.stream("简单解释什么是 Agent"):
        print(chunk.content, end="", flush=True)
    print("\n")


def demo_multi_turn():
    """多轮对话 + System Prompt"""
    print("=== 多轮对话 ===")
    llm = ChatGateway(api_key=API_KEY, temperature=0.3)
    messages = [
        SystemMessage(content="你是一个资深 Python 开发者，回答简洁专业。"),
        HumanMessage(content="用 LangChain 做 Agent 开发的核心步骤是什么？"),
    ]
    response = llm.invoke(messages)
    print(response.content)
    print()


def demo_chain():
    """LangChain 链式调用（Prompt + LLM + Parser）"""
    print("=== Chain 链式调用 ===")
    from langchain_core.output_parsers import StrOutputParser
    from langchain_core.prompts import ChatPromptTemplate

    llm = ChatGateway(api_key=API_KEY)
    prompt = ChatPromptTemplate.from_messages([
        ("system", "你是一个翻译专家，将用户输入翻译为{language}。只输出翻译结果。"),
        ("human", "{text}"),
    ])
    chain = prompt | llm | StrOutputParser()
    result = chain.invoke({"language": "英文", "text": "大语言模型正在改变软件开发的方式"})
    print(result)
    print()


if __name__ == "__main__":
    demo_basic_chat()
    demo_stream()
    demo_multi_turn()
    demo_chain()
