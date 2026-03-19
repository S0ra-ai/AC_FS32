import { ref } from 'vue'

/**
 * 路由守卫配置
 * @param {import('vue-router').Router} router
 */
export function setupRouterGuards(router) {
    router.beforeEach((to, from, next) => {
        setDocumentTitle(to)

        if (to.meta.requiresAdminAuth) {
            if (!isAdminAuthenticated()) {
                next({ path: '/admin/login', query: { redirect: to.fullPath } })
                return
            }
        } else if (to.meta.requiresAuth) {
            if (!isAuthenticated()) {
                next({ path: '/login', query: { redirect: to.fullPath } })
                return
            }
        }

        next()
    })

    router.afterEach(() => {})

    router.onError((error) => {
        console.error('路由错误:', error)
    })
}

function setDocumentTitle(to) {
    document.title = to.meta.title || 'PuppyFit'
}

function isAuthenticated() {
    return !!localStorage.getItem('token')
}

function isAdminAuthenticated() {
    return !!localStorage.getItem('admin-token')
}

/** @returns {Object|null} 当前用户信息 */
export function getCurrentUser() {
    const userStr = localStorage.getItem('user')
    if (userStr) {
        try {
            return JSON.parse(userStr)
        } catch {
            return null
        }
    }
    return null
}

/** @returns {'parent'|'teacher'|'admin'|null} */
export function getUserType() {
    const user = getCurrentUser()
    return user?.type || null
}
