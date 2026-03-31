"""
统一配置管理 —— 所有 API Key、模型名、URL 只在 .env 里配置一次

使用方式：
    from config import get_gateway_llm, get_deepseek_llm, get_ollama_llm

    llm = get_gateway_llm()       # 企业自建 AI 网关（HTTP）
    llm = get_deepseek_llm()      # DeepSeek
    llm = get_bailian_llm()       # 阿里云百炼
    llm = get_ollama_llm()        # 本地 Ollama

配置文件：项目根目录的 .env 文件（已被 .gitignore 忽略，不会提交到 Git）
模板文件：.env.example（可以提交，不含真实 Key）
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")


# ============================================================
# 企业自建 AI 网关（HTTP，与 OpenAI Chat Completions 风格类似；URL/头字段按你的网关文档填写）
# ============================================================
GATEWAY_URL = os.getenv(
    "AI_GATEWAY_URL",
    "https://your-ai-gateway.example.com/api/v2/llm/chat",
)
GATEWAY_API_KEY = os.getenv("AI_GATEWAY_API_KEY", "")
GATEWAY_UID = os.getenv("AI_GATEWAY_UID", "")
GATEWAY_PRODUCT_NAME = os.getenv("AI_GATEWAY_PRODUCT_NAME", "")
GATEWAY_MODEL = os.getenv("AI_GATEWAY_MODEL", "qwen-max")
GATEWAY_PROVIDER = os.getenv("AI_GATEWAY_PROVIDER", "ali")

# ============================================================
# DeepSeek
# ============================================================
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

# ============================================================
# 阿里云百炼
# ============================================================
BAILIAN_API_KEY = os.getenv("BAILIAN_API_KEY", "")
BAILIAN_BASE_URL = os.getenv("BAILIAN_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
BAILIAN_MODEL = os.getenv("BAILIAN_MODEL", "qwen-max")

# ============================================================
# Ollama
# ============================================================
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

# ============================================================
# 高德地图 MCP Server
# ============================================================
AMAP_API_KEY = os.getenv("AMAP_API_KEY", "")


# ============================================================
# 工厂方法：一行代码获取 LLM 实例
# ============================================================

def get_gateway_llm(**kwargs):
    """获取企业自建 AI 网关的 LLM 实例（ChatGateway）"""
    from gateway_llm import ChatGateway
    return ChatGateway(
        gateway_url=kwargs.get("gateway_url", GATEWAY_URL),
        api_key=kwargs.get("api_key", GATEWAY_API_KEY),
        model_name=kwargs.get("model_name", GATEWAY_MODEL),
        provider=kwargs.get("provider", GATEWAY_PROVIDER),
        gateway_uid=kwargs.get("gateway_uid", GATEWAY_UID),
        gateway_product_name=kwargs.get("gateway_product_name", GATEWAY_PRODUCT_NAME),
        **{k: v for k, v in kwargs.items() if k not in (
            "gateway_url", "api_key", "model_name", "provider",
            "gateway_uid", "gateway_product_name"
        )},
    )


def get_deepseek_llm(**kwargs):
    """获取 DeepSeek 的 LLM 实例"""
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(
        model=kwargs.get("model", DEEPSEEK_MODEL),
        api_key=kwargs.get("api_key", DEEPSEEK_API_KEY),
        base_url=kwargs.get("base_url", DEEPSEEK_BASE_URL),
        **{k: v for k, v in kwargs.items() if k not in ("model", "api_key", "base_url")},
    )


def get_bailian_llm(**kwargs):
    """获取阿里云百炼的 LLM 实例"""
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(
        model=kwargs.get("model", BAILIAN_MODEL),
        api_key=kwargs.get("api_key", BAILIAN_API_KEY),
        base_url=kwargs.get("base_url", BAILIAN_BASE_URL),
        **{k: v for k, v in kwargs.items() if k not in ("model", "api_key", "base_url")},
    )


def get_ollama_llm(**kwargs):
    """获取本地 Ollama 的 LLM 实例"""
    from langchain_ollama import ChatOllama
    return ChatOllama(
        model=kwargs.get("model", OLLAMA_MODEL),
        base_url=kwargs.get("base_url", OLLAMA_BASE_URL),
        **{k: v for k, v in kwargs.items() if k not in ("model", "base_url")},
    )
