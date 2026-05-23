import os
from dotenv import load_dotenv

load_dotenv()

DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "")

DATABASE_URL = "sqlite+aiosqlite:///./chat.db"

AVAILABLE_MODELS = {
    "qwen-plus": "通义千问 Plus",
    "qwen-turbo": "通义千问 Turbo",
    "qwen-max": "通义千问 Max",
    "qwen-vl-plus": "通义千问 VL Plus",
}

DEFAULT_MODEL = "qwen-plus"

HOST = "0.0.0.0"
PORT = 8000

# 部署子路径（用于反向代理，如 /qwen）
BASE_PATH = "/qwen"