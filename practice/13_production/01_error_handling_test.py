"""
=============================================================
练习：错误处理与重试（生产向 LLM 调用）
=============================================================

| 要点 | 说明 |
|------|------|
| 模式 | 重试、Fallback、结构化校验、超时、日志 |
| LLM | 百炼 `get_bailian_llm()` |

【运行命令】
    uv run python practice/13_production/01_error_handling_test.py
"""

import logging
import sys
import time
from functools import wraps
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from config import get_bailian_llm
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

llm = get_bailian_llm()


def retry_with_backoff(max_retries=3, base_delay=1.0):
    """指数退避重试装饰器。"""

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if attempt == max_retries:
                        print(f"  ❌ 重试 {max_retries} 次后仍失败: {e}")
                        raise
                    delay = base_delay * (2**attempt)
                    print(f"  ⚠️ 第 {attempt + 1} 次失败: {e}, {delay}秒后重试...")
                    time.sleep(delay)

        return wrapper

    return decorator


@retry_with_backoff(max_retries=2, base_delay=0.5)
def safe_llm_call(question: str) -> str:
    """带重试的 LLM 调用"""
    response = llm.invoke(question)
    return response.content


def demo_retry():
    print("=" * 50)
    print("模式一：重试机制")
    print("=" * 50)

    try:
        result = safe_llm_call("用一句话解释什么是微服务")
        print(f"  结果: {result}")
    except Exception as e:
        print(f"  ❌ 演示失败: {e}")
    print()


def llm_with_fallback(question: str, fallback_answer: str = "抱歉，暂时无法回答") -> str:
    """带降级的 LLM 调用。"""
    try:
        response = llm.invoke(question)
        return response.content
    except Exception as e:
        print(f"  ⚠️ 模型调用失败: {e}")
        print("  📋 使用降级回答")
        return fallback_answer


def demo_fallback():
    print("=" * 50)
    print("模式二：Fallback 降级策略")
    print("=" * 50)

    result = llm_with_fallback(
        "你好",
        fallback_answer="您好，系统繁忙，请稍后再试。",
    )
    print(f"  结果: {result}")
    print()


class AnalysisResult(BaseModel):
    """结构化分析结果"""

    sentiment: str = Field(description="情感倾向：positive/negative/neutral")
    confidence: float = Field(description="置信度 0-1")
    keywords: list[str] = Field(description="关键词列表")


def validated_analysis(text: str, max_attempts: int = 3) -> AnalysisResult | None:
    """带输出验证的 LLM 调用。"""
    structured_llm = llm.with_structured_output(AnalysisResult)

    for attempt in range(max_attempts):
        try:
            result = structured_llm.invoke(f"分析以下文本的情感倾向：{text}")
            if result.sentiment not in ["positive", "negative", "neutral"]:
                raise ValueError(f"无效的情感值: {result.sentiment}")
            if not 0 <= result.confidence <= 1:
                raise ValueError(f"置信度超出范围: {result.confidence}")
            return result
        except Exception as e:
            print(f"  ⚠️ 第 {attempt + 1} 次输出验证失败: {e}")

    print("  ❌ 多次尝试后仍无法获得有效输出")
    return None


def demo_validation():
    print("=" * 50)
    print("模式三：输出验证")
    print("=" * 50)

    result = validated_analysis("这家餐厅的服务太好了，菜品也非常美味！")
    if result:
        print(f"  情感: {result.sentiment}")
        print(f"  置信度: {result.confidence}")
        print(f"  关键词: {result.keywords}")
    print()


def demo_timeout():
    print("=" * 50)
    print("模式四：超时控制")
    print("=" * 50)

    llm_with_timeout = get_bailian_llm(timeout=30)

    try:
        response = llm_with_timeout.invoke("用一句话介绍 Python")
        print(f"  结果: {response.content}")
    except Exception as e:
        print(f"  ⏰ 调用超时或失败: {e}")
    print()


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("agent")


def logged_llm_call(question: str) -> str:
    """带日志的 LLM 调用"""
    logger.info(f"LLM 调用开始 | 输入长度: {len(question)}")
    start_time = time.time()

    try:
        response = llm.invoke(question)
        elapsed = time.time() - start_time
        logger.info(
            f"LLM 调用成功 | 耗时: {elapsed:.2f}s | " f"输出长度: {len(response.content)}"
        )
        return response.content
    except Exception as e:
        elapsed = time.time() - start_time
        logger.error(f"LLM 调用失败 | 耗时: {elapsed:.2f}s | 错误: {e}")
        raise


def demo_logging():
    print("=" * 50)
    print("模式五：日志记录")
    print("=" * 50)

    try:
        result = logged_llm_call("用一句话解释什么是 Docker")
        print(f"  结果: {result}")
    except Exception as e:
        print(f"  ❌ 演示失败: {e}")
    print()


if __name__ == "__main__":
    demo_retry()
    demo_fallback()
    demo_validation()
    demo_timeout()
    demo_logging()
