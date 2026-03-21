import http from '../request'

export interface LoginParams {
  username: string
  password: string
}

export interface LoginResult {
  token: string
  user: {
    username: string
    role: string
  }
}

export const authApi = {
  login: (data: LoginParams) =>
    http.post<LoginResult>('/api/auth/login', data),

  register: (data: LoginParams) =>
    http.post('/api/auth/register', data),

  refreshToken: () =>
    http.post<{ token: string }>('/api/auth/refresh'),
}
