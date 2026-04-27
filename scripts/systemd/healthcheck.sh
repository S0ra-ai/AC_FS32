#!/usr/bin/env bash
# ============================================================
# AC_FS32 智巡健康检查脚本
# ------------------------------------------------------------
# 功能:
#   1. 调用 Monitor /health 端点 (默认 http://127.0.0.1:9090/health)
#   2. 连续失败 FAIL_THRESHOLD 次后, 调 systemctl restart zhixun-robot
#   3. 失败计数持久化到 /var/run/zhixun/health_fail_count
#
# 注意:
#   - Monitor 端口默认 9090 (config/system.json 中的 monitor.port)
#   - /health 端点目前由 RES-02 待补; 当端点未就绪时, 任意 5xx/连接拒绝
#     都会被记录, 但会按 GRACE_MODE 决定是否真的重启
#   - GRACE_MODE=1 (默认) 时, 仅记录日志, 不强制重启 (避免误杀)
#     GRACE_MODE=0 时, 达到阈值即重启
# ============================================================

set -u

HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:9090/health}"
FAIL_THRESHOLD="${FAIL_THRESHOLD:-3}"
SERVICE_NAME="${SERVICE_NAME:-zhixun-robot.service}"
STATE_DIR="${STATE_DIR:-/var/run/zhixun}"
COUNTER_FILE="$STATE_DIR/health_fail_count"
GRACE_MODE="${GRACE_MODE:-1}"
TIMEOUT_SECS="${TIMEOUT_SECS:-5}"

mkdir -p "$STATE_DIR" 2>/dev/null || true
[ -f "$COUNTER_FILE" ] || echo 0 > "$COUNTER_FILE"

current=$(cat "$COUNTER_FILE" 2>/dev/null || echo 0)

http_code=$(curl -s -o /dev/null -m "$TIMEOUT_SECS" -w '%{http_code}' "$HEALTH_URL" 2>/dev/null || echo 000)

if [ "$http_code" = "200" ]; then
    echo 0 > "$COUNTER_FILE"
    echo "healthcheck: ok ($HEALTH_URL) http=$http_code"
    exit 0
fi

current=$((current + 1))
echo "$current" > "$COUNTER_FILE"
echo "healthcheck: FAIL ($HEALTH_URL) http=$http_code count=$current/$FAIL_THRESHOLD"

if [ "$current" -ge "$FAIL_THRESHOLD" ]; then
    if [ "$GRACE_MODE" = "1" ]; then
        echo "healthcheck: threshold reached but GRACE_MODE=1, NOT restarting (端点可能未实现)"
        echo 0 > "$COUNTER_FILE"
        exit 0
    fi
    echo "healthcheck: threshold reached, restarting $SERVICE_NAME"
    systemctl restart "$SERVICE_NAME" || true
    echo 0 > "$COUNTER_FILE"
fi

exit 0
