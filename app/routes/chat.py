import json
import base64
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Form, UploadFile, File
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.models import get_session, Conversation, Message
from app.services.qwen_service import stream_chat, build_messages, is_vl_model
from app.config import AVAILABLE_MODELS, DEFAULT_MODEL

router = APIRouter(prefix="/api")


@router.get("/models")
async def get_models():
    return {"models": AVAILABLE_MODELS, "default": DEFAULT_MODEL}


@router.get("/conversations")
async def list_conversations(session: AsyncSession = Depends(get_session)):
    result = await session.execute(
        select(Conversation).order_by(Conversation.updated_at.desc())
    )
    conversations = result.scalars().all()
    return {
        "conversations": [
            {
                "id": c.id,
                "title": c.title,
                "model": c.model,
                "created_at": c.created_at.isoformat(),
                "updated_at": c.updated_at.isoformat(),
            }
            for c in conversations
        ]
    }


@router.get("/conversations/{conv_id}")
async def get_conversation(conv_id: str, session: AsyncSession = Depends(get_session)):
    result = await session.execute(
        select(Conversation).where(Conversation.id == conv_id)
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="对话不存在")

    msg_result = await session.execute(
        select(Message)
        .where(Message.conversation_id == conv_id)
        .order_by(Message.created_at)
    )
    messages = msg_result.scalars().all()
    return {
        "id": conv.id,
        "title": conv.title,
        "model": conv.model,
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "image_data": m.image_data,
                "created_at": m.created_at.isoformat(),
            }
            for m in messages
        ],
    }


@router.post("/chat/send")
async def send_message(
    conversation_id: str = Form(...),
    content: str = Form(""),
    model: str = Form(DEFAULT_MODEL),
    mode: str = Form("default"),
    image: UploadFile | None = File(None),
    session: AsyncSession = Depends(get_session),
):
    image_data = None
    if image and image.filename:
        image_bytes = await image.read()
        if len(image_bytes) > 10 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="图片大小不能超过 10MB")
        image_data = base64.b64encode(image_bytes).decode("utf-8")

    if not content.strip() and not image_data:
        raise HTTPException(status_code=400, detail="请输入消息内容或上传图片")

    if image_data and not is_vl_model(model):
        model = "qwen-vl-plus"

    result = await session.execute(
        select(Conversation).where(Conversation.id == conversation_id)
    )
    conv = result.scalar_one_or_none()

    if not conv:
        conv = Conversation(id=conversation_id, model=model)
        session.add(conv)
        await session.commit()

    user_msg = Message(
        conversation_id=conversation_id,
        role="user",
        content=content,
        image_data=image_data,
    )
    session.add(user_msg)
    await session.commit()

    msg_result = await session.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at)
    )
    all_messages = msg_result.scalars().all()

    history = [
        {
            "role": m.role,
            "content": m.content,
            "image_data": m.image_data,
        }
        for m in all_messages[:-1]
    ]

    messages = build_messages(history, content, image_data, mode)

    conv_id = conversation_id
    conv_title_source = content if content.strip() else ("图片消息" if image_data else "新对话")

    async def event_generator():
        from app.models import async_session as session_factory

        full_response = ""
        async for chunk in stream_chat(model, messages):
            full_response += chunk
            yield {"event": "chunk", "data": json.dumps({"content": chunk})}

        async with session_factory() as save_session:
            assistant_msg = Message(
                conversation_id=conv_id,
                role="assistant",
                content=full_response,
            )
            save_session.add(assistant_msg)

            if not full_response.startswith("[错误"):
                title = conv_title_source[:30] + "..." if len(conv_title_source) > 30 else conv_title_source
                await save_session.execute(
                    Conversation.__table__.update()
                    .where(Conversation.id == conv_id)
                    .values(title=title, updated_at=datetime.now(timezone.utc))
                )
            else:
                await save_session.execute(
                    Conversation.__table__.update()
                    .where(Conversation.id == conv_id)
                    .values(updated_at=datetime.now(timezone.utc))
                )
            await save_session.commit()

        yield {"event": "done", "data": json.dumps({"message_id": assistant_msg.id})}

    return EventSourceResponse(event_generator())


@router.post("/conversations/new")
async def new_conversation(
    model: str = Form(DEFAULT_MODEL),
    session: AsyncSession = Depends(get_session),
):
    conv = Conversation(model=model)
    session.add(conv)
    await session.commit()
    return {
        "id": conv.id,
        "title": conv.title,
        "model": conv.model,
        "created_at": conv.created_at.isoformat(),
    }


@router.delete("/conversations/{conv_id}")
async def delete_conversation(
    conv_id: str, session: AsyncSession = Depends(get_session)
):
    await session.execute(
        delete(Message).where(Message.conversation_id == conv_id)
    )
    await session.execute(
        delete(Conversation).where(Conversation.id == conv_id)
    )
    await session.commit()
    return {"status": "ok"}


@router.delete("/conversations/{conv_id}/messages")
async def clear_messages(
    conv_id: str, session: AsyncSession = Depends(get_session)
):
    await session.execute(
        delete(Message).where(Message.conversation_id == conv_id)
    )
    await session.commit()
    return {"status": "ok"}