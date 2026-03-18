#!/bin/bash
# AC_FS32 udev Rules Setup
# Usage: sudo bash scripts/setup_udev.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
RULES_DIR="$SCRIPT_DIR/rules"

echo "=== AC_FS32 udev Rules Setup ==="

if [ "$EUID" -ne 0 ]; then
    echo "Error: Please run with sudo"
    exit 1
fi

for rules_file in "$RULES_DIR"/*.rules; do
    if [ -f "$rules_file" ]; then
        fname=$(basename "$rules_file")
        echo "Installing: $fname"
        cp "$rules_file" "/etc/udev/rules.d/$fname"
    fi
done

echo "Reloading udev rules..."
udevadm control --reload-rules
udevadm trigger

echo "=== Done! Installed udev rules ==="
ls -la /etc/udev/rules.d/99-*.rules 2>/dev/null || true
