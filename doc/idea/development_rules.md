# AC_FS32 开发铁律

> **版本**: 1.0  
> **创建**: 2026/03/19  
> **适用**: 所有开发者及 AI 编程助手

---

## 规则一：需求与计划留档

- 所有新需求、功能规划、设计方案 **必须** 写入 `doc/idea/` 目录
- 文件命名：`snake_case.md`，按功能模块或主题命名
- 每份文档需包含版本号和创建日期
- 任务状态变更需同步更新对应文档

## 规则二：变更记录

- 任何代码、配置、文档的变更 **必须** 在 `CHANGELOG` 中记录
- 遵循项目 CHANGELOG 格式：`:added` / `:changed` / `:fixed` / `:removed`
- 每个版本号对应一次有意义的变更集合
- Bugfix 使用 patch 版本号（如 1.1.1），功能使用 minor 版本号（如 1.2.0）

## 规则三：Git Flow 规范

- 所有开发在功能分支进行：`feature/*`、`fix/*`、`release/*`、`hotfix/*`
- 从 `develop` 创建分支，完成后用 `--no-ff` 合并回 `develop`
- 提交信息遵循 Conventional Commits（`feat:` / `fix:` / `docs:` / `refactor:`）
- 每次提交附加 `Co-authored-by` trailer
- 详细规范参见 `doc/idea/git_flow_development.md`

---

## 违反后果

不遵守以上规则的变更将被视为不合规，需要回退并重新提交。
