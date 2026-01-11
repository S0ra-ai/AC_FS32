@echo off
REM 监控工具启动脚本
REM 从 src 目录运行

echo 启动 AC_FS32 监控工具...
echo.

REM 检查是否在 src 目录
if not exist "script\monitor.py" (
    echo 错误: 请在 src 目录下运行此脚本
    pause
    exit /b 1
)

REM 使用 uv 运行 streamlit
uv run streamlit run script\monitor.py

pause
