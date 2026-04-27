# 智巡 ZhiXun UI Guide

## 反馈层（DS-08）

前端统一采用 iOS Style 反馈层：

- **Toast/HUD**：通过 `frontend/src/components/Toast.vue` 挂载在 `App.vue`，业务代码统一使用 `@/utils/toast` 的 `successToast`、`errorToast`、`warningToast`、`infoToast`、`loadingToast`。
- **ErrorBoundary**：页面或复杂业务区块可用 `frontend/src/components/ErrorBoundary.vue` 包裹，展示重试/返回首页 fallback，同时记录错误并弹出一致错误提示。
- **Skeleton**：列表、卡片、Dashboard 加载态使用 `frontend/src/components/Skeleton.vue` 或 `_base/Skeleton.vue`，支持 `text`、`card`、`avatar`、`list`、`dashboard` 变体。
- **API 错误**：`frontend/src/api/request.ts` 保持抛出 `ApiError`；Store 捕获后应写入 `error` 状态或 `notifications`，不得静默吞错或返回假成功结果。

图标统一走 DS-03 `BaseIcon` / Lucide 图标映射，不使用 emoji 作为图标。
