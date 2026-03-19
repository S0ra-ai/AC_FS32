import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const useUserStore = defineStore('user', () => {
    const token = ref(localStorage.getItem('token') || '')
    const userInfo = ref(JSON.parse(localStorage.getItem('user') || '{}'))

    const isLoggedIn = computed(() => !!token.value)
    const userRole = computed(() => userInfo.value.role || '')
    const userName = computed(() => userInfo.value.name || '')

    function login(userData, userToken) {
        token.value = userToken
        userInfo.value = userData
        localStorage.setItem('token', userToken)
        localStorage.setItem('user', JSON.stringify(userData))
    }

    function logout() {
        token.value = ''
        userInfo.value = {}
        localStorage.removeItem('token')
        localStorage.removeItem('user')
    }

    function updateUserInfo(newInfo) {
        userInfo.value = { ...userInfo.value, ...newInfo }
    }

    return {
        token,
        userInfo,
        isLoggedIn,
        userRole,
        userName,
        login,
        logout,
        updateUserInfo
    }
})
