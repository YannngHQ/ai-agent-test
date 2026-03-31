"""
用 OpenAI SDK 直接调用阿里云百炼（DashScope）
================================================

这种方式不经过自建 HTTP 网关，直接调百炼的 OpenAI 兼容接口。
好处是可以用标准的 OpenAI SDK，写法更简洁。

运行方式：
    uv run python learn/extra_gateway/bailian_openai.py
"""

from openai import OpenAI

# ============================================================
# 方式一：直接调百炼（和你截图中的代码一样）
# ============================================================
# 百炼提供了 OpenAI 兼容接口，改个 base_url 就行
client = OpenAI(
    api_key="sk-xxxxxxxxxxxxx",  # ⚠️ 替换为你的百炼 API Key
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
)


def basic_chat():
    """基本对话"""
    print("=== 基本对话 ===")
    completion = client.chat.completions.create(
        model="qwen-max",
        messages=[
            {"role": "system", "content": "你是一个有用的助手。"},
            {"role": "user", "content": "你是谁？用一句话介绍自己"},
        ],
    )
    # 标准 OpenAI 返回格式，直接取 message.content
    print(completion.choices[0].message.content)
    print()


def chat_with_params():
    """带参数调用"""
    print("=== 带参数调用 ===")
    completion = client.chat.completions.create(
        model="qwen-max",
        messages=[
            {"role": "user", "content": "写一首关于编程的俳句"},
        ],
        temperature=0.8,
        max_tokens=200,
    )
    print(completion.choices[0].message.content)
    print()


def stream_chat():
    """流式调用"""
    print("=== 流式调用 ===")
    stream = client.chat.completions.create(
        model="qwen-max",
        messages=[
            {"role": "user", "content": "简单解释什么是 Agent"},
        ],
        stream=True,
    )
    for chunk in stream:
        delta = chunk.choices[0].delta
        if delta.content:
            print(delta.content, end="", flush=True)
    print("\n")


# ============================================================
# 方式二：用 OpenAI SDK 调自建 HTTP 网关（需要适配）
# ============================================================
# 因为 Gateway 返回格式不兼容 OpenAI SDK，
# 所以不能直接用。需要用 requests 调（见 gateway_chat.py）
#
# 如果你的自建网关以后升级为 OpenAI 兼容格式，
# 就可以像下面这样用：
#
# gateway_client = OpenAI(
#     api_key="your_gateway_key",
#     base_url="https://your-ai-gateway.example.com/api/v2",  # 假设路径兼容
#     default_headers={
#         "AI-Gateway-Uid": "<按网关要求>",
#         "AI-Gateway-Product-Name": "<按网关要求>",
#     },
# )


if __name__ == "__main__":
    basic_chat()
    chat_with_params()
    stream_chat()
