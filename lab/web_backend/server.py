"""
web_backend/server.py - FastAPI + SSE server

把 WebEngine 的事件流包装成 SSE endpoint。
"""

import asyncio
import json
import os
import base64
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Body, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from engine_adapter import WebEngine


# ====== Pydantic models ======


class ChatRequest(BaseModel):
    user_message: str = Field(..., min_length=1, max_length=8000)
    session_id: Optional[str] = None  # 预留：未来支持会话恢复
    image_base64: Optional[str] = None  # 可选：base64 编码的图片（MiniMax-M3 多模态）


class HealthResponse(BaseModel):
    status: str
    model: str
    tool_count: int
    mcp_servers: int
    mcp_tools: int
    fallback_enabled: bool


# ====== FastAPI app ======

@asynccontextmanager
async def lifespan(app: FastAPI):
    """启动时初始化 WebEngine（包含 MCP discover + sub-agent factory）"""
    engine = WebEngine()
    await engine.init_mcp_and_orchestration()
    app.state.engine = engine
    try:
        yield
    finally:
        await engine.shutdown()


app = FastAPI(
    title="MiniHarness Web",
    description="MiniHarness agent 的 SSE 后端",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS（开发用：允许 Vite dev server 的 5173）
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ====== Endpoints ======


@app.get("/api/health")
async def health() -> HealthResponse:
    engine: WebEngine = app.state.engine
    return HealthResponse(
        status="ok",
        model=engine.cfg.LLM_MODEL,
        tool_count=len(engine.tool_registry.list_tools()),
        mcp_servers=len(engine._mcp_status.get("enabled_servers", [])),
        mcp_tools=len(engine._mcp_status.get("tools_registered", [])),
        fallback_enabled=bool(
            engine.cfg.LLM_FALLBACK_API_KEY
            and engine.cfg.LLM_FALLBACK_BASE_URL
            and engine.cfg.LLM_FALLBACK_MODEL
        ),
    )


# ====== Session management ======


class SessionSummary(BaseModel):
    session_id: str
    title: str
    message_count: int
    updated_at: str


@app.get("/api/sessions", response_model=List[SessionSummary])
async def list_sessions():
    """列出所有会话（按更新时间倒序）"""
    engine: WebEngine = app.state.engine
    sessions_dir = engine.conversation_store.store_dir

    sessions = []
    for f in sorted(sessions_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        if f.stem == "_current":
            continue
        try:
            with open(f, encoding="utf-8") as fp:
                data = json.load(fp)
            messages = data.get("messages", [])
            title = data.get("title") or f"会话 {f.stem}"
            updated_at = data.get("updated_at")
            if isinstance(updated_at, (int, float)):
                updated_at = datetime.fromtimestamp(updated_at).isoformat()
            elif not updated_at:
                updated_at = datetime.fromtimestamp(f.stat().st_mtime).isoformat()
            sessions.append(SessionSummary(
                session_id=f.stem,
                title=title,
                message_count=len([m for m in messages if m.get("role") != "system"]),
                updated_at=str(updated_at),
            ))
        except Exception:
            continue

    return sessions


# ====== Image upload (multimodal support for MiniMax-M3) ======


@app.post("/api/upload_image")
async def upload_image(file: UploadFile = File(...)):
    """上传图片并返回 base64 编码（用于 MiniMax-M3 多模态）
    
    支持格式：JPEG, PNG, WebP
    最大大小：4MB
    """
    # 验证文件类型
    allowed_types = {"image/jpeg", "image/png", "image/webp"}
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400, 
            detail=f"不支持的图片格式: {file.content_type}。只支持: {', '.join(allowed_types)}"
        )
    
    # 读取文件内容
    content = await file.read()
    
    # 限制大小
    max_size = 4 * 1024 * 1024  # 4MB
    if len(content) > max_size:
        raise HTTPException(
            status_code=400, 
            detail=f"图片太大: {len(content)} bytes。最大允许: {max_size} bytes"
        )
    
    # 转换为 base64
    image_base64 = base64.b64encode(content).decode("utf-8")
    
    return {
        "success": True,
        "image_base64": image_base64,
        "content_type": file.content_type,
        "size_bytes": len(content),
        "size_mb": round(len(content) / (1024 * 1024), 2),
    }


@app.get("/api/sessions/{session_id}")
async def load_session(session_id: str):
    """加载指定会话的完整消息历史"""
    engine: WebEngine = app.state.engine
    messages = engine.conversation_store.load(session_id)
    if not messages:
        return JSONResponse({"error": "Session not found"}, status_code=404)

    path = engine.conversation_store._session_path(session_id)
    title = session_id
    created_at = None
    updated_at = None
    if path.exists():
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            title = data.get("title", session_id)
            created_at = data.get("created_at")
            updated_at = data.get("updated_at")
        except Exception:
            pass

    return {
        "session_id": session_id,
        "title": title,
        "messages": messages,
        "created_at": created_at,
        "updated_at": updated_at,
    }


@app.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str):
    """删除指定会话"""
    engine: WebEngine = app.state.engine
    path = engine.conversation_store._session_path(session_id)

    if not path.exists():
        return JSONResponse({"error": "Session not found"}, status_code=404)

    try:
        path.unlink()
        return {"deleted": session_id}
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


# ====== Chat endpoints ======


@app.post("/api/chat")
async def chat(req: ChatRequest):
    """Chat endpoint with multimodal support (MiniMax-M3)"""
    engine: WebEngine = app.state.engine

    async def event_generator():
        try:
            async for event in engine.run(
                req.user_message,
                session_id=req.session_id,
                image_base64=req.image_base64,
            ):
                yield {
                    "event": event.event_type.value,
                    "data": json.dumps({
                        "event_type": event.event_type.value,
                        "timestamp": event.timestamp.isoformat(),
                        "metadata": event.metadata,
                    }, ensure_ascii=False),
                }
        except asyncio.CancelledError:
            yield {
                "event": "error",
                "data": json.dumps({"error": "client_disconnected"}),
            }
        except Exception as e:
            yield {
                "event": "error",
                "data": json.dumps({
                    "error": str(e),
                    "type": type(e).__name__,
                }),
            }
    
    return EventSourceResponse(event_generator())


@app.get("/api/chat/stream")
async def chat_stream(user_message: str = "", session_id: str = ""):
    """EventSource 兼容的 GET 端点（浏览器原生 SSE 只支持 GET）"""
    if not user_message:
        return JSONResponse(
            {"error": "user_message is required"}, status_code=400
        )

    engine: WebEngine = app.state.engine

    async def event_generator():
        try:
            async for event in engine.run(user_message, session_id=session_id or None):
                yield {
                    "event": event.event_type.value,
                    "data": json.dumps({
                        "event_type": event.event_type.value,
                        "timestamp": event.timestamp.isoformat(),
                        "metadata": event.metadata,
                    }, ensure_ascii=False),
                }
        except asyncio.CancelledError:
            yield {
                "event": "error",
                "data": json.dumps({"error": "client_disconnected"}),
            }
        except Exception as e:
            yield {
                "event": "error",
                "data": json.dumps({
                    "error": str(e),
                    "type": type(e).__name__,
                }),
            }

    return EventSourceResponse(event_generator())


@app.get("/")
async def root():
    return JSONResponse({
        "name": "MiniHarness Web",
        "endpoints": [
            "GET /api/health",
            "POST /api/chat",
            "GET /api/chat/stream?user_message=xxx (EventSource)",
        ],
        "docs": "/docs",
    })


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "server:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )