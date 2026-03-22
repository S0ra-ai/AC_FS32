'''
:brief 手柄诊断脚本
:desc
    独立运行的手柄检测与实时输入监控工具。
    不依赖 MainController，直接使用 inputs 库读取手柄事件。

    功能：
    1. 检测 inputs 库可用性
    2. 枚举所有输入设备（区分类型）
    3. 检测 /dev/input/js* 设备（Linux）
    4. 实时打印手柄轴值和按键状态
    5. Ctrl+C 优雅退出

    使用方法：
        uv run src/sub/test/test_gamepad.py

:author AI
:date 2026/03/23
:version 1.0.0
:history
    1.0.0 - 2026/03/23
        :brief 初始创建
'''

import os
import sys
import time
import signal
import platform
from pathlib import Path

# 运行标志
_running = True


def _signal_handler(sig, frame):
    global _running
    _running = False
    print("\n\n🛑 收到中断信号，退出...")


signal.signal(signal.SIGINT, _signal_handler)


def check_inputs_library():
    '''
    :brief 检测 inputs 库是否可用
    :return (bool, module_or_None, error_msg)
    '''
    try:
        import inputs
        return True, inputs, None
    except ImportError as e:
        return False, None, str(e)


def list_linux_devices():
    '''
    :brief 列出 Linux /dev/input 设备
    '''
    if platform.system() != "Linux":
        print("  ⊘ 非 Linux 平台，跳过 /dev/input 检测")
        return

    import glob
    js_devices = sorted(glob.glob("/dev/input/js*"))
    event_devices = sorted(glob.glob("/dev/input/event*"))

    print(f"  /dev/input/js*   : {len(js_devices)} 个")
    for d in js_devices:
        try:
            stat = os.stat(d)
            readable = os.access(d, os.R_OK)
            print(f"    {d} — {'✓ 可读' if readable else '✗ 无权限'}")
        except OSError as e:
            print(f"    {d} — ✗ {e}")

    print(f"  /dev/input/event* : {len(event_devices)} 个")


def list_inputs_devices(inputs_mod):
    '''
    :brief 使用 inputs 库枚举所有设备
    '''
    all_devices = list(inputs_mod.devices)
    gamepads = inputs_mod.devices.gamepads
    keyboards = inputs_mod.devices.keyboards
    mice = inputs_mod.devices.mice
    other = inputs_mod.devices.other_devices

    print(f"\n  总设备数: {len(all_devices)}")
    print(f"  🎮 手柄 (gamepads): {len(gamepads)}")
    for i, gp in enumerate(gamepads):
        path = getattr(gp, '_character_device_path', '?')
        print(f"    [{i}] {gp.name} ({path})")

    print(f"  ⌨️  键盘 (keyboards): {len(keyboards)}")
    for kb in keyboards:
        print(f"    - {kb.name}")

    print(f"  🖱️  鼠标 (mice): {len(mice)}")
    for m in mice:
        print(f"    - {m.name}")

    if other:
        print(f"  📦 其他: {len(other)}")
        for o in other:
            print(f"    - {o.name}")

    return gamepads


def realtime_monitor(gamepad):
    '''
    :brief 实时监控手柄输入事件
    :param gamepad: inputs GamePad 对象
    '''
    global _running

    name = getattr(gamepad, 'name', 'Unknown')
    print(f"\n{'='*60}")
    print(f"🎮 实时监控: {name}")
    print(f"{'='*60}")
    print("操作手柄查看事件输出。Ctrl+C 退出。\n")

    # 轴和按键状态
    axes = {}
    buttons = {}
    event_count = 0
    start_time = time.time()

    while _running:
        try:
            events = gamepad.read()
        except Exception:
            time.sleep(0.01)
            continue

        for event in events:
            if not _running:
                break

            event_count += 1
            elapsed = time.time() - start_time

            if event.ev_type == "Sync":
                continue

            if event.ev_type == "Absolute":
                old_val = axes.get(event.code, None)
                axes[event.code] = event.state
                # 只在变化时打印
                if old_val != event.state:
                    normalized = ""
                    if event.code not in ("ABS_HAT0X", "ABS_HAT0Y"):
                        norm_val = event.state / 32768.0
                        normalized = f" (归一化: {norm_val:+.3f})"
                    print(f"  [{elapsed:7.2f}s] 🕹️  轴  {event.code:<16} = {event.state:>6}{normalized}")

            elif event.ev_type == "Key":
                state_str = "按下 ⬇️" if event.state == 1 else "释放 ⬆️"
                buttons[event.code] = event.state
                print(f"  [{elapsed:7.2f}s] 🔘 按键 {event.code:<16} = {state_str}")

            elif event.ev_type == "Misc":
                print(f"  [{elapsed:7.2f}s] 📎 杂项 {event.code:<16} = {event.state}")

    # 退出统计
    total_time = time.time() - start_time
    print(f"\n📊 统计: {event_count} 个事件, {total_time:.1f}s")
    if axes:
        print(f"   轴最终值:")
        for k, v in sorted(axes.items()):
            print(f"     {k}: {v}")
    if buttons:
        pressed = [k for k, v in buttons.items() if v == 1]
        if pressed:
            print(f"   仍按下的按键: {pressed}")


def main():
    print("=" * 60)
    print("🎮 AC_FS32 手柄诊断工具 v1.0.0")
    print("=" * 60)

    # Step 1: 系统信息
    print(f"\n📋 系统: {platform.system()} {platform.machine()}")
    print(f"   Python: {platform.python_version()}")

    # Step 2: Linux 设备检测
    print(f"\n🔍 Step 1: 系统输入设备")
    list_linux_devices()

    # Step 3: inputs 库检测
    print(f"\n🔍 Step 2: inputs 库检测")
    ok, inputs_mod, err = check_inputs_library()
    if not ok:
        print(f"  ✗ inputs 库不可用: {err}")
        print(f"  💡 安装方法: uv pip install inputs")
        sys.exit(1)
    print(f"  ✓ inputs 库已加载")

    # Step 4: 枚举设备
    print(f"\n🔍 Step 3: 设备枚举")
    gamepads = list_inputs_devices(inputs_mod)

    if not gamepads:
        print("\n❌ 未检测到手柄！")
        print("\n💡 排查建议:")
        print("  1. 确认手柄已通过 USB/2.4G dongle 连接")
        print("  2. 检查 lsusb 输出是否有手柄设备")
        if platform.system() == "Linux":
            print("  3. 检查 xpad 驱动: lsmod | grep xpad")
            print("  4. 查看内核日志: dmesg | tail -20")
            print("  5. 非标准手柄可能需要: echo 'VID PID' > /sys/bus/usb/drivers/xpad/new_id")
        sys.exit(1)

    # Step 5: 选择手柄
    if len(gamepads) == 1:
        selected = gamepads[0]
        print(f"\n✅ 使用手柄: {selected.name}")
    else:
        print(f"\n检测到 {len(gamepads)} 个手柄，请选择:")
        for i, gp in enumerate(gamepads):
            print(f"  [{i}] {gp.name}")
        try:
            idx = int(input("输入编号 (默认 0): ") or "0")
            selected = gamepads[idx]
        except (ValueError, IndexError):
            selected = gamepads[0]
        print(f"✅ 使用手柄: {selected.name}")

    # Step 6: 实时监控
    realtime_monitor(selected)
    print("\n✅ 诊断结束")


if __name__ == "__main__":
    main()
