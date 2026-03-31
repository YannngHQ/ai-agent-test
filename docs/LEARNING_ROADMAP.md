# AI Agent 开发完整学习路线图

> 所有学习内容统一在 `practice/` 目录下，共 13 个阶段、52 个文件
>
> **详细索引见 [`practice/INDEX.md`](../practice/INDEX.md)**


## 学习路线总览（13 个阶段）

```
阶段         目录                    内容
────────────────────────────────────────────────────────
① 基础入门   01_basics + 02.../01-08  LLM 调用 + 提示词 + 工具
② Agent整合  02_tools_agent/09-15     Agent + 输出解析器
③ MCP协议    06_mcp/01-09             MCP 全系列 + Cursor 集成
④ 多轮对话   07_dialogue/             对话 + 持久化 + Runnables
⑤ 记忆能力   08_memory/               Checkpointer + 持久化
⑥ 自研MCP    09_mcp_dev/              终端控制 + 沙盒
⑦ RAG知识库  03_rag/                  RAG + 自学习
⑧ 浏览器     10_browser/              Playwright + HTML 瘦身
⑨ 数据库     11_database/             SQLite/MySQL MCP 工具
⑩ LangGraph  04_workflow/             StateGraph + Supervisor
⑪ 项目实战   05_my_projects/          编程智能体
⑫ 场景实战   12_real_world/           客服/数据分析/文档QA/多Agent/代码助手
⑬ 生产化     13_production/           错误处理/FastAPI 部署
```

> **推荐路径：** ① → ⑪ 按顺序学基础和课程内容，⑫⑬ 作为扩展实战


---

## 各阶段详情

### ① 基础入门（Ch 3-4）
LLM 调用三种方式、提示词模板、Few-Shot、自定义工具、Schema 控制

### ② Agent 整合（Ch 5）
Agent 创建、JSON 解析器、PythonREPL、输出解析器选型指南

### ③ MCP 协议（Ch 6-7）
MCP 概念 → 原理 → 高德实战 → 路径规划 → 旅行攻略 → stdio/SSE/HTTP 传输 → Playwright/GitHub MCP

### ④ 多轮对话（Ch 8）
对话原理、LCEL 对话链、InMemoryChatMessageHistory、RunnableWithMessageHistory、文件持久化、Runnables 全解

### ⑤ 记忆能力（Ch 9）
MemorySaver、自定义 FileSaver（BaseCheckpointSaver）、Redis/MongoDB 持久化

### ⑥ 自研 MCP 工具（Ch 10+14）
subprocess 模块、FastMCP Shell 工具、终端管理器、沙盒隔离

### ⑦ RAG 知识库（Ch 11-12）
文档切分 → 向量化 → FAISS 检索 → RAG 链 → MCP 工具封装 → 自学习

### ⑧ 浏览器控制（Ch 13）
Playwright 基础、HTML 瘦身、浏览器 MCP Agent

### ⑨ 数据库工具（Ch 15）
SQLite CRUD、FastMCP 数据库工具、NL→SQL Agent

### ⑩ LangGraph（Ch 16-17）
StateGraph 核心、条件/循环工作流、MessagesState、Supervisor 多智能体

### ⑪ 编程智能体（Ch 18-19）
Supervisor + Terminal/Database/Knowledge Agent

### ⑫ 场景实战（扩展）
| 文件 | 场景 |
|------|------|
| 01_customer_service | 智能客服（分类→路由→RAG→转人工） |
| 02_data_analysis_agent | 数据分析 Agent (Text-to-SQL) |
| 03_document_qa | 企业文档 RAG 问答 |
| 04_multi_agent_team | 多 Agent 协作（产品→架构→开发→测试→评审） |
| 05_code_assistant | 代码助手（生成/审查/解释/修复） |

### ⑬ 生产化（扩展）
| 文件 | 内容 |
|------|------|
| 01_error_handling | 重试/降级/校验/超时/日志 |
| 02_api_service | FastAPI 部署/流式/会话管理 |


---

## 零基础补课

1. **读** `docs/PHASE0_BEGINNER_GUIDE.md` — AI 基本概念
2. **读** `docs/PYTHON_FOR_JAVA_DEVS.md`（Java 转过来的话）
3. **跑** `python main.py` — 环境检查
4. **按 `practice/INDEX.md` 开始学习**


---

## 补充文档

| 文件 | 用途 |
|------|------|
| [PHASE0_BEGINNER_GUIDE.md](PHASE0_BEGINNER_GUIDE.md) | LLM/Token/推理过程等零基础概念 |
| [PYTHON_FOR_JAVA_DEVS.md](PYTHON_FOR_JAVA_DEVS.md) | Python 语法快速对照（Java 开发者版） |
| [FRAMEWORKS_OVERVIEW.md](FRAMEWORKS_OVERVIEW.md) | AI Agent 框架全景对比 |
| [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | 常见报错排查指南 |
