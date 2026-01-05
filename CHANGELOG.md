## 2026-01-04

### 重构
- 重组目录结构：
  - 创建 `core/pub/` 存放公共事件和状态
  - 创建 `core/private/` 存放核心私有内容  
  - 迁移 `core/pub_event/` 到 `core/pub/event/`
  - 迁移 `core/states.py` 到 `core/pub/states.py`
- 统一注释风格：
  - 状态键注释放在定义上方
  - 简化文档注释
- 整合所有开发文档到 DEV-README.md

### 优化
- 前置导入所有核心模块
- 添加模块可用性检查
- 规范化状态键定义

## 2025-12-28
- 初始版本
