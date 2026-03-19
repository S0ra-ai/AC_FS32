# v1.5.2 — `--init` 首次初始化模式 + Bug 修复

> **状态**: ✅ 已完成  
> **创建**: 2026/03/20  
> **完成**: 2026/03/20  
> **版本**: v1.5.2  
> **前置**: v1.5.1 (已完成)

---

## 1. 概述

系统首次启动时缺少模型文件，启动流程中报错与正常运行报错混在一起。
本版本新增 `--init` 显式初始化命令，同时修复 3 个启动 bug。

---

## 2. 问题背景

### 2.1 缺少首次运行引导
- 系统首次启动时，4 个 AI 模型（Whisper / NanoTrack / Piper / YOLOv5）文件缺失
- 模型在正常启动流程中尝试下载，但部分下载源失效（NanoTrack 404）、部分缺依赖（YOLOv5 需 seaborn）
- 用户无法区分"首次需要初始化"和"正常启动"，初始化报错与运行报错混在一起
- 需要一个显式的 `--init` 命令完成首次环境准备

### 2.2 Windows 音频初始化崩溃
- `MainController._setup_audio()` 传递 `sample_rate=`、`chunk_size=` 参数
- Windows 的 `AudioOutput.__init__()` 参数名为 `rate=`、`chunk=`（未继承基类）
- 导致 `TypeError: AudioOutput.__init__() got an unexpected keyword argument 'sample_rate'`
- Linux 实现正确继承了 `AudioOutputDevice` 基类，无此问题

### 2.3 WakeupController 无法实例化
- `SubModule` 基类要求实现 `restart()` 抽象方法
- `WakeupController.shutdown()` 尾部有一段孤立的 docstring + 代码（本应是 restart 方法体），缺少 `def restart()` 定义
- 导致 `TypeError: Can't instantiate abstract class WakeupController with abstract method restart`

### 2.4 NanoTrack 模型下载源失效
- 当前下载 URL `github.com/niconielsen32/ObjectTracking` 返回 HTTP 404
- 需要更换为可用的官方源

---

## 3. 改造内容

### 3.1 `--init` CLI 参数 (`src/main.py`)
- 使用 `argparse` 解析命令行参数
- `--init` 模式流程：
  1. 强制设置 `config/models.json` 的 `first_start=true`
  2. 创建 MainController（触发核心初始化 + 模型下载）
  3. 检查 10 个关键依赖包（torch, whisper, cv2, piper, librosa, numpy, pyaudio, serial, fastapi, mediapipe）
  4. 查询 ModelManager 验证每个模型状态
  5. 输出汇总结果，退出（不启动硬件和子模块）
- 正常模式（无参数）行为完全不变
- 用法: `uv run python src/main.py --init`

### 3.2 修复 Windows AudioOutput/AudioInput (`src/core/hal/hal_win/sound.py`)
- `AudioInput` 继承 `AudioInputDevice` 基类
- `AudioOutput` 继承 `AudioOutputDevice` 基类
- 参数统一为 `sample_rate` / `chunk_size`（与基类一致）
- 内部引用统一为 `self._sample_rate` / `self._chunk_size` / `self._device_id` / `self._channels`

### 3.3 修复 WakeupController (`src/sub/wakeup_word/__init__.py`)
- 移除 `shutdown()` 尾部的孤立代码块
- 正确定义 `def restart(self, **kwargs) -> None:` 方法
- 遵循 SubModule 模板：`_save_config_to_store()` → `shutdown()` → `_load_config_from_store()` → merge → `initialize()`

### 3.4 修复 NanoTrack 下载 URL (`src/model/model_nanotrack/__init__.py`)
- 旧源: `github.com/niconielsen32/ObjectTracking` (404)
- 新源: `github.com/HonglinChu/SiamTrackers` (NanoTrack 官方仓库)

### 3.5 删除 `sync_models.ps1`
- 移除根目录下的模型同步脚本（不再需要）

---

## 4. 文件变更

| 文件 | 操作 |
|------|------|
| `src/main.py` | 修改 — 添加 argparse、`--init` 模式 |
| `src/core/hal/hal_win/sound.py` | 修改 — AudioInput/AudioOutput 继承基类 |
| `src/sub/wakeup_word/__init__.py` | 修改 — 补全 restart() 方法 |
| `src/model/model_nanotrack/__init__.py` | 修改 — 更新下载 URL |
| `CHANGELOG` | 修改 — 新增 v1.5.2 条目 |
| `sync_models.ps1` | 删除 |
