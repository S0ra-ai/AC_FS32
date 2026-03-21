import http from '../request'

export interface LoginParams {
  username: string
  password: string
}

export interface LoginResult {
  token: string
  access_token: string
  user: {
    id: string
    username: string
    role: string
  }
}

export const authApi = {
  login: (data: LoginParams) =>
    http.post<{ data: LoginResult }>('/api/auth/login', data).then(r => (r as any).data ?? r),

  register: (data: LoginParams & { role?: string }) =>
    http.post<{ data: LoginResult }>('/api/auth/register', data).then(r => (r as any).data ?? r),

  refreshToken: () =>
    http.post<{ data: LoginResult }>('/api/auth/refresh').then(r => (r as any).data ?? r),
}
