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
| `src/core/` | 核心框架（EventBus、StateStore、HAL 等） |
| `src/sub/` | 子模块（所有业务逻辑） |
| `src/web/` | 监控前端（纯静态 HTML/JS） |
| `config/` | 运行时配置（JSON） |
| `doc/` | 开发文档 |

详见 [doc/SubmoduleDevelopment.md](doc/SubmoduleDevelopment.md) 了解完整架构。

> **注意**：`src/script/monitor.py` 已弃用，请勿维护。新的监控通过 MonitorAPI Web 界面 (http://localhost:9090) 进行。

---

## 2. Git 工作流

本项目采用 **Git Flow** 分支模型，详见 [doc/GitWorkflow.md](doc/GitWorkflow.md)。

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
- [ ] 更新 `CHANGELOG`

### 4.2 详细文档

- [子模块开发手册](doc/SubmoduleDevelopment.md)

---

## 5. 测试要求

- 测试脚本放在 `src/sub/test/` 目录
- 使用 `TestMainController` 模式模拟核心组件
- 硬件测试每步留 5 秒观察间隔
- 支持 Ctrl+C 安全中断

---

## 6. Pull Request 要求

1. PR 标题遵循 Conventional Commits 格式
2. 描述清楚变更内容和测试方法
3. 功能分支 → `develop`（Squash merge）
4. 确保不引入已知错误

---

## 7. Docker 开发工作流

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
- `dog` — 四足机器人

### 注意事项
- 硬件设备访问需要 `privileged: true`
- 配置文件通过 volume 挂载（只读）
- AI 模型不打入镜像，通过 volume 挂载
- `config/cloud_api.json` 包含 API 密钥，不提交 Git

---

## 8. 许可证

本项目采用 [MPL-2.0](LICENSE) 许可证。提交代码即表示你同意以相同许可证授权你的贡献。
