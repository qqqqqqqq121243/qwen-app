import os
from dotenv import load_dotenv

load_dotenv()

# DashScope API 配置
DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "")

# 数据库配置
DATABASE_URL = "sqlite+aiosqlite:///./chat.db"

# 可用模型列表
AVAILABLE_MODELS = {
    "qwen-plus": "通义千问 Plus",
    "qwen-turbo": "通义千问 Turbo",
    "qwen-max": "通义千问 Max",
    "qwen-vl-plus": "通义千问 VL Plus",
}

DEFAULT_MODEL = "qwen-plus"

# 服务配置
HOST = "0.0.0.0"
PORT = 8000