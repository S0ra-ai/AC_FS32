@echo off
REM 监控工具启动脚本（已弃用，请直接访问 http://127.0.0.1:9090/）
REM 需在 src 目录下运行

echo 启动 AC_FS32 监控工具...
echo.

REM 检查是否在 src 目录
if not exist "script\monitor.py" (
    cd /d "%~dp0"
    if not exist "script\monitor.py" (
        echo 错误: 找不到 script\monitor.py
        pause
        exit /b 1
    )
)

uv run streamlit run script\monitor.py

pause
