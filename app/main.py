from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.routes.chat import router as chat_router
from app.models import init_db
from app.config import AVAILABLE_MODELS, DEFAULT_MODEL, BASE_PATH

templates = Jinja2Templates(directory="app/templates")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(title="Qwen Chat", lifespan=lifespan, root_path=BASE_PATH)
app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.include_router(chat_router)


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(
        "chat.html",
        {
            "request": request,
            "models": AVAILABLE_MODELS,
            "default_model": DEFAULT_MODEL,
            "base_path": BASE_PATH,
        },
    )