"""
AI Agent API

POST /agent/chat  — 发送自然语言指令，返回执行结果
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..agent.agent import iot_agent
from ..logger import get_logger

logger = get_logger("router.agent")
router = APIRouter(prefix="/agent", tags=["agent"])


class ChatRequest(BaseModel):
    message: str


@router.post("/chat", summary="发送自然语言指令给 AI Agent")
async def chat(body: ChatRequest):
    if not body.message.strip():
        raise HTTPException(status_code=400, detail="消息不能为空")

    logger.info(f"Agent 聊天请求 | message={body.message[:100]}")
    try:
        result = await iot_agent.chat(body.message)
        return result
    except Exception as e:
        logger.error(f"Agent 处理失败 | error={e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"AI Agent 处理失败：{str(e)}")
