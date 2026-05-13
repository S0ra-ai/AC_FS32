# AC_FS32 文档导航

> 按角色快速找到所需文档。所有路径相对于项目根目录。

---

## 🧑‍💻 普通用户

| 文档 | 说明 |
|------|------|
| [README.md](../README.md) | 项目介绍与快速开始 |
| [doc/INTRODUCTION.md](INTRODUCTION.md) | 项目概述——事件驱动、模块化、多平台、AI 原生 |
| [doc/FEATURES.md](FEATURES.md) | 完整功能列表与 CLI 使用指南 |
| [doc/CONFIGURATION.md](CONFIGURATION.md) | 配置参考手册（所有配置文件字段说明） |
| [doc/DEPLOYMENT.md](DEPLOYMENT.md) | 部署指南（树莓派 / 开发机） |

---

## 🔧 子模块开发者

| 文档 | 说明 |
|------|------|
| [doc/SubmoduleDevelopment.md](SubmoduleDevelopment.md) | 子模块开发完整手册（核心架构、开发规范、最佳实践） |
| [doc/ARCHITECTURE.md](ARCHITECTURE.md) | 系统架构说明（核心组件与数据流） |
| [doc/MONITOR_API.md](MONITOR_API.md) | MonitorAPI 接口文档（REST + WebSocket 双通道） |
| [doc/TaskFlow.md](TaskFlow.md) | TaskFlow 任务编排与 Git Flow 自动化（项目 `project_id=ac_fs32`） |
| [doc/idea/code_standards.md](idea/code_standards.md) | 代码规范与质量标准 |
| [doc/idea/development_rules.md](idea/development_rules.md) | 开发铁律（强制性规则） |
| [doc/idea/backend_api.md](idea/backend_api.md) | 后端 API 文档（FastAPI + SQLAlchemy + JWT） |

---

## 🏗️ 架构师 / 核心开发者

| 文档 | 说明 |
|------|------|
| [doc/ARCHITECTURE.md](ARCHITECTURE.md) | 系统架构说明 |
| [doc/GitWorkflow.md](GitWorkflow.md) | Git 工作流与分支规范 |
| [doc/TaskFlow.md](TaskFlow.md) | TaskFlow 任务编排与 Git Flow 自动化 |
| [CONTRIBUTING.md](../CONTRIBUTING.md) | 贡献指南（开发环境搭建与参与方式） |
| [doc/idea/v1_14_0_cos_storage.md](idea/v1_14_0_cos_storage.md) | COS 对象存储规划（v1.14.0 ~ v1.15.2） |

---

## 🔩 固件开发者

| 文档 | 说明 |
|------|------|
| [doc/firmware/README.md](firmware/README.md) | STM32 固件文档总览 |
| [doc/firmware/PROTOCOL_REFERENCE.md](firmware/PROTOCOL_REFERENCE.md) | 串口通信协议参考手册 |
| [doc/firmware/ARCHITECTURE_STM32.md](firmware/ARCHITECTURE_STM32.md) | STM32 固件架构与数据流 |

### 固件架构图

| 图表 | 说明 |
|------|------|
| [command_data_flow.svg](firmware/diagrams/command_data_flow.svg) | 命令数据流 |
| [pid_control_loop.svg](firmware/diagrams/pid_control_loop.svg) | PID 控制回路 |
| [protocol_state_machine.svg](firmware/diagrams/protocol_state_machine.svg) | 协议状态机 |
| [stm32_system_arch.svg](firmware/diagrams/stm32_system_arch.svg) | STM32 系统架构 |

---

## 📊 图表索引

以下图表位于 `doc/diagrams/`，均提供 `.drawio` 源文件和 `.svg` 预览。

| 图表 | 说明 |
|------|------|
| [architecture.svg](diagrams/architecture.svg) | 系统整体架构 |
| [startup_sequence.svg](diagrams/startup_sequence.svg) | 启动流程时序 |
| [event_driven.svg](diagrams/event_driven.svg) | 事件驱动模型 |
| [event_flow.svg](diagrams/event_flow.svg) | 事件流向 |
| [event_pipeline.svg](diagrams/event_pipeline.svg) | 事件处理管线 |
| [submodule_arch.svg](diagrams/submodule_arch.svg) | 子模块架构 |
| [submodule_lifecycle.svg](diagrams/submodule_lifecycle.svg) | 子模块生命周期 |
| [hal_hierarchy.svg](diagrams/hal_hierarchy.svg) | HAL 硬件抽象层级 |
| [monitor_api.svg](diagrams/monitor_api.svg) | 监控 API 架构 |
| [llm_architecture.svg](diagrams/llm_architecture.svg) | LLM 大模型架构 |
| [semantic_pipeline.svg](diagrams/semantic_pipeline.svg) | 语义处理管线 |
| [interaction_flow.svg](diagrams/interaction_flow.svg) | 交互流程 |
| [voice_confirm_sequence.svg](diagrams/voice_confirm_sequence.svg) | 语音确认时序 |
| [person_follow_voice.svg](diagrams/person_follow_voice.svg) | 人体跟随与语音交互 |
| [follower_state_machine.svg](diagrams/follower_state_machine.svg) | 跟随者状态机 |
| [calibration_flow.svg](diagrams/calibration_flow.svg) | 标定流程 |
| [cli_modes_flow.svg](diagrams/cli_modes_flow.svg) | CLI 模式流程 |
| [fitness_flow.svg](../bak/puppy/ac_fs32/doc/diagrams/fitness_flow.svg) | 历史健身模式流程（已归档） |
| [user_scenario.svg](diagrams/user_scenario.svg) | 用户场景 |
| [vision_algorithms.svg](diagrams/vision_algorithms.svg) | 视觉算法 |
| [workflow_engine.svg](diagrams/workflow_engine.svg) | 工作流引擎 |

---

## 🎬 演示物料

| 资源 | 说明 |
|------|------|
| `frontend/src/pages/showcase/` | 内嵌于前端的展示页（卧室巡检、产品效果） |
| `frontend/src/static/showcase/` | 演示静态资产（裁剪后短视频与音频） |
| [scripts/README.md](../scripts/README.md) | 演示物料生成脚本（TTS、PPT/PDF、artefact 重新生成） |
| `doc/智巡作品效果图/` | 项目作品集图集（架构图、产品形态、算法路线） |

---

## 🛠️ 工程化与协作

| 文档 | 说明 |
|------|------|
| [doc/TaskFlow.md](TaskFlow.md) | TaskFlow MCP 任务流程与 Git Flow 自动化 |
| [doc/GitWorkflow.md](GitWorkflow.md) | Git 分支模型与提交规范 |
| [CONTRIBUTING.md](../CONTRIBUTING.md) | 贡献指南 |
| [doc/HANDOVER.md](HANDOVER.md) | **项目交接文档**（新 owner / 接手者必读：当前状态、遗留事项、回滚预案） |

---

## 🗄️ 归档文档

### 已完成版本规划存档

位于 `doc/archive/releases/`，记录已完成实施的版本规划，供历史参考。

| 文档 | 说明 |
|------|------|
| [README.md](archive/releases/README.md) | 归档说明 |
| [system_upgrade_plan.md](archive/releases/system_upgrade_plan.md) | 系统升级计划 |
| [v1_2_1_polish.md](archive/releases/v1_2_1_polish.md) | v1.2.1 细节打磨 |
| [v1_3_0_improvement.md](archive/releases/v1_3_0_improvement.md) | v1.3.0 改进 |
| [v1_4_0_fitness_system.md](archive/releases/v1_4_0_fitness_system.md) | v1.4.0 健身系统 |
| [v1_5_0_llm_simplification.md](archive/releases/v1_5_0_llm_simplification.md) | v1.5.0 LLM 简化 |
| [v1_5_2_init_mode.md](archive/releases/v1_5_2_init_mode.md) | v1.5.2 初始化模式 |
| [v1_7_0_monitor_extension.md](archive/releases/v1_7_0_monitor_extension.md) | v1.7.0 监控扩展 |
| [v1_8_0_workflow_engine.md](archive/releases/v1_8_0_workflow_engine.md) | v1.8.0 工作流引擎 |

### 竞赛相关文档

位于 `doc/archive/competitions/`，包含竞赛申报材料与图表。

| 目录 | 说明 |
|------|------|
| [大创/](archive/competitions/大创/) | 大学生创新创业训练计划申报材料 |
| [小挑/](archive/competitions/小挑/) | "挑战杯" 竞赛商业计划书 |
| [images/](archive/competitions/images/) | 竞赛共用图片资源 |
