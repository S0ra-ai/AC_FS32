#!/bin/bash
# AC_FS32 One-Click Deployment Script
# Usage: bash scripts/install.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo "=========================================="
echo "  AC_FS32 Deployment"
echo "=========================================="

# Step 1: Install udev rules
echo ""
echo "[1/4] Installing udev rules..."
if [ "$EUID" -eq 0 ]; then
    bash "$SCRIPT_DIR/setup_udev.sh"
else
    echo "  Skipping udev (run with sudo for hardware setup)"
fi

# Step 2: Install Python dependencies
echo ""
echo "[2/4] Installing Python dependencies..."
cd "$PROJECT_DIR"
if command -v uv &> /dev/null; then
    uv sync
else
    echo "  Warning: uv not found. Install with: curl -LsSf https://astral.sh/uv/install.sh | sh"
    echo "  Then run: uv sync"
fi

# Step 3: Create .env if not exists
echo ""
echo "[3/4] Checking .env configuration..."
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

# Step 4: Install systemd service (optional)
echo ""
echo "[4/4] SystemD service setup..."
if [ "$EUID" -eq 0 ]; then
    SERVICE_FILE="$SCRIPT_DIR/ac_fs32.service"
    if [ -f "$SERVICE_FILE" ]; then
        # Update WorkingDirectory to actual project path
        sed "s|WorkingDirectory=.*|WorkingDirectory=$PROJECT_DIR|g" "$SERVICE_FILE" > /etc/systemd/system/ac_fs32.service
        sed -i "s|User=.*|User=$(logname)|g" /etc/systemd/system/ac_fs32.service
        systemctl daemon-reload
        echo "  Service installed: ac_fs32.service"
        echo "  Enable with: sudo systemctl enable ac_fs32"
        echo "  Start with:  sudo systemctl start ac_fs32"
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
echo "  2. Run: uv run python src/main.py"
echo "  3. Or enable service: sudo systemctl enable --now ac_fs32"
