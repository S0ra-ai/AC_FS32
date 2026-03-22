#!/bin/bash
# AC_FS32 One-Click Deployment Script
# Usage: bash scripts/install.sh
#   or:  sudo bash scripts/install.sh  (with udev + systemd)

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

# --- Detect runtime user (the real user behind sudo) ---
if [ -n "$SUDO_USER" ]; then
    AC_USER="$SUDO_USER"
elif command -v logname &>/dev/null; then
    AC_USER="$(logname 2>/dev/null || whoami)"
else
    AC_USER="$(whoami)"
fi
HOME_DIR="$(eval echo "~$AC_USER")"

echo "=========================================="
echo "  AC_FS32 Deployment"
echo "=========================================="
echo "  User:    $AC_USER"
echo "  Home:    $HOME_DIR"
echo "  Project: $PROJECT_DIR"

# Step 1: Install udev rules
echo ""
echo "[1/5] Installing udev rules..."
if [ "$EUID" -eq 0 ]; then
    bash "$SCRIPT_DIR/setup_udev.sh"
else
    echo "  Skipping udev (run with sudo for hardware setup)"
fi

# Step 2: Install system packages (Linux only)
echo ""
echo "[2/6] Installing system packages..."
if [ "$EUID" -eq 0 ]; then
    if command -v apt &>/dev/null; then
        # libasound2-dev: pyalsaaudio 编译头文件 (uv sync 时自动编译)
        # python3-picamera2: 仅通过 apt 提供 (libcamera 依赖)
        apt install -y libasound2-dev python3-picamera2 2>/dev/null \
            && echo "  Installed: libasound2-dev python3-picamera2" \
            || echo "  Warning: some system packages failed to install (non-fatal)"
    fi
else
    echo "  Skipping system packages (run with sudo)"
fi

# Step 3: Install Python dependencies
echo ""
echo "[3/6] Installing Python dependencies..."
cd "$PROJECT_DIR"
if command -v uv &>/dev/null; then
    # picamera2 需要 system-site-packages (仅 apt 提供)
    uv venv --system-site-packages --python 3.11 2>/dev/null || true
    uv sync
else
    echo "  Warning: uv not found. Install with: curl -LsSf https://astral.sh/uv/install.sh | sh"
    echo "  Then run: uv sync"
fi

# Step 4: Create .env if not exists
echo ""
echo "[4/6] Checking .env configuration..."
if [ ! -f "$PROJECT_DIR/.env" ]; then
    if [ -f "$PROJECT_DIR/.env.example" ]; then
        cp "$PROJECT_DIR/.env.example" "$PROJECT_DIR/.env"
        echo "  Created .env from .env.example"
        echo "  Please edit .env with your API keys and settings"
    else
        echo "  Warning: .env.example not found"
    fi
else
    echo "  .env already exists"
fi

# Step 5: Detect uv binary path
echo ""
echo "[5/6] Detecting uv binary..."
UV_BIN=""
for candidate in \
    "$HOME_DIR/.local/bin/uv" \
    "$HOME_DIR/.cargo/bin/uv" \
    "/usr/local/bin/uv" \
    "/usr/bin/uv" \
    "$(command -v uv 2>/dev/null)"; do
    if [ -x "$candidate" ]; then
        UV_BIN="$candidate"
        break
    fi
done

if [ -z "$UV_BIN" ]; then
    echo "  Warning: uv binary not found, using fallback path"
    UV_BIN="$HOME_DIR/.local/bin/uv"
else
    echo "  Found: $UV_BIN"
fi

# Step 6: Install systemd service
echo ""
echo "[6/6] SystemD service setup..."
if [ "$EUID" -eq 0 ]; then
    TEMPLATE="$SCRIPT_DIR/ac_fs32.service"
    TARGET="/etc/systemd/system/ac_fs32.service"
    if [ -f "$TEMPLATE" ]; then
        sed -e "s|{{AC_USER}}|$AC_USER|g" \
            -e "s|{{HOME_DIR}}|$HOME_DIR|g" \
            -e "s|{{PROJECT_DIR}}|$PROJECT_DIR|g" \
            -e "s|{{UV_BIN}}|$UV_BIN|g" \
            "$TEMPLATE" > "$TARGET"
        systemctl daemon-reload
        echo "  Service installed: $TARGET"
        echo "  Enable with: sudo systemctl enable ac_fs32"
        echo "  Start with:  sudo systemctl start ac_fs32"
    else
        echo "  Error: template not found: $TEMPLATE"
    fi
else
    echo "  Skipping systemd (run with sudo)"
fi

echo ""
echo "=========================================="
echo "  Deployment Complete!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "  1. Edit .env with your API keys"
echo "  2. Set platform type in config/system.json:"
echo "       0 = Test (Windows), 1 = Car, 2 = Dog"
echo "  3. Run: uv run python src/main.py --init"
echo "  4. Run: uv run python src/main.py"
echo "  5. Or enable service: sudo systemctl enable --now ac_fs32"
