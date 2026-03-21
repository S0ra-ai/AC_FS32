/**
 * uni.request 封装
 * 统一 BaseURL / Token 注入 / 错误处理 / 401 跳转
 */

const BASE_URL_KEY = 'api_base_url'
const DEFAULT_BASE_URL = 'http://localhost:9090'

function getBaseUrl(): string {
  return uni.getStorageSync(BASE_URL_KEY) || DEFAULT_BASE_URL
}

export function setBaseUrl(url: string) {
  uni.setStorageSync(BASE_URL_KEY, url)
}

interface RequestOptions {
  url: string
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE'
  data?: any
  header?: Record<string, string>
  showError?: boolean
}

interface ApiResponse<T = any> {
  data: T
  statusCode: number
}

export function request<T = any>(options: RequestOptions): Promise<T> {
  const token = uni.getStorageSync('token')
  const baseUrl = getBaseUrl()

  const header: Record<string, string> = {
    'Content-Type': 'application/json',
    ...options.header,
  }
  if (token) {
    header['Authorization'] = `Bearer ${token}`
  }

  return new Promise((resolve, reject) => {
    uni.request({
      url: `${baseUrl}${options.url}`,
      method: options.method || 'GET',
      data: options.data,
      header,
      timeout: 15000,
      success: (res: UniApp.RequestSuccessCallbackResult) => {
        if (res.statusCode >= 200 && res.statusCode < 300) {
          resolve(res.data as T)
        } else if (res.statusCode === 401) {
          uni.removeStorageSync('token')
          uni.removeStorageSync('user')
          uni.reLaunch({ url: '/pages/login/login' })
          reject(new Error('未授权，请重新登录'))
        } else if (res.statusCode === 429) {
          if (options.showError !== false) {
            uni.showToast({ title: '请求过于频繁', icon: 'none' })
          }
          reject(new Error('请求过于频繁'))
        } else {
          const msg = (res.data as any)?.detail || `请求失败 (${res.statusCode})`
          if (options.showError !== false) {
            uni.showToast({ title: msg, icon: 'none' })
          }
          reject(new Error(msg))
        }
      },
      fail: (err) => {
        if (options.showError !== false) {
          uni.showToast({ title: '网络连接失败', icon: 'none' })
        }
        reject(new Error(err.errMsg || '网络连接失败'))
      },
    })
  })
}

export const http = {
  get: <T = any>(url: string, data?: any) =>
    request<T>({ url, method: 'GET', data }),
  post: <T = any>(url: string, data?: any) =>
    request<T>({ url, method: 'POST', data }),
  put: <T = any>(url: string, data?: any) =>
    request<T>({ url, method: 'PUT', data }),
  del: <T = any>(url: string, data?: any) =>
    request<T>({ url, method: 'DELETE', data }),
}

export default http
