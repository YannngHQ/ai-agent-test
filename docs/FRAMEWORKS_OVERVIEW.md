# AI Agent 主流框架全景对比

> 2024-2025 年 Agent 开发生态

## 一、框架分类

```
                         AI Agent 开发工具全景
┌─────────────────────────────────────────────────────────────────┐
│                                                                 │
│  编程框架（代码级别）              低代码平台（可视化）            │
│  ┌───────────────────┐          ┌───────────────────┐          │
│  │ LangChain         │          │ Dify              │          │
│  │ LangGraph         │          │ Coze (扣子)       │          │
│  │ LlamaIndex        │          │ FastGPT           │          │
│  │ CrewAI            │          │ Flowise           │          │
│  │ AutoGen           │          │ Langflow          │          │
│  │ Semantic Kernel   │          └───────────────────┘          │
│  │ Spring AI (Java)  │                                         │
│  └───────────────────┘          协议标准                        │
│                                 ┌───────────────────┐          │
│  模型推理/部署                   │ MCP (Anthropic)   │          │
│  ┌───────────────────┐          │ A2A (Google)      │          │
│  │ Ollama            │          │ OpenAI API 规范    │          │
│  │ vLLM              │          └───────────────────┘          │
│  │ llama.cpp         │                                         │
│  └───────────────────┘                                         │
└─────────────────────────────────────────────────────────────────┘
```

---

## 二、编程框架详细对比

### 1. LangChain + LangGraph（Python / JS）

**定位：** 最成熟的 Agent 开发框架生态

| 维度 | 详情 |
|------|------|
| 语言 | Python、JavaScript/TypeScript |
| 核心能力 | Chain 链式调用、Agent、RAG、Memory、Tool |
| 工作流 | LangGraph（状态机，支持条件分支、循环、人机交互） |
| 生态 | 最丰富，300+ 集成（模型、数据库、工具） |
| 部署 | LangServe / LangGraph Platform |
| 监控 | LangSmith（调试、追踪、评估） |
| 适合 | 通用 Agent 开发、生产项目 |

**优点：**
- 社区最大，文档最全
- 组件化设计，灵活组合
- LCEL 管道语法直观
- LangGraph 是目前最好的 Agent 编排引擎

**缺点：**
- API 变化较快（大版本升级有 breaking change）
- 过度抽象，简单场景可能显得复杂

**本项目使用的就是这个框架。**

---

### 2. LlamaIndex（Python / TS）

**定位：** RAG 专精框架，知识库领域最强

| 维度 | 详情 |
|------|------|
| 核心能力 | 文档加载、索引构建、查询引擎、Agent |
| 特长 | 各种复杂 RAG 策略（分层索引、多步检索、知识图谱） |
| 对比 | RAG 比 LangChain 更专业，Agent 生态不如 LangChain |

**适合场景：** 知识库问答、文档搜索、企业知识管理

**建议：** 如果你主要做 RAG，LlamaIndex 值得深入学习。

---

### 3. CrewAI（Python）

**定位：** 多 Agent 协作框架

| 维度 | 详情 |
|------|------|
| 核心概念 | Crew（团队）、Agent（角色）、Task（任务）、Tool（工具） |
| 特长 | 定义多个 Agent 角色，让它们像团队一样协作完成任务 |
| 底层 | 基于 LangChain |

**示例：** 定义 "产品经理"、"开发者"、"测试者" 三个 Agent，
让它们协作完成一个功能的设计、开发和测试。

**适合场景：** 多角色协作、复杂任务分解

---

### 4. AutoGen（Python）—— 微软

**定位：** 多 Agent 对话框架，偏研究向

| 维度 | 详情 |
|------|------|
| 核心概念 | ConversableAgent、GroupChat |
| 特长 | 多 Agent 对话、代码执行、人机协作 |
| 版本 | AutoGen 0.4 有大改版（AG2） |

**适合场景：** 研究探索、对话式协作

---

### 5. Semantic Kernel（C# / Python / Java）—— 微软

**定位：** 微软的 AI 编排 SDK，对 .NET/Java 友好

| 维度 | 详情 |
|------|------|
| 语言 | C#（最成熟）、Python、Java |
| 核心概念 | Kernel、Plugin、Planner |
| 特长 | 企业级，和微软生态集成好（Azure、Office 365） |

**对你的价值：** 如果将来做 Java Agent 开发，Semantic Kernel 的 Java SDK 可以关注。

---

### 6. Spring AI（Java）

**定位：** Spring 生态的 AI 框架

| 维度 | 详情 |
|------|------|
| 语言 | Java |
| 核心能力 | ChatClient、Prompt、Function Calling、RAG、Vector Store |
| 集成 | OpenAI、Ollama、Azure、Anthropic 等 |
| 特长 | Spring Boot 原生集成 |

**对你的价值：** 作为 Java 工程师，这个框架可以让你用熟悉的语言做 Agent 开发。
但目前 Python 生态远比 Java 成熟，建议先学 Python 方案再了解 Java 方案。

---

## 三、低代码平台对比

| 平台 | 开源 | 核心特点 | 适合 |
|------|------|----------|------|
| **Dify** | ✅ | 最热门的开源 AI 应用平台，可视化编排 Agent/RAG | 快速搭建原型 |
| **Coze (扣子)** | ❌ | 字节跳动产品，中文生态好，丰富的插件市场 | 国内 ToC 场景 |
| **FastGPT** | ✅ | 专注知识库问答，可视化工作流 | 知识库场景 |
| **Flowise** | ✅ | LangChain 的可视化版本，拖拽连线 | LangChain 可视化 |
| **Langflow** | ✅ | 类似 Flowise，DataStax 维护 | LangChain 可视化 |

**建议：** 先学编程框架打好基础，再了解低代码平台。低代码适合快速验证和非开发人员使用。

---

## 四、协议标准

### MCP（Model Context Protocol）—— Anthropic

- 标准化 AI 模型与外部工具/数据源的通信
- 定义 Tool 和 Resource 两种原语
- Cursor、Claude Desktop 等已支持

### A2A（Agent-to-Agent）—— Google

- 标准化 Agent 之间的通信协议
- 让不同框架构建的 Agent 可以互相对话
- 较新，生态还在建设中

### OpenAI API 规范

- 事实上的行业标准 API 格式
- 几乎所有模型提供商都兼容
- Chat Completion、Function Calling、Embedding 等

---

## 五、技术选型建议

### 你现在应该学什么

```
优先级 1（必学）：LangChain + LangGraph
  理由：生态最成熟，找工作/项目最有用

优先级 2（推荐学）：RAG 深入 → LlamaIndex
  理由：知识库是最常见的 AI 落地场景

优先级 3（了解）：CrewAI / Dify
  理由：多 Agent 协作和低代码平台趋势

优先级 4（备选）：Spring AI
  理由：结合你的 Java 背景，等 Java 生态更成熟后可以转
```

### 不同场景怎么选

| 场景 | 推荐方案 |
|------|----------|
| 通用 Agent 开发 | LangChain + LangGraph |
| 知识库/文档问答 | LlamaIndex 或 LangChain RAG |
| 多 Agent 协作 | CrewAI 或 LangGraph |
| 快速原型验证 | Dify |
| Java 技术栈 | Spring AI |
| 企业微软生态 | Semantic Kernel |
| 数据分析 Agent | LangChain + SQL 工具 / DB-GPT |
