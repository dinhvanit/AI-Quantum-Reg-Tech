from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.domain.contracts import ChatbotRequest

router = APIRouter(prefix="/api/v1/chatbot", tags=["chatbot"])


@router.post("/chat")
async def chat(body: ChatbotRequest) -> dict:
    if body.messages[-1].role != "user":
        raise HTTPException(status_code=400, detail="Tin nhắn cuối phải là câu hỏi của bạn.")
    if sum(len(message.content) for message in body.messages) > 16_000:
        raise HTTPException(status_code=413, detail="Lịch sử hội thoại vượt giới hạn cho phép.")

    from app.agents.chatbot import answer

    result = await answer(body.messages, body.provider)
    if "error" in result:
        status = 503 if "cấu hình" in result["error"].lower() or "không nhận được" in result["error"].lower() else 400
        raise HTTPException(status_code=status, detail=result["error"])
    return result
