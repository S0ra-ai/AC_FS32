# 已完成版本规划归档

> 本目录存放**已完成实施**的版本规划文档，仅供历史参考。
> 活跃规划仍保留在 `doc/idea/` 目录中。

## 文档索引

| 文件 | 版本 | 说明 |
|------|------|------|
| [system_upgrade_plan.md](system_upgrade_plan.md) | — | 通用平台 + 本地 AI + 云端通信的系统升级总体规划 |
| [v1_2_1_polish.md](v1_2_1_polish.md) | v1.2.1 | 系统收尾与前后端对接修复 |
| [v1_3_0_improvement.md](v1_3_0_improvement.md) | v1.3.0 | 功能完善与优化计划 |
| [v1_4_0_fitness_system.md](v1_4_0_fitness_system.md) | v1.4.0 | 健身互动系统 (青少年仰卧起坐计数 + 运动识别框架) |
| [v1_5_0_llm_simplification.md](v1_5_0_llm_simplification.md) | v1.5.0 | LLM 服务通用化 + 离线语音管道默认化 |
| [v1_5_2_init_mode.md](v1_5_2_init_mode.md) | v1.5.2 | `--init` 首次初始化模式 + Bug 修复 |
| [v1_7_0_monitor_extension.md](v1_7_0_monitor_extension.md) | v1.7.0 | 监控系统扩展与前端重设计 |
| [v1_8_0_workflow_engine.md](v1_8_0_workflow_engine.md) | v1.8.0 | 工作流引擎与监控系统增强 |
| [error_codes.md](error_codes.md) | — | 错误码表（统一错误码定义与分类） |
| [frontend_conversation.md](frontend_conversation.md) | v1.2.0 | 前端智能对话系统 |
| [preset_commands.md](preset_commands.md) | v1.2.0 | 预制指令集 |

## 归档标准

当版本规划中的全部任务完成并合入 `develop` 分支后，将规划文档从 `doc/idea/` 移入此目录。

## 版本留存策略

- 已完成实施的功能文档归档至本目录，作为历史参考保留。
- 文档保留 **N+2 个次版本**：例如当前版本为 v1.15.x 时，v1.13.x 及更早版本的归档文档可被清理。
- 仍有未完成阶段的活跃规划文档保留在 `doc/idea/` 目录中，不做归档。
