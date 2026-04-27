export { authApi } from './modules/auth'
export { deviceApi } from './modules/device'
export { systemApi } from './modules/system'
export { conversationApi, createConversationWs } from './modules/conversation'
export { mapApi } from './modules/map'
export { adminApi } from './modules/admin'
export { achievementApi } from './modules/achievement'

// BE-01: fitness/teacher 模块已弃用（v1.35），从 _deprecated 重新导出以保持现有页面可编译
// 后续 PG-01~12 重写页面后将移除以下导出
export { fitnessApi } from './_deprecated/fitness'
export { teacherApi } from './_deprecated/teacher'
