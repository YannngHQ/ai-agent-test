"""
第 8 章 · Runnable 组件深入（8-9～8-10）
====================================

与 `practice/02_tools_agent/06_template_compare_and_chain_test.py`（偏 Chain 模式）互补：聚焦 Runnable 原语与组合方式。

═══════════════════════════════════════════════════════════════════════
知识点速览
═══════════════════════════════════════════════════════════════════════
| 组件 | 作用 |
|------|------|
| invoke / batch / stream | Runnable 统一调用面；流式适合长文本 |
| RunnablePassthrough | 透传或 assign 附加字段，便于拼装 dict 流水线 |
| RunnableLambda | 把普通函数接进 LCEL |
| RunnableParallel | 多分支并行（同一输入 fan-out） |
| RunnableBranch | 条件选分支（新代码可自定义 router + Lambda 替代） |
| API Key | OpenAI 兼容客户端要求 Bearer 为 ASCII；勿在 .env 用中文占位符当 Key |
═══════════════════════════════════════════════════════════════════════

运行：uv run python practice/07_dialogue/03_runnables_deep_dive_test.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableBranch, RunnableLambda, RunnableParallel, RunnablePassthrough

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from config import get_bailian_llm


def _print_llm_error(exc: BaseException) -> None:
    if isinstance(exc, UnicodeEncodeError):
        print(
            "[LLM 调用失败] HTTP 头需 ASCII：请把 .env 里 BAILIAN_API_KEY 换成真实 Key，"
            "勿使用中文占位符。"
        )
        print(f"  详情: {exc}")
        return
    print(f"[API 不可用或调用失败] {type(exc).__name__}: {exc}")


def demo_runnable_interface() -> None:
    """同一 Runnable 上演示 invoke、batch、stream（先无 LLM，再补一段 LLM 链）。"""
    print("=== demo_runnable_interface：invoke / batch / stream ===\n")
    # 预期输出 ↓
    # === demo_runnable_interface：invoke / batch / stream ===
    # （空行）

    r = RunnableLambda(lambda s: s.strip().upper())
    print("invoke:", r.invoke("  hello "))
    # 预期输出 ↓
    # invoke: HELLO
    print("batch:", r.batch([" a", "b ", " c"]))
    # 预期输出 ↓
    # batch: ['A', 'B', 'C']
    print("stream chunks:", list(r.stream("xy")))
    # 预期输出 ↓
    # stream chunks: ['XY']

    print("\n--- 含 LLM 的短链（与上面 API 相同）---\n")
    # 预期输出 ↓
    # --- 含 LLM 的短链（与上面 API 相同）---
    # （空行）

    llm = get_bailian_llm()
    prompt = ChatPromptTemplate.from_template("用不超过8个字回答：{q}")
    chain = prompt | llm | StrOutputParser()
    try:
        one = chain.invoke({"q": "1+1等于？"})
        print("LLM invoke:", one)
        # 预期输出（大模型生成，每次不同）↓
        # LLM invoke: 等于2
        two = chain.batch([{"q": "2+2？"}, {"q": "3+3？"}])
        print("LLM batch 条数:", len(two))
        # 预期输出（大模型生成，每次不同）↓
        # LLM batch 条数: 2
        for i, ch in enumerate(chain.stream({"q": "说一个字：好"})):
            print(f"  stream[{i}]: {ch!r}")
        # 预期输出（大模型生成，每次不同）↓
        #   stream[0]: '好'
    except Exception as e:
        _print_llm_error(e)
        # 预期输出（中文占位 Key）↓
        # [LLM 调用失败] HTTP 头需 ASCII：...
        # 预期输出（其他）↓
        # [API 不可用或调用失败] ...
    print()


def demo_runnable_passthrough() -> None:
    """RunnablePassthrough：原样通过；assign 合并新字段。"""
    print("=== demo_runnable_passthrough ===\n")
    # 预期输出 ↓
    # === demo_runnable_passthrough ===
    # （空行）

    pipe = RunnablePassthrough.assign(
        doubled=RunnableLambda(lambda d: d["x"] * 2),
        label=RunnableLambda(lambda d: f"n={d['x']}"),
    )
    out = pipe.invoke({"x": 21})
    print(out)
    # 预期输出 ↓
    # {'x': 21, 'doubled': 42, 'label': 'n=21'}
    print()


def demo_runnable_lambda() -> None:
    """RunnableLambda：自定义函数接入链。"""
    print("=== demo_runnable_lambda ===\n")
    # 预期输出 ↓
    # === demo_runnable_lambda ===
    # （空行）

    normalize = RunnableLambda(lambda text: " ".join(text.lower().split()))
    score = RunnableLambda(lambda t: min(100, len(t) * 3))
    chain = normalize | score
    print(chain.invoke("  Hello   World  "))
    # 预期输出 ↓
    # 33
    print()


def demo_runnable_parallel() -> None:
    """RunnableParallel：并行执行多个 Runnable（同一输入）。"""
    print("=== demo_runnable_parallel ===\n")
    # 预期输出 ↓
    # === demo_runnable_parallel ===
    # （空行）

    para = RunnableParallel(
        length=RunnableLambda(lambda s: len(s)),
        upper=RunnableLambda(lambda s: s.upper()),
        words=RunnableLambda(lambda s: len(s.split())),
    )
    print(para.invoke("a bc DEF"))
    # 预期输出 ↓
    # {'length': 8, 'upper': 'A BC DEF', 'words': 3}
    print()


def demo_runnable_branch() -> None:
    """RunnableBranch（条件分支）+ 自定义 Lambda 路由（推荐在新代码中显式 if/else）。"""
    print("=== demo_runnable_branch：RunnableBranch + 自定义路由 ===\n")
    # 预期输出 ↓
    # === demo_runnable_branch：RunnableBranch + 自定义路由 ===
    # （空行）

    branch = RunnableBranch(
        (
            lambda d: d.get("route") == "short",
            RunnableLambda(lambda d: {"reply": d["text"][:4]}),
        ),
        (
            lambda d: d.get("route") == "long",
            RunnableLambda(lambda d: {"reply": d["text"] + "!!!"}),
        ),
        RunnableLambda(lambda d: {"reply": "unknown"}),
    )
    print("short:", branch.invoke({"route": "short", "text": "abcdefghij"}))
    # 预期输出 ↓
    # short: {'reply': 'abcd'}
    print("long:", branch.invoke({"route": "long", "text": "hi"}))
    # 预期输出 ↓
    # long: {'reply': 'hi!!!'}
    print("default:", branch.invoke({"route": "other", "text": "x"}))
    # 预期输出 ↓
    # default: {'reply': 'unknown'}

    router = RunnableLambda(
        lambda d: {"reply": d["text"].upper()}
        if d["kind"] == "up"
        else {"reply": d["text"][::-1]}
    )
    print("custom router up:", router.invoke({"kind": "up", "text": "ab"}))
    # 预期输出 ↓
    # custom router up: {'reply': 'AB'}
    print("custom router rev:", router.invoke({"kind": "rev", "text": "ab"}))
    # 预期输出 ↓
    # custom router rev: {'reply': 'ba'}
    print("\n说明：社区趋势是多在 LangGraph / 显式函数里做路由；RunnableBranch 仍可读老代码。")
    # 预期输出 ↓
    # 说明：社区趋势是多在 LangGraph / 显式函数里做路由；RunnableBranch 仍可读老代码。
    print()


def demo_runnable_comparison() -> None:
    """各 Runnable 类型对照（与 06 号练习中的链模式形成互补）。"""
    print("=== demo_runnable_comparison：类型对照表 ===\n")
    # 预期输出 ↓
    # === demo_runnable_comparison：类型对照表 ===
    # （空行）

    rows = [
        ("RunnableLambda", "任意函数", "轻量转换、分支内逻辑"),
        ("RunnablePassthrough", "透传 / assign", "拼装 dict、保留上游字段"),
        ("RunnableParallel", "并行子 Runnable", "一输入多路计算、拼结果 dict"),
        ("RunnableBranch", "条件选 Runnable", "legacy 分支；新代码可用 Lambda 替代"),
        ("| 管道", "串行组合", "LCEL 主写法，见 06_template_compare_and_chain"),
    ]
    print(f"{'类型':<22} {'角色':<18} {'典型场景'}")
    # 预期输出 ↓
    # 类型                     角色                 典型场景
    for name, role, scene in rows:
        print(f"{name:<22} {role:<18} {scene}")
    # 预期输出 ↓
    # RunnableLambda         任意函数               轻量转换、分支内逻辑
    # RunnablePassthrough    透传 / assign        拼装 dict、保留上游字段
    # RunnableParallel       并行子 Runnable        一输入多路计算、拼结果 dict
    # RunnableBranch         条件选 Runnable        legacy 分支；新代码可用 Lambda 替代
    # | 管道                 串行组合               LCEL 主写法，见 06_template_compare_and_chain
    print()


if __name__ == "__main__":
    demo_runnable_interface()
    demo_runnable_passthrough()
    demo_runnable_lambda()
    demo_runnable_parallel()
    demo_runnable_branch()
    demo_runnable_comparison()
