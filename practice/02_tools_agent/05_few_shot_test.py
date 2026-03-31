"""
FewShotPromptTemplate / FewShotChatMessagePromptTemplate
========================================================

少样本学习(Few-Shot Learning)：给大模型几个"示例"，让它学会输出格式和规则。
不需要训练模型，只靠提示词里的示例就能让模型"看样学样"。

核心类：
  FewShotPromptTemplate              → 文本模板版（老写法）
  FewShotChatMessagePromptTemplate   → 聊天消息版（推荐）

类比 Java：
  类似于给一个方法传入测试用例（input→output），让它"学会"你想要的行为。

运行：uv run python practice/02_tools_agent/05_few_shot_test.py
"""

from config import get_gateway_llm
from langchain_core.prompts import (
    ChatPromptTemplate,
    FewShotChatMessagePromptTemplate,
    HumanMessagePromptTemplate,
    SystemMessagePromptTemplate,
)
from langchain_core.output_parsers import StrOutputParser

llm = get_gateway_llm()


# ============================================================
# 1. FewShotChatMessagePromptTemplate 基础用法
# ============================================================
def demo_basic_few_shot():
    """
    最常用的 Few-Shot 方式：给几个 (输入, 输出) 示例对，
    模型会模仿示例的格式来回答新问题。
    """
    print("=== 1. 基础 Few-Shot ===")
    # → === 1. 基础 Few-Shot ===

    # 准备示例数据（就是 input→output 的例子）
    examples = [
        {"input": "开心", "output": "😊 正面情绪 | 积极"},
        {"input": "生气了", "output": "😠 负面情绪 | 消极"},
        {"input": "还行吧", "output": "😐 中性情绪 | 一般"},
    ]

    # 定义每个示例的显示格式（一对 user→assistant 消息）
    example_prompt = ChatPromptTemplate.from_messages([
        ("user", "{input}"),
        ("assistant", "{output}"),
    ])

    # 创建 FewShotChatMessagePromptTemplate
    few_shot_prompt = FewShotChatMessagePromptTemplate(
        example_prompt=example_prompt,
        examples=examples,
    )

    # 组装最终 Prompt
    final_prompt = ChatPromptTemplate.from_messages([
        ("system", "你是一个情绪分析器。按照示例的格式分析用户输入的情绪。"),
        few_shot_prompt,
        ("user", "{input}"),
    ])

    chain = final_prompt | llm | StrOutputParser()

    test_inputs = ["今天太棒了！", "无所谓", "烦死了这个 bug"]
    for text in test_inputs:
        result = chain.invoke({"input": text})
        print(f"  输入: {text}")
        # →   输入: <与本轮 text 相同>
        print(f"  输出: {result}")
        # 预期输出（大模型按 Few-Shot 仿写，每次不同）↓
        # 😊 正面情绪 | 积极
    print()
    # → （空行）


# ============================================================
# 2. 动态选择示例（根据输入选最相关的几个示例）
# ============================================================
def demo_dynamic_examples():
    """
    示例太多时全塞进去会超出 token 限制。
    可以根据用户输入动态选择最相关的几个示例。
    """
    print("=== 2. 动态选择示例 ===")
    # → === 2. 动态选择示例 ===

    # 所有示例库
    all_examples = [
        {"input": "SELECT * FROM users", "output": "查询类 | 读取全表数据，建议加 WHERE 条件"},
        {"input": "INSERT INTO orders VALUES (1, 'test')", "output": "写入类 | 插入单条数据"},
        {"input": "DELETE FROM logs WHERE date < '2024-01-01'", "output": "删除类 | 按条件清理历史数据"},
        {"input": "UPDATE users SET status = 0 WHERE id = 5", "output": "更新类 | 修改单条记录"},
        {"input": "CREATE TABLE tmp_analysis AS SELECT ...", "output": "DDL类 | 创建临时分析表"},
        {"input": "DROP TABLE IF EXISTS tmp_old", "output": "DDL类 | 删除临时表，注意确认表名"},
    ]

    def select_examples(user_input: str, k: int = 3) -> list[dict]:
        """简单的关键词匹配选择器（生产中可以用向量相似度）"""
        scored = []
        keywords_map = {
            "SELECT": ["SELECT", "查询", "读"],
            "INSERT": ["INSERT", "插入", "写"],
            "DELETE": ["DELETE", "删除", "清"],
            "UPDATE": ["UPDATE", "修改", "更新"],
            "CREATE": ["CREATE", "建表", "DDL"],
            "DROP": ["DROP", "删表", "DDL"],
        }

        user_upper = user_input.upper()
        for ex in all_examples:
            score = 0
            for keyword_group in keywords_map.values():
                for kw in keyword_group:
                    if kw.upper() in user_upper and kw.upper() in ex["input"].upper():
                        score += 1
            scored.append((score, ex))

        scored.sort(key=lambda x: -x[0])
        return [ex for _, ex in scored[:k]]

    example_prompt = ChatPromptTemplate.from_messages([
        ("user", "{input}"),
        ("assistant", "{output}"),
    ])

    final_prompt = ChatPromptTemplate.from_messages([
        ("system", "你是一个 SQL 审查器。分析 SQL 语句的类型和风险，按示例格式输出。"),
        # 这里用占位符，实际示例在 invoke 时动态填入
        FewShotChatMessagePromptTemplate(
            example_prompt=example_prompt,
            examples=[],  # 先设空，后面动态赋值
            input_variables=[],
        ),
        ("user", "{input}"),
    ])

    test_sqls = [
        "SELECT count(*) FROM orders WHERE amount > 1000",
        "DELETE FROM users WHERE last_login < '2023-01-01'",
        "UPDATE products SET price = price * 0.8",
    ]

    for sql in test_sqls:
        selected = select_examples(sql, k=2)
        few_shot_prompt = FewShotChatMessagePromptTemplate(
            example_prompt=example_prompt,
            examples=selected,
        )
        dynamic_prompt = ChatPromptTemplate.from_messages([
            ("system", "你是一个 SQL 审查器。分析 SQL 语句的类型和风险，按示例格式输出。"),
            few_shot_prompt,
            ("user", "{input}"),
        ])
        chain = dynamic_prompt | llm | StrOutputParser()

        print(f"  SQL: {sql}")
        print(f"  选中示例: {[e['input'][:30] for e in selected]}")
        result = chain.invoke({"input": sql})
        print(f"  分析: {result}\n")
    # 预期输出（大模型生成「分析」行，每次不同）↓
    #   分析: 查询类 | 对 WHERE 与聚合的简要风险提示……
    print()
    # → （空行）


# ============================================================
# 3. JSON 结构化输出的 Few-Shot
# ============================================================
def demo_json_few_shot():
    """
    让模型输出结构化 JSON。
    通过 Few-Shot 示例固定输出格式，比单纯用 system 指令更可靠。
    """
    print("=== 3. JSON 结构化输出 ===")
    # → === 3. JSON 结构化输出 ===

    examples = [
        {
            "input": "java.lang.OutOfMemoryError: Java heap space",
            "output": '{"error_type": "OOM", "component": "JVM Heap", "severity": "高", "suggestion": "增大 -Xmx 参数或排查内存泄漏"}',
        },
        {
            "input": "Connection refused: connect to namenode:8020",
            "output": '{"error_type": "网络", "component": "HDFS NameNode", "severity": "高", "suggestion": "检查 NameNode 是否启动，端口是否开放"}',
        },
        {
            "input": "WARN: GC overhead limit exceeded",
            "output": '{"error_type": "GC", "component": "JVM GC", "severity": "中", "suggestion": "调整 GC 策略或增加堆内存"}',
        },
    ]

    example_prompt = ChatPromptTemplate.from_messages([
        ("user", "{input}"),
        ("assistant", "{output}"),
    ])

    few_shot_prompt = FewShotChatMessagePromptTemplate(
        example_prompt=example_prompt,
        examples=examples,
    )

    final_prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是一个大数据运维错误分析器。\n"
         "分析错误日志，输出 JSON 格式结果。\n"
         "严格按照示例中的 JSON 字段输出，不要输出其他内容。"),
        few_shot_prompt,
        ("user", "{input}"),
    ])

    chain = final_prompt | llm | StrOutputParser()

    test_errors = [
        "kafka.common.NotLeaderForPartitionException: This server is not the leader for partition topic-0",
        "org.apache.spark.SparkException: Task not serializable",
        "WARN: Disk usage on /data1 is 92%",
    ]

    # 每轮「错误」行与 test_errors 中字符串一致；「分析」为 JSON 风格字符串，大模型生成，每次不同。
    # 预期输出（分析行示例，每次不同）↓
    #   分析: {"error_type": "Kafka", "component": "...", "severity": "高", "suggestion": "..."}

    for error in test_errors:
        print(f"  错误: {error}")
        # →   错误: <与本轮 error 相同>
        result = chain.invoke({"input": error})
        print(f"  分析: {result}\n")
        # 预期输出（大模型生成 JSON，每次不同）↓
        #   分析: {"error_type": "...", ...}
    print()
    # → （空行）


# ============================================================
# 4. 代码生成的 Few-Shot（教模型写特定风格的代码）
# ============================================================
def demo_code_gen_few_shot():
    """教模型按照你们团队的代码风格来生成代码"""
    print("=== 4. 代码生成 Few-Shot ===")
    # → === 4. 代码生成 Few-Shot ===

    examples = [
        {
            "requirement": "写一个函数读取 CSV 文件",
            "code": (
                "def read_csv(file_path: str) -> pd.DataFrame:\n"
                '    """读取 CSV 文件并返回 DataFrame。"""\n'
                "    logger.info(f\"Reading CSV: {file_path}\")\n"
                "    df = pd.read_csv(file_path)\n"
                "    logger.info(f\"Loaded {len(df)} rows\")\n"
                "    return df"
            ),
        },
        {
            "requirement": "写一个函数执行 SQL 查询",
            "code": (
                "def execute_query(sql: str, params: dict | None = None) -> list[dict]:\n"
                '    """执行 SQL 查询并返回结果列表。"""\n'
                "    logger.info(f\"Executing SQL: {sql[:100]}\")\n"
                "    with get_connection() as conn:\n"
                "        result = conn.execute(text(sql), params or {})\n"
                "        rows = [dict(row) for row in result]\n"
                "    logger.info(f\"Query returned {len(rows)} rows\")\n"
                "    return rows"
            ),
        },
    ]

    example_prompt = ChatPromptTemplate.from_messages([
        ("user", "{requirement}"),
        ("assistant", "```python\n{code}\n```"),
    ])

    few_shot_prompt = FewShotChatMessagePromptTemplate(
        example_prompt=example_prompt,
        examples=examples,
    )

    final_prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是一个 Python 开发助手。按照示例中的代码风格生成代码。\n"
         "要求：有 type hint、有 docstring、有 logger 日志、简洁明了。\n"
         "只输出代码，不要解释。"),
        few_shot_prompt,
        ("user", "{requirement}"),
    ])

    chain = final_prompt | llm | StrOutputParser()

    test_requirements = [
        "写一个函数上传文件到 S3",
        "写一个函数发送 Kafka 消息",
    ]

    # 每轮「需求」与 test_requirements 一致；「生成」为 markdown 代码块，大模型写出，每次不同。
    for req in test_requirements:
        print(f"  需求: {req}")
        # →   需求: <与本轮 req 相同>
        result = chain.invoke({"requirement": req})
        print(f"  生成:\n{result}\n")
        # 预期输出（大模型生成代码块，每次不同）↓
        #   ```python
        #   def upload_to_s3(...):
        #       ...
        #   ```


if __name__ == "__main__":
    #demo_basic_few_shot()
    demo_dynamic_examples()
    #demo_json_few_shot()
    #demo_code_gen_few_shot()
