import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authApi, type LoginParams } from '@/api/modules/auth'

export const useAuthStore = defineStore('auth', () => {
  const token = ref('')
  const user = ref<{ username: string; role: string } | null>(null)

  const isLoggedIn = computed(() => !!token.value)
  const currentUser = computed(() => user.value)

  /** 从本地存储初始化 */
  function initFromStorage() {
    token.value = uni.getStorageSync('token') || ''
    const savedUser = uni.getStorageSync('user')
    if (savedUser) {
      try {
        user.value = typeof savedUser === 'string' ? JSON.parse(savedUser) : savedUser
      } catch (_) {
        user.value = null
      }
    }
  }

  /** 登录 */
  async function login(params: LoginParams) {
    const res = await authApi.login(params)
    token.value = res.token
    user.value = res.user
    uni.setStorageSync('token', res.token)
    uni.setStorageSync('user', JSON.stringify(res.user))
    return res
  }

  /** 登出 */
  function logout() {
    token.value = ''
    user.value = null
    uni.removeStorageSync('token')
    uni.removeStorageSync('user')
    uni.reLaunch({ url: '/pages/login/login' })
  }

  /** 刷新 Token */
  async function refreshToken() {
    try {
      const res = await authApi.refreshToken()
      token.value = res.token
      uni.setStorageSync('token', res.token)
    } catch (_) {
      logout()
    }
  }

  return {
    token,
    user,
    isLoggedIn,
    currentUser,
    initFromStorage,
    login,
    logout,
    refreshToken,
  }
})
