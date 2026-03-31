# AI Agent 学习指南（统一索引）

> **learn/** = 教程参考（看知识点）  |  **practice/** = 动手练习（写代码跑起来）
>
> 推荐顺序：先看 learn 教程了解概念 → 再跑 practice 练习巩固
>
> 对应课程：某课 AI 智能体开发课（20章），已用最新 API 重写


## 你的当前进度 & 学习路径

```
阶段         目录                    课程章节    内容
─────────────────────────────────────────────────────────────────
① 基础入门   01_basics/              Ch3        LLM 调用
             02_tools_agent/01-08    Ch4        提示词 + 工具
② Agent整合  02_tools_agent/09-15    Ch5        Agent + 解析器
③ MCP协议    06_mcp/01-09            Ch6-7      MCP 全系列 + Cursor 集成
④ 多轮对话   07_dialogue/            Ch8        对话 + 持久化 + Runnables
⑤ 记忆能力   08_memory/              Ch9        Checkpointer + 持久化
⑥ 自研MCP    09_mcp_dev/             Ch10+14    终端控制 + 沙盒
⑦ RAG知识库  03_rag/                 Ch11-12    RAG + 自学习
⑧ 浏览器控制 10_browser/             Ch13       Playwright + HTML 瘦身
⑨ 数据库工具 11_database/            Ch15       SQLite/MySQL MCP
⑩ LangGraph  04_workflow/            Ch16-17    StateGraph + Supervisor
⑪ 项目实战   05_my_projects/         Ch18-19    编程智能体
⑫ 场景实战   12_real_world/          扩展       客服 / RAG / 多 Agent 等
⑬ 生产实践   13_production/          扩展       错误处理 / FastAPI 服务
```

> **两种学法都行：**
>
> **路径 A（按阶段）**：① → ② → ③ → ④ → ⑤ → ⑥ → ⑦ → ⑧ → ⑨ → ⑩ → ⑪（推荐）
>
> **路径 B（按兴趣跳）**：学完 ①②③ 后，④⑤⑥⑦⑧⑨ 可按兴趣挑着看，⑩⑪ 最后做


---

## 阶段一：基础入门（Ch 3-4，LLM 调用 + 提示词 + 工具）

### 学习顺序

```
① learn/01_basic_chat.py        LLM 调用原理、参数
   ↓
② practice/01_basics/01_my_chat  自己跑通 invoke/stream/对话
   ↓
③ practice/02.../01_llm_call     三种调用方式对比
   ↓
④ learn/02_prompt_engineering     提示词工程
   ↓
⑤ practice/02.../02-05           提示词模板 → 复用 → 消息模板 → FewShot
   ↓
⑥ practice/02.../06_template     模板对比 + 6种链式调用
   ↓
⑦ practice/02.../07_custom_tools 自定义工具全流程
   ↓
⑧ practice/02.../08_tool_schema  工具入参精确控制
```

### 文件清单

| 序号 | 文件 | 内容 | 课程 |
|------|------|------|------|
| ① | [learn/.../01_basic_chat.py](../learn/phase1_basics/01_basic_chat.py) | LLM 基础 | 3-4~3-5 |
| ② | [practice/01_basics/01_my_chat.py](01_basics/01_my_chat.py) | 基础对话练习 | 3-4 |
| ③ | [practice/02.../01_llm_call_test.py](02_tools_agent/01_llm_call_test.py) | 三种调用方式对比 | 3-6~3-8 |
| ④ | [learn/.../02_prompt_engineering.py](../learn/phase1_basics/02_prompt_engineering.py) | 提示词工程 | 4-2 |
| ⑤ | [practice/02.../02_prompt_template_test.py](02_tools_agent/02_prompt_template_test.py) | ChatPromptTemplate | 4-2~4-3 |
| ⑥ | [practice/02.../03_prompt_reuse_test.py](02_tools_agent/03_prompt_reuse_test.py) | 模板复用（含体系总览） | 4-4 |
| ⑦ | [practice/02.../04_message_template_test.py](02_tools_agent/04_message_template_test.py) | MessageTemplate 专项 | 4-4 |
| ⑧ | [practice/02.../05_few_shot_test.py](02_tools_agent/05_few_shot_test.py) | FewShot 少样本 | 4-5 |
| ⑨ | [practice/02.../06_template_compare_and_chain_test.py](02_tools_agent/06_template_compare_and_chain_test.py) | 模板对比 + 链式调用 | 4-6 |
| ⑩ | [practice/02.../07_custom_tools_test.py](02_tools_agent/07_custom_tools_test.py) | 自定义工具全流程 | 4-7 |
| ⑪ | [practice/02.../08_tool_schema_test.py](02_tools_agent/08_tool_schema_test.py) | args_schema 精确控制 | 4-8 |


---

## 阶段二：Agent 整合 + 输出解析（Ch 5）

### 学习顺序

```
practice/02.../09_agent_create    Agent 快速创建（★ 推荐入口）
   ↓
practice/02.../10_json_output     JsonOutputParser
   ↓
practice/02.../11_python_repl     PythonREPL 基础
   ↓
practice/02.../12_repl_website    自动生成企业官网
   ↓
practice/02.../13_prompt_optimize 提示词优化
   ↓
practice/02.../14_output_parsers  7种解析器（★ 选型指南）
   ↓
practice/02.../15_date_parser     日期解析
```

### 文件清单

| 序号 | 文件 | 内容 | 课程 |
|------|------|------|------|
| ① | [09_agent_create_test.py](02_tools_agent/09_agent_create_test.py) | Agent 创建和调用 | 5-1 |
| ② | [10_json_output_parser_test.py](02_tools_agent/10_json_output_parser_test.py) | JsonOutputParser | 5-2 |
| ③ | [11_python_repl_test.py](02_tools_agent/11_python_repl_test.py) | PythonREPL 基础 | 5-3 |
| ④ | [12_python_repl_website_test.py](02_tools_agent/12_python_repl_website_test.py) | 自动编写企业官网 | 5-4 |
| ⑤ | [13_website_prompt_optimize_test.py](02_tools_agent/13_website_prompt_optimize_test.py) | 提示词迭代优化 | 5-5 |
| ⑥ | [14_output_parsers_test.py](02_tools_agent/14_output_parsers_test.py) | 解析器全解 + 选型 | 5-6 |
| ⑦ | [15_date_parser_test.py](02_tools_agent/15_date_parser_test.py) | 日期解析 + 日程助手 | 5-7 |


---

## 阶段三：MCP 协议全系列（Ch 6-7）

### 学习顺序

```
06_mcp/01_mcp_overview          MCP 概念 + 模拟 Server
   ↓
06_mcp/02_mcp_principles        MCP 原理 + 生态
   ↓
06_mcp/03_amap_mcp              高德 MCP 接入（真实案例）
   ↓
06_mcp/04_amap_route            复杂路径规划 + HTML 可视化
   ↓
06_mcp/05_travel_guide          官方案例复刻：昆明旅行攻略
   ↓
06_mcp/06_mcp_stdio             MCP 通信：stdio 本地传输
   ↓
06_mcp/07_mcp_sse_http          MCP 通信：SSE & HTTP 远程传输
   ↓
06_mcp/08_playwright_mcp        Playwright MCP + Agent
   ↓
06_mcp/09_github_mcp            GitHub MCP + Cursor 配置汇总
```

### 文件清单

| 序号 | 文件 | 内容 | 课程 |
|------|------|------|------|
| ① | [01_mcp_overview_test.py](06_mcp/01_mcp_overview_test.py) | MCP 概览 | 6-1 |
| ② | [02_mcp_principles_test.py](06_mcp/02_mcp_principles_test.py) | MCP 原理 + JSON-RPC | 6-2 |
| ③ | [03_amap_mcp_test.py](06_mcp/03_amap_mcp_test.py) | 高德 MCP 接入 | 6-3~6-5 |
| ④ | [04_amap_route_visualization_test.py](06_mcp/04_amap_route_visualization_test.py) | 路径规划 + 可视化 | 6-6 |
| ⑤ | [05_amap_travel_guide_test.py](06_mcp/05_amap_travel_guide_test.py) | 旅行攻略 + H5 | 6-7 |
| ⑥ | [06_mcp_stdio_transport_test.py](06_mcp/06_mcp_stdio_transport_test.py) | stdio 本地通信 | 6-8 |
| ⑦ | [07_mcp_sse_http_transport_test.py](06_mcp/07_mcp_sse_http_transport_test.py) | SSE + HTTP 远程通信 | 6-9 |
| ⑧ | [08_playwright_mcp_test.py](06_mcp/08_playwright_mcp_test.py) | Playwright MCP | 7-2~7-5 |
| ⑨ | [09_github_mcp_test.py](06_mcp/09_github_mcp_test.py) | GitHub MCP + 配置汇总 | 7-6~7-9 |


---

## 阶段四：多轮对话（Ch 8）

### 学习顺序

```
07_dialogue/01_multi_turn_basics    多轮对话原理 + LCEL + RunnableWithMessageHistory
   ↓
07_dialogue/02_file_persistence     会话持久化 + Agent 集成
   ↓
07_dialogue/03_runnables_deep_dive  Runnables 组件详解
```

### 文件清单

| 序号 | 文件 | 内容 | 课程 |
|------|------|------|------|
| ① | [01_multi_turn_basics_test.py](07_dialogue/01_multi_turn_basics_test.py) | 对话原理 + LCEL + MessageHistory + 交互循环 | 8-1~8-6 |
| ② | [02_file_persistence_test.py](07_dialogue/02_file_persistence_test.py) | FileChatMessageHistory + Agent 多轮对话 | 8-7~8-8 |
| ③ | [03_runnables_deep_dive_test.py](07_dialogue/03_runnables_deep_dive_test.py) | Runnables 全解（Passthrough/Lambda/Parallel/Branch） | 8-9~8-10 |


---

## 阶段五：Agent 记忆能力（Ch 9）

### 学习顺序

```
08_memory/01_memory_overview    记忆概念 + MemorySaver + Chain/Graph 对比
   ↓
08_memory/02_file_saver         手写 FileSaver（BaseCheckpointSaver 接口）
   ↓
08_memory/03_redis_mongo_saver  Redis/MongoDB 持久化（Docker 扩展）
```

### 文件清单

| 序号 | 文件 | 内容 | 课程 |
|------|------|------|------|
| ① | [01_memory_overview_test.py](08_memory/01_memory_overview_test.py) | 记忆类型 + MemorySaver + 对比 | 9-1 |
| ② | [02_file_saver_test.py](08_memory/02_file_saver_test.py) | 自定义 FileSaver 持久化 | 9-5~9-8 |
| ③ | [03_redis_mongo_saver_test.py](08_memory/03_redis_mongo_saver_test.py) | Redis/Mongo 持久化 + Docker | 9-2~9-4 |


---

## 阶段六：自研 MCP 工具（Ch 10 + Ch 14 精华）

### 学习顺序

```
09_mcp_dev/01_subprocess        subprocess 模块详解
   ↓
09_mcp_dev/02_shell_mcp_tool    Shell MCP 工具 + Agent 集成
   ↓
09_mcp_dev/03_terminal_tools    终端管理 MCP + 沙盒概念
```

### 文件清单

| 序号 | 文件 | 内容 | 课程 |
|------|------|------|------|
| ① | [01_subprocess_test.py](09_mcp_dev/01_subprocess_test.py) | subprocess.run / Popen / 管道 / 安全 | 10-1~10-2 |
| ② | [02_shell_mcp_tool_test.py](09_mcp_dev/02_shell_mcp_tool_test.py) | FastMCP Shell 工具 + Agent 流式输出 | 10-3~10-4 |
| ③ | [03_terminal_tools_test.py](09_mcp_dev/03_terminal_tools_test.py) | 终端管理器 + 沙盒隔离 + Cursor 配置 | 10-5~10-8, 14 |


---

## 阶段七：RAG 知识库（Ch 11-12）

### 学习顺序

```
03_rag/01_rag_basics           RAG 全流程（切分→向量化→检索→生成）
   ↓
03_rag/02_rag_mcp_tool         RAG 封装为 MCP 工具
   ↓
03_rag/03_self_learning        RAG 自学习（自动采集+知识沉淀）
```

### 文件清单

| 序号 | 文件 | 内容 | 课程 |
|------|------|------|------|
| ① | [01_rag_basics_test.py](03_rag/01_rag_basics_test.py) | RAG 概念 + 切分 + FAISS + RAG链 | 11-1~11-3 |
| ② | [02_rag_mcp_tool_test.py](03_rag/02_rag_mcp_tool_test.py) | RAG → MCP 工具 → Agent | 11-4~11-6 |
| ③ | [03_self_learning_test.py](03_rag/03_self_learning_test.py) | 自动采集 + 对话学习 + 知识增长 | 12-1~12-10 |


---

## 阶段八：浏览器控制（Ch 13）

### 学习顺序

```
10_browser/01_browser_basics       Playwright 基础（对比 selenium）
   ↓
10_browser/02_browser_mcp_agent    HTML 瘦身 + 浏览器 MCP + Agent
```

### 文件清单

| 序号 | 文件 | 内容 | 课程 |
|------|------|------|------|
| ① | [01_browser_basics_test.py](10_browser/01_browser_basics_test.py) | Playwright vs Selenium + 多标签页 | 13-1~13-6 |
| ② | [02_browser_mcp_agent_test.py](10_browser/02_browser_mcp_agent_test.py) | HTML 清理 + 搜索 MCP + Agent | 13-7~13-10 |


---

## 阶段九：数据库工具（Ch 15）

### 学习顺序

```
11_database/01_database_mcp_tools  SQLite MCP 工具全套（+ MySQL 扩展）
   ↓
11_database/02_database_agent      数据库 Agent（NL→SQL + 分析）
```

### 文件清单

| 序号 | 文件 | 内容 | 课程 |
|------|------|------|------|
| ① | [01_database_mcp_tools_test.py](11_database/01_database_mcp_tools_test.py) | SQLite CRUD MCP 工具 + MySQL Docker | 15-1~15-9, 16-1~16-3 |
| ② | [02_database_agent_test.py](11_database/02_database_agent_test.py) | NL→SQL + 数据分析 Agent | 15 综合 |


---

## 阶段十：LangGraph 多智能体（Ch 16-17）

### 学习顺序

```
04_workflow/01_langgraph_basics       StateGraph + 条件路由 + 循环
   ↓
04_workflow/02_langgraph_workflow      实战工作流（关键词→搜索→回复）
   ↓
04_workflow/03_multi_agent_supervisor  ★ Supervisor 多智能体架构
```

### 文件清单

| 序号 | 文件 | 内容 | 课程 |
|------|------|------|------|
| ① | [01_langgraph_basics_test.py](04_workflow/01_langgraph_basics_test.py) | StateGraph / Node / Edge / 条件 / 循环 / MessagesState | 16-4~16-6 |
| ② | [02_langgraph_workflow_test.py](04_workflow/02_langgraph_workflow_test.py) | 关键词提取 + 搜索 + 内容流水线 | 17-1~17-4 |
| ③ | [03_multi_agent_supervisor_test.py](04_workflow/03_multi_agent_supervisor_test.py) | Supervisor 架构 + 多 Agent 协作 | 17-5~17-7 |


---

## 阶段十一：编程智能体实战（Ch 18-19）

### 文件清单

| 序号 | 文件 | 内容 | 课程 |
|------|------|------|------|
| ① | [01_programming_agent_test.py](05_my_projects/01_programming_agent_test.py) | ★ Supervisor + Terminal/Database/Knowledge Agent | 18-19 |


---

## 阶段十二：场景实战（12_real_world/）

### 学习顺序

```
12_real_world/01_customer_service      LangGraph 客服 + RAG + 路由
   ↓
12_real_world/02_data_analysis_agent   Text-to-SQL Agent（Mock DB）
   ↓
12_real_world/03_document_qa           企业文档 RAG 问答
   ↓
12_real_world/04_multi_agent_team      多角色顺序协作
   ↓
12_real_world/05_code_assistant        代码生成/审查/解释/修 Bug 工具 Agent
```

### 文件清单

| 序号 | 文件 | 内容 |
|------|------|------|
| ① | [01_customer_service_test.py](12_real_world/01_customer_service_test.py) | 智能客服 + FAISS（Ollama 不可用时 Hash 向量兜底） |
| ② | [02_data_analysis_agent_test.py](12_real_world/02_data_analysis_agent_test.py) | 数据分析 ReAct Agent + 只读 SQL 工具 |
| ③ | [03_document_qa_test.py](12_real_world/03_document_qa_test.py) | 文档切分 + RAG + 来源引用 |
| ④ | [04_multi_agent_team_test.py](12_real_world/04_multi_agent_team_test.py) | 产品→架构→开发→测试→评审 |
| ⑤ | [05_code_assistant_test.py](12_real_world/05_code_assistant_test.py) | CodeBot 多工具 Agent |


---

## 阶段十三：生产实践（13_production/）

### 文件清单

| 序号 | 文件 | 内容 |
|------|------|------|
| ① | [01_error_handling_test.py](13_production/01_error_handling_test.py) | 重试、Fallback、结构化校验、超时、日志 |
| ② | [02_api_service_test.py](13_production/02_api_service_test.py) | FastAPI 对话 / 流式 / 健康检查（百炼） |


---

## 与原课程的差异说明

| 维度 | 原课程 | 本练习 |
|------|--------|--------|
| 环境管理 | anaconda | uv（更现代） |
| 浏览器 | selenium | Playwright（与 MCP 生态一致） |
| 沙盒 | Lima VM + Docker | subprocess + 目录隔离（轻量） |
| 知识库 | 阿里云百炼托管 RAG | 本地 FAISS（0 外部依赖） |
| 数据库 | MySQL in Docker VM | SQLite 本地 + MySQL Docker 可选 |
| LangGraph | create_react_agent (旧) | langgraph.prebuilt.create_react_agent |
| MCP Client | async with (旧) | v0.1.0+ 新 API |


---

## 各练习文件函数明细

### practice/01_basics/01_my_chat.py
- 基础 `invoke` 调用
- `stream` 流式输出
- `SystemMessage` + `HumanMessage` 多轮对话

### practice/02_tools_agent/01_llm_call_test.py
- 方式1：`ChatOpenAI` 调 DeepSeek / 百炼
- 方式2：`ChatGateway` 调企业自建 HTTP AI 网关
- 方式3：`requests` 直接调原始HTTP

### practice/02_tools_agent/02_prompt_template_test.py
- `demo_basic()` — 简单变量替换
- `demo_with_system()` — System + User 角色模板
- `demo_few_shot()` — Few-Shot SQL翻译器
- `demo_with_parser()` — 模板 + 输出解析器
- `demo_stream()` — 流式输出
- `test_format_only()` — 纯格式化不调大模型
- `test()` — 三种调用方式对比
- `test_production_patterns()` — 4种生产模式

### practice/02_tools_agent/03_prompt_reuse_test.py
- ★ 头注释含：消息模板体系总览 / 为什么用模板 / 组装关系 / Q&A
- `demo_message_templates()` — 单条消息模板
- `demo_reuse_explain/compare/code_review()` — 复用模板不同场景
- `demo_few_shot_reuse()` — Few-Shot示例工厂
- `demo_dynamic_assembly()` — 动态消息组装（★ 生产最高频）

### practice/02_tools_agent/04_message_template_test.py
- `demo_system_template()` — SystemMessagePromptTemplate
- `demo_human_template()` — HumanMessagePromptTemplate
- `demo_ai_template()` — AIMessagePromptTemplate
- `demo_prompt_factory()` — 三者组合的Prompt工厂

### practice/02_tools_agent/05_few_shot_test.py
- `demo_basic_few_shot()` — FewShotChatMessagePromptTemplate
- `demo_dynamic_examples()` — 动态选择相关示例
- `demo_json_few_shot()` — 教模型输出JSON
- `demo_code_gen_few_shot()` — 按团队风格生成代码

### practice/02_tools_agent/06_template_compare_and_chain_test.py
- `demo_template_comparison()` — 模板类型对比
- `demo_simple_chain()` — 最简链
- `demo_sequential_chain()` — 多步串行
- `demo_chain_with_lambda()` — RunnableLambda
- `demo_parallel_chain()` — 并行执行
- `demo_branch_chain()` — 条件分支
- `demo_full_chain()` — 实战：技术选型分析器

### practice/02_tools_agent/07_custom_tools_test.py
- `demo_bind_tools()` — 定义+绑定工具
- `demo_llm_decides()` — 大模型决策调用
- `demo_full_loop()` — 工具调用完整闭环
- `demo_multi_tool_call()` — 多工具连续调用
- `demo_tools_with_prompt()` — 工具+角色设定

### practice/02_tools_agent/08_tool_schema_test.py
- `demo_basic_tool()` — @tool + docstring
- `demo_args_schema()` — Pydantic Field 精确控制
- `demo_enum_params()` — Literal 枚举
- `demo_nested_params()` — 嵌套对象
- `demo_structured_tool()` — StructuredTool 手动创建
- `demo_full_with_schema()` — 实战：任务创建工具

### practice/02_tools_agent/09_agent_create_test.py
- `demo_tool_calling_agent()` — create_tool_calling_agent（推荐）
- `demo_custom_prompt_agent()` — 自定义角色 Agent
- `demo_agent_with_history()` — 多轮对话
- `demo_agent_max_iterations()` — 最大迭代控制

### practice/02_tools_agent/10_json_output_parser_test.py
- `demo_basic_json()` — 无Schema的JSON输出
- `demo_pydantic_json()` — Pydantic Schema约束
- `demo_agent_with_json()` — Agent+JSON巡检报告
- `demo_batch_json()` — 批量JSON处理

### practice/02_tools_agent/11_python_repl_test.py
- `demo_python_repl_basic()` — PythonREPL 底层用法
- `demo_python_repl_tool()` — PythonREPLTool + Agent
- `demo_llm_generate_code()` — LLM 生成代码 + 手动执行
- `demo_chart_generation()` — 生成图表

### practice/02_tools_agent/12_python_repl_website_test.py
- `demo_single_page()` — 单页企业官网
- `demo_multi_page()` — 多页网站
- `demo_chain_generate()` — Chain生成+手动写文件

### practice/02_tools_agent/13_website_prompt_optimize_test.py
- `demo_prompt_comparison()` — 基础 vs 结构化提示对比
- `demo_structured_requirement()` — 结构化需求模板
- `demo_iterative_optimization()` — 生成→审查→优化迭代
- `demo_prompt_factory()` — Prompt工厂
- `demo_temperature_effect()` — temperature 对比

### practice/02_tools_agent/14_output_parsers_test.py
- `demo_str_parser()` — StrOutputParser
- `demo_list_parser()` — CommaSeparatedListOutputParser
- `demo_pydantic_parser()` — PydanticOutputParser
- `demo_structured_parser()` — StructuredOutputParser
- `demo_enum_parser()` — EnumOutputParser
- `demo_fixing_parser()` — OutputFixingParser（容错）
- `demo_parser_comparison()` — ★ 选型指南

### practice/02_tools_agent/15_date_parser_test.py
- `demo_pydantic_date()` — PydanticParser + 日期
- `demo_json_multi_date()` — 多日期提取
- `demo_custom_date_parser()` — 自定义 DateOutputParser
- `demo_schedule_assistant()` — 智能日程助手

### practice/06_mcp/01_mcp_overview_test.py
- `demo_tool_vs_resource()` — Tool vs Resource 区别
- `demo_mcp_agent()` — Agent + MCP 工具模拟
- `demo_mcp_schema()` — MCP 工具 JSON Schema
- `demo_langchain_vs_mcp()` — LangChain Tool vs MCP Tool 选型

### practice/06_mcp/02_mcp_principles_test.py
- `demo_jsonrpc_format()` — JSON-RPC 2.0 消息格式
- `demo_lifecycle()` — MCP 生命周期模拟
- `demo_transport_comparison()` — 三种传输方式对比
- `demo_ecosystem()` — MCP 生态现状
- `demo_llm_explain_mcp()` — LLM 辅助理解 MCP

### practice/06_mcp/03_amap_mcp_test.py
- `demo_amap_tool_schemas()` — 高德 MCP 工具 Schema
- `demo_amap_call_flow()` — 7 步调用流程
- `demo_integration_methods()` — 两种接入方式
- `demo_jsonrpc_session()` — JSON-RPC 会话跟踪
- `demo_llm_tool_selection()` — LLM 模拟工具选择
- `demo_value_comparison()` — 有无 MCP 对比
- `demo_langchain_mcp_client()` — langchain_mcp_adapters 三种连接
- `demo_mcp_adapter_workflow()` — ★ FastMCP + load_mcp_tools
- `demo_multi_server_client()` — MultiServerMCPClient 多 Server
- `demo_amap_agent()` — ★ 出行助手 Agent
- `demo_real_amap_mcp()` — ★ 连接真实高德 MCP

### practice/06_mcp/04_amap_route_visualization_test.py
- `demo_multi_stop_route()` — 多站点路径规划
- `demo_route_visualization()` — ★ HTML 地图可视化
- `demo_nlp_route_planning()` — ★ 自然语言路径规划 Agent
- `demo_travel_planner_h5()` — ★ 出行规划 H5 页面

### practice/06_mcp/05_amap_travel_guide_test.py
- `demo_travel_guide()` — ★ 昆明4天旅行攻略 + H5页面

### practice/06_mcp/06_mcp_stdio_transport_test.py
- `demo_create_mcp_server()` — FastMCP 本地 Server
- `demo_stdio_client()` — ★ stdio 完整通信流程
- `demo_langchain_integration()` — load_mcp_tools + LLM

### practice/06_mcp/07_mcp_sse_http_transport_test.py
- `demo_http_transport()` — ★ Streamable HTTP 远程 Server
- `demo_sse_transport()` — SSE 远程 Server
- `demo_multi_server_remote()` — MultiServerMCPClient 远程连接
- `demo_transport_summary()` — 三种传输方式代码对比

### practice/06_mcp/08_playwright_mcp_test.py
- `demo_playwright_tool_schema()` — Playwright 工具 Schema
- `demo_playwright_agent_flow()` — Agent + Playwright 执行流程
- `demo_real_playwright_mcp()` — 真实 Playwright MCP 连接
- `demo_structured_logging()` — 执行日志结构化

### practice/06_mcp/09_github_mcp_test.py
- `demo_github_tool_schema()` — GitHub 工具 Schema
- `demo_github_agent_flow()` — LangGraph Agent + GitHub MCP
- `demo_real_github_mcp()` — 真实 GitHub MCP 连接
- `demo_cursor_mcp_config()` — ★ Cursor MCP 配置汇总

### practice/07_dialogue/01_multi_turn_basics_test.py
- `demo_dialogue_principle()` — 多轮对话原理
- `demo_lcel_dialogue()` — LCEL 对话链
- `demo_message_history()` — InMemoryChatMessageHistory
- `demo_runnable_with_history()` — RunnableWithMessageHistory
- `demo_interactive_loop()` — 3轮模拟对话

### practice/07_dialogue/02_file_persistence_test.py
- `demo_file_chat_history()` — FileChatMessageHistory 持久化
- `demo_agent_with_dialogue()` — Agent + 多轮对话
- `demo_session_management()` — 多会话管理

### practice/07_dialogue/03_runnables_deep_dive_test.py
- `demo_runnable_interface()` — invoke/batch/stream
- `demo_runnable_passthrough()` — RunnablePassthrough
- `demo_runnable_lambda()` — RunnableLambda
- `demo_runnable_parallel()` — RunnableParallel
- `demo_runnable_branch()` — RunnableBranch
- `demo_runnable_comparison()` — ★ Runnable 类型对比

### practice/08_memory/01_memory_overview_test.py
- `demo_memory_concepts()` — 短期/长期/工作记忆
- `demo_memory_saver()` — LangGraph MemorySaver
- `demo_chain_vs_graph_memory()` — Chain vs Graph 记忆对比

### practice/08_memory/02_file_saver_test.py
- `demo_checkpoint_interface()` — BaseCheckpointSaver 接口
- `demo_file_saver()` — JSON FileSaver 实现
- `demo_file_saver_agent()` — FileSaver + Agent

### practice/08_memory/03_redis_mongo_saver_test.py
- `demo_redis_concept()` — RedisSaver 概念 + Docker
- `demo_mongo_concept()` — MongoDBSaver 概念 + Docker
- `demo_persistence_comparison()` — ★ 四种持久化方案对比
- `demo_docker_compose()` — Docker Compose 配置

### practice/09_mcp_dev/01_subprocess_test.py
- `demo_subprocess_run()` — subprocess.run 基础
- `demo_subprocess_popen()` — Popen 异步执行
- `demo_pipe_chain()` — 管道链
- `demo_safety_tips()` — 安全实践

### practice/09_mcp_dev/02_shell_mcp_tool_test.py
- `demo_create_shell_server()` — FastMCP Shell 工具
- `demo_shell_mcp_client()` — stdio 连接 Shell Server
- `demo_shell_agent()` — Agent + Shell 工具
- `demo_streaming_output()` — 流式输出格式化

### practice/09_mcp_dev/03_terminal_tools_test.py
- `demo_terminal_manager()` — 终端管理器类
- `demo_terminal_mcp_server()` — 终端 MCP Server
- `demo_sandbox_concept()` — 沙盒隔离概念
- `demo_cursor_terminal_mcp()` — Cursor 终端 MCP 配置

### practice/03_rag/01_rag_basics_test.py
- `demo_rag_concept()` — RAG 概念与必要性
- `demo_text_splitting()` — RecursiveCharacterTextSplitter
- `demo_embedding_and_store()` — Embedding + FAISS
- `demo_rag_chain()` — 完整 RAG 链
- `demo_prompt_optimization()` — RAG 提示词优化

### practice/03_rag/02_rag_mcp_tool_test.py
- `demo_rag_as_tool()` — RAG → @tool
- `demo_rag_mcp_server()` — RAG → FastMCP Server
- `demo_rag_agent()` — Agent + RAG 工具

### practice/03_rag/03_self_learning_test.py
- `demo_auto_ingest()` — 自动采集新文件
- `demo_conversation_learning()` — 对话经验学习
- `demo_self_learning_agent()` — 自学习 Agent 完整循环

### practice/10_browser/01_browser_basics_test.py
- `demo_browser_concepts()` — Playwright vs Selenium 对比
- `demo_playwright_basics()` — Playwright API 基础
- `demo_selenium_comparison()` — Selenium 等效代码
- `demo_multi_tab()` — 多标签页控制

### practice/10_browser/02_browser_mcp_agent_test.py
- `demo_html_cleaning()` — HTML 瘦身（去标签/属性/注释）
- `demo_browser_search_tool()` — 搜索 MCP 工具
- `demo_browser_agent()` — Agent + 浏览器工具

### practice/11_database/01_database_mcp_tools_test.py
- `demo_sqlite_basics()` — SQLite CRUD 基础
- `demo_database_mcp_server()` — FastMCP 数据库工具全套
- `demo_database_mcp_client()` — stdio 连接数据库 Server
- `demo_mysql_extension()` — MySQL Docker 扩展

### practice/11_database/02_database_agent_test.py
- `demo_database_agent()` — 数据库 Agent 综合任务
- `demo_nl_to_sql()` — 自然语言 → SQL
- `demo_data_analysis()` — 数据分析 Agent

### practice/04_workflow/01_langgraph_basics_test.py
- `demo_langgraph_concepts()` — StateGraph / Node / Edge / START / END
- `demo_linear_workflow()` — 线性工作流
- `demo_conditional_workflow()` — 条件路由
- `demo_loop_workflow()` — 循环工作流
- `demo_messages_state()` — MessagesState
- `demo_graph_visualization()` — 图可视化

### practice/04_workflow/02_langgraph_workflow_test.py
- `demo_keyword_extraction_workflow()` — 关键词→搜索→回复
- `demo_content_pipeline()` — 内容创作流水线
- `demo_state_management()` — 高级状态管理

### practice/04_workflow/03_multi_agent_supervisor_test.py
- `demo_supervisor_concept()` — Supervisor 模式概念
- `demo_simple_supervisor()` — 简单 Supervisor 实现
- `demo_supervisor_with_tools()` — 带工具的多 Agent
- `demo_structured_output()` — 结构化执行日志

### practice/05_my_projects/01_programming_agent_test.py
- `demo_architecture_overview()` — ★ Supervisor 架构概览
- `demo_specialist_tools()` — 三类专家工具（终端/数据库/知识库）
- `demo_supervisor_graph()` — LangGraph Supervisor 构建
- `demo_simple_task()` — 无 LLM 确定性任务演示
- `demo_full_agent()` — ★ 完整编程智能体（LLM 驱动）

### practice/12_real_world/01_customer_service_test.py
- `build_knowledge_base()` — FAISS 客服知识库
- `build_customer_service_graph()` — LangGraph 编排
- `main()` — 多轮用户问题演示

### practice/12_real_world/02_data_analysis_agent_test.py
- `execute_mock_sql()` / `get_database_schema` / `run_sql_query` / `get_sample_data` — Mock 数仓工具
- `ask_agent()` / `main()` — ReAct Agent 演示

### practice/12_real_world/03_document_qa_test.py
- `split_documents()` / `build_vectorstore()` / `build_qa_chain()` — RAG 链
- `main()` — 多问题问答

### practice/12_real_world/04_multi_agent_team_test.py
- `product_manager_agent()` … `reviewer_agent()` — 五角色节点
- `build_team_workflow()` / `main()` — 顺序图 + 单次需求跑通

### practice/12_real_world/05_code_assistant_test.py
- `generate_code` / `review_code` / `explain_code` / `fix_bug` — 工具定义
- `ask()` / `main()` — CodeBot 四场景

### practice/13_production/01_error_handling_test.py
- `retry_with_backoff` / `safe_llm_call()` — 重试
- `llm_with_fallback()` / `validated_analysis()` / `demo_timeout()` / `logged_llm_call()`

### practice/13_production/02_api_service_test.py
- FastAPI `app`：`/health`、`/chat`、`/chat/stream`
- 内存 session；`if __name__` 打印启动说明
