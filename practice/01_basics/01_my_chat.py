"""
练习：通过项目 config 工厂调用大模型（OpenAI 兼容接口）
对应教程：learn/phase1_basics/01_basic_chat.py

与教程相同：invoke / stream / 多轮消息的用法不变，仅 llm 的获取方式改为集中配置。

运行（在项目根目录）：uv run python practice/01_basics/01_my_chat.py
"""

import sys
from pathlib import Path

from langchain_core.messages import HumanMessage, SystemMessage

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from config import get_deepseek_llm

# ============================================================
# 切换不同后端：在上方 from config import … 引入对应工厂，改下一行赋值；
# 密钥与 base URL 在项目根目录 .env（见 .env.example）。
#   get_gateway_llm()   — 企业自建 HTTP AI 网关（AI_GATEWAY_*）
#   get_deepseek_llm()  — DeepSeek（DEEPSEEK_*）
#   get_bailian_llm()   — 阿里云百炼（BAILIAN_*）
#   get_ollama_llm()    — 本地 Ollama（OLLAMA_*）
# ============================================================
llm = get_deepseek_llm()


# 下面的代码和教程 01 完全一样，只是 llm 变量换了

# 1. invoke 同步调用
print("=== invoke ===")
# 预期输出: === invoke ===
response = llm.invoke("你好，用一句话介绍你自己")
print(response.content)
# 预期输出（大模型生成，每次不同）↓
# 你好，我是 DeepSeek，一个由深度求索公司开发的 AI 助手……

# 2. stream 流式输出
print("\n=== stream ===")
# 预期输出: （空行后）=== stream ===
for chunk in llm.stream("简单解释什么是 Agent"):
    print(chunk.content, end="", flush=True)
print()
# 预期输出（大模型流式生成，每次不同；多段 chunk 拼成一行，最后换行）↓
# Agent 一般指能感知环境、做决策并执行动作的智能体……

# 3. 多轮对话
print("\n=== 多轮对话 ===")
# 预期输出: （空行后）=== 多轮对话 ===
messages = [
    SystemMessage(content="你是一个 Python 专家，回答简洁。"),
    HumanMessage(content="列表推导式和 map 哪个快？"),
]
response = llm.invoke(messages)
print(response.content)
# 预期输出（大模型生成，每次不同）↓
# 通常列表推导式在 CPython 中更快；map 需函数调用，小任务差异不大……
