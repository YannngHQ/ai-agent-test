"""
快速验证脚本 —— 确认环境配置正常

运行：uv run python main.py

功能：
  1. 检查 .env 配置是否有效
  2. 调用百炼 LLM 做一次简单对话
  3. 如果成功，说明环境就绪，可以开始学习
"""

from config import (
    BAILIAN_API_KEY,
    DEEPSEEK_API_KEY,
    OLLAMA_BASE_URL,
    get_bailian_llm,
    get_ollama_llm,
)


def check_env():
    """检查环境配置"""
    print("=== 环境检查 ===\n")

    checks = [
        ("BAILIAN_API_KEY", bool(BAILIAN_API_KEY), "阿里云百炼（practice 默认 LLM）"),
        ("DEEPSEEK_API_KEY", bool(DEEPSEEK_API_KEY), "DeepSeek（可选）"),
        ("OLLAMA", False, f"本地 Ollama ({OLLAMA_BASE_URL})"),
    ]

    try:
        import requests
        resp = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=2)
        checks[2] = ("OLLAMA", resp.status_code == 200, f"本地 Ollama ({OLLAMA_BASE_URL})")
    except Exception:
        pass

    for name, ok, desc in checks:
        status = "✅" if ok else "❌"
        print(f"  {status} {name:<20} {desc}")
    # 预期输出 ↓
    # ✅ BAILIAN_API_KEY      阿里云百炼（practice 默认 LLM）
    # ❌ DEEPSEEK_API_KEY     DeepSeek（可选）
    # ❌ OLLAMA               本地 Ollama (http://localhost:11434)

    if not BAILIAN_API_KEY:
        print("\n⚠️  至少配置 BAILIAN_API_KEY 才能运行 practice/ 下的文件")
        print("   步骤：复制 .env.example → .env，填入 Key")
    return any(ok for _, ok, _ in checks)


def quick_test():
    """快速调用测试"""
    print("\n=== 快速调用测试 ===\n")
    try:
        llm = get_bailian_llm()
        result = llm.invoke("用一句话介绍你自己")
        print(f"  百炼回复: {result.content[:100]}")
        # 预期输出（大模型生成，每次不同）↓
        # 百炼回复: 我是通义千问，由阿里云开发的AI助手...
    except Exception as e:
        print(f"  百炼调用失败: {e}")
        print("  请检查 BAILIAN_API_KEY 是否正确")


if __name__ == "__main__":
    has_llm = check_env()
    if has_llm:
        quick_test()

    print("\n" + "=" * 50)
    print("开始学习: uv run python practice/01_basics/01_my_chat.py")
    print("学习索引: practice/INDEX.md")
