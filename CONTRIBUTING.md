# 贡献指南

感谢你对 AC_FS32 项目的关注！本文档介绍如何参与贡献。

---

## 1. 开发环境搭建

### 1.1 前置要求

- Python 3.11
- Git
- [uv](https://github.com/astral-sh/uv) 包管理器
- 推荐 VS Code + Python 扩展

### 1.2 快速开始

```bash
# 克隆仓库
git clone <repo-url>
cd AC_FS32

# 安装依赖
uv sync

# 切换到开发分支
git checkout develop

# 运行系统
uv run python src/main.py
```

### 1.3 项目结构速览

| 目录 | 职责 |
|------|------|
| `src/core/` | 核心框架（EventBus、StateStore、HAL、MonitorAPI 等） |
| `src/sub/` | 子模块（所有业务逻辑） |
| `config/` | 运行时配置（JSON） |
| `backend/` | Web 后端（FastAPI + SQLite） |
| `frontend/` | 用户前端（UniApp + Vue3） |
| `doc/` | 开发文档 |

详见 [doc/SubmoduleDevelopment.md](doc/SubmoduleDevelopment.md) 了解完整架构。

> **监控系统**：通过 `MonitorAPI` Web 界面 (http://localhost:9090) 进行实时监控，详见 [doc/MONITOR_API.md](doc/MONITOR_API.md)。

---

## 2. Git 工作流

本项目采用 **Git Flow** 分支模型，详见 [doc/GitWorkflow.md](doc/GitWorkflow.md)。

> 💡 **推荐通过 TaskFlow MCP 自动化执行 Git Flow**：项目已绑定 `project_id="ac_fs32"`，所有任务、分支、合并、CHANGELOG 标记建议走 TaskFlow 工具链，详见 [doc/TaskFlow.md](doc/TaskFlow.md)。手工 `git` 操作仍然可用，但需要遵守相同的规范。

### 快速流程

```bash
# 1. 从 develop 创建功能分支
git checkout -b feature/your-feature develop

# 2. 开发并提交（遵循 Conventional Commits）
git commit -m "feat(scope): 功能描述"

# 3. 推送并创建 PR → develop
git push origin feature/your-feature
```

### 提交规范

使用 [Conventional Commits](https://www.conventionalcommits.org/) 格式：

```
<type>(<scope>): <subject>
```

常用 type：`feat` | `fix` | `docs` | `refactor` | `test` | `chore`

常用 scope：`core` | `controller` | `hal` | `monitor` | `tts` | `asr` | `config` | `doc` | `deps`

### Issue 与文档同步

- 任务编排建议通过 TaskFlow（`project_id="ac_fs32"`）完成，所有任务落到 `.plan/confirmed/` 并按 step 状态机推进；详见 [doc/TaskFlow.md](doc/TaskFlow.md)
- 任务拆分时，使用 GitHub 原生父子 Issue / Sub-issue 关系；不要用正文中的 `#123`、`Closes #123`、任务清单链接或评论引用代替层级关系
- 当变更影响功能行为、配置、接口、部署方式或开发流程时，在同一轮变更中同步更新相关文档（如 `README.md`、`doc/`、模块 README、`CONTRIBUTING.md`）
- 更新 `CHANGELOG` 时，版本标题行需包含日期、7 位短 `commit hash` 和分支标记；如果当前改动尚未形成真实提交，不要先写假的 hash，提交后再回填
- 如果某条变更先写在 `feature/*` 分支上，后续合并回 `develop` 后还要在 `CHANGELOG` 补一条 `[develop]` 标记，明确该功能线已完成回合
- 交付默认以 Git 变更为准：在对应分支完成修改后，自行提交并推送到远端 `origin`，不要只停留在本地工作区

---

## 3. 编码规范摘要

### 3.1 命名

- 目录/文件：`snake_case`（如 `voice_recognition/`）
- 类名：`CamelCase`（如 `ChassisController`）
- 事件类：以 `Event` 结尾（如 `ChassisMoveEvent`）
- 状态键：`module.feature.property`（如 `chassis.current_linear_speed`）

### 3.2 注释风格

```python
'''
:brief 函数功能简述
:param name: 参数说明
:return 返回值说明
'''
```

### 3.3 错误处理

- 不跨模块 `raise` 异常
- 使用 `self.handle_error(e, fatal=True/False)` 发布错误事件

### 3.4 AI 编程规范

面向 AI 助手的完整编码规范参见 [.github/copilot-instructions.md](.github/copilot-instructions.md)。

---

## 4. 子模块开发

### 4.1 Checklist

- [ ] 创建目录 `src/sub/module_name/`
- [ ] 实现主类 `__init__.py`（继承 `SubModule`）
- [ ] 定义事件 `events.py`（可选）
- [ ] 定义状态键 `states.py`（可选）
- [ ] 创建配置 `config/module_name.json`（可选）
- [ ] 注册模块 `config/submodules.json`
- [ ] 编写测试 `src/sub/test/test_module_name.py`
- [ ] 同步更新受影响文档与 `CHANGELOG`

### 4.2 详细文档

- [子模块开发手册](doc/SubmoduleDevelopment.md)

---

## 5. 测试要求

- 集成测试通过 `--test` 参数触发，由 `src/test_runner.py` 执行
- 使用真实 `MainController` 实例，通过事件注入验证系统联通性
- TTS 语音播报测试进度和结果

---

## 5. CLI 测试模式开发

### 5.1 测试架构

测试模式 (`main.py --test`) 采用**事件注入集成测试**方式，发布真实事件验证全链路联通性。

**6 个测试阶段**：

| 阶段 | 内容 | quick 模式 |
|------|------|-----------|
| Phase 1: 系统自检 | 核心组件 / HAL / 子模块 / 平台 | ✅ 包含 |
| Phase 2: 事件总线 | pub/sub / 继承 / 取消订阅 / 字段 | ✅ 包含 |
| Phase 3: 核心模块 | TTS / ASR / 底盘 / MQTT 等 | ✅ 包含 |
| Phase 4: 硬件外设 | 蜂鸣器 / LED / RGB / OLED | ❌ 仅 full |
| Phase 5: 错误恢复 | 错误事件 / 急停+恢复 / 稳定性 | ❌ 仅 full |
| Phase 6: 工作流 | WorkflowEngine 状态与路由 | ❌ 仅 full |

### 5.2 添加新测试用例

在 `src/test_runner.py` 的对应 Phase 方法中添加测试：

```python
# 在 _phase3_module_tests() 中添加
result = self._test_with_event(
    "your_module",
    YourModuleEvent(param=value),
    expected_response=YourResponseEvent,
    timeout=5.0
)
self._results.append(result)
```

### 5.3 调试模式 (`--debug`)

```bash
uv run python src/main.py --debug
```

自动启用 Monitor 监控服务（无视 `system.json` 中的 `monitor.enabled` 配置），
方便开发时通过 `http://localhost:9090` 实时查看事件流和系统状态。

### 5.4 测试注意事项

- 测试结果以 `TestResult` / `PhaseResult` 数据类结构化存储
- 退出码：`0` = 全部通过，`1` = 存在失败
- 支持 Ctrl+C 安全中断

---

## 6. 监控 API 扩展开发

### 6.1 添加新的 REST 端点

在 `src/core/MonitorAPI.py` 的 `MonitorAPI.setup_routes()` 方法中添加：

```python
@self.app.get("/api/your_endpoint")
async def your_endpoint():
    return {"data": self._collect_your_data()}
```

### 6.2 监控前端

监控 Web 前端已内嵌于 `MonitorAPI`，通过 `http://localhost:9090` 直接访问。

用户端前端位于 `frontend/`（UniApp + Vue3），详见 [frontend/README.md](frontend/README.md)。

### 6.3 WebSocket 事件扩展

Monitor 通过 WebSocket `/ws` 推送所有 EventBus 事件。如需推送自定义数据：

```python
# 在你的子模块中发布事件即可，Monitor 会自动捕获并推送
self._event_bus.publish(YourCustomEvent(data=...))
```

---

## 7. Pull Request 要求

1. PR 标题遵循 Conventional Commits 格式
2. 描述清楚变更内容和测试方法
3. 功能分支 → `develop`（Squash merge）
4. 若变更影响使用方式/配置/API/流程，同步更新相关文档与 `CHANGELOG`
5. 提交完成后推送到远端 `origin`
6. 确保不引入已知错误

---

## 8. Docker 开发工作流

### 本地构建与运行
```bash
# 构建镜像
docker compose build

# 启动（前台，查看日志）
docker compose up

# 后台启动
docker compose up -d

# 查看日志
docker compose logs -f ac_fs32

# 停止
docker compose down
```

### 环境变量
通过 `AC_FS32_PLATFORM` 环境变量设置平台类型（优先于配置文件）：
- `test` — 测试模式（无硬件）
- `car` — 小车（Ackermann 底盘）
- 历史 `dog` 平台代码已迁入 `bak/puppy/ac_fs32/`，当前活跃平台仅 `car` / `test`

### 注意事项
- 硬件设备访问需要 `privileged: true`
- 配置文件通过 volume 挂载（只读）
- AI 模型不打入镜像，通过 volume 挂载
- `config/cloud_api.json` 包含 API 密钥，不提交 Git

---

## 9. 文档落地约束

为避免 AI 助手在仓库根 / `frontend/` / `backend/` 等源码目录堆积一次性交付报告，请遵守：

- **禁止**在 `frontend/`、`frontend/src/components/_base/`、`backend/` 或仓库根新增以下文件名模式：
  - `*_DELIVERY*.md` / `*_DELIVERY_REPORT.md` / `*_DELIVERY_CHECKLIST.md`
  - `*_VERIFICATION*.md` / `*.verification.md` / `*.spec.md`
  - `*_COMPLETION*.md` / `*COMPLETION_REPORT.md` / `*COMPLETION_SUMMARY.md`
  - `SKELETON_*.md` / `SKELETON_*.txt`
  - `*_QUICK_REFERENCE.md` / `*_INTEGRATION_GUIDE.md` / `*_INTEGRATION_TIPS.md`
  - `*_IMPLEMENTATION_SUMMARY.md` / `IMPLEMENTATION_SUMMARY.md`
  - `OVERVIEW.md` / `CHECKLIST.md` / `DELIVERY.md` / `QUICK_START.md`（仓库根与源码目录）
  - `test-*.md` / `*-test.md` 等临时验证笔记
- **任何长期文档**请进 `doc/` 目录（按主题分册，如 `doc/UI_GUIDE.md`、`doc/DEPLOYMENT.md`），不要散落在源码目录。
- **运行截图 / 调试快照**请放 `doc/images/`（长期）或 `bak/screenshots/<version>/`（临时归档）；**禁止**在仓库根目录新增 `*.png`。
- **README 类文档**仅允许：仓库根 `README.md`、`frontend/README.md`、`backend/README.md`、`doc/**/README.md`、`bak/**/README.md` 与各子模块目录顶层 `README.md`。
- 历史 AI 过程性文档已统一归档至 `bak/frontend-docs-v1.34/` 与 `bak/root-docs-v1.34/`，临时截图归档至 `bak/screenshots-v1.34/`，请勿恢复到原位。

PR review 时如发现违反上述模式的新增文件，应要求迁移到 `doc/` 或拒绝合并。

---

## 10. 许可证

本项目采用 [MPL-2.0](LICENSE) 许可证。提交代码即表示你同意以相同许可证授权你的贡献。
