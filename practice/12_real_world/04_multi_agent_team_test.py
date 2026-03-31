"""
=============================================================
练习：多 Agent 协作团队（LangGraph 顺序编排）
=============================================================

| 要点 | 说明 |
|------|------|
| 模式 | 产品 → 架构 → 开发 → 测试 → 评审 |
| 编排 | StateGraph 线性边 |
| LLM | 百炼 `get_bailian_llm()` |

【运行命令】
    uv run python practice/12_real_world/04_multi_agent_team_test.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from config import get_bailian_llm
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import END, StateGraph
from pydantic import BaseModel

llm = get_bailian_llm()


class TeamWorkflowState(BaseModel):
    """多 Agent 协作工作流的状态"""

    user_requirement: str = ""
    product_spec: str = ""
    tech_design: str = ""
    code: str = ""
    test_cases: str = ""
    review_result: str = ""


def product_manager_agent(state: TeamWorkflowState) -> dict:
    """产品经理：分析需求，输出需求文档"""
    print("\n👔 [产品经理] 正在分析需求...")

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "你是一个资深产品经理。根据用户的原始需求，输出一个简洁的产品需求文档。"
                "包含：功能描述、用户故事、核心功能列表、验收标准。"
                "控制在 200 字以内。",
            ),
            ("human", "用户需求：{requirement}"),
        ]
    )
    chain = prompt | llm | StrOutputParser()
    try:
        spec = chain.invoke({"requirement": state.user_requirement})
    except Exception as e:
        spec = f"（模型调用失败：{e}）"
    print(f"  输出: {spec[:80]}...")
    return {"product_spec": spec}


def architect_agent(state: TeamWorkflowState) -> dict:
    """架构师：根据需求文档设计技术方案"""
    print("\n🏗️ [架构师] 正在设计技术方案...")

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "你是一个资深技术架构师。根据产品需求文档，设计技术方案。"
                "包含：技术选型、核心模块设计、数据结构、API 设计。"
                "用 Python 技术栈。控制在 200 字以内。",
            ),
            ("human", "产品需求文档：\n{spec}"),
        ]
    )
    chain = prompt | llm | StrOutputParser()
    try:
        design = chain.invoke({"spec": state.product_spec})
    except Exception as e:
        design = f"（模型调用失败：{e}）"
    print(f"  输出: {design[:80]}...")
    return {"tech_design": design}


def developer_agent(state: TeamWorkflowState) -> dict:
    """开发者：根据技术方案写代码"""
    print("\n💻 [开发者] 正在编写代码...")

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "你是一个高级 Python 开发者。根据技术方案编写核心代码。"
                "要求：代码简洁、有类型注解、有 docstring。"
                "只输出最核心的代码（一个主要类或函数），不超过 30 行。",
            ),
            ("human", "技术方案：\n{design}"),
        ]
    )
    chain = prompt | llm | StrOutputParser()
    try:
        code = chain.invoke({"design": state.tech_design})
    except Exception as e:
        code = f"（模型调用失败：{e}）"
    print(f"  输出: {code[:80]}...")
    return {"code": code}


def tester_agent(state: TeamWorkflowState) -> dict:
    """测试工程师：根据需求和代码编写测试用例"""
    print("\n🧪 [测试工程师] 正在编写测试用例...")

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "你是一个测试工程师。根据产品需求和代码实现，编写测试用例。"
                "包含：正常场景测试、边界条件测试、异常场景测试。"
                "用 pytest 风格，不超过 20 行。",
            ),
            ("human", "产品需求：\n{spec}\n\n代码实现：\n{code}"),
        ]
    )
    chain = prompt | llm | StrOutputParser()
    try:
        tests = chain.invoke({"spec": state.product_spec, "code": state.code})
    except Exception as e:
        tests = f"（模型调用失败：{e}）"
    print(f"  输出: {tests[:80]}...")
    return {"test_cases": tests}


def reviewer_agent(state: TeamWorkflowState) -> dict:
    """评审员：综合评审所有产出"""
    print("\n📋 [评审员] 正在进行最终评审...")

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "你是一个技术总监，负责最终评审。"
                "请对以下交付物做简要评审（100字以内）："
                "1. 需求是否清晰完整"
                "2. 技术方案是否合理"
                "3. 代码质量如何"
                "4. 测试覆盖是否充分"
                "给出总体评分（A/B/C/D）和改进建议。",
            ),
            (
                "human",
                "需求文档：\n{spec}\n\n"
                "技术方案：\n{design}\n\n"
                "代码实现：\n{code}\n\n"
                "测试用例：\n{tests}",
            ),
        ]
    )
    chain = prompt | llm | StrOutputParser()
    try:
        review = chain.invoke(
            {
                "spec": state.product_spec,
                "design": state.tech_design,
                "code": state.code,
                "tests": state.test_cases,
            }
        )
    except Exception as e:
        review = f"（模型调用失败：{e}）"
    return {"review_result": review}


def build_team_workflow():
    graph = StateGraph(TeamWorkflowState)

    graph.add_node("product_manager", product_manager_agent)
    graph.add_node("architect", architect_agent)
    graph.add_node("developer", developer_agent)
    graph.add_node("tester", tester_agent)
    graph.add_node("reviewer", reviewer_agent)

    graph.set_entry_point("product_manager")
    graph.add_edge("product_manager", "architect")
    graph.add_edge("architect", "developer")
    graph.add_edge("developer", "tester")
    graph.add_edge("tester", "reviewer")
    graph.add_edge("reviewer", END)

    return graph.compile()


def main():
    print("🏢 多 Agent 协作团队启动")
    print("=" * 60)

    workflow = build_team_workflow()

    requirement = "开发一个 TODO 待办事项 API 服务，支持增删改查和按状态筛选"

    print(f"\n📝 原始需求: {requirement}")
    print("=" * 60)

    try:
        result = workflow.invoke(TeamWorkflowState(user_requirement=requirement))
    except Exception as e:
        print(f"\n❌ 工作流执行失败: {e}\n")
        return

    print("\n" + "=" * 60)
    print("📦 团队协作完成！最终交付物：")
    print("=" * 60)

    sections = [
        ("📋 产品需求", result["product_spec"]),
        ("🏗️ 技术方案", result["tech_design"]),
        ("💻 代码实现", result["code"]),
        ("🧪 测试用例", result["test_cases"]),
        ("📋 评审结果", result["review_result"]),
    ]

    for title, content in sections:
        print(f"\n{title}")
        print("-" * 40)
        print(content)

    print()


if __name__ == "__main__":
    main()
