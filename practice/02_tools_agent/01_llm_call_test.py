"""
三种方式调用大模型 —— 对比测试

方式 1: ChatOpenAI 调 DeepSeek / 百炼（OpenAI 兼容接口）
方式 2: ChatGateway 调企业自建 HTTP AI 网关（LangChain 封装）
方式 3: requests 直接调企业自建 HTTP AI 网关（原始 HTTP）

运行全部：  uv run python practice/02_tools_agent/01_llm_call_test.py
只跑某个：  uv run python practice/02_tools_agent/01_llm_call_test.py 1   (只跑方式1)
           uv run python practice/02_tools_agent/01_llm_call_test.py 2   (只跑方式2)
           uv run python practice/02_tools_agent/01_llm_call_test.py 3   (只跑方式3)
"""

import sys
import json
from pathlib import Path

from langchain_community.chat_models import ChatOpenAI
from openai import api_key, base_url

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "learn" / "extra_gateway"))


# ============================================================
# 方式 1: ChatOpenAI（DeepSeek / 百炼）
# ============================================================
def test_openai_sdk():
    from config import get_deepseek_llm

    # --- DeepSeek ---
    llm = get_deepseek_llm()

    # --- 或者百炼 ---
    # from config import get_bailian_llm
    # llm = get_bailian_llm()

    print("=== 方式1: ChatOpenAI invoke ===")
    # 预期输出 ↓
    # === 方式1: ChatOpenAI invoke ===
    response = llm.invoke("你好，用一句话介绍你自己")
    print(response.content)
    # 预期输出（大模型生成，每次不同）↓
    # 你好，我是……（一句自我介绍）

    print("\n=== 方式1: ChatOpenAI stream ===")
    # 预期输出 ↓
    # （先一空行）
    # === 方式1: ChatOpenAI stream ===
    for chunk in llm.stream("简单介绍下什么是Agent"):
        print(chunk.content, end="", flush=True)
    print()
    # 预期输出（大模型流式生成，每次不同）↓
    # Agent 是……（流式拼成一行后换行）


# ============================================================
# 方式 2: ChatGateway（企业自建 HTTP AI 网关，LangChain 封装）
# ============================================================
def test_gateway_langchain():
    from config import get_gateway_llm

    llm = get_gateway_llm()

    print("=== 方式2: ChatGateway invoke ===")
    # 预期输出 ↓
    # === 方式2: ChatGateway invoke ===
    response = llm.invoke("你好，用一句话介绍你自己")
    print(response.content)
    # 预期输出（大模型生成，每次不同）↓
    # 你好，我是通义千问……（网关返回的助手自我介绍，措辞因模型而异）

    print("\n=== 方式2: ChatGateway stream ===")
    # 预期输出 ↓
    # （先一空行）
    # === 方式2: ChatGateway stream ===
    for chunk in llm.stream("简单介绍下什么是Agent"):
        print(chunk.content, end="", flush=True)
    print()
    # 预期输出（大模型流式生成，每次不同）↓
    # Agent 是……（多 chunk 拼成一行后换行）


# ============================================================
# 方式 3: requests 直接调企业自建 HTTP AI 网关
# ============================================================
def test_gateway_requests():
    import requests

    from config import (
        GATEWAY_API_KEY,
        GATEWAY_PRODUCT_NAME,
        GATEWAY_UID,
        GATEWAY_URL,
    )

    HEADERS = {
        "AI-Gateway-Uid": GATEWAY_UID,
        "AI-Gateway-Product-Name": GATEWAY_PRODUCT_NAME,
        "AI-Gateway-Intention-Code": "",
        "X-Action-Id": "",
        "Content-Type": "application/json",
        "Authorization": f"Bearer {GATEWAY_API_KEY}",
    }

    # --- 非流式 ---
    print("=== 方式3: requests 非流式 ===")
    # 预期输出 ↓
    # === 方式3: requests 非流式 ===
    payload = {
        "model": "qwen-max",
        "messages": [
            {"role": "system", "content": "你是一个有用的 AI 助手。"},
            {"role": "user", "content": "你好，用一句话介绍你自己"},
        ],
        "temperature": 0.6,
        "stream": False,
        "provider": "ali",
        "max_tokens": 4000,
    }
    resp = requests.post(GATEWAY_URL, headers=HEADERS, json=payload, timeout=60)
    resp.raise_for_status()
    data = resp.json()
    print(data["choices"][0]["text"])
    # 预期输出（网关返回文本，每次可能略有不同）↓
    # 你好，我是通义千问……

    # --- 流式 ---
    print("\n=== 方式3: requests 流式 ===")
    # 预期输出 ↓
    # （先一空行）
    # === 方式3: requests 流式 ===
    payload["stream"] = True
    payload["messages"][1]["content"] = "简单介绍下什么是Agent"
    with requests.post(GATEWAY_URL, headers=HEADERS, json=payload, stream=True, timeout=60) as resp:
        resp.raise_for_status()
        for line in resp.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data:"):
                continue
            data_str = line.split("data:", 1)[1].strip()
            if data_str == "[DONE]":
                break
            chunk_data = json.loads(data_str)
            choice = chunk_data["choices"][0]
            content = choice.get("text", "") or choice.get("delta", {}).get("content", "")
            if content:
                print(content, end="", flush=True)
    print()
    # 预期输出（SSE 流式拼接，每次不同）↓
    # Agent 通常指……（多 chunk 拼一行后换行）


def test():
    from config import get_deepseek_llm

    llm = get_deepseek_llm()

    result = llm.invoke("你是谁？")
    print(result.content)
    # 预期输出（大模型生成，每次不同）↓
    # 我是 DeepSeek / 通义千问……

    for e in llm.stream("你是谁？"):
        print(e, end="", flush=True)
    # 预期输出（流式；此处 print 的是 chunk 对象 repr，随实现/模型变化）↓
    # content='我' additional_kwargs={} …（多段 AIMessageChunk 连在一起）


# ============================================================
# 对比总结（运行后打印）
# ============================================================
def print_comparison():
    print("""
╔══════════════════════════════════════════════════════════════════╗
║                    三种调用方式对比                              ║
╠═══════════╦══════════════════╦══════════════════╦═══════════════╣
║           ║  方式1 ChatOpenAI ║  方式2 ChatGateway ║ 方式3 requests ║
╠═══════════╬══════════════════╬══════════════════╬═══════════════╣
║ 依赖      ║ langchain-openai ║ 自定义封装        ║ 只需 requests  ║
║ 接口协议  ║ OpenAI 兼容      ║ 企业网关          ║ 企业网关       ║
║ LangChain ║ ✅ 完全支持      ║ ✅ 完全支持       ║ ❌ 不支持     ║
║ Chain/Agent║ ✅ 直接用       ║ ✅ 直接用         ║ ❌ 需手动     ║
║ 适合场景  ║ 标准 API         ║ 企业自建网关      ║ 快速测试      ║
╚═══════════╩══════════════════╩══════════════════╩═══════════════╝
""")
    # 预期输出 ↓（与上方多行字符串一致，终端前后可能各有一空行）
    # ╔══════════════════════════════════════════════════════════════════╗
    # ║                    三种调用方式对比                              ║
    # ╠═══════════╦══════════════════╦══════════════════╦═══════════════╣
    # ║           ║  方式1 ChatOpenAI ║  方式2 ChatGateway ║ 方式3 requests ║
    # ╠═══════════╬══════════════════╬══════════════════╬═══════════════╣
    # ║ 依赖      ║ langchain-openai ║ 自定义封装        ║ 只需 requests  ║
    # ║ 接口协议  ║ OpenAI 兼容      ║ 企业网关          ║ 企业网关       ║
    # ║ LangChain ║ ✅ 完全支持      ║ ✅ 完全支持       ║ ❌ 不支持     ║
    # ║ Chain/Agent║ ✅ 直接用       ║ ✅ 直接用         ║ ❌ 需手动     ║
    # ║ 适合场景  ║ 标准 API         ║ 企业自建网关      ║ 快速测试      ║
    # ╚═══════════╩══════════════════╩══════════════════╩═══════════════╝


def main():
    """交互式菜单，选择要执行的方式"""
    menu = """
╔══════════════════════════════════════╗
║    大模型调用方式对比测试             ║
╠══════════════════════════════════════╣
║  1 - ChatOpenAI (DeepSeek/百炼)     ║
║  2 - ChatGateway (企业网关)          ║
║  3 - requests (企业网关 原始HTTP)     ║
║  4 - 全部运行                        ║
║  5 - 查看对比总结                    ║
║  0 - 退出                           ║
╚══════════════════════════════════════╝
"""
    funcs = {
        "1": ("方式1: ChatOpenAI", test_openai_sdk),
        "2": ("方式2: ChatGateway", test_gateway_langchain),
        "3": ("方式3: requests", test_gateway_requests),
    }

    while True:
        print(menu)
        # 预期输出 ↓（与 menu 变量多行字符串一致）
        # ╔══════════════════════════════════════╗
        # ║    大模型调用方式对比测试             ║
        # ╠══════════════════════════════════════╣
        # ║  1 - ChatOpenAI (DeepSeek/百炼)     ║
        # ║  2 - ChatGateway (企业网关)          ║
        # ║  3 - requests (企业网关 原始HTTP)     ║
        # ║  4 - 全部运行                        ║
        # ║  5 - 查看对比总结                    ║
        # ║  0 - 退出                           ║
        # ╚══════════════════════════════════════╝
        choice = input("请输入编号: ").strip()

        if choice == "0":
            print("退出。")
            # 预期输出 ↓
            # 退出。
            break
        elif choice == "5":
            print_comparison()
            # 预期输出: 与 print_comparison() 末尾注释中的表格一致
        elif choice == "4":
            for key, (name, func) in funcs.items():
                print(f"\n{'='*50}")
                print(f"▶ 运行 {name}")
                print('='*50)
                # 预期输出 ↓（name 随循环变化）
                # ==================================================
                # ▶ 运行 方式1: ChatOpenAI
                # ==================================================
                try:
                    func()
                except Exception as e:
                    print(f"⚠️ {name} 失败: {e}")
                    # 预期输出 ↓（仅失败时出现；异常信息因环境而异）
                    # ⚠️ 方式1: ChatOpenAI 失败: …
            print_comparison()
        elif choice in funcs:
            name, func = funcs[choice]
            print(f"\n▶ 运行 {name}\n")
            # 预期输出 ↓（name 随选项变化）
            # （空行）
            # ▶ 运行 方式1: ChatOpenAI
            # （空行）
            try:
                func()
            except Exception as e:
                print(f"⚠️ {name} 失败: {e}")
                # 预期输出 ↓（仅失败时出现）
                # ⚠️ 方式1: ChatOpenAI 失败: …
        else:
            print("无效输入，请输入 0-5")
            # 预期输出 ↓
            # 无效输入，请输入 0-5

        input("\n按回车继续...")
        # 预期输出: 打印「\n按回车继续...」后阻塞等待输入（无其它 print）


if __name__ == "__main__":
    # 直接调用想测试的方法，注释/取消注释切换
    # test_openai_sdk()
    # test_gateway_langchain()
    # test_gateway_requests()
    # print_comparison()
    main()  # 交互式菜单
# ============================================================
# 免费 API Key 获取指南
# ============================================================
#
# 【DeepSeek】（最推荐，额度最大）
#   注册地址: https://platform.deepseek.com/
#   免费额度: 注册送 2000 万 tokens（有效期 12 个月）
#   获取步骤:
#     1. 访问上面的地址，注册账号
#     2. 登录后点击左侧「API Keys」
#     3. 点击「创建 API Key」
#     4. 复制 Key，写入项目根目录 .env 的 DEEPSEEK_API_KEY（见 .env.example）
#   base_url: https://api.deepseek.com
#   可用模型: deepseek-chat (V3), deepseek-reasoner (R1)
#
# 【阿里云百炼】
#   注册地址: https://bailian.console.aliyun.com/
#   免费额度: 每个模型 100 万 tokens，总计 5000 万+（有效期 90 天）
#   获取步骤:
#     1. 用支付宝/淘宝登录阿里云
#     2. 搜索「百炼」并开通
#     3. 进入百炼控制台 → API Key 管理 → 创建
#   base_url: https://dashscope.aliyuncs.com/compatible-mode/v1
#   可用模型: qwen-max, qwen-plus, qwen-turbo 等
