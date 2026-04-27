import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { authApi, type LoginParams, type LoginResult } from '@/api'
import { useNotificationsStore } from './notifications'

export interface AuthUser {
  id?: string
  username: string
  role: string
}

export interface JwtPayload {
  sub?: string
  username?: string
  role?: string
  exp?: number
}

const TOKEN_KEY = 'token'
const USER_KEY = 'user'

function getErrorMessage(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback
}

function parseStoredUser(value: unknown): AuthUser | null {
  if (!value) return null
  try {
    const parsed = typeof value === 'string' ? JSON.parse(value) : value
    if (parsed && typeof parsed.username === 'string' && typeof parsed.role === 'string') {
      return {
        id: typeof parsed.id === 'string' ? parsed.id : undefined,
        username: parsed.username,
        role: parsed.role,
      }
    }
  } catch (error) {
    console.warn('[AuthStore] Failed to parse stored user:', error)
  }
  return null
}

function parseJwtPayload(jwt: string): JwtPayload {
  try {
    const parts = jwt.split('.')
    if (parts.length !== 3) return {}
    const payload = JSON.parse(atob(parts[1]))
    if (!payload || typeof payload !== 'object') return {}
    return payload as JwtPayload
  } catch (error) {
    console.warn('[AuthStore] Failed to parse JWT payload:', error)
    return {}
  }
}

function userFromLogin(result: LoginResult, fallbackUsername: string): AuthUser {
  const token = result.token || result.access_token || ''
  const payload = parseJwtPayload(token)
  return {
    id: payload.sub || result.user?.id,
    username: payload.username || result.user?.username || fallbackUsername,
    role: payload.role || result.user?.role || 'operator',
  }
}

export const useAuthStore = defineStore('auth', () => {
  const token = ref('')
  const user = ref<AuthUser | null>(null)
  const sessionLoaded = ref(false)
  const loading = ref(false)
  const error = ref<string | null>(null)
  const lastRefreshedAt = ref(0)

  const isLoggedIn = computed(() => !!token.value)
  const currentUser = computed(() => user.value)
  const isAdmin = computed(() => user.value?.role === 'admin')
  const sessionExpiresAt = computed(() => {
    if (!token.value) return null
    const exp = parseJwtPayload(token.value).exp
    return typeof exp === 'number' ? exp * 1000 : null
  })
  const isSessionExpired = computed(() => {
    const expiresAt = sessionExpiresAt.value
    return expiresAt !== null && expiresAt <= Date.now()
  })

  function persistSession(nextToken: string, nextUser: AuthUser | null): void {
    token.value = nextToken
    user.value = nextUser
    if (nextToken) {
      uni.setStorageSync(TOKEN_KEY, nextToken)
    } else {
      uni.removeStorageSync(TOKEN_KEY)
    }
    if (nextUser) {
      uni.setStorageSync(USER_KEY, JSON.stringify(nextUser))
    } else {
      uni.removeStorageSync(USER_KEY)
    }
  }

  function initFromStorage(): void {
    token.value = uni.getStorageSync(TOKEN_KEY) || ''
    user.value = parseStoredUser(uni.getStorageSync(USER_KEY))
    if (token.value && !user.value) {
      const payload = parseJwtPayload(token.value)
      if (payload.username || payload.sub) {
        user.value = {
          id: payload.sub,
          username: payload.username || payload.sub || 'operator',
          role: payload.role || 'operator',
        }
      }
    }
    sessionLoaded.value = true
  }

  async function login(params: LoginParams): Promise<LoginResult> {
    loading.value = true
    error.value = null
    try {
      const result = await authApi.login(params)
      const nextToken = result.token || result.access_token
      if (!nextToken) throw new Error('登录响应缺少 token')
      const nextUser = userFromLogin({ ...result, token: nextToken }, params.username)
      persistSession(nextToken, nextUser)
      lastRefreshedAt.value = Date.now()
      return { ...result, token: nextToken }
    } catch (err) {
      const message = getErrorMessage(err, '登录失败')
      error.value = message
      useNotificationsStore().push({ title: '登录失败', message, severity: 'error' })
      throw err
    } finally {
      loading.value = false
    }
  }

  function logout(options: { redirect?: boolean } = {}): void {
    persistSession('', null)
    error.value = null
    sessionLoaded.value = true
    if (options.redirect !== false) {
      uni.reLaunch({ url: '/pages/login/login' })
    }
  }

  async function refreshToken(): Promise<string | null> {
    if (!token.value) return null
    loading.value = true
    error.value = null
    try {
      const result = await authApi.refreshToken()
      const nextToken = result.token || result.access_token
      if (!nextToken) throw new Error('刷新响应缺少 token')
      const nextUser = userFromLogin({ ...result, token: nextToken }, user.value?.username || 'operator')
      persistSession(nextToken, nextUser)
      lastRefreshedAt.value = Date.now()
      return nextToken
    } catch (err) {
      const message = getErrorMessage(err, '登录状态已失效')
      error.value = message
      useNotificationsStore().push({ title: '登录已失效', message, severity: 'warning' })
      logout()
      throw err
    } finally {
      loading.value = false
    }
  }

  async function refreshMe(): Promise<AuthUser | null> {
    if (!token.value) return null
    try {
      const me = await authApi.me()
      const nextUser: AuthUser = {
        id: me.id,
        username: me.username,
        role: me.role,
      }
      persistSession(token.value, nextUser)
      lastRefreshedAt.value = Date.now()
      return nextUser
    } catch (err) {
      const payload = parseJwtPayload(token.value)
      const nextUser: AuthUser = {
        id: payload.sub || user.value?.id,
        username: payload.username || user.value?.username || payload.sub || 'operator',
        role: payload.role || user.value?.role || 'operator',
      }
      console.warn('[AuthStore] auth/me failed, falling back to JWT payload:', err)
      persistSession(token.value, nextUser)
      lastRefreshedAt.value = Date.now()
      return nextUser
    }
  }

  return {
    token,
    user,
    sessionLoaded,
    loading,
    error,
    lastRefreshedAt,
    isLoggedIn,
    currentUser,
    isAdmin,
    sessionExpiresAt,
    isSessionExpired,
    initFromStorage,
    login,
    logout,
    refreshToken,
    refreshMe,
  }
})
