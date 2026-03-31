"""
=============================================================
练习：将 Agent 部署为 FastAPI HTTP 服务
=============================================================

| 要点 | 说明 |
|------|------|
| 框架 | FastAPI + uvicorn |
| LLM | 百炼 `get_bailian_llm()`；健康检查与对话均走百炼 |

【运行命令】
    uv run python practice/13_production/02_api_service_test.py
    # 打印启动说明后退出；真正起服务见下方。

【启动 HTTP 服务】
    在项目根目录执行（用文件路径加载 app，避免数字开头文件名无法作为包模块导入）：
    uv run python -c "
    import importlib.util
    from pathlib import Path
    p = Path('practice/13_production/02_api_service_test.py')
    spec = importlib.util.spec_from_file_location('api_svc', p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    import uvicorn
    uvicorn.run(m.app, host='0.0.0.0', port=8000)
    "
    # 文档: http://localhost:8000/docs

【生产环境还需要】
- 用 Redis 替代内存 session_store
- 接入真正的认证系统（JWT/OAuth2）
- 配置限流（如 slowapi）
- 前置 Nginx/API Gateway
"""

import json
import logging
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from config import BAILIAN_MODEL, get_bailian_llm
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

logger = logging.getLogger("agent-api")

app = FastAPI(
    title="AI Agent API",
    description="基于 LangChain 的 AI Agent HTTP 服务",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

llm = get_bailian_llm()


class ChatRequest(BaseModel):
    """对话请求"""

    message: str = Field(description="用户消息", min_length=1, max_length=4000)
    session_id: str = Field(default="", description="会话ID，用于多轮对话")
    system_prompt: str = Field(
        default="你是一个有用的AI助手。",
        description="系统提示词",
    )
    temperature: float = Field(default=0.7, ge=0, le=2, description="温度参数")


class ChatResponse(BaseModel):
    """对话响应"""

    request_id: str = Field(description="请求唯一ID")
    content: str = Field(description="AI 回复内容")
    model: str = Field(description="使用的模型")
    elapsed_ms: int = Field(description="耗时(毫秒)")


class HealthResponse(BaseModel):
    """健康检查响应"""

    status: str
    model: str
    model_available: bool
    uptime_seconds: float


MAX_SESSIONS = 1000
MAX_HISTORY_PER_SESSION = 20

session_store: dict[str, list] = {}
START_TIME = time.time()


def get_session_messages(session_id: str) -> list:
    """获取 session 的历史消息"""
    if not session_id or session_id not in session_store:
        return []
    return session_store[session_id]


def save_session_messages(session_id: str, user_msg, ai_msg):
    """保存对话到 session"""
    if not session_id:
        return
    if session_id not in session_store:
        if len(session_store) >= MAX_SESSIONS:
            oldest = next(iter(session_store))
            del session_store[oldest]
        session_store[session_id] = []
    session_store[session_id].append(user_msg)
    session_store[session_id].append(ai_msg)
    if len(session_store[session_id]) > MAX_HISTORY_PER_SESSION:
        session_store[session_id] = session_store[session_id][-MAX_HISTORY_PER_SESSION:]


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """健康检查 —— 监控系统用，会尝试调用模型验证可用性"""
    model_available = True
    try:
        llm.invoke("ping")
    except Exception:
        model_available = False

    return HealthResponse(
        status="ok" if model_available else "degraded",
        model=BAILIAN_MODEL,
        model_available=model_available,
        uptime_seconds=round(time.time() - START_TIME, 1),
    )


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """对话端点（非流式）"""
    request_id = str(uuid.uuid4())[:8]
    start_time = time.time()

    logger.info(f"[{request_id}] 收到请求: {request.message[:50]}...")

    try:
        _llm = get_bailian_llm(temperature=request.temperature)

        messages = [SystemMessage(content=request.system_prompt)]
        messages.extend(get_session_messages(request.session_id))
        messages.append(HumanMessage(content=request.message))

        response = _llm.invoke(messages)

        save_session_messages(
            request.session_id,
            HumanMessage(content=request.message),
            response,
        )

        elapsed_ms = int((time.time() - start_time) * 1000)
        logger.info(f"[{request_id}] 完成: {elapsed_ms}ms")

        return ChatResponse(
            request_id=request_id,
            content=response.content or "",
            model=BAILIAN_MODEL,
            elapsed_ms=elapsed_ms,
        )

    except Exception as e:
        logger.error(f"[{request_id}] 错误: {e}")
        raise HTTPException(status_code=500, detail=f"模型调用失败: {e}")


@app.post("/chat/stream")
async def chat_stream(request: ChatRequest):
    """流式对话端点 —— SSE (Server-Sent Events)"""

    async def generate():
        try:
            _llm = get_bailian_llm(temperature=request.temperature)

            messages = [SystemMessage(content=request.system_prompt)]
            messages.extend(get_session_messages(request.session_id))
            messages.append(HumanMessage(content=request.message))

            full_content = ""
            for chunk in _llm.stream(messages):
                full_content += chunk.content or ""
                data = json.dumps(
                    {"content": chunk.content, "done": False},
                    ensure_ascii=False,
                )
                yield f"data: {data}\n\n"

            save_session_messages(
                request.session_id,
                HumanMessage(content=request.message),
                AIMessage(content=full_content),
            )

            yield f"data: {json.dumps({'content': '', 'done': True})}\n\n"
        except Exception as e:
            error_data = json.dumps({"error": str(e), "done": True})
            yield f"data: {error_data}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.time()
        response = await call_next(request)
        elapsed = (time.time() - start) * 1000
        logger.info(
            f"{request.method} {request.url.path} " f"→ {response.status_code} ({elapsed:.0f}ms)"
        )
        return response


app.add_middleware(LoggingMiddleware)


if __name__ == "__main__":
    print("""
╔══════════════════════════════════════════════════════════╗
║  AI Agent API 服务                                      ║
╠══════════════════════════════════════════════════════════╣
║                                                          ║
║  说明: 本文件定义 FastAPI `app`，可直接被 uvicorn 加载    ║
║                                                          ║
║  打印说明: uv run python practice/13_production/         ║
║            02_api_service_test.py                        ║
║                                                          ║
║  启动(示例，在项目根): 见本文件顶部 docstring 中的         ║
║  importlib + uvicorn.run 一行命令                        ║
║                                                          ║
║  API 文档: http://localhost:8000/docs                    ║
║                                                          ║
╚══════════════════════════════════════════════════════════╝
    """)
