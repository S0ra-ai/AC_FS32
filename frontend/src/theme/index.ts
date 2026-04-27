/**
 * :brief 智巡 ZhiXun 主题切换工具
 * :desc 在 H5 上读写 document.documentElement[data-theme]，
 *       并通过 localStorage 持久化用户选择。
 *       Auto 模式下监听 prefers-color-scheme，跟随系统。
 *       小程序/App 端无 documentElement，相关 API 会安全降级。
 *
 * :author Copilot (DS-01)
 * :date 2026-04-30
 * :version 1.0.0
 */

import { ref, readonly, type Ref } from 'vue'

import { tokens } from './tokens'

export type ThemeMode = 'light' | 'dark'
export type ThemePreference = ThemeMode | 'auto'

const STORAGE_KEY = 'zhixun:theme'

// ----------------------------------------------------------------------------
// 内部工具
// ----------------------------------------------------------------------------

/** 是否在 H5（具备 DOM）环境 */
function hasDom(): boolean {
  return typeof document !== 'undefined' && !!document.documentElement
}

/** 读取系统当前是否偏好深色 */
function systemPrefersDark(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) {
    return false
  }
  return window.matchMedia('(prefers-color-scheme: dark)').matches
}

/** 安全读取 localStorage（失败返回 null） */
function readStoredPreference(): ThemePreference | null {
  try {
    if (typeof localStorage === 'undefined') return null
    const v = localStorage.getItem(STORAGE_KEY)
    if (v === 'light' || v === 'dark' || v === 'auto') return v
    return null
  } catch {
    return null
  }
}

/** 安全写入 localStorage */
function writeStoredPreference(mode: ThemePreference): void {
  try {
    if (typeof localStorage === 'undefined') return
    localStorage.setItem(STORAGE_KEY, mode)
  } catch {
    /* noop */
  }
}

// ----------------------------------------------------------------------------
// 全局响应式状态（模块单例）
// ----------------------------------------------------------------------------

const preferenceRef: Ref<ThemePreference> = ref<ThemePreference>('auto')
const effectiveRef: Ref<ThemeMode> = ref<ThemeMode>('light')

let mediaQuery: MediaQueryList | null = null
let mediaListener: ((e: MediaQueryListEvent) => void) | null = null

/** 计算实际生效的模式 */
function resolveEffective(pref: ThemePreference): ThemeMode {
  if (pref === 'auto') return systemPrefersDark() ? 'dark' : 'light'
  return pref
}

/** 写入 documentElement[data-theme] */
function writeDomAttribute(pref: ThemePreference): void {
  if (!hasDom()) return
  const root = document.documentElement
  if (pref === 'auto') {
    // auto 模式：移除 data-theme，让 @media (prefers-color-scheme) 接管
    root.removeAttribute('data-theme')
  } else {
    root.setAttribute('data-theme', pref)
  }
}

/** 启用/停用 prefers-color-scheme 监听（仅 auto 模式需要） */
function bindMediaListener(enable: boolean): void {
  if (typeof window === 'undefined' || !window.matchMedia) return

  if (enable) {
    if (mediaQuery && mediaListener) return // 已绑定
    mediaQuery = window.matchMedia('(prefers-color-scheme: dark)')
    mediaListener = (e: MediaQueryListEvent) => {
      // 仅在 auto 模式下响应
      if (preferenceRef.value === 'auto') {
        effectiveRef.value = e.matches ? 'dark' : 'light'
      }
    }
    if (typeof mediaQuery.addEventListener === 'function') {
      mediaQuery.addEventListener('change', mediaListener)
    } else if (typeof (mediaQuery as MediaQueryList).addListener === 'function') {
      // Safari < 14 兼容
      ;(mediaQuery as MediaQueryList).addListener(mediaListener)
    }
  } else {
    if (mediaQuery && mediaListener) {
      if (typeof mediaQuery.removeEventListener === 'function') {
        mediaQuery.removeEventListener('change', mediaListener)
      } else if (typeof (mediaQuery as MediaQueryList).removeListener === 'function') {
        ;(mediaQuery as MediaQueryList).removeListener(mediaListener)
      }
    }
    mediaQuery = null
    mediaListener = null
  }
}

// ----------------------------------------------------------------------------
// 公共 API
// ----------------------------------------------------------------------------

/**
 * 应用主题。会写入 DOM、更新响应式状态、持久化到 localStorage。
 * 入口建议在 App.vue onLaunch 调用：applyTheme(getThemePreference())。
 */
export function applyTheme(mode: ThemePreference): void {
  preferenceRef.value = mode
  effectiveRef.value = resolveEffective(mode)
  writeDomAttribute(mode)
  writeStoredPreference(mode)
  bindMediaListener(mode === 'auto')
}

/** 当前实际生效的模式（已解析 auto） */
export function getCurrentTheme(): ThemeMode {
  return effectiveRef.value
}

/** 用户选择的偏好（包含 auto） */
export function getThemePreference(): ThemePreference {
  // 优先返回内存状态；首次调用时回落到 localStorage
  const stored = readStoredPreference()
  if (stored !== null) return stored
  return preferenceRef.value
}

/**
 * Vue Composable：返回响应式状态与切换函数。
 * 用法：
 *   const { preference, current, setTheme } = useTheme()
 */
export function useTheme() {
  return {
    /** 用户选择（'light' | 'dark' | 'auto'，只读 ref） */
    preference: readonly(preferenceRef),
    /** 实际生效（'light' | 'dark'，只读 ref） */
    current: readonly(effectiveRef),
    /** 切换主题 */
    setTheme: (mode: ThemePreference) => applyTheme(mode),
  }
}

// ----------------------------------------------------------------------------
// 自动初始化（从 localStorage 恢复，未设置则默认 auto）
// ----------------------------------------------------------------------------

const initialPref = readStoredPreference() ?? 'auto'
preferenceRef.value = initialPref
effectiveRef.value = resolveEffective(initialPref)
// DOM 写入延后到 applyTheme（onLaunch）以避开 SSR；浏览器端立即同步一次：
if (hasDom()) {
  writeDomAttribute(initialPref)
  bindMediaListener(initialPref === 'auto')
}

// 重导出令牌，方便 `import { tokens } from '@/theme'`
export { tokens }
export * from './tokens'
