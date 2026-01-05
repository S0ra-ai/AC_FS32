'''
:brief ModelManager 功能测试
:desc
    测试模型管理器的各项功能

:author k1d
:date 2026/01/04
'''
import sys
from pathlib import Path

# 添加项目根目录到 path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.init.model import initialize_models
from core.ModelManager import get_model_manager


def test_model_manager():
    '''测试模型管理器基本功能'''
    print("=" * 60)
    print("ModelManager 功能测试")
    print("=" * 60)
    
    # 初始化模型系统
    print("\n[1] 初始化模型系统...")
    initialize_models()
    
    # 获取模型管理器
    model_manager = get_model_manager()
    print("✓ 模型管理器初始化成功")
    
    # 测试 1: 获取已注册的模型列表
    print("\n[2] 测试获取模型列表...")
    models = model_manager.get_model_list()
    print(f"✓ 已注册的模型: {models}")
    
    if not models:
        print("⚠ 警告: 没有注册任何模型")
        return
    
    # 使用第一个模型进行测试
    test_model = models[0]
    print(f"\n使用 '{test_model}' 进行后续测试...")
    
    # 测试 2: 检查模型是否注册
    print(f"\n[3] 测试模型注册检查...")
    if model_manager.is_registered(test_model):
        print(f"✓ 模型 '{test_model}' 已注册")
    else:
        print(f"✗ 模型 '{test_model}' 未注册")
        return
    
    # 测试 3: 获取模型目录
    print(f"\n[4] 测试获取模型目录...")
    model_dir = model_manager.get_model_dir(test_model)
    if model_dir:
        print(f"✓ 模型目录: {model_dir}")
        print(f"  目录存在: {model_dir.exists()}")
    else:
        print(f"✗ 无法获取模型目录")
    
    # 测试 4: 获取默认尺寸
    print(f"\n[5] 测试获取默认尺寸...")
    default_size = model_manager.get_default_size(test_model)
    if default_size:
        print(f"✓ 默认尺寸: {default_size}")
    else:
        print(f"⚠ 没有设置默认尺寸")
    
    # 测试 5: 获取支持的尺寸
    print(f"\n[6] 测试获取支持的尺寸...")
    sizes = model_manager.get_supported_sizes(test_model)
    if sizes:
        print(f"✓ 支持的尺寸: {sizes}")
    else:
        print(f"⚠ 没有定义支持的尺寸")
    
    # 测试 6: 获取模型路径
    print(f"\n[7] 测试获取模型路径...")
    if default_size:
        model_path = model_manager.get_model_path(test_model, size=default_size)
        if model_path:
            print(f"✓ 模型路径: {model_path}")
            print(f"  文件存在: {model_path.exists()}")
        else:
            print(f"✗ 无法获取模型路径")
    else:
        print(f"⚠ 跳过（没有默认尺寸）")
    
    # 测试 7: 验证模型
    print(f"\n[8] 测试验证模型...")
    if default_size:
        # 快速验证（不加载）
        is_valid = model_manager.verify_model(test_model, size=default_size, load=False)
        print(f"  快速验证（文件检查）: {'✓ 通过' if is_valid else '✗ 失败'}")
        
        # 完整验证（加载模型，仅在快速验证通过时执行）
        if is_valid:
            print(f"  完整验证（模型加载）: 执行中...")
            is_valid_full = model_manager.verify_model(test_model, size=default_size, load=True)
            print(f"  完整验证结果: {'✓ 通过' if is_valid_full else '✗ 失败'}")
    else:
        print(f"⚠ 跳过（没有默认尺寸）")
    
    # 测试 8: 获取完整信息
    print(f"\n[9] 测试获取模型完整信息...")
    info = model_manager.get_model_info(test_model)
    if info:
        print(f"✓ 模型信息:")
        print(f"  名称: {info.get('name')}")
        print(f"  目录: {info.get('dir')}")
        print(f"  默认尺寸: {info.get('default_size')}")
        print(f"  支持的尺寸: {info.get('supported_sizes')}")
        print(f"  默认路径: {info.get('default_path')}")
    else:
        print(f"✗ 无法获取模型信息")
    
    # 测试 9: 测试不存在的模型
    print(f"\n[10] 测试处理不存在的模型...")
    fake_model = "model_nonexistent"
    if not model_manager.is_registered(fake_model):
        print(f"✓ 正确识别不存在的模型 '{fake_model}'")
    
    result = model_manager.get_model_dir(fake_model)
    if result is None:
        print(f"✓ 不存在的模型返回 None")
    
    print("\n" + "=" * 60)
    print("测试完成！")
    print("=" * 60)


if __name__ == "__main__":
    try:
        test_model_manager()
    except Exception as e:
        print(f"\n✗ 测试过程中发生错误: {e}")
        import traceback
        traceback.print_exc()
