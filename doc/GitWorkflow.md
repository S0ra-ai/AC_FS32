# AC_FS32 Git 工作流规范

> 本文档定义项目的 Git 分支策略、Issue 关系、提交规范和版本管理规则。

---

## 1. 分支模型 — Git Flow

项目采用 Git Flow 分支模型，所有分支均有明确的创建来源和合并目标。

### 1.1 长期分支

| 分支 | 说明 | 保护规则 |
|------|------|----------|
| `main` | 生产分支，始终可部署 | 禁止直接推送，仅通过 PR 合入 |
| `develop` | 开发主干，集成最新特性 | 日常开发基准 |

### 1.2 临时分支

| 分支类型 | 创建自 | 合并到 | 用途 |
|----------|--------|--------|------|
| `feature/*` | `develop` | `develop` | 新功能开发 |
| `release/*` | `develop` | `main` + `develop` | 发布准备（版本号、文档、测试） |
| `hotfix/*` | `main` | `main` + `develop` | 紧急线上修复 |

### 1.3 分支命名规范

```
feature/controller-motion        # 功能：底盘运动控制
feature/monitor-fastapi          # 功能：FastAPI 监控服务
feature/tts-edge-support         # 功能：TTS Edge 支持
hotfix/websocket-crash           # 热修复：WebSocket 崩溃
hotfix/serial-timeout            # 热修复：串口超时
release/0.5.0                    # 发布：v0.5.0
```

**规则**：
- 全小写，单词之间用 `-` 连接
- 简短且描述性，不超过 3-4 个单词
- 不使用个人名字或日期

---

## 2. 工作流程

### 2.1 功能开发

```bash
# 1. 从 develop 创建功能分支
git checkout develop
git pull origin develop
git checkout -b feature/your-feature

# 2. 开发、提交（遵循 Conventional Commits）
git add .
git commit -m "feat(scope): 功能描述"

# 3. 推送并创建 PR → develop
git push origin feature/your-feature
# 在 GitHub 上创建 Pull Request: feature/your-feature → develop

# 4. 合并后清理
git checkout develop
git pull origin develop
git branch -d feature/your-feature
```

### 2.2 发布流程

```bash
# 1. 从 develop 创建发布分支
git checkout -b release/X.Y.Z develop

# 2. 更新版本号、CHANGELOG、最终测试
# 编辑 CHANGELOG, README.md 等

# 3. 合并到 main 并打标签
git checkout main
git merge --no-ff release/X.Y.Z
git tag -a vX.Y.Z -m "Release vX.Y.Z"

# 4. 回合到 develop
git checkout develop
git merge --no-ff release/X.Y.Z

# 5. 清理
git branch -d release/X.Y.Z
git push origin main develop --tags
```

### 2.3 紧急修复

```bash
# 1. 从 main 创建修复分支
git checkout -b hotfix/bug-description main

# 2. 修复并提交
git commit -m "fix(scope): 修复描述"

# 3. 合并到 main 并打标签
git checkout main
git merge --no-ff hotfix/bug-description
git tag -a vX.Y.Z -m "Hotfix vX.Y.Z"

# 4. 回合到 develop
git checkout develop
git merge --no-ff hotfix/bug-description

# 5. 清理
git branch -d hotfix/bug-description
```

### 2.4 Issue 拆分与文档同步

- 拆分任务时，必须使用 GitHub 原生父子 Issue / Sub-issue 关系建立层级
- `#123`、`refs #123`、`Closes #123`、任务清单链接、评论互相引用只用于说明或关闭关联，不用于代替父子关系本身
- 当变更影响功能行为、配置、接口、部署方式或开发流程时，应在同一 PR 中同步更新相关文档（如 `README.md`、`doc/`、模块 README、`CONTRIBUTING.md`）
- 默认交付标准是：改动已在对应分支形成提交，并已推送到远端 `origin`；仅本地未提交/未推送的工作不视为完成

---

## 3. Conventional Commits 规范

### 3.1 格式

```
<type>(<scope>): <subject>

[optional body]

[optional footer]
```

- **subject**：祈使句，首字母不大写，末尾不加句号，中文亦可
- **body**：解释 _为什么_ 做这个变更（可选）
- **footer**：`BREAKING CHANGE:` 或关联 Issue（可选）

### 3.2 Type 对照表

| Type | 含义 | 示例 |
|------|------|------|
| `feat` | 新功能 | `feat(controller): 添加定时运动支持` |
| `fix` | Bug 修复 | `fix(hal): 修复串口超时处理` |
| `docs` | 仅文档变更 | `docs(readme): 更新项目结构` |
| `refactor` | 重构（无功能变化） | `refactor(event): 优化事件分发性能` |
| `perf` | 性能优化 | `perf(stream): 减少帧拷贝` |
| `test` | 测试相关 | `test(controller): 添加外设验证脚本` |
| `chore` | 构建/工具/依赖 | `chore(deps): 更新 fastapi 版本` |
| `style` | 格式/注释（无逻辑变化） | `style(core): 统一注释风格` |
| `ci` | CI/CD 配置 | `ci: 添加 GitHub Actions 流水线` |

### 3.3 Scope 列表

| Scope | 对应目录/模块 |
|-------|---------------|
| `core` | `src/core/` 核心框架 |
| `controller` | `src/sub/controller/` 底盘控制 |
| `hal` | `src/core/hal/` 硬件抽象层 |
| `monitor` | `src/core/MonitorAPI.py` + `src/web/` |
| `tts` | `src/sub/text_to_speech/` |
| `asr` | `src/sub/voice_recognition/` |
| `wakeup` | `src/sub/wakeup_word/` |
| `perception` | `src/sub/perception_fusion/` |
| `config` | `config/*.json` |
| `doc` | `doc/` + `README.md` |
| `deps` | `pyproject.toml` 依赖 |

### 3.4 示例

```
feat(controller): 添加蜂鸣器和 LED 外设控制

通过 BuzzerEvent 和 LEDEvent 实现对 STM32 板载外设的事件驱动控制。
新增 6 个事件类型和对应的 handler。

Closes #12
```

```
fix(hal): 修复电池电压读取返回 None 的问题

enable_reception 未在初始化时调用，导致传感器数据无法接收。

BREAKING CHANGE: MotorDriver.initialize() 现在自动调用 enable_reception(True)
```

---

## 4. 版本号 — 语义化版本 (SemVer)

格式：`MAJOR.MINOR.PATCH` / `MAJOR.MINOR.PATCH.SUB`

| 变更类型 | 版本号递增 | 示例 |
|----------|------------|------|
| 不兼容的 API 变更 | MAJOR | `1.0.0 → 2.0.0` |
| 向后兼容的新功能 | MINOR | `0.4.0 → 0.5.0` |
| 向后兼容的 Bug 修复 | PATCH | `0.5.0 → 0.5.1` |
| 小修（文档微调、元数据、格式） | SUB | `1.27.0 → 1.27.0.1` |

### 4.1 四段式小修版本 (`X.Y.Z.N`)

对于不影响功能行为的小幅修改（CHANGELOG 格式调整、文档拼写修正、README 徽章更新、配置微调等），使用第四段子版本号：

```
1.27.0.1    # CHANGELOG 添加 commit hash
1.27.0.2    # CHANGELOG 添加分支标记
```

**适用场景**：文档微调、元数据变更、格式修正、徽章/注释更新
**不适用**：新功能、Bug 修复、API 变更（这些使用 `X.Y.Z` 正式版本）

### 4.2 Hotfix 版本后缀

Hotfix 分支修复不新增完整版本号，使用后缀标记：

```
hotfix/cos-config-1.26.0    # 分支命名：描述-基准版本
1.26.0-hotfix1              # CHANGELOG 版本号（如需标记）
```

### 4.3 Tag 规则

- 格式：`vMAJOR.MINOR.PATCH`（如 `v0.5.0`）
- 仅在 `main` 分支上打 tag
- 使用 annotated tag：`git tag -a v0.5.0 -m "Release v0.5.0"`

### 4.4 预发布版本

- `0.x.y`：初始开发阶段，API 可能变化
- 达到 `1.0.0` 后即表示公共 API 稳定

### 4.5 CHANGELOG 版本行格式

```
VERSION - DATE (COMMIT_HASH) [BRANCH]
1.27.0 - 2026/03/22 (3a7ab8d) [develop]
1.26.0 - 2026/03/22 (7083f97) [main]
```

- `COMMIT_HASH`：7 位短哈希，对应该版本的主要提交
- `[BRANCH]`：`[main]` 表示已合入生产分支，`[develop]` 表示仅在开发分支
- 尚未形成真实提交前，不得在 `CHANGELOG` 中伪造 `COMMIT_HASH`；应在提交后回填真实短哈希
- 如果某条变更先记录在 `feature/*`、`hotfix/*` 或 `release/*` 分支上，后续合并回 `develop` / `main` 后，必须再补一条目标分支记录，明确“已合入 develop/main”；该记录使用真实 merge/squash commit hash 与目标分支标记

---

## 5. Pull Request 规范

### 5.1 PR 标题

遵循 Conventional Commits 格式：
```
feat(controller): 添加定时运动和外设控制
```

### 5.2 PR 描述模板

```markdown
## 变更说明
简述本 PR 做了什么。

## 变更类型
- [ ] feat: 新功能
- [ ] fix: Bug 修复
- [ ] docs: 文档
- [ ] refactor: 重构
- [ ] test: 测试

## 测试验证
描述如何验证此变更。

## 关联 Issue
Closes #XX
```

> 说明：`Closes #XX` 用于关闭或关联议题，不用于代替父子 Issue / Sub-issue 关系。

### 5.3 合并策略

- `feature → develop`：Squash merge（合并为单个提交）
- `release → main`：Merge commit（保留完整历史）
- `hotfix → main/develop`：Merge commit

---

## 6. 项目分支规划

各版本的具体分支规划（功能分支名称、并行策略等）记录在对应的版本规划文档中：

- 历史版本规划参见 [`doc/archive/releases/`](archive/releases/README.md)
- 活跃版本规划参见 [`doc/idea/`](idea/) 中相应文档

**规划流程**：
1. 在 `doc/idea/` 中编写版本规划，列出各功能分支
2. 按照 §2 工作流程开发各分支
3. 版本发布后，将规划文档归档至 `doc/archive/releases/`

---

## 7. CHANGELOG 维护

### 7.1 格式

```
## [X.Y.Z] - YYYY-MM-DD

### Added（新增）
- 功能描述

### Changed（变更）
- 变更描述

### Fixed（修复）
- 修复描述

### Removed（移除）
- 移除描述
```

### 7.2 规则

- 每个版本一个条目，按倒序排列（最新在前）
- 使用 `## [Unreleased]` 记录开发中的变更
- 发布时将 `[Unreleased]` 替换为版本号和日期
- 版本标题行按 §4.5 追加 `COMMIT_HASH` 与 `[BRANCH]`
- 功能分支完成并合回 `develop` 后，要在 `CHANGELOG` 中增加或补齐一条 `[develop]` 标记，不能只停留在 `feature/*` 记录
