import json
from typing import AsyncGenerator

import dashscope
from dashscope import Generation, MultiModalConversation
from app.config import DASHSCOPE_API_KEY, AVAILABLE_MODELS

dashscope.api_key = DASHSCOPE_API_KEY

VL_MODELS = {"qwen-vl-plus"}


def is_vl_model(model: str) -> bool:
    return model in VL_MODELS


def build_messages(history: list[dict], new_content: str, image_data: str | None = None) -> list[dict]:
    messages = []

    for msg in history:
        role = msg["role"]
        content = msg["content"]
        img = msg.get("image_data")

        if img:
            messages.append({
                "role": role,
                "content": [
                    {"text": content},
                    {"image": img},
                ],
            })
        else:
            messages.append({"role": role, "content": content})

    if image_data:
        messages.append({
            "role": "user",
            "content": [
                {"text": new_content},
                {"image": f"data:image/jpeg;base64,{image_data}"},
            ],
        })
    else:
        messages.append({"role": "user", "content": new_content})

    return messages


async def stream_chat(
    model: str,
    messages: list[dict],
) -> AsyncGenerator[str, None]:
    if is_vl_model(model):
        generator = MultiModalConversation.call(
            model=model,
            messages=messages,
            stream=True,
        )
        for response in generator:
            if response.status_code == 200:
                output = response.output
                if output.choices:
                    choice = output.choices[0]
                    if hasattr(choice, "message") and choice.message.content:
                        for item in choice.message.content:
                            if hasattr(item, "text"):
                                yield item.text
            elif response.status_code == 400:
                yield f"\n\n[错误: 请求参数错误 - {response.message}]"
                return
            elif response.status_code == 401:
                yield "\n\n[错误: API Key 无效或未设置，请检查 .env 文件中的 DASHSCOPE_API_KEY]"
                return
            else:
                yield f"\n\n[错误: {response.status_code} - {response.message}]"
                return
    else:
        generator = Generation.call(
            model=model,
            messages=messages,
            stream=True,
            result_format="message",
        )
        for response in generator:
            if response.status_code == 200:
                output = response.output
                if output.choices:
                    choice = output.choices[0]
                    delta = getattr(choice, "delta", None)
                    if delta and delta.content:
                        yield delta.content
            elif response.status_code == 400:
                yield f"\n\n[错误: 请求参数错误 - {response.message}]"
                return
            elif response.status_code == 401:
                yield "\n\n[错误: API Key 无效或未设置，请检查 .env 文件中的 DASHSCOPE_API_KEY]"
                return
            else:
                yield f"\n\n[错误: {response.status_code} - {response.message}]"
                return