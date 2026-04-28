export interface PrimaryTabItem {
  key: 'today' | 'devices' | 'chat' | 'tasks' | 'me'
  label: string
  path: string
  icon: string
}

export const PRIMARY_TABS: PrimaryTabItem[] = [
  { key: 'today', label: '首页', path: '/pages/index/index', icon: 'calendar' },
  { key: 'devices', label: '设备', path: '/pages/devices/devices', icon: 'device' },
  { key: 'chat', label: '指令', path: '/pages/conversation/conversation', icon: 'message' },
  { key: 'tasks', label: '任务', path: '/pages/tasks/tasks', icon: 'clipboard' },
  { key: 'me', label: '我的', path: '/pages/settings/settings', icon: 'user' },
]

export function matchPrimaryTab(path: string): PrimaryTabItem {
  const normalized = path.startsWith('/') ? path : `/${path}`
  return PRIMARY_TABS.find(item => normalized === item.path || normalized.includes(item.path)) ?? PRIMARY_TABS[0]
}
