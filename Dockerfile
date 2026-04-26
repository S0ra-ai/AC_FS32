# AC_FS32 Docker 部署
# 多阶段构建：前端构建 + 后端运行时
# 目标平台：linux/amd64, linux/arm64
# 注意：src/ 为树莓派机器人端代码，不包含在此镜像中

# syntax=docker/dockerfile:1

# ============================================================
# Stage 1: frontend-build — 构建 Vue 3 前端
# ============================================================
FROM node:20-alpine AS frontend-build

WORKDIR /build

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY frontend/ ./
RUN npm run build

# ============================================================
# Stage 2: backend — FastAPI 后端运行时
# ============================================================
FROM python:3.11-slim AS backend

# 系统依赖
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 先复制依赖清单，利用 Docker 层缓存
COPY pyproject.toml ./

# 安装后端相关 Python 依赖（排除 torch/whisper 等机器人端重型包）
RUN --mount=type=cache,target=/root/.cache/pip,sharing=locked \
    pip install --no-cache-dir \
    "fastapi>=0.115.0" \
    "uvicorn[standard]>=0.34.0" \
    "websockets>=12.0" \
    "paho-mqtt>=2.0.0" \
    "sqlalchemy>=2.0.0" \
    "pydantic-settings>=2.0.0" \
    "passlib[bcrypt]>=1.7.4" \
    "pyjwt>=2.8.0" \
    "python-multipart>=0.0.6" \
    "httpx>=0.27.0" \
    "requests>=2.28.0" \
    "openai>=1.0.0" \
    "dashscope>=1.0.0" \
    "websocket-client>=1.7.0" \
    "msgpack>=1.0.0" \
    "pillow>=12.0.0" \
    "cos-python-sdk-v5>=1.9.0"

# 复制后端源代码
COPY backend/ ./backend/

# 从前端构建阶段复制产物
COPY --from=frontend-build /build/dist /app/static

# 复制默认配置（运行时通过 volume 覆盖）
COPY config/ ./config/

# 创建数据和日志目录
RUN mkdir -p /app/data /app/logs

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/docs || exit 1

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
