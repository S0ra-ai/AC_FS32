
# 阿克曼底盘快速测试
import time

# 直接写代码，不等待输入
print("=== 阿克曼底盘快速测试 ===")

try:
    # 导入驱动
    from ackermann_controller import RobotController
    
    print("正在初始化...")
    driver = RobotController()
    
    print("前进1秒")
    driver.move(0.1, 0)  # 低速前进
    time.sleep(1)
    
    print("停止")
    driver.stop()
    time.sleep(0.5)
    
    print("左转1秒")
    driver.move(0.1, 0.2)  # 低速左转
    time.sleep(1)
    
    print("停止")
    driver.stop()
    time.sleep(0.5)
    
    print("右转1秒")
    driver.move(0.1, -0.2)  # 低速右转
    time.sleep(1)
    
    print("最终停止")
    driver.stop()
    
    driver.shutdown()
    
    print("✅ 快速测试完成!")
    
except Exception as e:
    print(f"❌ 错误: {e}")
    import traceback
    traceback.print_exc()
    