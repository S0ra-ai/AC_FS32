#!/usr/bin/env bash
# ==============================================================================
# AC_FS32 模型同步脚本
# ==============================================================================
# 将本地模型文件同步到树莓派，避免在设备上重新下载
#
# 用法:
#   ./sync_models.sh                                    # 默认同步到 pi@raspberry
#   ./sync_models.sh pi@192.168.1.100                   # 自定义主机
#   ./sync_models.sh pi@192.168.1.100:/custom/path/     # 完全自定义路径
# ==============================================================================

set -euo pipefail

# --- 配置 ---
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODEL_DIR="${SCRIPT_DIR}/src/model"
DEFAULT_HOST="pi@raspberry"
DEFAULT_REMOTE_PATH="~/Projects/AC_FS32/src/model/"

# --- 解析参数 ---
if [[ $# -ge 1 ]]; then
    TARGET="$1"
    if [[ "$TARGET" == *:* ]]; then
        # 完整路径: user@host:/path/
        REMOTE="$TARGET"
    else
        # 仅主机: user@host
        REMOTE="${TARGET}:${DEFAULT_REMOTE_PATH}"
    fi
else
    REMOTE="${DEFAULT_HOST}:${DEFAULT_REMOTE_PATH}"
fi

echo "========================================"
echo "  AC_FS32 模型同步"
echo "========================================"
echo "  源目录: ${MODEL_DIR}"
echo "  目标:   ${REMOTE}"
echo "========================================"

# --- 检查源目录 ---
if [[ ! -d "$MODEL_DIR" ]]; then
    echo "❌ 模型目录不存在: ${MODEL_DIR}"
    exit 1
fi

# --- 列出将要同步的文件 ---
echo ""
echo "📦 将要同步的模型文件:"
echo "----------------------------------------"
find "$MODEL_DIR" -type f \( -name "*.onnx" -o -name "*.onnx.json" -o -name "*.pt" -o -name "*.tflite" -o -name "*.bin" \) | while read -r f; do
    size=$(du -h "$f" | cut -f1)
    relpath="${f#$MODEL_DIR/}"
    echo "  ${size}  ${relpath}"
done
echo "----------------------------------------"

# --- 计算总大小 ---
TOTAL_SIZE=$(find "$MODEL_DIR" -type f \( -name "*.onnx" -o -name "*.onnx.json" -o -name "*.pt" -o -name "*.tflite" -o -name "*.bin" \) -exec du -ch {} + 2>/dev/null | tail -1 | cut -f1)
echo "  总计: ${TOTAL_SIZE:-0}"
echo ""

# --- 确认 ---
read -rp "开始同步? [Y/n] " confirm
if [[ "${confirm,,}" == "n" ]]; then
    echo "已取消"
    exit 0
fi

# --- 执行同步 ---
echo ""
echo "🚀 正在同步..."
rsync -avz --progress \
    --include='*/' \
    --include='*.onnx' \
    --include='*.onnx.json' \
    --include='*.pt' \
    --include='*.tflite' \
    --include='*.bin' \
    --exclude='*' \
    "${MODEL_DIR}/" \
    "${REMOTE}"

echo ""
echo "✅ 同步完成!"
