"""
@tool 装饰器 + args_schema 精确控制工具入参
============================================

上一个文件(07)用 @tool 快速定义了工具，
这个文件深入讲解如何精确控制工具的入参：类型、校验、默认值、描述。

核心知识：
  - @tool 的参数选项
  - args_schema：用 Pydantic 模型定义入参结构
  - 参数校验和默认值
  - 复杂参数（嵌套对象、列表、枚举）

类比 Java：
  @tool          → @RequestMapping
  args_schema    → @RequestBody + DTO + @Valid
  Field(...)     → @NotNull @Size @Pattern 等注解

运行：uv run python practice/02_tools_agent/08_tool_schema_test.py
"""

import json
from enum import Enum

from config import get_ollama_llm
from pydantic import BaseModel, Field
from langchain_core.tools import tool, StructuredTool
from langchain_core.messages import HumanMessage, ToolMessage

llm = get_ollama_llm()

# 若没有 Ollama，可改用 config.get_bailian_llm() 或 get_gateway_llm()


# ============================================================
# 1. @tool 基础：通过 docstring 和类型注解控制参数
# ============================================================
def demo_basic_tool():
    """
    最简单的方式：
    - 函数参数的类型注解 → 告诉大模型参数类型
    - docstring → 告诉大模型工具用途和参数含义
    """
    print("=== 1. @tool 基础参数控制 ===")
    # → === 1. @tool 基础参数控制 ===

    @tool
    def send_email(
        to: str,
        subject: str,
        body: str,
        urgent: bool = False,
    ) -> str:
        """发送邮件。
        Args:
            to: 收件人邮箱地址
            subject: 邮件主题
            body: 邮件正文
            urgent: 是否紧急邮件，默认 False
        """
        return f"邮件已发送至 {to}，主题: {subject}，紧急: {urgent}"

    # 查看 LangChain 从函数提取出的工具信息
    print(f"  工具名: {send_email.name}")
    print(f"  描述: {send_email.description}")
    print(f"  参数 Schema: {json.dumps(send_email.args, indent=2, ensure_ascii=False)}")
    print()
    # → （空行）
    # 预期输出 ↓（与 print 一致；Schema 为 json.dumps(..., indent=2)，布尔值为小写 false）
    #   工具名: send_email
    #   描述: 发送邮件。
    # Args:
    #     to: 收件人邮箱地址
    #     subject: 邮件主题
    #     body: 邮件正文
    #     urgent: 是否紧急邮件，默认 False
    #   参数 Schema: {
    #   "to": {
    #     "title": "To",
    #     "type": "string"
    #   },
    #   "subject": {
    #     "title": "Subject",
    #     "type": "string"
    #   },
    #   "body": {
    #     "title": "Body",
    #     "type": "string"
    #   },
    #   "urgent": {
    #     "default": false,
    #     "title": "Urgent",
    #     "type": "boolean"
    #   }
    # }


# ============================================================
# 2. args_schema：用 Pydantic 精确控制入参
# ============================================================
def demo_args_schema():
    """
    用 Pydantic BaseModel 作为 args_schema，可以精确控制：
    - 参数类型
    - 参数描述（给大模型看的）
    - 默认值
    - 校验规则
    """
    print("=== 2. args_schema (Pydantic) ===")
    # → === 2. args_schema (Pydantic) ===

    # 定义入参 Schema（像 Java 的 DTO + @Valid）
    class SearchParams(BaseModel):
        """数据库搜索参数"""
        keyword: str = Field(description="搜索关键词")
        table: str = Field(description="要搜索的表名，如 'users', 'orders', 'products'")
        limit: int = Field(default=10, description="返回结果数量上限", ge=1, le=100)
        sort_by: str = Field(default="id", description="排序字段")
        ascending: bool = Field(default=True, description="是否升序排列")

    @tool(args_schema=SearchParams)
    def search_database(
        keyword: str,
        table: str,
        limit: int = 10,
        sort_by: str = "id",
        ascending: bool = True,
    ) -> str:
        """在指定数据表中搜索数据。"""
        order = "ASC" if ascending else "DESC"
        sql = f"SELECT * FROM {table} WHERE content LIKE '%{keyword}%' ORDER BY {sort_by} {order} LIMIT {limit}"
        return f"模拟执行 SQL: {sql}"

    print(f"  工具名: {search_database.name}")
    print(f"  参数 Schema:")
    print(f"  {json.dumps(search_database.args, indent=2, ensure_ascii=False)}")

    # 手动测试
    result = search_database.invoke({
        "keyword": "Python",
        "table": "articles",
        "limit": 5,
    })
    print(f"  测试结果: {result}")
    print()
    # → （空行）
    # 预期输出 ↓（参数 Schema 与 json.dumps(search_database.args, indent=2) 多行展开一致）
    #   工具名: search_database
    #   参数 Schema:
    #   {
    #   "keyword": {
    #     "description": "搜索关键词",
    #     "title": "Keyword",
    #     "type": "string"
    #   },
    #   "table": {
    #     "description": "要搜索的表名，如 'users', 'orders', 'products'",
    #     "title": "Table",
    #     "type": "string"
    #   },
    #   "limit": {
    #     "default": 10,
    #     "description": "返回结果数量上限",
    #     "maximum": 100,
    #     "minimum": 1,
    #     "title": "Limit",
    #     "type": "integer"
    #   },
    #   "sort_by": {
    #     "default": "id",
    #     "description": "排序字段",
    #     "title": "Sort By",
    #     "type": "string"
    #   },
    #   "ascending": {
    #     "default": true,
    #     "description": "是否升序排列",
    #     "title": "Ascending",
    #     "type": "boolean"
    #   }
    #   }
    #   测试结果: 模拟执行 SQL: SELECT * FROM articles WHERE content LIKE '%Python%' ORDER BY id ASC LIMIT 5


# ============================================================
# 3. 枚举参数：限定参数取值范围
# ============================================================
def demo_enum_params():
    """
    用 Literal 或 Enum 限定参数只能取特定值。
    大模型会看到这些可选值，更准确地传参。
    """
    print("=== 3. 枚举参数 ===")
    # → === 3. 枚举参数 ===

    from typing import Literal

    class DataExportParams(BaseModel):
        """数据导出参数"""
        table_name: str = Field(description="要导出的表名")
        format: Literal["csv", "json", "parquet", "excel"] = Field(
            description="导出格式：csv, json, parquet, excel"
        )
        compression: Literal["none", "gzip", "snappy"] = Field(
            default="none",
            description="压缩方式"
        )
        partition_by: str | None = Field(
            default=None,
            description="分区字段，如 'date', 'region'。不填则不分区"
        )

    @tool(args_schema=DataExportParams)
    def export_data(
        table_name: str,
        format: str,
        compression: str = "none",
        partition_by: str | None = None,
    ) -> str:
        """导出数据表为指定格式的文件。"""
        result = f"导出 {table_name} → {format} 格式"
        if compression != "none":
            result += f"，{compression} 压缩"
        if partition_by:
            result += f"，按 {partition_by} 分区"
        return result

    print(f"  参数 Schema:")
    print(f"  {json.dumps(export_data.args, indent=2, ensure_ascii=False)}")

    result = export_data.invoke({
        "table_name": "user_behavior",
        "format": "parquet",
        "compression": "snappy",
        "partition_by": "date",
    })
    print(f"  测试: {result}")
    print()
    # → （空行）
    # 预期输出 ↓（Schema 与 json.dumps(export_data.args, indent=2) 一致；enum 数组可多行）
    #   参数 Schema:
    #   {
    #   "table_name": {
    #     "description": "要导出的表名",
    #     "title": "Table Name",
    #     "type": "string"
    #   },
    #   "format": {
    #     "description": "导出格式：csv, json, parquet, excel",
    #     "enum": [
    #       "csv",
    #       "json",
    #       "parquet",
    #       "excel"
    #     ],
    #     "title": "Format",
    #     "type": "string"
    #   },
    #   "compression": {
    #     "default": "none",
    #     "description": "压缩方式",
    #     "enum": [
    #       "none",
    #       "gzip",
    #       "snappy"
    #     ],
    #     "title": "Compression",
    #     "type": "string"
    #   },
    #   "partition_by": {
    #     "anyOf": [
    #       {"type": "string"},
    #       {"type": "null"}
    #     ],
    #     "default": null,
    #     "description": "分区字段，如 'date', 'region'。不填则不分区",
    #     "title": "Partition By"
    #   }
    #   }
    #   测试: 导出 user_behavior → parquet 格式，snappy 压缩，按 date 分区


# ============================================================
# 4. 嵌套对象参数
# ============================================================
def demo_nested_params():
    """
    复杂工具可能需要嵌套对象作为参数。
    用 Pydantic 嵌套模型来定义。
    """
    print("=== 4. 嵌套对象参数 ===")
    # → === 4. 嵌套对象参数 ===

    class FilterCondition(BaseModel):
        """单个过滤条件"""
        field: str = Field(description="字段名")
        operator: str = Field(description="操作符：=, !=, >, <, >=, <=, LIKE, IN")
        value: str = Field(description="比较值")

    class QueryParams(BaseModel):
        """复杂查询参数"""
        table: str = Field(description="表名")
        columns: list[str] = Field(
            default=["*"],
            description="要查询的列名列表，默认全部"
        )
        filters: list[FilterCondition] = Field(
            default=[],
            description="过滤条件列表"
        )
        group_by: str | None = Field(default=None, description="分组字段")
        limit: int = Field(default=100, description="返回行数上限")

    @tool(args_schema=QueryParams)
    def advanced_query(
        table: str,
        columns: list[str] = None,
        filters: list[dict] = None,
        group_by: str | None = None,
        limit: int = 100,
    ) -> str:
        """执行高级数据库查询。支持多列选择、多条件过滤、分组。"""
        cols = ", ".join(columns or ["*"])
        sql = f"SELECT {cols} FROM {table}"

        if filters:
            conditions = []
            for f in filters:
                if isinstance(f, dict):
                    conditions.append(f"{f['field']} {f['operator']} '{f['value']}'")
                else:
                    conditions.append(f"{f.field} {f.operator} '{f.value}'")
            sql += " WHERE " + " AND ".join(conditions)

        if group_by:
            sql += f" GROUP BY {group_by}"
        sql += f" LIMIT {limit}"
        return f"模拟 SQL: {sql}"

    print(f"  参数 Schema:")
    schema = advanced_query.args
    print(f"  {json.dumps(schema, indent=2, ensure_ascii=False)}")

    result = advanced_query.invoke({
        "table": "orders",
        "columns": ["user_id", "SUM(amount)"],
        "filters": [
            {"field": "status", "operator": "=", "value": "completed"},
            {"field": "amount", "operator": ">", "value": "100"},
        ],
        "group_by": "user_id",
        "limit": 50,
    })
    print(f"  测试: {result}")
    print()
    # → （空行）
    # 预期输出 ↓（Schema 与 json.dumps(advanced_query.args, indent=2) 一致）
    #   参数 Schema:
    #   {
    #   "table": {
    #     "description": "表名",
    #     "title": "Table",
    #     "type": "string"
    #   },
    #   "columns": {
    #     "default": [
    #       "*"
    #     ],
    #     "description": "要查询的列名列表，默认全部",
    #     "items": {"type": "string"},
    #     "title": "Columns",
    #     "type": "array"
    #   },
    #   "filters": {
    #     "default": [],
    #     "description": "过滤条件列表",
    #     "items": {"$ref": "#/$defs/FilterCondition"},
    #     "title": "Filters",
    #     "type": "array"
    #   },
    #   "group_by": {
    #     "anyOf": [
    #       {"type": "string"},
    #       {"type": "null"}
    #     ],
    #     "default": null,
    #     "description": "分组字段",
    #     "title": "Group By"
    #   },
    #   "limit": {
    #     "default": 100,
    #     "description": "返回行数上限",
    #     "title": "Limit",
    #     "type": "integer"
    #   }
    #   }
    #   测试: 模拟 SQL: SELECT user_id, SUM(amount) FROM orders WHERE status = 'completed' AND amount > '100' GROUP BY user_id LIMIT 50


# ============================================================
# 5. StructuredTool：不用装饰器，手动创建工具
# ============================================================
def demo_structured_tool():
    """
    有时候函数已经写好了（比如调用已有的服务），
    不方便加 @tool 装饰器，可以用 StructuredTool.from_function()。
    """
    print("=== 5. StructuredTool 手动创建 ===")
    # → === 5. StructuredTool 手动创建 ===

    # 假设这是已有的函数（不能加装饰器）
    def existing_api_call(endpoint: str, method: str = "GET", body: str = "") -> str:
        return f"调用 API: {method} {endpoint}"

    class APICallParams(BaseModel):
        """API 调用参数"""
        endpoint: str = Field(description="API 端点路径，如 '/api/users'")
        method: str = Field(default="GET", description="HTTP 方法：GET, POST, PUT, DELETE")
        body: str = Field(default="", description="请求体（JSON 字符串），仅 POST/PUT 需要")

    # 手动创建工具
    api_tool = StructuredTool.from_function(
        func=existing_api_call,
        name="call_api",
        description="调用内部 REST API",
        args_schema=APICallParams,
    )

    print(f"  工具名: {api_tool.name}")
    print(f"  参数: {json.dumps(api_tool.args, indent=2, ensure_ascii=False)}")
    result = api_tool.invoke({"endpoint": "/api/users", "method": "GET"})
    print(f"  测试: {result}")
    print()
    # → （空行）
    # 预期输出 ↓（参数与 json.dumps(api_tool.args, indent=2) 多行展开一致）
    #   工具名: call_api
    #   参数: {
    #   "endpoint": {
    #     "description": "API 端点路径，如 '/api/users'",
    #     "title": "Endpoint",
    #     "type": "string"
    #   },
    #   "method": {
    #     "default": "GET",
    #     "description": "HTTP 方法：GET, POST, PUT, DELETE",
    #     "title": "Method",
    #     "type": "string"
    #   },
    #   "body": {
    #     "default": "",
    #     "description": "请求体（JSON 字符串），仅 POST/PUT 需要",
    #     "title": "Body",
    #     "type": "string"
    #   }
    #   }
    #   测试: 调用 API: GET /api/users


# ============================================================
# 6. 完整实战：带 Schema 的工具 + 大模型调用
# ============================================================
def demo_full_with_schema():
    """
    把上面定义的带 Schema 的工具绑定到大模型，看看效果。
    """
    print("=== 6. 完整实战：Schema 工具 + 大模型 ===")
    # → === 6. 完整实战：Schema 工具 + 大模型 ===

    class CreateTaskParams(BaseModel):
        """创建任务的参数"""
        title: str = Field(description="任务标题")
        assignee: str = Field(description="负责人姓名")
        priority: str = Field(
            default="medium",
            description="优先级：low(低), medium(中), high(高), critical(紧急)"
        )
        tags: list[str] = Field(default=[], description="标签列表，如 ['bug', 'feature']")
        due_days: int = Field(default=7, description="截止天数（从今天起）", ge=1, le=90)

    @tool(args_schema=CreateTaskParams)
    def create_task(
        title: str,
        assignee: str,
        priority: str = "medium",
        tags: list[str] = None,
        due_days: int = 7,
    ) -> str:
        """创建一个工作任务。用于当用户要求分配任务、创建工单时调用。"""
        tags_str = ", ".join(tags) if tags else "无"
        return (
            f"✅ 任务已创建\n"
            f"  标题: {title}\n"
            f"  负责人: {assignee}\n"
            f"  优先级: {priority}\n"
            f"  标签: {tags_str}\n"
            f"  截止: {due_days}天后"
        )

    llm_with_tools = llm.bind_tools([create_task])
    tool_map = {"create_task": create_task}

    questions = [
        "帮我创建一个紧急任务，让张三修复登录页面的 bug，打上 bug 和 frontend 标签，3天内完成",
        "创建一个任务让李四下周完成数据迁移方案的文档",
    ]

    # tool_calls 中 args、以及 [AI] 最终话术随模型变化；工具执行结果为确定性模板字符串
    # 预期输出（大模型解析参数，每次不同）↓
    #   [解析出的参数] { "title": "...", "assignee": "张三", "priority": "critical", "tags": ["bug", "frontend"], "due_days": 3 }
    #   [执行结果]
    #   ✅ 任务已创建
    #     标题: ...
    #     负责人: 张三
    #     ...

    for question in questions:
        print(f"\n  [用户] {question}")
        # → \n  [用户] <与 question 一致>

        messages = [HumanMessage(content=question)]

        response = llm_with_tools.invoke(messages)
        messages.append(response)

        if response.tool_calls:
            for tc in response.tool_calls:
                print(f"  [解析出的参数] {json.dumps(tc['args'], indent=4, ensure_ascii=False)}")
                # 预期输出（大模型填参，每次不同）↓
                #   [解析出的参数] {
                #       "title": "修复登录页面 bug",
                #       "assignee": "张三",
                #       ...
                #   }

                if tc["name"] in tool_map:
                    result = tool_map[tc["name"]].invoke(tc["args"])
                    print(f"  [执行结果]\n{result}")
                    # 预期输出 ↓（由 create_task 返回值格式决定，随解析出的 args 变化）
                    #   [执行结果]
                    #   ✅ 任务已创建
                    #     标题: …
                    #     负责人: …
                    #     优先级: …
                    #     标签: …
                    #     截止: …天后
                    messages.append(ToolMessage(content=result, tool_call_id=tc["id"]))

            final = llm_with_tools.invoke(messages)
            print(f"  [AI] {final.content}")
            # 预期输出（大模型生成，每次不同）↓
            #   [AI] 已为您创建任务……
        else:
            print(f"  [AI] {response.content}")
            # 预期输出（大模型生成，每次不同）↓
            #   [AI] …

    print()
    # → （空行）


if __name__ == "__main__":
    demo_basic_tool()
    demo_args_schema()
    demo_enum_params()
    demo_nested_params()
    demo_structured_tool()
    demo_full_with_schema()
