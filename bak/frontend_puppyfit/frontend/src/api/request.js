import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '../router'

const request = axios.create({
    baseURL: '',
    timeout: 10000,
    headers: {
        'Content-Type': 'application/json'
    }
})

// 请求拦截：自动注入 Token
request.interceptors.request.use(
    (config) => {
        const token = localStorage.getItem('token')
        if (token) {
            config.headers.Authorization = `Bearer ${token}`
        }
        return config
    },
    (error) => {
        console.error('请求发送失败:', error)
        return Promise.reject(error)
    }
)

// 响应拦截：统一错误处理
request.interceptors.response.use(
    (response) => {
        const res = response.data

        if (res.code !== undefined && res.code !== 200) {
            ElMessage.error(res.message || '请求失败')

            switch (res.code) {
                case 401:
                    handleUnauthorized()
                    break
                case 403:
                    ElMessage.error('权限不足，无法访问')
                    break
                case 500:
                    ElMessage.error('服务器错误，请稍后重试')
                    break
            }

            return Promise.reject(new Error(res.message || '请求失败'))
        }

        return res
    },
    (error) => {
        console.error('网络请求错误:', error)

        if (error.response) {
            const status = error.response.status

            switch (status) {
                case 401:
                    handleUnauthorized()
                    break
                case 403:
                    ElMessage.error('权限不足，无法访问')
                    break
                case 404:
                    ElMessage.error('请求的资源不存在')
                    break
                case 500:
                    ElMessage.error('服务器错误，请稍后重试')
                    break
                case 502:
                    ElMessage.error('网关错误')
                    break
                case 503:
                    ElMessage.error('服务不可用')
                    break
                case 504:
                    ElMessage.error('网关超时')
                    break
                default:
                    ElMessage.error(`请求失败: ${status}`)
            }
        } else if (error.code === 'ECONNABORTED') {
            ElMessage.error('请求超时，请检查网络')
        } else if (!navigator.onLine) {
            ElMessage.error('网络连接已断开')
        } else {
            ElMessage.error('网络错误，请稍后重试')
        }

        return Promise.reject(error)
    }
)

/** 处理 401：清除凭证并根据角色跳转登录页 */
function handleUnauthorized() {
    ElMessage.warning('登录已过期，请重新登录')

    localStorage.removeItem('token')
    localStorage.removeItem('user')
    localStorage.removeItem('admin-token')

    const currentPath = window.location.pathname
    const loginPath = currentPath.startsWith('/admin') ? '/admin/login' : '/login'
    router.push({ path: loginPath, query: { redirect: currentPath } })
}

export default request
