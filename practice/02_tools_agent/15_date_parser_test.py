"""
自然语言转日期格式 —— 精准控制大模型的日期输出
==============================================

承接 14 文件（解析器全解），本文件专注日期解析这一个场景。
展示如何让大模型把 "下周三"、"三天后"、"去年圣诞节" 这种自然语言转为标准日期。


一、为什么日期解析特别难？
═══════════════════════════════════════════════════════════════════════
  自然语言日期表达千变万化：
    "下周三"          → 需要知道今天是周几
    "三天后"          → 需要知道今天日期
    "去年圣诞节"      → 2024-12-25（取决于当前年份）
    "国庆节后第一个工作日" → 需要考虑假期日历
    "23年3月"         → 2023-03-01？2023-03-31？

  大模型可以理解这些表达，但输出格式不一定稳定。
  解析器的作用 = 保证输出格式统一。
═══════════════════════════════════════════════════════════════════════


二、实现方案对比
═══════════════════════════════════════════════════════════════════════
  方案                   输出        复杂度   适合场景
  ────────────────────────────────────────────────────────────────
  PydanticOutputParser   datetime    中       需要日期对象做计算
  JsonOutputParser       dict/str    低       只需要日期字符串
  自定义 BaseOutputParser datetime   高       需要完全控制解析逻辑
  LLM + 正则后处理       str         低       快速原型
═══════════════════════════════════════════════════════════════════════


三、Q&A
═══════════════════════════════════════════════════════════════════════
  Q: 为什么不用 DatetimeOutputParser？
  A: 当前 langchain 版本(1.2.x) 没有内置该类。
     但用 PydanticOutputParser + datetime 字段可以达到同样效果。

  Q: 大模型算日期准确吗？
  A: 简单的（明天、下周一）通常准确。
     复杂的（含假期、工作日）建议让模型生成偏移量，
     然后用 Python 的 datetime 自己算。
═══════════════════════════════════════════════════════════════════════


运行：uv run python practice/02_tools_agent/15_date_parser_test.py
"""

from datetime import datetime, date, timedelta
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import (
    JsonOutputParser,
    PydanticOutputParser,
    BaseOutputParser,
)
from pydantic import BaseModel, Field
from config import get_gateway_llm

llm = get_gateway_llm()


# ============================================================
# 1. PydanticOutputParser + datetime：最推荐的方式
#
#    用 Pydantic 定义 date/datetime 字段，parser 自动校验格式
# ============================================================

def demo_pydantic_date():
    """
    用 PydanticOutputParser 让模型输出 ISO 日期格式。
    Pydantic 会自动把 "2024-03-15" 转成 date 对象。
    """
    print("=== 1. PydanticOutputParser + datetime ===\n")

    class DateResult(BaseModel):
        """日期解析结果"""
        original_text: str = Field(description="原始自然语言文本")
        parsed_date: str = Field(description="解析后的日期，格式 YYYY-MM-DD")
        confidence: str = Field(description="置信度：高/中/低")
        reasoning: str = Field(description="推理过程，简要说明")

    parser = PydanticOutputParser(pydantic_object=DateResult)

    today = date.today().isoformat()
    weekday = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][date.today().weekday()]

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是日期解析专家。将自然语言日期表达转为标准日期格式。\n"
         f"今天是 {today}（{weekday}）。\n"
         "务必根据今天的日期来计算相对日期。\n\n"
         "{format_instructions}"),
        ("human", "请解析：{text}"),
    ])

    chain = prompt | llm | parser

    test_cases = [
        "明天",
        "下周五",
        "三天后",
        "上个月15号",
        "今年国庆节",
        "后天下午",
    ]

    for text in test_cases:
        try:
            result = chain.invoke({
                "text": text,
                "format_instructions": parser.get_format_instructions(),
            })
            print(f"  '{text}' → {result.parsed_date} ({result.confidence}) - {result.reasoning}")
        except Exception as e:
            print(f"  '{text}' → 解析失败: {str(e)[:60]}")
    # 预期输出（大模型生成，每次不同。假设今天 2026-03-24 周二）↓
    #   '明天' → 2026-03-25 (高) - 今天3月24日，明天就是3月25日
    #   '下周五' → 2026-04-03 (高) - 今天周二，下周五是4月3日
    #   '三天后' → 2026-03-27 (高) - 3月24日加3天
    #   '上个月15号' → 2026-02-15 (高) - 上个月是2月
    #   '今年国庆节' → 2026-10-01 (高) - 中国国庆节是10月1日
    #   '后天下午' → 2026-03-26 (中) - 后天是3月26日，具体时间不明确


# ============================================================
# 2. JsonOutputParser：多日期提取
#
#    从一段文本中提取所有日期信息
# ============================================================

def demo_json_multi_date():
    """
    用 JsonOutputParser 从一段文本中提取所有日期。
    适合日程安排、会议纪要等场景。
    """
    print("=== 2. JsonOutputParser 多日期提取 ===\n")

    class DateExtraction(BaseModel):
        """从文本中提取的多个日期"""
        dates: list[dict] = Field(
            description="提取的日期列表，每项包含 event(事件)、date(YYYY-MM-DD)、time(HH:MM或空)"
        )
        summary: str = Field(description="一句话总结时间安排")

    parser = JsonOutputParser(pydantic_object=DateExtraction)
    today = date.today().isoformat()

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         f"你是日程解析助手。今天是 {today}。\n"
         "从用户的文本中提取所有日期时间信息，转为标准格式。\n"
         "{format_instructions}"),
        ("human", "{text}"),
    ])

    chain = prompt | llm | parser

    texts = [
        "下周一上午10点开需求评审会，周三下午2点做代码review，周五晚上团建吃饭",
        "项目deadline是下个月底，中间3月28号有个里程碑检查，记得提前两天准备材料",
    ]

    import json
    for text in texts:
        print(f"原文: {text}")
        result = chain.invoke({
            "text": text,
            "format_instructions": parser.get_format_instructions(),
        })
        for d in result.get("dates", []):
            print(f"  📅 {d.get('date', '?')} {d.get('time', '')} - {d.get('event', '?')}")
        print(f"  总结: {result.get('summary', '')}\n")
    # 预期输出（大模型生成，每次不同。假设今天 2026-03-24 周二）↓
    # 原文: 下周一上午10点开需求评审会...
    #   📅 2026-03-30 10:00 - 需求评审会
    #   📅 2026-04-01 14:00 - 代码review
    #   📅 2026-04-03 18:00 - 团建吃饭
    #   总结: 下周有3个安排，周一评审、周三review、周五团建
    #
    # 原文: 项目deadline是下个月底...
    #   📅 2026-04-30  - 项目deadline
    #   📅 2026-03-28  - 里程碑检查
    #   📅 2026-03-26  - 准备材料（提前两天）
    #   总结: 3月28日里程碑检查，提前26日准备，4月底项目截止


# ============================================================
# 3. 自定义 BaseOutputParser：完全控制解析逻辑
#
#    当内置解析器不够用时，自己写一个
# ============================================================

def demo_custom_date_parser():
    """
    继承 BaseOutputParser 创建自定义日期解析器。
    - 让 LLM 输出 YYYY-MM-DD 格式
    - parser 验证格式并转为 date 对象
    - 解析失败时返回明确错误
    """
    print("=== 3. 自定义 DateOutputParser ===\n")

    import re

    class DateOutputParser(BaseOutputParser[date]):
        """自定义日期解析器：将模型输出的日期字符串转为 date 对象"""

        def get_format_instructions(self) -> str:
            return (
                "只返回一个日期，格式必须是 YYYY-MM-DD（如 2024-03-15）。"
                "不要返回其他任何文字。"
            )

        def parse(self, text: str) -> date:
            text = text.strip()
            match = re.search(r'\d{4}-\d{2}-\d{2}', text)
            if match:
                return date.fromisoformat(match.group())
            raise ValueError(f"无法从 '{text}' 中解析日期，期望 YYYY-MM-DD 格式")

        @property
        def _type(self) -> str:
            return "date"

    parser = DateOutputParser()

    print(f"format_instructions: {parser.get_format_instructions()}")
    # 预期输出 ↓
    # format_instructions: 只返回一个日期，格式必须是 YYYY-MM-DD...

    # --- 验证 parse 方法 ---
    print(f"\nparse('2024-03-15') = {parser.parse('2024-03-15')}")
    print(f"parse('答案是2024-03-15。') = {parser.parse('答案是2024-03-15。')}")
    # 预期输出 ↓
    # parse('2024-03-15') = 2024-03-15
    # parse('答案是2024-03-15。') = 2024-03-15

    try:
        parser.parse("明天")
    except ValueError as e:
        print(f"parse('明天') → 报错: {e}")
    # 预期输出 ↓
    # parse('明天') → 报错: 无法从 '明天' 中解析日期，期望 YYYY-MM-DD 格式

    # --- 接入 Chain ---
    today = date.today().isoformat()
    weekday = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][date.today().weekday()]

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         f"今天是 {today}（{weekday}）。\n"
         "{format_instructions}"),
        ("human", "{text}"),
    ])

    chain = prompt | llm | parser

    tests = ["明天", "下周一", "圣诞节", "后天"]
    for text in tests:
        try:
            result = chain.invoke({
                "text": text,
                "format_instructions": parser.get_format_instructions(),
            })
            print(f"  '{text}' → {result} (类型: {type(result).__name__})")
        except Exception as e:
            print(f"  '{text}' → 失败: {e}")
    # 预期输出（大模型生成，每次不同。假设今天 2026-03-24 周二）↓
    #   '明天' → 2026-03-25 (类型: date)
    #   '下周一' → 2026-03-30 (类型: date)
    #   '圣诞节' → 2026-12-25 (类型: date)
    #   '后天' → 2026-03-26 (类型: date)

    # --- date 对象可以做日期计算 ---
    result = chain.invoke({
        "text": "下周五",
        "format_instructions": parser.get_format_instructions(),
    })
    print(f"\n  下周五 = {result}")
    print(f"  距今 {(result - date.today()).days} 天")
    print(f"  是周{result.isoweekday()}")
    # 预期输出 ↓
    # 下周五 = 2026-04-03
    # 距今 10 天
    # 是周5


# ============================================================
# 4. 实战：智能日程助手（综合应用）
#
#    结合 Agent + 日期解析 + JSON 输出
# ============================================================

def demo_schedule_assistant():
    """
    实战场景：用户用自然语言描述日程，系统解析后返回结构化日历数据。
    结合了 09(Agent) + 14(解析器) + 15(日期解析) 的知识。
    """
    print("=== 4. 智能日程助手 ===\n")

    class ScheduleItem(BaseModel):
        """日程项"""
        title: str = Field(description="事件标题")
        date: str = Field(description="日期 YYYY-MM-DD")
        time: str = Field(description="时间 HH:MM，未指定则为空字符串")
        duration: str = Field(description="持续时间，如 '1小时'、'30分钟'，未指定则为空")
        priority: str = Field(description="优先级：高/中/低")
        reminder: str = Field(description="提醒时间，如 '提前15分钟'，未指定则为空")

    class ScheduleResponse(BaseModel):
        """日程解析响应"""
        items: list[ScheduleItem] = Field(description="解析出的日程列表")
        conflicts: list[str] = Field(description="时间冲突提醒，无冲突则为空列表")

    parser = PydanticOutputParser(pydantic_object=ScheduleResponse)
    today = date.today().isoformat()
    weekday = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][date.today().weekday()]

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是智能日程助手。解析用户的自然语言日程并转为结构化数据。\n"
         f"今天是 {today}（{weekday}）。\n"
         "如果发现时间冲突，在 conflicts 中指出。\n\n"
         "{format_instructions}"),
        ("human", "{input}"),
    ])

    chain = prompt | llm | parser

    user_input = (
        "帮我安排下周的行程：\n"
        "周一上午9点开早会，大概半小时；\n"
        "周一下午2点到4点做需求评审；\n"
        "周三全天参加技术培训；\n"
        "周五下午3点做项目总结汇报，提前30分钟到会议室"
    )

    print(f"用户输入:\n{user_input}\n")

    result = chain.invoke({
        "input": user_input,
        "format_instructions": parser.get_format_instructions(),
    })

    print(f"解析结果（共 {len(result.items)} 项）:")
    for item in result.items:
        time_str = f" {item.time}" if item.time else ""
        duration_str = f" ({item.duration})" if item.duration else ""
        reminder_str = f" [提醒: {item.reminder}]" if item.reminder else ""
        print(f"  📅 {item.date}{time_str}{duration_str} "
              f"[{item.priority}] {item.title}{reminder_str}")

    if result.conflicts:
        print(f"\n⚠️ 冲突提醒:")
        for c in result.conflicts:
            print(f"  - {c}")
    else:
        print(f"\n✅ 无时间冲突")
    # 预期输出（大模型生成，每次不同。假设今天 2026-03-24 周二）↓
    # 解析结果（共 4 项）:
    #   📅 2026-03-30 09:00 (30分钟) [中] 早会
    #   📅 2026-03-30 14:00 (2小时) [高] 需求评审
    #   📅 2026-04-01 09:00 (全天) [中] 技术培训
    #   📅 2026-04-03 15:00 () [高] 项目总结汇报 [提醒: 提前30分钟]
    #
    # ✅ 无时间冲突


if __name__ == "__main__":
    # --- 基础 ---
    # demo_pydantic_date()
    # demo_json_multi_date()

    # --- 进阶 ---
    demo_custom_date_parser()

    # --- 实战 ---
    # demo_schedule_assistant()
