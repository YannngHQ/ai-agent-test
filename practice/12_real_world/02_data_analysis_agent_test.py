"""
=============================================================
练习：数据分析 Agent（Text-to-SQL + 解读）
=============================================================

| 要点 | 说明 |
|------|------|
| Agent | langgraph.prebuilt.create_react_agent |
| 工具 | Schema / 样本数据 / 只读 SQL（Mock） |
| LLM | 百炼 `get_bailian_llm()` |

【运行命令】
    uv run python practice/12_real_world/02_data_analysis_agent_test.py

【业务背景】
让非技术人员用自然语言查询数据：
  "上个月销售额最高的前5个产品是什么？"
  → Agent 自动生成 SQL → 执行查询 → 解读结果

【架构设计】
┌───────────────┐     ┌──────────────┐     ┌──────────────┐
│ 自然语言问题   │ ──→ │  SQL 生成     │ ──→ │  SQL 执行     │
└───────────────┘     └──────────────┘     └──────┬───────┘
                                                    ↓
                                           ┌──────────────┐
                                           │  结果解读     │
                                           │  (数据洞察)   │
                                           └──────────────┘
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from config import get_bailian_llm
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent

llm = get_bailian_llm()


# ============================================================
# 1. 模拟数据库环境
# ============================================================
MOCK_DATABASE = {
    "tables": {
        "products": {
            "columns": ["id", "name", "category", "price", "stock"],
            "data": [
                (1, "iPhone 15", "手机", 5999, 500),
                (2, "MacBook Pro", "电脑", 12999, 200),
                (3, "AirPods Pro", "配件", 1799, 1000),
                (4, "iPad Air", "平板", 4399, 300),
                (5, "Apple Watch", "手表", 2999, 400),
                (6, "华为 Mate 60", "手机", 4999, 600),
                (7, "ThinkPad X1", "电脑", 8999, 150),
                (8, "小米手环", "手表", 249, 2000),
            ],
        },
        "orders": {
            "columns": ["id", "product_id", "quantity", "amount", "order_date", "status"],
            "data": [
                (1001, 1, 2, 11998, "2024-01-15", "completed"),
                (1002, 3, 5, 8995, "2024-01-16", "completed"),
                (1003, 2, 1, 12999, "2024-01-17", "completed"),
                (1004, 6, 3, 14997, "2024-01-18", "completed"),
                (1005, 4, 2, 8798, "2024-01-19", "pending"),
                (1006, 5, 1, 2999, "2024-01-20", "completed"),
                (1007, 1, 1, 5999, "2024-01-21", "completed"),
                (1008, 8, 10, 2490, "2024-01-22", "completed"),
                (1009, 7, 1, 8999, "2024-01-23", "cancelled"),
                (1010, 3, 3, 5397, "2024-01-24", "completed"),
            ],
        },
        "users": {
            "columns": ["id", "name", "city", "vip_level", "registration_date"],
            "data": [
                (1, "张三", "北京", "金卡", "2023-01-10"),
                (2, "李四", "上海", "银卡", "2023-03-15"),
                (3, "王五", "深圳", "钻石", "2022-06-20"),
                (4, "赵六", "杭州", "普通", "2024-01-01"),
                (5, "孙七", "广州", "金卡", "2023-08-12"),
            ],
        },
    }
}


def execute_mock_sql(sql: str) -> str:
    """模拟 SQL 执行引擎。"""
    sql_lower = sql.lower().strip()

    if "count" in sql_lower and "products" in sql_lower:
        return "| count |\n|-------|\n| 8     |"

    if "count" in sql_lower and "orders" in sql_lower:
        if "completed" in sql_lower:
            return "| count |\n|-------|\n| 8     |"
        return "| count |\n|-------|\n| 10    |"

    if "sum" in sql_lower and "amount" in sql_lower:
        if "completed" in sql_lower:
            return "| total_amount |\n|--------------|\n| 66874        |"
        return "| total_amount |\n|--------------|\n| 84571        |"

    if "category" in sql_lower and "group by" in sql_lower:
        return (
            "| category | count | total_amount |\n"
            "|----------|-------|--------------|\n"
            "| 手机     | 3     | 32994        |\n"
            "| 电脑     | 1     | 12999        |\n"
            "| 配件     | 2     | 14392        |\n"
            "| 平板     | 1     | 8798         |\n"
            "| 手表     | 2     | 5489         |\n"
        )

    if "order by" in sql_lower and "amount" in sql_lower and "desc" in sql_lower:
        return (
            "| product    | amount |\n"
            "|------------|--------|\n"
            "| 华为Mate60 | 14997  |\n"
            "| MacBook Pro| 12999  |\n"
            "| iPhone 15  | 11998  |\n"
        )

    if "products" in sql_lower and ("select *" in sql_lower or "name" in sql_lower):
        rows = MOCK_DATABASE["tables"]["products"]["data"]
        header = "| id | name | category | price | stock |"
        separator = "|----|------|----------|-------|-------|"
        lines = [header, separator]
        for row in rows[:5]:
            lines.append(f"| {row[0]} | {row[1]} | {row[2]} | {row[3]} | {row[4]} |")
        return "\n".join(lines)

    return "查询执行成功，返回 0 条结果。请检查 SQL 语句。"


# ============================================================
# 2. 定义 Agent 工具
# ============================================================


@tool
def get_database_schema() -> str:
    """获取数据库的表结构信息（表名、字段名、字段类型）。
    在写 SQL 之前，先调用此工具了解数据库结构。"""
    schema_info = []
    for table_name, table_info in MOCK_DATABASE["tables"].items():
        cols = ", ".join(table_info["columns"])
        row_count = len(table_info["data"])
        schema_info.append(f"表: {table_name} ({row_count}行)\n  字段: {cols}")
    return "\n\n".join(schema_info)


@tool
def run_sql_query(sql: str) -> str:
    """执行 SQL 查询并返回结果。
    只支持 SELECT 查询，不允许 INSERT/UPDATE/DELETE 等修改操作。
    输入参数是一个合法的 SQL SELECT 语句。"""
    sql_stripped = sql.strip().lower()
    dangerous_keywords = ["insert", "update", "delete", "drop", "alter", "truncate"]
    for kw in dangerous_keywords:
        if kw in sql_stripped:
            return f"安全限制：不允许执行 {kw.upper()} 操作。只支持 SELECT 查询。"

    if not sql_stripped.startswith("select"):
        return "只支持 SELECT 查询语句。"

    return execute_mock_sql(sql)


@tool
def get_sample_data(table_name: str) -> str:
    """获取指定表的前 3 条样本数据，帮助理解数据内容。"""
    table = MOCK_DATABASE["tables"].get(table_name)
    if not table:
        return f"表 {table_name} 不存在"

    header = " | ".join(table["columns"])
    lines = [header, "-" * len(header)]
    for row in table["data"][:3]:
        lines.append(" | ".join(str(v) for v in row))
    return "\n".join(lines)


# ============================================================
# 3. 构建数据分析 Agent
# ============================================================
SYSTEM_PROMPT = """你是一个专业的数据分析师助手。

你的工作流程：
1. 先调用 get_database_schema 了解有哪些表和字段
2. 如果需要了解数据内容，调用 get_sample_data 查看样本
3. 根据用户的问题编写 SQL 查询
4. 调用 run_sql_query 执行 SQL
5. 解读查询结果，用通俗易懂的语言回答用户

注意事项：
- 只使用 SELECT 查询
- SQL 要考虑性能（大数据场景下很重要）
- 回答要包含数据洞察，不仅仅是罗列数字
- 用中文回答
"""

tools = [get_database_schema, run_sql_query, get_sample_data]
agent = create_react_agent(model=llm, tools=tools, prompt=SYSTEM_PROMPT)


# ============================================================
# 4. 测试数据分析 Agent
# ============================================================
def ask_agent(question: str):
    """向数据分析 Agent 提问"""
    print(f"\n{'=' * 60}")
    print(f"📊 用户: {question}")
    print(f"{'=' * 60}")
    # 预期输出 ↓
    # （两行各 60 个「=」；中间一行为「📊 用户: 」+ 本次 question 全文）

    try:
        result = agent.invoke({"messages": [HumanMessage(content=question)]})
    except Exception as e:
        print(f"\n❌ Agent 调用失败: {e}\n")
        return

    print("\n[Agent 工作过程]")
    for msg in result["messages"]:
        role = msg.__class__.__name__
        if hasattr(msg, "tool_calls") and msg.tool_calls:
            for tc in msg.tool_calls:
                print(f"  🔧 调用工具: {tc['name']}({tc['args']})")
        elif role == "ToolMessage":
            content = msg.content[:100] + "..." if len(msg.content) > 100 else msg.content
            print(f"  📋 工具结果: {content}")

    final = result["messages"][-1]
    print(f"\n💡 分析结果:\n{final.content}")
    # 预期输出（最终自然语言总结由模型生成，每次不同）↓
    #
    # 💡 分析结果:
    # 数据库中主要有 products、orders、users 三张表……


def main():
    print("📊 数据分析 Agent 启动")
    print("可用表: products(产品), orders(订单), users(用户)\n")
    # 预期输出 ↓
    # 📊 数据分析 Agent 启动
    # 可用表: products(产品), orders(订单), users(用户)
    #

    questions = [
        "数据库里有哪些表？每个表有什么字段？",
        "一共有多少条已完成的订单？总金额是多少？",
        "按产品类别统计，哪个类别卖得最好？",
        "销售额最高的前3个订单是哪些？",
    ]

    for q in questions:
        ask_agent(q)
        print()

    # 预期输出 ↓
    # 以上循环共 4 次；每轮结束后多打印一个空行


if __name__ == "__main__":
    main()
