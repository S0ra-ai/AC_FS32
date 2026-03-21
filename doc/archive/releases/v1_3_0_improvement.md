# v1.3.0 功能完善与优化计划

> **状态**: ✅ 已完成  
> **创建**: 2026/03/19  
> **完成**: 2026/03/19  
> **版本**: v1.3.0  
> **前置**: v1.2.1 (已完成)

---

## 1. 概述

v1.2.1 完成了前后端对接修复和 aarch64 适配后，系统核心功能已基本可用。
本版本聚焦三个方向：

1. **安全与质量加固** — 修复审计发现的安全隐患和代码质量问题
2. **未迁移功能平移** — 从 bak/ 迁移剩余有价值的功能到新架构
3. **文档与对外呈现** — 完整功能列表、对外介绍文档

---

## 2. 安全加固 (P0 — 必须立即修复)

### 2.1 默认凭据移除

**问题**: `backend/database/init_db.py` 硬编码 `admin/admin123` 默认密码  
**方案**: 首次初始化时生成随机密码，仅在控制台输出一次

### 2.2 JWT 密钥

**问题**: `backend/config.py` 的 `SECRET_KEY` 有硬编码默认值  
**方案**: 启动时检测是否为默认值，是则打印强烈警告日志

### 2.3 .env 安全

**检查**: 确认 `.env` 在 `.gitignore` 中

---

## 3. 代码质量 (P1)

### 3.1 吞没异常清理

**问题**: 49 处 `except: pass` 隐藏错误  
**方案**: 分类处理：
- 预期异常（如 queue.Full）→ 保留但加 debug 日志
- 非预期异常 → 加 warning/error 日志
- 关键路径异常 → 加 handle_error()

**重点文件**:
- `src/core/hal/motor_driver.py` (7 处)
- `src/sub/ws_streamer/__init__.py` (5 处)
- `src/sub/calibration/__init__.py` (3 处)

### 3.2 SubModule raise 审计

**问题**: 部分子模块使用裸 `raise` 而非 `handle_error()`  
**影响模块**: lidar_controller, person_follower, logger, perception_fusion, text_to_speech, voice_recognition  
**方案**: 所有 `raise` 前加 `self.handle_error(e, fatal=True/False, error_code="Exxxx")`

### 3.3 pytest 配置

**现状**: 11 个测试文件存在但无 pytest 配置段  
**方案**: 在 pyproject.toml 中添加 `[tool.pytest.ini_options]`

---

## 4. bak/ 未迁移功能评估

### 4.1 值得迁移 (本版本)

| 功能 | bak/ 来源 | 优先级 | 说明 |
|------|-----------|--------|------|
| QR 码检测 | `car/src/example/qrcode/` | HIGH | 用于路标识别、物资标签 |
| 自动驾驶/车道检测 | `car/src/example/self_driving/` | MEDIUM | 结构化道路场景 |
| SDK 工具库 | `car/src/driver/sdk/common.py` | LOW | RGB 颜色常量、数学工具 |

### 4.2 本版本迁移 (已确认)

| 功能 | 方案 |
|------|------|
| 跌倒检测 | MoveNet TFLite 替代 MediaPipe Pose (aarch64 原生支持) |
| 目标追踪 | cv2.TrackerNano (NanoTrack ONNX, bak/已有, 轻量级) |

### 4.3 暂不迁移

| 功能 | 理由 |
|------|------|
| 多机器人编队 | 不需要 |
| PuppyFit 后端 | 完全不同的业务线，已淘汰 |
| 人脸识别 | 隐私合规风险，暂不实现 |

### 4.4 新增需求

| 功能 | 说明 | 优先级 |
|------|------|--------|
| 前端 ESLint | 代码规范 | LOW |
| 前端 .env.example | 环境变量模板 | LOW |
| GitHub Actions CI | pytest + ruff 自动化 | MEDIUM |

---

## 5. 文档输出

### 5.1 完整功能列表

创建 `doc/FEATURES.md` — 面向开发者的详尽功能清单，包括：
- 21 个子模块的完整功能描述
- 核心框架组件能力
- 后端 API 端点总表
- 前端页面功能说明
- 配置文件索引
- 硬件支持矩阵

### 5.2 对外介绍文档

创建 `doc/INTRODUCTION.md` — 面向外部人员的项目介绍：
- 项目定位与愿景
- 系统能力概览（非技术语言）
- 典型应用场景
- 技术亮点
- 架构简图
- 演示截图占位

---

## 6. 执行顺序

```
Phase A: 安全加固 (fix/security-hardening)
  A1: 默认密码 → A2: JWT 警告 → A3: .env 检查

Phase B: 代码质量 (fix/code-quality)
  B1: 吞没异常清理 → B2: raise 审计 → B3: pytest 配置

Phase C: 功能迁移 (feature/qr-detection)
  C1: QR 码检测子模块

Phase D: 文档 (docs/v1.3.0)
  D1: FEATURES.md 完整功能列表
  D2: INTRODUCTION.md 对外介绍
  D3: CHANGELOG v1.3.0
```
