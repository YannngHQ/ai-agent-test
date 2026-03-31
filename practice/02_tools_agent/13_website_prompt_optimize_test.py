"""
智能体企业官网提示词修改和优化
===============================

承接上一个文件 12_python_repl_website_test.py（自动生成企业官网）。
12 解决了"能不能生成"的问题，这个文件解决"怎么生成得更好"。

核心思路：通过优化提示词，让 Agent 生成更高质量、更可控的网页。


一、提示词优化的 5 个层次
═══════════════════════════════════════════════════════════════════════
  Level 1  基础提示    "生成一个官网"       → 结果随机，质量不稳定
  Level 2  角色约束    加 system role       → 输出更专业
  Level 3  结构化需求  分模块描述           → 内容更完整
  Level 4  样式约束    CSS/设计细节         → 视觉更统一
  Level 5  迭代优化    审查→反馈→重新生成    → 持续提升质量
═══════════════════════════════════════════════════════════════════════


二、提示词优化核心技巧
═══════════════════════════════════════════════════════════════════════
  1. 明确角色    → 你是资深前端工程师，5年企业官网经验
  2. 拆解任务    → 先布局结构，再填充内容，最后调样式
  3. 给出约束    → 响应式、不用外部CDN、语义化标签
  4. 提供示例    → 参考 xxx 风格
  5. 分步生成    → 先骨架 → 再细化 → 最后优化
  6. 输出校验    → 代码末尾做验证（文件是否生成、HTML是否合法）
═══════════════════════════════════════════════════════════════════════


三、对比 12 文件的改进点
═══════════════════════════════════════════════════════════════════════
  12 的做法（基础版）           13 的改进（优化版）
  ──────────────────────────────────────────────────────────
  一句话描述需求               结构化需求清单
  不约束设计风格               详细的 CSS 规范
  一次生成完毕                 分步骤生成 + 审查优化
  无质量校验                   生成后自动校验
═══════════════════════════════════════════════════════════════════════


四、Q&A
═══════════════════════════════════════════════════════════════════════
  Q: 为什么同样的需求，每次生成的网页差别很大？
  A: LLM 有随机性（temperature）。提示词越精确，输出越稳定。
     用 temperature=0 可以减少随机性，但可能创意不足。

  Q: 生成的 HTML 有语法错误怎么办？
  A: 在提示词里加校验步骤，让 Agent 自查。或者用 PythonREPL
     调用 html.parser 做基本校验。

  Q: 提示词太长会不会影响效果？
  A: 适度的详细是好的。关键是结构清晰、重点突出。
     过长但重点模糊反而不好。
═══════════════════════════════════════════════════════════════════════


运行：uv run python practice/02_tools_agent/13_website_prompt_optimize_test.py
"""

import os
from langchain_experimental.tools import PythonREPLTool
from langchain_experimental.utilities import PythonREPL
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser
from config import get_gateway_llm

llm = get_gateway_llm()

OUTPUT_DIR = "/tmp/company_website_v2"


# ============================================================
# 1. Level 1 vs Level 3：基础提示 vs 结构化需求
#
#    对比效果：同一个企业，不同提示词，生成质量天壤之别
# ============================================================

def demo_prompt_comparison():
    """
    对比基础提示和结构化提示的效果差异。
    不实际调 LLM，只展示两种提示词的写法区别。
    """
    print("=== 1. 提示词对比：基础 vs 结构化 ===\n")

    # --- Level 1：基础提示（12 文件的做法）---
    basic_prompt = ChatPromptTemplate.from_messages([
        ("system", "你是前端开发。"),
        ("human", "帮我生成一个企业官网，公司叫星辰科技，做AI的。"),
        MessagesPlaceholder("agent_scratchpad"),
    ])

    # --- Level 3：结构化需求提示（优化后）---
    structured_prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是一位资深前端工程师，拥有 5 年企业官网开发经验。\n"
         "你擅长响应式设计、现代 CSS、语义化 HTML。\n"
         "生成的代码必须满足以下规范：\n"
         "1. 使用语义化 HTML5 标签（header/nav/main/section/footer）\n"
         "2. CSS 使用 CSS 变量管理配色，方便主题切换\n"
         "3. 响应式布局，适配桌面和移动端\n"
         "4. 不依赖外部 CDN，所有样式内嵌\n"
         "5. 代码结构清晰，关键位置有注释"),
        ("human", "{input}"),
        MessagesPlaceholder("agent_scratchpad"),
    ])

    print("[Level 1 基础提示词]:")
    for msg in basic_prompt.format_messages(input="", agent_scratchpad=[]):
        if hasattr(msg, 'content') and msg.content:
            print(f"  {msg.__class__.__name__}: {msg.content[:80]}")
    # 预期输出 ↓
    # SystemMessage: 你是前端开发。
    # HumanMessage: 帮我生成一个企业官网，公司叫星辰科技，做AI的。

    print("\n[Level 3 结构化提示词]:")
    for msg in structured_prompt.format_messages(input="", agent_scratchpad=[]):
        if hasattr(msg, 'content') and msg.content:
            print(f"  {msg.__class__.__name__}: {msg.content[:80]}...")
    # 预期输出 ↓
    # SystemMessage: 你是一位资深前端工程师，拥有 5 年企业官网开发经验。...
    # HumanMessage: ...

    print("\n对比结论：")
    print("  基础版：角色模糊、需求不清、无规范约束 → 输出随机")
    print("  优化版：角色明确、规范详细、有技术约束 → 输出可控")


# ============================================================
# 2. 结构化需求模板：将企业信息模板化
#
#    把企业信息拆成标准字段，保证每次生成都包含完整内容
# ============================================================

def demo_structured_requirement():
    """
    用模板变量传入企业信息，比把所有信息写在一个字符串里更清晰。
    承接 12 文件的 demo_single_page，升级提示词质量。
    """
    print("=== 2. 结构化需求模板 ===\n")

    python_tool = PythonREPLTool()

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是资深前端工程师，精通企业官网开发。\n\n"
         "## 技术规范\n"
         "- HTML5 语义化标签\n"
         "- CSS 变量管理配色：--primary, --secondary, --bg, --text\n"
         "- Flexbox/Grid 响应式布局\n"
         "- 移动端适配（media query < 768px）\n"
         "- 不使用外部 CDN\n\n"
         "## 页面结构要求\n"
         "1. 顶部导航栏（Logo + 菜单：首页/服务/关于/联系）\n"
         "2. Hero 大图区（公司口号 + 副标题 + CTA 按钮）\n"
         "3. 服务展示区（3-4 个卡片，每个有图标、标题、描述）\n"
         "4. 数据亮点区（公司数据：成立年份/客户数/项目数等）\n"
         "5. 关于我们区（简介 + 发展历程）\n"
         "6. 联系方式区（地址/邮箱/电话）\n"
         "7. 底部版权（© 年份 公司名）\n\n"
         "## 输出要求\n"
         f"- 用 Python 代码将 HTML 写入 {OUTPUT_DIR}/v2_index.html\n"
         f"- 先 os.makedirs('{OUTPUT_DIR}', exist_ok=True)\n"
         "- 末尾 print 文件路径和大小"),
        ("human",
         "企业信息：\n"
         "- 公司名称：{company_name}\n"
         "- 英文名：{company_en}\n"
         "- 企业口号：{slogan}\n"
         "- 副标题：{subtitle}\n"
         "- 核心服务：{services}\n"
         "- 成立年份：{year}\n"
         "- 客户数量：{clients}\n"
         "- 项目数量：{projects}\n"
         "- 联系邮箱：{email}\n"
         "- 联系电话：{phone}\n"
         "- 公司地址：{address}\n"
         "- 配色方案：{color_scheme}\n"),
        MessagesPlaceholder("agent_scratchpad"),
    ])

    agent = create_tool_calling_agent(llm, [python_tool], prompt)
    executor = AgentExecutor(
        agent=agent, tools=[python_tool],
        verbose=True, max_iterations=5,
    )

    result = executor.invoke({
        "company_name": "星辰科技有限公司",
        "company_en": "StarTech Inc.",
        "slogan": "用 AI 驱动未来",
        "subtitle": "专注企业智能化转型，让技术赋能每一个业务场景",
        "services": "AI 智能助手、大数据分析平台、云原生解决方案、智能运维系统",
        "year": "2020",
        "clients": "200+",
        "projects": "500+",
        "email": "contact@startech.com",
        "phone": "010-88888888",
        "address": "北京市海淀区中关村科技园 A 座 18 层",
        "color_scheme": "主色 #1a73e8（科技蓝）、辅色 #34a853（成功绿）、背景 #f8f9fa、文字 #202124",
    })

    print(f"\n结果: {result['output']}")
    # 预期输出（大模型生成，每次不同）↓
    #   Invoking: `Python_REPL` with code...
    #   网页已生成: /tmp/company_website_v2/v2_index.html
    #   文件大小: 8234 bytes

    path = f"{OUTPUT_DIR}/v2_index.html"
    if os.path.exists(path):
        size = os.path.getsize(path)
        print(f"文件验证: {path} ({size} bytes)")
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        has_css_var = "--primary" in content
        has_responsive = "@media" in content or "media" in content
        has_semantic = "<header" in content and "<footer" in content
        print(f"  CSS变量: {'✅' if has_css_var else '❌'}")
        print(f"  响应式: {'✅' if has_responsive else '❌'}")
        print(f"  语义化: {'✅' if has_semantic else '❌'}")
        # 预期输出 ↓
        # 文件验证: /tmp/company_website_v2/v2_index.html (8234 bytes)
        #   CSS变量: ✅
        #   响应式: ✅
        #   语义化: ✅


# ============================================================
# 3. 迭代优化：审查 → 反馈 → 重新生成
#
#    让 Agent 审查自己生成的代码，给出改进建议，然后重新生成
# ============================================================

def demo_iterative_optimization():
    """
    两阶段优化：
      第 1 步：Agent 生成初版网页
      第 2 步：另一个 Agent（审查员）审查并给出优化建议
      第 3 步：把审查建议喂回去，生成优化版

    这是 "提示词链" 的思想：生成 → 审查 → 优化，循环迭代。
    """
    print("=== 3. 迭代优化：生成 → 审查 → 优化 ===\n")

    # --- 第 1 步：生成初版 ---
    print("[Step 1] 生成初版...")
    gen_prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是前端工程师。生成一个科技公司的官网 HTML（单文件，内嵌CSS）。\n"
         "公司名：云帆数据，口号：让数据创造价值。\n"
         "只返回 HTML 代码，不要解释。"),
        ("human", "生成官网首页"),
    ])

    gen_chain = gen_prompt | llm | StrOutputParser()
    v1_html = gen_chain.invoke({})
    print(f"  初版大小: {len(v1_html)} 字符")
    # 预期输出（大模型生成，每次不同）↓
    # 初版大小: 5200 字符

    # --- 第 2 步：审查 ---
    print("\n[Step 2] 审查初版...")
    review_prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是一位前端代码审查专家。审查以下企业官网 HTML 代码。\n"
         "从以下维度评分（1-10）并给出具体改进建议：\n"
         "1. 代码规范（语义化HTML、CSS组织）\n"
         "2. 视觉设计（配色、排版、间距）\n"
         "3. 响应式（移动端适配）\n"
         "4. 内容完整性（模块是否齐全）\n"
         "5. 用户体验（动画、交互、加载速度）\n\n"
         "格式要求：先逐项评分，再列出 TOP 3 最需要改进的地方。"),
        ("human", "请审查以下代码：\n```html\n{html_code}\n```"),
    ])

    review_chain = review_prompt | llm | StrOutputParser()
    review = review_chain.invoke({"html_code": v1_html[:3000]})
    print(f"  审查报告:\n{review}")
    # 预期输出（大模型生成，每次不同）↓
    #   审查报告:
    #   1. 代码规范：7/10 - 缺少 CSS 变量，建议统一管理配色
    #   2. 视觉设计：6/10 - 间距不够一致，卡片阴影可以加上
    #   3. 响应式：5/10 - 缺少 media query
    #   4. 内容完整性：8/10 - 模块齐全
    #   5. 用户体验：5/10 - 无动画效果
    #
    #   TOP 3 改进：
    #   1. 添加 @media 响应式适配
    #   2. 使用 CSS 变量统一配色
    #   3. 添加 hover 动画和过渡效果

    # --- 第 3 步：根据审查意见优化 ---
    print("\n[Step 3] 根据审查优化...")
    optimize_prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是资深前端工程师。根据审查意见优化以下 HTML 代码。\n"
         "只返回优化后的完整 HTML 代码，不要解释。"),
        ("human",
         "原始代码：\n```html\n{original}\n```\n\n"
         "审查意见：\n{review}\n\n"
         "请优化代码。"),
    ])

    optimize_chain = optimize_prompt | llm | StrOutputParser()
    v2_html = optimize_chain.invoke({
        "original": v1_html[:3000],
        "review": review,
    })
    print(f"  优化版大小: {len(v2_html)} 字符")
    # 预期输出（大模型生成，每次不同）↓
    # 优化版大小: 7800 字符

    # --- 保存对比 ---
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    for name, html in [("v1_before.html", v1_html), ("v2_after.html", v2_html)]:
        path = f"{OUTPUT_DIR}/{name}"
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"  保存: {path} ({os.path.getsize(path)} bytes)")
    # 预期输出 ↓
    # 保存: /tmp/company_website_v2/v1_before.html (5200 bytes)
    # 保存: /tmp/company_website_v2/v2_after.html (7800 bytes)

    print("\n  用浏览器分别打开两个文件，对比优化前后的效果。")


# ============================================================
# 4. Prompt 模板工厂：可复用的官网生成器
#
#    把提示词抽象成工厂函数，不同企业只需换参数
# ============================================================

def demo_prompt_factory():
    """
    封装一个可复用的官网生成 prompt 工厂。
    不同企业只需传入不同参数，prompt 结构保持一致。
    承接 03 文件学过的 Prompt 工厂模式。
    """
    print("=== 4. Prompt 工厂：可复用官网生成器 ===\n")

    def create_website_prompt(
        style: str = "科技",
        sections: list[str] = None,
        design_rules: list[str] = None,
    ) -> ChatPromptTemplate:
        """
        官网 prompt 工厂。

        style:        风格（科技/简约/商务/创意）
        sections:     页面模块列表
        design_rules: 额外设计规则
        """
        if sections is None:
            sections = ["导航栏", "Hero区", "服务展示", "数据亮点", "联系方式", "底部版权"]
        if design_rules is None:
            design_rules = ["响应式布局", "CSS变量管理配色", "语义化HTML5"]

        sections_text = "\n".join(f"  {i+1}. {s}" for i, s in enumerate(sections))
        rules_text = "\n".join(f"  - {r}" for r in design_rules)

        return ChatPromptTemplate.from_messages([
            ("system",
             f"你是{style}风格企业官网设计专家。\n\n"
             f"## 页面模块\n{sections_text}\n\n"
             f"## 设计规范\n{rules_text}\n\n"
             "## 输出\n"
             "只返回完整 HTML 代码（内嵌CSS/JS），不要解释。"),
            ("human",
             "公司：{company}\n"
             "口号：{slogan}\n"
             "业务：{business}\n"
             "配色：{colors}"),
        ])

    # --- 科技风 ---
    tech_prompt = create_website_prompt(
        style="科技",
        design_rules=["深色主题", "渐变色背景", "发光边框效果", "代码字体标题"],
    )

    # --- 简约风 ---
    minimal_prompt = create_website_prompt(
        style="简约",
        sections=["全屏Logo", "一句话介绍", "联系方式"],
        design_rules=["大量留白", "只用黑白灰", "无动画"],
    )

    print("[科技风 prompt]:")
    msgs = tech_prompt.format_messages(
        company="星辰科技", slogan="AI驱动未来",
        business="AI解决方案", colors="#0a0a2e + #00d4ff",
    )
    for m in msgs:
        print(f"  {m.__class__.__name__}: {m.content[:80]}...")
    # 预期输出 ↓
    # SystemMessage: 你是科技风格企业官网设计专家。...
    # HumanMessage: 公司：星辰科技...

    print("\n[简约风 prompt]:")
    msgs = minimal_prompt.format_messages(
        company="无印良品", slogan="简单生活",
        business="生活用品", colors="#000 + #fff",
    )
    for m in msgs:
        print(f"  {m.__class__.__name__}: {m.content[:80]}...")
    # 预期输出 ↓
    # SystemMessage: 你是简约风格企业官网设计专家。...
    # HumanMessage: 公司：无印良品...

    # --- 实际生成（科技风）---
    print("\n[实际生成科技风官网]")
    chain = tech_prompt | llm | StrOutputParser()
    html = chain.invoke({
        "company": "星辰科技",
        "slogan": "用 AI 驱动未来",
        "business": "AI 智能助手、大数据平台",
        "colors": "深蓝渐变 #0a0a2e → #1a1a4e，亮色 #00d4ff",
    })

    path = f"{OUTPUT_DIR}/tech_style.html"
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"  保存: {path} ({os.path.getsize(path)} bytes)")
    # 预期输出（大模型生成，每次不同）↓
    # 保存: /tmp/company_website_v2/tech_style.html (6500 bytes)


# ============================================================
# 5. Temperature 对生成质量的影响
#
#    同一提示词，不同 temperature，对比输出稳定性
# ============================================================

def demo_temperature_effect():
    """
    temperature 控制模型输出的随机性。
    0 = 确定性最高（适合代码生成），1+ = 创意性强（适合营销文案）。
    """
    print("=== 5. Temperature 对生成的影响 ===\n")

    prompt = ChatPromptTemplate.from_messages([
        ("system", "你是前端工程师，生成一个企业官网的 Hero 区 HTML 片段。"),
        ("human", "公司：星辰科技，口号：用AI驱动未来。只返回 HTML，不要解释。"),
    ])

    for temp in [0, 0.5, 1.0]:
        temp_llm = get_gateway_llm(temperature=temp)
        chain = prompt | temp_llm | StrOutputParser()
        result = chain.invoke({})
        print(f"[temperature={temp}] 输出长度: {len(result)} 字符")
        print(f"  前100字符: {result[:100]}...")
        print()
    # 预期输出（大模型生成，每次不同）↓
    # [temperature=0] 输出长度: 800 字符
    #   前100字符: <section class="hero" style="background: linear-gradient(135deg, #1a73e8, #0d47a1)...
    #
    # [temperature=0.5] 输出长度: 850 字符
    #   前100字符: <div class="hero-section" style="min-height: 100vh; background: #0a1628...
    #
    # [temperature=1.0] 输出长度: 920 字符
    #   前100字符: <section id="hero-banner" style="position: relative; overflow: hidden...
    #
    # 规律：temperature 越低越稳定（多次跑结果相似），越高越有创意但不稳定

    print("结论：")
    print("  代码生成 → temperature=0（稳定优先）")
    print("  创意文案 → temperature=0.7~1.0（多样优先）")


if __name__ == "__main__":
    demo_prompt_comparison()
    # demo_structured_requirement()
    # demo_iterative_optimization()
    # demo_prompt_factory()
    # demo_temperature_effect()
