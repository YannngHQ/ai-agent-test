import json

import requests

GATEWAY_URL = "https://your-ai-gateway.example.com/api/v2/llm/chat"
API_KEY = "xxxxxxxxxxxxx"  # ⚠️ 替换为你的真实 API Key（不要提交到 Git！）

HEADERS = {
    "AI-Gateway-Uid": "",  # 按你的网关文档填写，不需要可留空
    "AI-Gateway-Product-Name": "",
    "AI-Gateway-Intention-Code": "",
    "X-Action-Id": "",
    "Content-Type": "application/json",
    "Authorization": f"Bearer {API_KEY}",
}


def chat(user_message: str, system_prompt: str = "你是一个有用的 AI 助手。") -> str:
    """非流式调用，返回完整回复"""
    payload = {
        "model": "qwen-max",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        "temperature": 0.6,
        "stream": False,
        "provider": "ali",
        "max_tokens": 4000,
    }
    resp = requests.post(GATEWAY_URL, headers=HEADERS, json=payload, timeout=60)
    if not resp.ok:
        print(f"请求失败: {resp.status_code} {resp.reason}")
        print(f"响应内容: {resp.text}")
        resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["text"]


def chat_stream(user_message: str, system_prompt: str = "你是一个有用的 AI 助手。"):
    """流式调用，逐步打印回复"""
    payload = {
        "model": "qwen-max",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        "temperature": 0.6,
        "stream": True,
        "provider": "ali",
        "max_tokens": 4000,
    }
    with requests.post(
        GATEWAY_URL, headers=HEADERS, json=payload, stream=True, timeout=60
    ) as resp:
        if not resp.ok:
            print(f"请求失败: {resp.status_code} {resp.reason}")
            print(f"响应内容: {resp.text}")
            resp.raise_for_status()
        for line in resp.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data:"):
                continue
            data_str = line.split("data:", 1)[1].strip()
            if data_str == "[DONE]":
                break
            chunk = json.loads(data_str)
            choice = chunk["choices"][0]
            content = (
                choice.get("text", "")
                or choice.get("delta", {}).get("content", "")
            )
            if content:
                print(content, end="", flush=True)
    print()


if __name__ == "__main__":
    print("=== 非流式调用 ===")
    answer = chat("介绍一下自己")
    print(answer)

    print("\n=== 流式调用 ===")
    chat_stream("用三句话解释什么是大语言模型")
