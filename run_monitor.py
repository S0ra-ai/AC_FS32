#!/usr/bin/env python
'''
:brief 运行监控工具的便捷脚本 [已弃用]
:desc
    已被内置的 MonitorAPI Web 界面替代。
    系统启动后直接访问 http://<host>:9090/ 即可使用新的监控界面。

:author AI
:date 2026/02/05
:version 1.1.0
:history
    1.1.0 - 2026/03/15
        :brief 适配 uv 工作流，修正路径
    1.0.0 - 2026/02/05
        :brief 初始版本
'''
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
SRC_DIR = PROJECT_ROOT / "src"
MONITOR_SCRIPT = SRC_DIR / "script" / "monitor.py"

if __name__ == "__main__":
    print("启动 AC_FS32 系统监控工具...")
    print(f"监控脚本: {MONITOR_SCRIPT}")
    print("=" * 60)
    
    try:
        subprocess.run([
            sys.executable, "-m", "streamlit", "run",
            str(MONITOR_SCRIPT),
            "--server.headless", "true",
            "--browser.gatherUsageStats", "false"
        ], cwd=str(SRC_DIR))
    except KeyboardInterrupt:
        print("\n监控工具已停止")
    except Exception as e:
        print(f"\n启动失败: {e}")
        print("\n请确保已安装 streamlit: uv add streamlit")
