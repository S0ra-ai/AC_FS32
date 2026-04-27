#!/usr/bin/env bash
# ============================================================
# AC_FS32 智巡 systemd 单元安装脚本
# ------------------------------------------------------------
# 用法:  sudo bash scripts/systemd/install.sh
# 作用:
#   1. 把 zhixun-robot.service / watchdog.{service,timer} 拷贝到
#      /etc/systemd/system/
#   2. 创建日志/状态目录并赋权
#   3. systemctl daemon-reload && enable && start
# ============================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SYSTEMD_DIR="/etc/systemd/system"
LOG_DIR="/var/log/zhixun"
STATE_DIR="/var/run/zhixun"

# 默认运行账户; 可用 ZHIXUN_USER 覆盖
RUN_USER="${ZHIXUN_USER:-zhixun}"
RUN_GROUP="${ZHIXUN_GROUP:-$RUN_USER}"

if [ "$EUID" -ne 0 ]; then
    echo "ERROR: 请使用 sudo 运行: sudo bash $0" >&2
    exit 1
fi

echo "==> 安装 AC_FS32 智巡 systemd 单元 (user=$RUN_USER)"

if ! id "$RUN_USER" >/dev/null 2>&1; then
    echo "WARN: 用户 '$RUN_USER' 不存在; 请先创建: sudo useradd -m -s /bin/bash $RUN_USER"
    echo "      或设置 ZHIXUN_USER=pi sudo bash $0 使用 Pi 默认账户"
    exit 1
fi

echo "[1/5] 创建日志/状态目录"
install -d -m 0755 -o "$RUN_USER" -g "$RUN_GROUP" "$LOG_DIR"
install -d -m 0755 -o "$RUN_USER" -g "$RUN_GROUP" "$STATE_DIR"

echo "[2/5] 赋予 healthcheck.sh 可执行权限"
chmod 0755 "$SCRIPT_DIR/healthcheck.sh"

echo "[3/5] 拷贝单元文件到 $SYSTEMD_DIR"
install -m 0644 "$SCRIPT_DIR/zhixun-robot.service"     "$SYSTEMD_DIR/zhixun-robot.service"
install -m 0644 "$SCRIPT_DIR/zhixun-watchdog.service"  "$SYSTEMD_DIR/zhixun-watchdog.service"
install -m 0644 "$SCRIPT_DIR/zhixun-watchdog.timer"    "$SYSTEMD_DIR/zhixun-watchdog.timer"

echo "[4/5] systemctl daemon-reload"
systemctl daemon-reload

echo "[5/5] enable + start"
systemctl enable  zhixun-robot.service
systemctl restart zhixun-robot.service
systemctl enable  zhixun-watchdog.timer
systemctl restart zhixun-watchdog.timer

echo
echo "==> 安装完成"
echo "    查看状态: systemctl status zhixun-robot"
echo "    查看日志: journalctl -u zhixun-robot -f"
echo "    查看健康: systemctl list-timers zhixun-watchdog.timer"
