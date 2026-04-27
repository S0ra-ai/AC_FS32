#!/usr/bin/env bash
# ============================================================
# AC_FS32 智巡 systemd 单元卸载脚本
# 用法:  sudo bash scripts/systemd/uninstall.sh
# ============================================================

set -uo pipefail

SYSTEMD_DIR="/etc/systemd/system"

if [ "$EUID" -ne 0 ]; then
    echo "ERROR: 请使用 sudo 运行: sudo bash $0" >&2
    exit 1
fi

echo "==> 卸载 AC_FS32 智巡 systemd 单元"

for unit in zhixun-watchdog.timer zhixun-watchdog.service zhixun-robot.service; do
    if systemctl list-unit-files | grep -q "^$unit"; then
        echo "[*] 停止并禁用 $unit"
        systemctl stop    "$unit" 2>/dev/null || true
        systemctl disable "$unit" 2>/dev/null || true
    fi
    if [ -f "$SYSTEMD_DIR/$unit" ]; then
        rm -f "$SYSTEMD_DIR/$unit"
        echo "    已删除 $SYSTEMD_DIR/$unit"
    fi
done

systemctl daemon-reload
systemctl reset-failed 2>/dev/null || true

echo
echo "==> 卸载完成 (日志目录 /var/log/zhixun 与状态目录 /var/run/zhixun 保留, 如需清理请手动 rm -rf)"
