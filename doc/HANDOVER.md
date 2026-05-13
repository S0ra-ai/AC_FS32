# AC_FS32 项目交接文档

> **交接版本**：v0.7.11.8
> **交接日期**：2026-05-13
> **当前分支**：`develop @ 41b3beb` (已推 origin)
> **备份 tag**：`backup/before-cleanup-20260513` @ a1a5e29 (已推 origin)
> **仓库**：https://github.com/ZhuchenZhong/AC_FS32

本文档为 AC_FS32 项目的**正式交接说明**，覆盖：项目定位、当前状态、仓库结构、
开发流程、运行/构建/测试方法、文档地图、已知遗留事项、回滚预案与后续 owner
应当优先关注的事项。新接手者请先通读本文，再结合 `README.md` 与 `doc/INDEX.md`
深入各模块。

---

## §1 项目定位与一句话介绍

AC_FS32 是一个 **事件驱动、模块化、可热重载** 的智能机器人控制系统，
覆盖**车端 (树莓派/Linux)** + **后端 API** + **移动端 H5** + **运维监控** 四端。

核心能力：
- **车端实时控制**：HAL → MotorDriver/串口 → STM32；含 SLAM、定位、感知融合、
  避障、导航、语音交互（唤醒词/ASR/TTS/LLM Agent）、视觉跟踪、姿态识别
- **事件总线 + 状态存储 + 数据缓冲 + 流通道** 四件套作为模块解耦核心
- **HTTP/WebSocket Monitor**：FastAPI 实时遥测、远程操作、视频/音频流
- **TaskFlow** 作为开发工作流编排器（task / 分支 / CHANGELOG / Git Flow）

---

## §2 当前发布与版本快照

| 项 | 状态 |
|----|------|
| CHANGELOG 顶部版本 | **v0.7.11.10** (2026-05-13) — TaskFlow DSL 格式 |
| develop HEAD | `41b3beb docs(changelog): fill v0.7.11.8 commit hash` |
| 最近 work commit | `655a667 chore(repo): final handoff audit cleanup` |
| 远程同步 | `origin/develop @ 41b3beb`（已推送）|
| 工作树状态 | `git status` **完全干净** |
| 备份 tag | `backup/before-cleanup-20260513 @ a1a5e29` (origin pushed) |
| 历史 release tag | v1.33.0 / v1.26.0 / v1.25.* / v1.22.0 / v1.16.2 / ... |

> 注：v1.x 系列是历史 puppyfit/狗形态老版本；当前主线已重新基线到 v0.7.x（小车形态 + 全栈现代化）。

---

## §3 仓库目录结构（顶层）

```
AC_FS32/
├── src/                    # Python 源代码
│   ├── main.py             # 入口
│   ├── config.py           # 路径常量
│   ├── core/               # 核心框架（EventBus/StateStore/HAL/Monitor/...）
│   └── sub/                # 业务子模块（30 个，详见 §4）
├── frontend/               # H5 前端 (Vue 3 + Vite + uni-app)
├── config/                 # 41 个运行时 JSON 配置（详见 §5）
├── data/                   # 运行数据（gitignored）
├── logs/                   # 运行日志（gitignored）
├── doc/                    # 项目文档（详见 §8）
│   ├── INDEX.md            # 文档总入口
│   ├── TaskFlow.md         # TaskFlow 接入指南
│   ├── HANDOVER.md         # 本文件
│   ├── archive/            # 归档文档
│   │   ├── legacy_plan/    # 旧 .plan/*.md（19 篇 puppyfit 时代笔记）
│   │   ├── releases/       # 历史 release notes
│   │   └── competitions/   # 比赛交付物
│   ├── api/                # API 文档
│   └── 智巡作品效果图/     # 演示物料
├── scripts/                # 脚手架/部署脚本
├── bak/                    # 历史归档（gitignored 但部分历史已纳入版本控制）
├── .plan/                  # **TaskFlow 工作区**（仅 TaskFlow 内容）
│   ├── index.yaml
│   ├── preferences.yaml
│   ├── confirmed/          # 任务定义（task-001..task-009）
│   └── ideas/              # 候选想法
├── .github/                # GitHub workflow + Copilot 指令
├── .gitignore
├── CHANGELOG               # 倒序：最新在顶部
├── CONTRIBUTING.md
├── README.md
├── LICENSE                 # MPL-2.0
├── pyproject.toml          # Python 依赖（uv 管理）
└── uv.lock                 # 依赖锁定
```

> 重要：**`.plan/` 现在只放 TaskFlow 内容**，旧的 19 个规划 .md 已迁至
> `doc/archive/legacy_plan/`（v0.7.11.8 完成）。

---

## §4 子模块清单（`src/sub/`）

共 30 个业务子模块（按字母序）：

| 模块 | 用途 |
|------|------|
| autonomous_exploration | 自主探索 |
| calibration | 标定（IMU/相机/电机偏移） |
| common | 公共组件 |
| controller | 底盘控制（核心） |
| event_runtime | 事件运行时治理 |
| fall_detection | 摔倒检测 |
| hand_gesture | 手势识别 |
| interaction_manager | 交互管理 |
| lidar_controller | 激光雷达控制 |
| llm_agent | LLM Agent（多步推理） |
| llm_service | LLM 服务封装 |
| localization_fusion | 多源定位融合 |
| logger | 日志（最先初始化） |
| mqtt_client | MQTT 客户端 |
| nano_tracker | 轻量目标跟踪 |
| navigation | 导航 |
| object_tracking | 目标跟踪 |
| perception_fusion | 感知融合 |
| person_follower | 人体跟随 |
| plan_executor | 计划执行 |
| qr_detector | 二维码识别 |
| semantic_planner | 语义规划（自然语言→任务图） |
| slam | SLAM |
| telemetry_bridge | 遥测桥（车端→Monitor） |
| test | 测试脚本（不参与启动） |
| text_to_speech | 语音合成 |
| voice_recognition | 语音识别 |
| wakeup_word | 唤醒词 |
| ws_streamer | WebSocket 视频/音频流 |

模块启停由 `config/submodules.json` 管理（`enabled_modules` + `auto_start`）。

---

## §5 配置文件清单（`config/`）

41 个 JSON 配置（与子模块一一对应，加上几个全局配置）。每个文件应有 `_meta.version` 用于
ConfigManager 版本迁移。关键全局配置：

| 文件 | 用途 |
|------|------|
| `system.json` | 平台类型 (`platform.type`：0=测试 / 1=小车)、Monitor 开关 |
| `submodules.json` | 子模块注册与启用 |
| `hal.json` | 硬件抽象层（摄像头/麦克风/扬声器/电机串口） |
| `models.json` | AI 模型注册 |
| `runtime_profiles.json` | 运行时配置文件 |
| `simulation_runtime.json` | 仿真运行时 |
| `capability_manifest.json` | 车端能力清单 |
| `action_registry.json` | 动作注册表 |
| `workflows.json` | 工作流定义 |
| `cos.json` / `cloud_api.json` | 云存储/云 API |

> **凭据安全**：`config/cloud_api.json` 已在 `.gitignore`；`.pri-tools/` 含
> `SecretKey.csv` + `cos_config.json` 也已 gitignore，**未被 git 追踪**。

---

## §6 启动与运行

### 6.1 环境

- **Python**：3.10+（推荐 3.11）
- **包管理**：[uv](https://github.com/astral-sh/uv)（本项目唯一来源）
- **前端**：Node 18+ / pnpm 或 npm
- **OS**：Linux/ARM (生产) 或 Windows (开发/仿真)

### 6.2 安装依赖

```powershell
# Python
uv sync                          # 根据 pyproject.toml + uv.lock 安装

# 前端
cd frontend
npm install                      # 或 pnpm install
```

### 6.3 启动车端

```powershell
# 测试模式（Windows，不连真实硬件）
# 1) 编辑 config/system.json 设置 platform.type = 0
uv run python src/main.py
```

```bash
# 生产模式（Linux/ARM 小车）
# 1) 编辑 config/system.json 设置 platform.type = 1
# 2) 确保 /dev/rrc 串口存在
uv run python src/main.py
```

### 6.4 启动 Monitor

Monitor 由 `config/system.json` 的 `monitor.enabled=true` 自动随主程序启动，
默认端口见配置。访问 `http://<host>:<port>/` 即可。

### 6.5 启动前端

```powershell
cd frontend
npm run dev:h5                   # H5 开发
npm run build:h5                 # 生产构建（已验证通过 ✅）
npm run type-check               # 类型检查（**目前有 baseline Vue/tm-ui 错误**）
```

### 6.6 测试

```powershell
# 运行已知通过的回归测试
uv run pytest src/sub/test/test_localization_fusion_navigation_gate.py `
              src/sub/test/test_capability_action_registry.py -q
# 上次会话基线：48 passed
```

---

## §7 开发流程

### 7.1 Git Flow（强制）

| 分支 | 规则 |
|------|------|
| `main` | 生产；只接收 release/* 和 hotfix/* |
| `develop` | 开发主干；feature/* 合入此 |
| `feature/<scope>-<slug>` | 新功能 |
| `release/<version>` | 发布候选 |
| `hotfix/<slug>` | 紧急修复 |

完整规范见 `doc/GitWorkflow.md` 与 `CONTRIBUTING.md`。

### 7.2 TaskFlow（强烈推荐）

本项目通过 TaskFlow MCP 编排所有非琐碎任务。详见 **`doc/TaskFlow.md`**。
关键约束：

- 所有 TaskFlow 普通工具调用必须传 `project_id="ac_fs32"`
- **绝不**传 `plan_dir` / `project_dir`（仅诊断工具可用）
- **CHANGELOG 已迁移至 TaskFlow DSL 格式**（v0.7.11.10 起）：可调用 `record_changelog_entry` / `validate_changelog_format` / `validate_changelog_versions`
- 真实 7 位 commit hash 必须在提交后回填，先用 `(PENDING)` 占位
- 每次合入 `develop/main` 后需要补一条 CHANGELOG 条目记录目标分支
- v1.x 完整历史（1952 行 / 0.1.0 → 1.39.1）已归档至 `doc/changelog/v1/CHANGELOG`

### 7.3 Conventional Commits

```
<type>(<scope>): <subject>
```

type 集合：feat / fix / docs / refactor / perf / test / chore / style
scope 集合：core / controller / hal / monitor / tts / asr / wakeup / perception /
config / doc / deps / repo / changelog / branches / taskflow / 各子模块名

每个 commit 末尾追加 `Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>`。

### 7.4 CHANGELOG 维护流程（**关键**）

**格式**：TaskFlow DSL（UTF-8 无 BOM + CRLF）。文件结构：

```
'''
:project AC_FS32 - 智能机器人控制系统
:author k1d (https://github.com/ZhuchenZhong)
:desc 记录项目的重大变更和版本历史
:version 0.7.11.10
:last_update 2026/05/13
'''

:history
    X.Y.Z - YYYY/MM/DD (7位hash) [branch]
        :brief 一句话总结
        - <type>(<scope>): 详细变更描述
        - <type>(<scope>): 详细变更描述
            - 子项详情（12-space 缩进）
```

**新增条目流程：**

1. **优先**用 `record_changelog_entry(project_id="ac_fs32", ...)` 自动追加并校验
2. 或手工 prepend：在 `:history` 下方插入新 entry，用 4-space 起始缩进
3. 标题格式：`X.Y.Z - YYYY/MM/DD (PENDING) [branch]`（注意斜杠日期、不带 `v` 前缀）
4. `git add CHANGELOG <other>; git commit -m "..."` 拿到真实短哈希
5. 用 `(Get-Content CHANGELOG -Raw) -replace 'PENDING', '<7-char-hash>' | [IO.File]::WriteAllText(...)` 回填
6. 第二次提交：`docs(changelog): fill X.Y.Z commit hash <hash>`
7. 文件编码：**UTF-8 无 BOM + CRLF**；写入用 `[System.IO.File]::WriteAllText($path, $content, (New-Object System.Text.UTF8Encoding $false))`

**重复版本号会被拒绝**；docs/chore/style 类小修使用 4 段版本号（如 `0.7.11.10`）。

**v1.x 历史归档**：完整 v0.9.2 ~ v1.39.1（1952 行 DSL）保留在 `doc/changelog/v1/CHANGELOG`。主 CHANGELOG 仅维护 v0.7.x 起的 entry + 0.1.0 起源锚点。

---

## §8 文档地图

| 路径 | 用途 | 维护频率 |
|------|------|----------|
| `README.md` | 项目首屏 | 重大变更时 |
| `CONTRIBUTING.md` | 贡献指南、Git Flow、Issue 规范 | 流程变更时 |
| `CHANGELOG` | **倒序**：最新在顶部 | **每次提交** |
| `doc/INDEX.md` | 文档总入口（按角色路由） | 文档结构变更时 |
| `doc/HANDOVER.md` | 本文件 | 交接节点 |
| `doc/TaskFlow.md` | TaskFlow 接入与调用规范 | TaskFlow 升级时 |
| `doc/SubmoduleDevelopment.md` | 子模块开发完整手册 | 框架变更时 |
| `doc/GitWorkflow.md` | Git Flow 详解 | 流程变更时 |
| `doc/api/` | 后端/接口文档 | API 变更时 |
| `doc/archive/legacy_plan/` | 旧规划 .md（参考用，不维护） | — |
| `doc/archive/releases/` | 历史 release notes | — |
| `doc/archive/competitions/` | 比赛交付物 | — |
| `doc/智巡作品效果图/` | 演示与宣传物料 | — |
| `.plan/index.yaml` | TaskFlow 全局任务索引 | TaskFlow 自动维护 |
| `.plan/confirmed/*.yaml` | TaskFlow 任务定义与状态 | TaskFlow 自动维护 |

---

## §9 本会话完成的 9 个 TaskFlow 任务

全部位于 `.plan/confirmed/`，状态均为 **done**：

| ID | 标题 | 主要产出 |
|----|------|----------|
| task-001 | repo-cleanup-baseline | 创建备份 tag、统计基线 |
| task-002 | taskflow-onboarding-commit | TaskFlow 接入并首提交 |
| task-003 | archive-legacy-docs | `docs/api/` → `doc/api/` 合并 |
| task-004 | purge-empty-and-temp | 清空目录与临时文件清理 |
| task-005 | relocate-showcase-assets | 演示物料归档 |
| task-006 | merge-home-charts-to-develop | feature/zhixun-home-charts 合入 develop |
| task-007 | doc-sync | 同步 README/CONTRIBUTING/INDEX，新增 doc/TaskFlow.md |
| task-008 | branch-prune | 清理 18 本地 + 7 远程 cherry-empty 分支 |
| task-009 | final-validation | 最终验证 |

外加交接审计追加：

- v0.7.11.8 (655a667) **chore(repo): final handoff audit cleanup**
  - .plan 19 篇旧 .md → doc/archive/legacy_plan/
  - .playwright-mcp 17 旧快照 untrack + gitignore
  - .worktrees 删除 + gitignore
  - CHANGELOG v0.7.11.7 commit hash 修正

---

## §10 ⚠️ 已知遗留与后续 owner 应优先处理事项

### 10.1 高优先级

1. **19 个保留的 `feature/*` 分支 + `chore/doc-01-cleanup`**
   - 状态：cherry-非空（可能是 squash-merge 后未删除）
   - 风险：占据分支列表噪音、可能误用
   - 建议动作：逐个 `git log feature/X ^develop` 人工复核，确认 squash-merged 后删除
   - 受影响分支前缀：`feature/res-04-systemd`、`feature/zhixun-be-03..06`、
     `feature/zhixun-ds-01..03`、`feature/zhixun-ds-06-pinia-stores-clean`、
     `feature/zhixun-ds-07/08`、`feature/zhixun-res-02-liveness/03/07-11`

2. **`pi` 远程 SSH 不通**
   - 现象：`git fetch --all` 报 `could not fetch pi`
   - 影响：仅警告，不影响功能
   - 建议动作：如不再使用，`git remote rm pi`；
     或保留则 `git config remote.pi.skipFetchAll true`

3. **`bak/` 历史归档中 81 个文件被 git 跟踪**
   - 原因：`bak/` 后加入 gitignore，旧 add 残留
   - 受影响：`bak/frontend-docs-v1.34/`、`bak/screenshots-v1.34/`、`bak/puppy/`、
     `bak/root-docs-v1.34/`、`bak/backend-fitness-v1.34/`、`bak/backend-teacher-v1.34/`
   - 决策：当前**保留**（保留历史可追溯）；如要瘦身执行 `git rm --cached -r bak/<dir>` 后 commit

### 10.2 中优先级

4. **frontend `npm run type-check` baseline 错误**
   - 现象：known Vue/tm-ui 类型错误，**不阻塞构建**
   - 影响：构建 OK (`npm run build:h5` ✅)，但 IDE 红波浪
   - 建议：升级 tm-ui 或在 CI 中暂用 `--noEmit` + 排除该列表

5. **sass legacy-js-api 弃用警告**
   - 现象：构建过程报 `legacy-js-api` 弃用警告
   - 风险：**Dart Sass 2.0.0 会破坏构建**
   - 建议：择机迁移到 modern API（`sass-embedded` + 重写 `@use` 语法）

### 10.3 低优先级

6. **CHANGELOG 历史条目格式参差**：v0.7.11 之前的早期条目混合中英、混合时间格式；
   不影响新条目，按需逐步规范

7. **`.plan/confirmed/` 中 task-001..009 已全部 done**：未来可考虑迁移到
   `.plan/archive/`（如 TaskFlow 支持），保持 confirmed/ 只放活跃任务

---

## §11 回滚预案

### 11.1 整体回滚到本次清理前

```powershell
# 备份 tag 已推到 origin，安全可用
git checkout backup/before-cleanup-20260513
git checkout -b rollback/<reason>
git push origin rollback/<reason>
```

或硬重置 develop（**危险**，需团队同意）：

```powershell
git checkout develop
git reset --hard backup/before-cleanup-20260513
git push --force-with-lease origin develop
```

### 11.2 单文件回滚（举例：找回某 .plan/*.md）

```powershell
git show backup/before-cleanup-20260513:.plan/04-text2action-migration.md > recovered.md
# 或直接打开 doc/archive/legacy_plan/04-text2action-migration.md
```

### 11.3 找回 .playwright-mcp 历史快照

```powershell
git show backup/before-cleanup-20260513:.playwright-mcp/page-2026-04-27T00-12-57-491Z.yml
```

---

## §12 下一步建议（针对新 owner）

按推荐顺序：

1. **熟悉框架**：通读 `doc/SubmoduleDevelopment.md`，跑通 `src/sub/test/` 一个测试
2. **跑通本地启动**：先 Windows 测试模式（`platform.type=0`），再 Linux 真车
3. **熟悉 TaskFlow**：通读 `doc/TaskFlow.md`，做一个简单 task 试手
4. **处理 §10.1 三项遗留**：分支清理、pi 远程、bak 历史
5. **建立 CI**：当前未发现 GitHub Actions 工作流（仅 `.github/copilot-instructions.md`），
   可补一个：`uv sync` + `uv run pytest src/sub/test/test_*.py` + `npm run build:h5`
6. **frontend type-check 修复**：解决 baseline 错误，让 type-check 进入 CI 门禁

---

## §13 常用命令速查

```powershell
# 状态
git status                                              # 工作树状态
git log --oneline -10                                   # 最近 10 提交
git branch -a                                           # 所有分支

# TaskFlow（在 MCP 客户端中）
list_registered_projects()                              # 列项目
get_runtime_info(project_id="ac_fs32")                  # 验证绑定
list_tasks(project_id="ac_fs32")                        # 列任务

# 测试
uv run pytest src/sub/test/test_localization_fusion_navigation_gate.py -v
uv run pytest src/sub/test/test_capability_action_registry.py -v

# 前端
cd frontend; npm run build:h5

# 主程序
uv run python src/main.py

# CHANGELOG 查看
Get-Content CHANGELOG -TotalCount 50

# 备份验证
git tag --list 'backup/*'
git log backup/before-cleanup-20260513 --oneline -1
```

---

## §14 联系与参考

- 仓库：https://github.com/ZhuchenZhong/AC_FS32
- 历史 owner：见 git log + `.plan/preferences.yaml`
- 本次交接执行者：GitHub Copilot CLI (Claude Opus 4.7) @ 2026-05-13
- 本次会话产生的相关 commit：`655a667`、`41b3beb`、`311387c`、`c57a303`、`18e5593`、
  `4a1a0c0`、`87e9dcd`、`4a2eec3`

---

**交接确认清单**（新 owner 验收时勾选）：

- [ ] 拉取最新 develop 并验证 `git log -1` = `41b3beb`
- [ ] `git status` 干净
- [ ] `uv sync` 成功
- [ ] `uv run python src/main.py` (测试模式) 启动成功
- [ ] `cd frontend; npm install; npm run build:h5` 成功
- [ ] 通读本文档与 `doc/INDEX.md`、`doc/TaskFlow.md`、`doc/SubmoduleDevelopment.md`
- [ ] 备份 tag `backup/before-cleanup-20260513` 可见

— END —
