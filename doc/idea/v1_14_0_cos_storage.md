# COS 对象存储规划

> **版本**: v1.14.0 ~ v1.15.2  
> **日期**: 2026/05/19  
> **状态**: Phase 1 已完成

---

## 1. 概述

使用腾讯云 COS (Cloud Object Storage) 托管 AI 模型文件，解决以下问题：
- GitHub/HuggingFace 源在国内网络环境下载不稳定
- 嵌入式平台 (小车/小狗) 部署时模型下载效率低
- 未来需要 OTA 热更新通道

## 2. 存储桶设计

### 2.1 基本信息

| 配置项 | 值 |
|--------|-----|
| 桶名 | `ac-fs32-resource-{APPID}` |
| 地域 | `ap-guangzhou` (默认，可配置) |
| 访问控制 | 公有读私有写 |
| 凭证存储 | `.pri-tools/SecretKey.csv` + `.pri-tools/cos_config.json` |

### 2.2 目录结构

```
ac-fs32-resource-{APPID}/
├── models/                          # AI 模型文件
│   ├── piper/
│   │   ├── zh_CN-huayan-medium.onnx          # ~60 MB
│   │   └── zh_CN-huayan-medium.onnx.json     # ~5 KB
│   ├── yolo/
│   │   └── yolov5s.pt                        # ~14 MB
│   ├── nanotrack/
│   │   ├── nanotrack_backbone_sim.onnx       # ~750 KB
│   │   └── nanotrack_head_sim.onnx           # ~383 KB
│   └── whisper/
│       └── base.pt                           # ~138 MB
│
├── firmware/                        # [预留] 固件更新包
│   └── (未来 OTA 热更新使用)
│
└── configs/                         # [预留] 远程配置同步
    └── (未来动态配置下发使用)
```

**模型总大小**: ~214 MB

### 2.3 公有读 URL 格式

```
https://{bucket}-{appid}.cos.{region}.myqcloud.com/models/{model_name}/{filename}
```

示例:
```
https://ac-fs32-resource-1250000000.cos.ap-guangzhou.myqcloud.com/models/piper/zh_CN-huayan-medium.onnx
```

## 3. 实施计划

### 3.1 Phase 1: COS 管理工具 (v1.14.0)

- [x] 创建 `scripts/cos_manager.py` — COS 操作工具
  - 读取 `.pri-tools/SecretKey.csv` 和 `.pri-tools/cos_config.json`
  - `--init`: 创建存储桶 (公有读私有写)
  - `--upload`: 上传本地模型到 COS
  - `--status`: 检查 COS 上的模型状态
  - `--download`: 从 COS 下载模型
- [x] 在 `src/main.py` 添加 `--upload` CLI 参数 (Windows + --init)
- [x] 修改模型加载器，嵌入式平台优先使用 COS 源
- [x] 添加 `cos-python-sdk-v5` 到依赖

**已实现版本**: v1.15.2 — 包含 APPID 自动检测、上传去重、默认 COS 源等功能。

### 3.2 Phase 2: 热更新框架 (未来)

> **仅规划，不实施**

- `firmware/` 目录存放固件版本包
- 版本清单文件 `firmware/manifest.json` 描述可用版本
- 客户端定期检查清单，对比本地版本，按需增量更新
- 支持回滚: 保留前 N 个版本

### 3.3 Phase 3: 远程配置 (未来)

> **仅规划，不实施**

- `configs/` 目录存放可远程下发的配置项
- 适用于: 工作流定义、模型参数调优、功能开关
- 配置版本化，支持灰度发布

## 4. 平台策略

| 平台 | 下载优先级 | 上传能力 |
|------|-----------|---------|
| Windows (type=0) | COS → 原始源 | 支持 (--init --upload) |
| 小车 (type=1) | COS → 原始源 | 不支持 |
| 小狗 (type=2) | COS → 原始源 | 不支持 |

## 5. 安全约束

- SecretId/SecretKey 仅存放于 `.pri-tools/` (已被 .gitignore 排除)
- 上传操作仅在 Windows 开发机执行
- 下载使用公有读 URL，无需凭证
- 不在代码中硬编码任何密钥
