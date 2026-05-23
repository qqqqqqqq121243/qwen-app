# Qwen Chat — 基于 FastAPI 的 AI 聊天应用

基于阿里云通义千问（Qwen）大模型 API 的服务端 AI 聊天网站，使用 FastAPI 框架构建，支持流式输出与多模态图片输入。

## 功能特性

- **流式对话**：基于 SSE（Server-Sent Events）实现逐字流式输出，打字机式实时响应
- **多模型切换**：支持 qwen-plus、qwen-turbo、qwen-max、qwen-vl-plus 等模型
- **多模态输入**：qwen-vl-plus 模型支持图片上传与识别
- **对话管理**：创建、切换、删除对话，自动保存历史记录
- **Markdown 渲染**：支持代码高亮、表格、列表等富文本展示
- **单用户模式**：当前为单用户设计，无需登录认证

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端框架 | FastAPI |
| 大模型 API | 阿里云 DashScope SDK（dashscope） |
| 流式推送 | SSE（sse-starlette） |
| 数据库 | SQLite + SQLAlchemy（异步 aiosqlite） |
| 前端渲染 | Jinja2 模板 + 原生 JavaScript |
| Markdown | marked.js + highlight.js |

## 项目结构

```
project-LLMapp/
├── app/
│   ├── main.py              # FastAPI 应用入口
│   ├── config.py            # 配置（API Key、模型列表、数据库）
│   ├── models.py            # SQLAlchemy 数据模型
│   ├── routes/
│   │   └── chat.py          # API 路由（对话管理、消息发送）
│   ├── services/
│   │   └── qwen_service.py  # Qwen API 流式调用（线程池桥接异步）
│   ├── templates/
│   │   └── chat.html        # 前端页面
│   └── static/
│       └── style.css        # 样式表
├── .env                     # 环境变量（DASHSCOPE_API_KEY）
├── requirements.txt         # Python 依赖
└── chat.db                  # SQLite 数据库（运行时生成）
```

## 快速开始

### 1. 配置环境

```bash
conda create -n TraeAI python=3.12
conda activate TraeAI
pip install -r requirements.txt
```

### 2. 设置 API Key

在 `.env` 文件中填入你的阿里云 DashScope API Key：

```
DASHSCOPE_API_KEY=sk-your-api-key-here
```

### 3. 启动服务

```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

访问 http://localhost:8000 即可使用。

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | 聊天页面 |
| GET | `/api/models` | 获取可用模型列表 |
| GET | `/api/conversations` | 获取对话列表 |
| POST | `/api/conversations/new` | 创建新对话 |
| GET | `/api/conversations/{id}` | 获取对话详情及消息 |
| DELETE | `/api/conversations/{id}` | 删除对话 |
| DELETE | `/api/conversations/{id}/messages` | 清空对话消息 |
| POST | `/api/chat/send` | 发送消息（SSE 流式响应） |
