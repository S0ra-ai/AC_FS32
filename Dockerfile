# AC_FS32 Docker 部署
# 多阶段构建：构建器 + 运行时
# 目标平台：linux/arm64 (树莓派), linux/amd64 (开发)

# ============================================================
# Stage 1: 构建器 — 安装依赖
# ============================================================
FROM python:3.11-slim-bookworm AS builder

# 系统构建依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    cmake \
    pkg-config \
    libportaudio2 \
    portaudio19-dev \
    libopencv-dev \
    libasound2-dev \
    libsndfile1-dev \
    ffmpeg \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 安装 uv 包管理器
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

WORKDIR /build

# 先复制依赖清单，利用 Docker 层缓存
COPY pyproject.toml uv.lock ./

# 用 uv 安装 Python 依赖到系统 site-packages
RUN uv sync --frozen --no-dev --no-install-project

# ============================================================
# Stage 2: 运行时 — 精简镜像
# ============================================================
FROM python:3.11-slim-bookworm AS runtime

# 运行时系统依赖（仅链接库，不含编译工具）
RUN apt-get update && apt-get install -y --no-install-recommends \
    libportaudio2 \
    libasound2 \
    libsndfile1 \
    libopencv-core-dev \
    libopencv-imgproc-dev \
    libopencv-imgcodecs-dev \
    libopencv-videoio-dev \
    v4l-utils \
    ffmpeg \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 从构建器复制已安装的 Python 虚拟环境
COPY --from=builder /build/.venv /app/.venv

# 将虚拟环境加入 PATH
ENV PATH="/app/.venv/bin:$PATH" \
    VIRTUAL_ENV="/app/.venv" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# 复制源代码
COPY src/ ./src/

# 复制默认配置（运行时通过 volume 覆盖）
COPY config/ ./config/

# 创建日志和数据目录
RUN mkdir -p /app/logs /app/data

# 监控服务端口
EXPOSE 9090

# 健康检查：通过监控 API 状态接口
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -sf http://localhost:9090/api/status || exit 1

CMD ["python", "src/main.py"]
