import http, { unwrapEnvelope } from '../request'
import type { ApiEnvelope, AuthUser, LoginParams, LoginResult, RegisterParams } from '../types'

export type { AuthUser, LoginParams, LoginResult, RegisterParams }

export const authApi = {
  login: async (data: LoginParams): Promise<LoginResult> =>
    unwrapEnvelope(await http.post<ApiEnvelope<LoginResult>>('/api/auth/login', data)),

  register: async (data: RegisterParams): Promise<LoginResult> =>
    unwrapEnvelope(await http.post<ApiEnvelope<LoginResult>>('/api/auth/register', data)),

  refreshToken: async (): Promise<LoginResult> =>
    unwrapEnvelope(await http.post<ApiEnvelope<LoginResult>>('/api/auth/refresh')),

  me: async (): Promise<AuthUser> =>
    unwrapEnvelope(await http.get<ApiEnvelope<AuthUser>>('/api/auth/me')),
}

export const auth = authApi
