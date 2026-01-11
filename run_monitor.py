#!/usr/bin/env python
"""运行监控工具的便捷脚本"""
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
MONITOR_SCRIPT = PROJECT_ROOT / "src" / "script" / "monitor.py"

if __name__ == "__main__":
    print("🚀 启动 AC_FS32 系统监控工具...")
    print(f"📂 监控脚本: {MONITOR_SCRIPT}")
    print("=" * 60)
    
    try:
        # 使用 streamlit 运行
        subprocess.run([
            sys.executable, "-m", "streamlit", "run",
            str(MONITOR_SCRIPT),
            "--server.headless", "true",
            "--browser.gatherUsageStats", "false"
        ])
    except KeyboardInterrupt:
        print("\n\n✋ 监控工具已停止")
    except Exception as e:
        print(f"\n❌ 启动失败: {e}")
        print("\n请确保已安装 streamlit: pip install streamlit")
