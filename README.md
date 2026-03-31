# AI Agent 开发学习项目

> 系统化学习 LangChain + LangGraph + MCP 协议，从入门到编程智能体
>
> 基于某课 AI 智能体开发 20 章课程，已用最新 API 重写全部代码


## 快速开始

```bash
# 1. 安装依赖
uv sync

# 2. 配置环境变量（复制 .env.example → .env，填入 API Key）
cp .env.example .env
# 编辑 .env，至少填入 BAILIAN_API_KEY（阿里云百炼）

# 3. 跑第一个文件
uv run python practice/01_basics/01_my_chat.py
```


## 项目结构

```
ai-agent-test/
├── practice/                     # 📝 全部学习文件（52 个，一条主线）
│   ├── 01_basics/                #   ① LLM 调用入门
│   ├── 02_tools_agent/           #   ①② 提示词 + 工具 + Agent + 解析器
│   ├── 03_rag/                   #   ⑦ RAG 知识库 + 自学习
│   ├── 04_workflow/              #   ⑩ LangGraph + 多智能体
│   ├── 05_my_projects/           #   ⑪ 编程智能体实战
│   ├── 06_mcp/                   #   ③ MCP 协议全系列
│   ├── 07_dialogue/              #   ④ 多轮对话 + Runnables
│   ├── 08_memory/                #   ⑤ Agent 记忆 + Checkpointer
│   ├── 09_mcp_dev/               #   ⑥ 终端控制 + 自研 MCP 工具
│   ├── 10_browser/               #   ⑧ 浏览器自动化（Playwright）
│   ├── 11_database/              #   ⑨ 数据库工具（SQLite/MySQL）
│   ├── 12_real_world/            #   ⑫ 业务场景（客服/分析/问答/协作）
│   ├── 13_production/            #   ⑬ 生产化（错误处理/API 服务）
│   └── INDEX.md                  #   ★ 完整学习索引（从这里开始）
│
├── docs/                         # 📚 补充文档（选读）
│   ├── PHASE0_BEGINNER_GUIDE.md  #   AI 基础概念（零基础必看）
│   ├── PYTHON_FOR_JAVA_DEVS.md   #   Python 快速上手
│   ├── FRAMEWORKS_OVERVIEW.md    #   框架生态全景
│   └── TROUBLESHOOTING.md        #   常见问题排错
│
├── config.py                     # 配置中心（LLM 工厂方法）
├── .env.example                  # 环境变量模板
└── pyproject.toml                # 依赖管理（uv）
```


## 学习路线（11 个阶段）

**详细索引见 [`practice/INDEX.md`](practice/INDEX.md)**，这里是总览：

```
阶段         目录                    课程      内容
────────────────────────────────────────────────────────
① 基础入门   01_basics + 02_t.../01-08  Ch 3-4  LLM 调用 + 提示词 + 工具
② Agent整合  02_tools_agent/09-15       Ch 5    Agent + 输出解析器
③ MCP协议    06_mcp/01-09               Ch 6-7  MCP 全系列 + Cursor 集成
④ 多轮对话   07_dialogue/               Ch 8    对话 + 持久化 + Runnables
⑤ 记忆能力   08_memory/                 Ch 9    Checkpointer + 持久化
⑥ 自研MCP    09_mcp_dev/                Ch10+14 终端控制 + 沙盒
⑦ RAG知识库  03_rag/                    Ch11-12 RAG + 自学习
⑧ 浏览器     10_browser/                Ch 13   Playwright + HTML 瘦身
⑨ 数据库     11_database/               Ch 15   SQLite/MySQL MCP 工具
⑩ LangGraph  04_workflow/               Ch16-17 StateGraph + Supervisor
⑪ 项目实战   05_my_projects/            Ch18-19 编程智能体
⑫ 场景实战   12_real_world/             扩展    客服/数据分析/文档QA/多Agent
⑬ 生产化     13_production/             扩展    错误处理/FastAPI 部署
```

> 推荐按 ① → ⑪ 顺序学习，也可学完 ①②③ 后按兴趣跳


## 技术栈

| 组件 | 版本 | 说明 |
|------|------|------|
| Python | 3.13+ | uv 管理 |
| LangChain | 1.2.13 | LLM 框架 |
| LangGraph | 1.1.3 | 工作流/多智能体 |
| MCP | 1.8.0+ | 工具协议 |
| langchain-mcp-adapters | 0.2.2 | MCP ↔ LangChain 桥接 |
| FAISS | 1.13.2 | 向量检索（本地） |
| FastMCP | (含在 mcp 包) | MCP Server 快速开发 |

### 与原课程的差异

| 维度 | 原课程 | 本项目 |
|------|--------|--------|
| 环境管理 | anaconda | **uv** |
| 浏览器 | selenium | **Playwright** |
| 沙盒 | Lima VM | **subprocess + 目录隔离** |
| 知识库 | 阿里云百炼 RAG | **本地 FAISS** |
| 数据库 | MySQL in Docker | **SQLite 本地 + MySQL Docker 可选** |
| LangGraph Agent | 旧 create_react_agent | **langgraph.prebuilt.create_react_agent** |
| MCP Client | async with (旧) | **v0.1.0+ 新 API** |


## LLM 配置

项目通过 `config.py` 提供 4 种 LLM 接入方式：

```python
from config import get_bailian_llm    # 阿里云百炼（默认）
from config import get_deepseek_llm   # DeepSeek
from config import get_ollama_llm     # 本地 Ollama
from config import get_gateway_llm    # 企业自建 HTTP AI 网关（ChatGateway）
```

在 `.env` 中至少配置一个 API Key 即可运行大部分文件。

推送到 **公开 GitHub** 前：确认未把 `.env` 加入版本库（本仓库已在 `.gitignore` 中忽略）；若使用自建网关，在本地 `.env` 里填写真实 `AI_GATEWAY_URL` 等即可覆盖仓库里的占位默认值。


## 核心概念速查

| 概念 | 一句话解释 |
|------|-----------|
| **ChatModel** | 统一的大模型调用接口 |
| **Prompt** | 发给模型的提示词模板 |
| **Chain (LCEL)** | `prompt \| llm \| parser` 管道组合 |
| **Tool** | 给模型调用外部功能的"手" |
| **Agent** | 自主决策使用工具的智能体 |
| **MCP** | AI 与工具通信的标准协议 |
| **RAG** | 检索增强生成（知识库问答） |
| **LangGraph** | 状态图工作流引擎 |
| **Checkpointer** | Agent 记忆持久化 |
| **Supervisor** | 多 Agent 路由调度架构 |
