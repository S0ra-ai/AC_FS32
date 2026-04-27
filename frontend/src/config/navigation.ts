export interface PrimaryTabItem {
  key: 'today' | 'devices' | 'chat' | 'tasks' | 'me'
  label: string
  path: string
  icon: string
}

export const PRIMARY_TABS: PrimaryTabItem[] = [
  { key: 'today', label: 'Today', path: '/pages/index/index', icon: 'calendar' },
  { key: 'devices', label: 'Devices', path: '/pages/devices/devices', icon: 'device' },
  { key: 'chat', label: 'Chat', path: '/pages/conversation/conversation', icon: 'message' },
  { key: 'tasks', label: 'Tasks', path: '/pages/tasks/tasks', icon: 'clipboard' },
  { key: 'me', label: 'Me', path: '/pages/settings/settings', icon: 'user' },
]

export function matchPrimaryTab(path: string): PrimaryTabItem {
  const normalized = path.startsWith('/') ? path : `/${path}`
  return PRIMARY_TABS.find(item => normalized === item.path || normalized.includes(item.path)) ?? PRIMARY_TABS[0]
}
