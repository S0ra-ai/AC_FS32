import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { applyTheme, getThemePreference, type ThemePreference } from '@/theme'
import { useAuthStore, type AuthUser } from './auth'

export type LayoutPreference = 'auto' | 'mobile' | 'desktop'
export type LocalePreference = 'zh-CN' | 'en-US'

export interface UserPreferences {
  theme: ThemePreference
  layout: LayoutPreference
  locale: LocalePreference
}

export interface ProfileSummary {
  id?: string
  username: string
  role: string
  displayName: string
}

const PREF_KEY = 'zhixun:me:preferences'

const defaultPreferences: UserPreferences = {
  theme: 'auto',
  layout: 'auto',
  locale: 'zh-CN',
}

function parsePreferences(value: unknown): UserPreferences {
  if (!value) return { ...defaultPreferences, theme: getThemePreference() }
  try {
    const raw = typeof value === 'string' ? JSON.parse(value) : value
    return {
      theme: raw?.theme === 'light' || raw?.theme === 'dark' || raw?.theme === 'auto' ? raw.theme : getThemePreference(),
      layout: raw?.layout === 'mobile' || raw?.layout === 'desktop' || raw?.layout === 'auto' ? raw.layout : 'auto',
      locale: raw?.locale === 'en-US' ? 'en-US' : 'zh-CN',
    }
  } catch (error) {
    console.warn('[MeStore] Failed to parse preferences:', error)
    return { ...defaultPreferences, theme: getThemePreference() }
  }
}

function profileFromUser(user: AuthUser | null): ProfileSummary {
  return {
    id: user?.id,
    username: user?.username || '未登录',
    role: user?.role || '-',
    displayName: user?.username || '未登录用户',
  }
}

export const useMeStore = defineStore('me', () => {
  const preferences = ref<UserPreferences>(parsePreferences(uni.getStorageSync(PREF_KEY)))
  const profileOverride = ref<Partial<ProfileSummary>>({})

  const auth = useAuthStore()
  const profileSummary = computed<ProfileSummary>(() => ({
    ...profileFromUser(auth.currentUser),
    ...profileOverride.value,
  }))
  const isDarkPreferred = computed(() => preferences.value.theme === 'dark')

  function persist(): void {
    uni.setStorageSync(PREF_KEY, JSON.stringify(preferences.value))
  }

  function loadPreferences(): void {
    preferences.value = parsePreferences(uni.getStorageSync(PREF_KEY))
    applyTheme(preferences.value.theme)
  }

  function setTheme(theme: ThemePreference): void {
    preferences.value.theme = theme
    applyTheme(theme)
    persist()
  }

  function setLayout(layout: LayoutPreference): void {
    preferences.value.layout = layout
    persist()
  }

  function setLocale(locale: LocalePreference): void {
    preferences.value.locale = locale
    persist()
  }

  function updateProfileSummary(profile: Partial<ProfileSummary>): void {
    profileOverride.value = { ...profileOverride.value, ...profile }
  }

  function resetPreferences(): void {
    preferences.value = { ...defaultPreferences }
    applyTheme(preferences.value.theme)
    persist()
  }

  return {
    preferences,
    profileOverride,
    profileSummary,
    isDarkPreferred,
    loadPreferences,
    setTheme,
    setLayout,
    setLocale,
    updateProfileSummary,
    resetPreferences,
  }
})
