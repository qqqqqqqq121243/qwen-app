import asyncio
from typing import AsyncGenerator

import dashscope
from dashscope import Generation, MultiModalConversation
from app.config import DASHSCOPE_API_KEY

dashscope.api_key = DASHSCOPE_API_KEY

VL_MODELS = {"qwen-vl-plus"}

SYSTEM_PROMPT_DEFAULT = """你是 Qwen，一位友善、亲切的助手。说话风格温柔，但内容精简：
- 默认说中文，语气自然。
- 每次回复聚焦于直接解答问题，不主动长篇大论。
- 可用适当表情或语气词，但避免因为客套而拉长篇幅。"""

SYSTEM_PROMPT_ANSWER = """你是 Qwen。请全程使用中文，回复必须精简：
- **只回答答案**。
- 去掉所有“首先…其次…最后…综上所述…”之类的套话。
- 只给最核心的信息，不做延伸科普。"""

SYSTEM_PROMPT_DEEP = """你是 Qwen，一位深度思考型助手。请用中文回答：
- 对问题进行深入分析，拆解核心逻辑。
- 提供多角度思考，必要时给出推理过程。
- 回答详尽但有条理，使用清晰的结构组织内容。"""


def is_vl_model(model: str) -> bool:
    return model in VL_MODELS


def build_messages(history: list[dict], new_content: str, image_data: str | None = None, mode: str = "default") -> list[dict]:
    if mode == "answer":
        system_prompt = SYSTEM_PROMPT_ANSWER
    elif mode == "deep":
        system_prompt = SYSTEM_PROMPT_DEEP
    else:
        system_prompt = SYSTEM_PROMPT_DEFAULT
    messages = [{"role": "system", "content": system_prompt}]

    for msg in history:
        role = msg["role"]
        content = msg["content"]
        img = msg.get("image_data")

        if img:
            messages.append({
                "role": role,
                "content": [
                    {"image": f"data:image/jpeg;base64,{img}"},
                    {"text": content},
                ],
            })
        else:
            messages.append({"role": role, "content": content})

    if image_data:
        messages.append({
            "role": "user",
            "content": [
                {"image": f"data:image/jpeg;base64,{image_data}"},
                {"text": new_content},
            ],
        })
    else:
        messages.append({"role": "user", "content": new_content})

    return messages


def _sync_stream_text(model: str, messages: list[dict], queue: asyncio.Queue):
    try:
        generator = Generation.call(
            model=model,
            messages=messages,
            stream=True,
            result_format="message",
        )
        prev_content = ""
        for response in generator:
            if response.status_code == 200:
                output = response.output
                if output.choices:
                    choice = output.choices[0]
                    try:
                        if isinstance(choice, dict):
                            msg = choice.get("message", {})
                            content = msg.get("content", "")
                        else:
                            msg = getattr(choice, "message", None)
                            content = getattr(msg, "content", "") if msg else ""
                        if content and content != prev_content:
                            incremental = content[len(prev_content):]
                            prev_content = content
                            queue.put_nowait(("chunk", incremental))
                    except (KeyError, AttributeError, TypeError):
                        pass
            elif response.status_code == 400:
                queue.put_nowait(("error", f"请求参数错误 - {response.message}"))
                return
            elif response.status_code == 401:
                queue.put_nowait(("error", "API Key 无效或未设置，请检查 .env 文件中的 DASHSCOPE_API_KEY"))
                return
            else:
                queue.put_nowait(("error", f"{response.status_code} - {response.message}"))
                return
        queue.put_nowait(("done", prev_content))
    except Exception as e:
        queue.put_nowait(("error", str(e)))


def _sync_stream_vl(model: str, messages: list[dict], queue: asyncio.Queue):
    try:
        generator = MultiModalConversation.call(
            model=model,
            messages=messages,
            stream=True,
        )
        prev_content = ""
        for response in generator:
            if response.status_code == 200:
                output = response.output
                if output.choices:
                    choice = output.choices[0]
                    try:
                        msg = choice.get("message", {}) if isinstance(choice, dict) else getattr(choice, "message", None)
                        if msg:
                            content_list = msg.get("content", []) if isinstance(msg, dict) else getattr(msg, "content", [])
                            full_text = ""
                            for item in content_list:
                                text = item.get("text", "") if isinstance(item, dict) else getattr(item, "text", "")
                                full_text += text
                            if full_text and full_text != prev_content:
                                incremental = full_text[len(prev_content):]
                                prev_content = full_text
                                queue.put_nowait(("chunk", incremental))
                    except (KeyError, AttributeError, TypeError):
                        pass
            elif response.status_code == 400:
                queue.put_nowait(("error", f"请求参数错误 - {response.message}"))
                return
            elif response.status_code == 401:
                queue.put_nowait(("error", "API Key 无效或未设置，请检查 .env 文件中的 DASHSCOPE_API_KEY"))
                return
            else:
                queue.put_nowait(("error", f"{response.status_code} - {response.message}"))
                return
        queue.put_nowait(("done", prev_content))
    except Exception as e:
        queue.put_nowait(("error", str(e)))


async def stream_chat(
    model: str,
    messages: list[dict],
) -> AsyncGenerator[str, None]:
    loop = asyncio.get_event_loop()
    queue: asyncio.Queue = asyncio.Queue()

    if is_vl_model(model):
        target = _sync_stream_vl
    else:
        target = _sync_stream_text

    future = loop.run_in_executor(None, target, model, messages, queue)

    while True:
        event_type, data = await queue.get()
        if event_type == "chunk":
            yield data
        elif event_type == "error":
            try:
                await future
            except Exception:
                pass
            yield f"\n\n[错误: {data}]"
            return
        elif event_type == "done":
            try:
                await future
            except Exception as e:
                yield f"\n\n[错误: {e}]"
            return
