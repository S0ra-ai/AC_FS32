import request from './index'

/**
 * 用户登录
 * @param {{ username: string, password: string, type: 'parent'|'teacher'|'admin' }} data
 */
export function login(data) {
    return request.post('/api/auth/login', data)
}

export function logout() {
    localStorage.removeItem('user')
    localStorage.removeItem('token')
}
