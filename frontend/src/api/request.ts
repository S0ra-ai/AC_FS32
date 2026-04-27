/**
 * uni.request typed client: BaseURL, token injection, envelope checks and ApiError.
 */

import type { ApiEnvelope, ApiErrorDetail } from './types'
import { errorToastFromError } from '@/utils/toast'

const BASE_URL_KEY = 'api_base_url'
const DEFAULT_BASE_URL = 'http://localhost:8000'
const DEFAULT_TIMEOUT_MS = 15000

type HttpMethod = 'GET' | 'POST' | 'PUT' | 'DELETE'

export type ApiErrorKind =
  | 'network'
  | 'auth'
  | 'forbidden'
  | 'not_found'
  | 'conflict'
  | 'validation'
  | 'rate_limit'
  | 'server'
  | 'missing_endpoint'
  | 'unknown'

export interface RequestOptions {
  url: string
  method?: HttpMethod
  data?: unknown
  header?: Record<string, string>
  showError?: boolean
  timeout?: number
}

export interface ApiErrorOptions {
  kind: ApiErrorKind
  message: string
  statusCode?: number
  code?: string
  details?: unknown
  url?: string
}

export class ApiError extends Error {
  readonly kind: ApiErrorKind
  readonly statusCode?: number
  readonly code?: string
  readonly details?: unknown
  readonly url?: string

  constructor(options: ApiErrorOptions) {
    super(options.message)
    this.name = 'ApiError'
    this.kind = options.kind
    this.statusCode = options.statusCode
    this.code = options.code
    this.details = options.details
    this.url = options.url
    Object.setPrototypeOf(this, ApiError.prototype)
  }
}

export type UnauthorizedHandler = (error: ApiError) => void

let unauthorizedHandler: UnauthorizedHandler = () => {
  uni.removeStorageSync('token')
  uni.removeStorageSync('user')
  uni.reLaunch({ url: '/pages/login/login' })
}

export function setUnauthorizedHandler(handler: UnauthorizedHandler): void {
  unauthorizedHandler = handler
}

export function getBaseUrl(): string {
  const stored = uni.getStorageSync(BASE_URL_KEY)
  return typeof stored === 'string' && stored.trim() ? stored.trim().replace(/\/+$/, '') : DEFAULT_BASE_URL
}

export function setBaseUrl(url: string): void {
  uni.setStorageSync(BASE_URL_KEY, url.trim().replace(/\/+$/, ''))
}

export function getAuthToken(): string {
  const token = uni.getStorageSync('token')
  return typeof token === 'string' ? token : ''
}

export function buildApiUrl(path: string): string {
  if (/^https?:\/\//i.test(path)) return path
  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  return `${getBaseUrl()}${normalizedPath}`
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function parseJsonMaybe(value: unknown): unknown {
  if (typeof value !== 'string') return value
  try {
    return JSON.parse(value) as unknown
  } catch {
    return value
  }
}

function getEnvelope(value: unknown): ApiEnvelope<unknown> | null {
  if (!isRecord(value)) return null
  const hasEnvelopeShape = 'success' in value || 'data' in value || 'message' in value || 'detail' in value
  return hasEnvelopeShape ? value as ApiEnvelope<unknown> : null
}

function detailToMessage(detail: unknown): string | null {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item: unknown) => isRecord(item) && typeof item.msg === 'string' ? item.msg : '')
      .filter(Boolean)
    return messages.length ? messages.join('; ') : null
  }
  if (isRecord(detail) && typeof detail.message === 'string') return detail.message
  return null
}

function messageFromBody(body: unknown, fallback: string): string {
  const envelope = getEnvelope(body)
  if (!envelope) return fallback
  return envelope.message || detailToMessage(envelope.detail) || fallback
}

function codeFromBody(body: unknown): string | undefined {
  const envelope = getEnvelope(body)
  return envelope?.code
}

function classifyStatus(statusCode: number): ApiErrorKind {
  if (statusCode === 401) return 'auth'
  if (statusCode === 403) return 'forbidden'
  if (statusCode === 404) return 'not_found'
  if (statusCode === 409) return 'conflict'
  if (statusCode === 422) return 'validation'
  if (statusCode === 429) return 'rate_limit'
  if (statusCode >= 500) return 'server'
  return 'unknown'
}

function toastForError(error: ApiError, showError: boolean | undefined): void {
  if (showError === false) return
  errorToastFromError(error)
}

function normalizeBody<T>(body: unknown, url: string): T {
  const envelope = getEnvelope(body)
  if (envelope?.success === false) {
    throw new ApiError({
      kind: 'unknown',
      message: envelope.message || detailToMessage(envelope.detail) || '请求失败',
      code: envelope.code,
      details: envelope,
      url,
    })
  }
  return body as T
}

function makeHttpError(statusCode: number, body: unknown, url: string): ApiError {
  const kind = classifyStatus(statusCode)
  return new ApiError({
    kind,
    statusCode,
    code: codeFromBody(body),
    details: body,
    url,
    message: messageFromBody(body, `请求失败 (${statusCode})`),
  })
}

export function createMissingEndpointError(message: string, url?: string): ApiError {
  return new ApiError({ kind: 'missing_endpoint', message, statusCode: 501, url })
}

export function request<T = any>(options: RequestOptions): Promise<T> {
  const token = getAuthToken()
  const url = buildApiUrl(options.url)
  const header: Record<string, string> = {
    'Content-Type': 'application/json',
    ...options.header,
  }
  if (token) header.Authorization = `Bearer ${token}`

  return new Promise((resolve, reject) => {
    uni.request({
      url,
      method: options.method || 'GET',
      data: options.data as UniApp.RequestOptions['data'],
      header,
      timeout: options.timeout || DEFAULT_TIMEOUT_MS,
      success: (res: UniApp.RequestSuccessCallbackResult) => {
        const body = parseJsonMaybe(res.data)
        try {
          if (res.statusCode >= 200 && res.statusCode < 300) {
            resolve(normalizeBody<T>(body, url))
            return
          }
          const error = makeHttpError(res.statusCode, body, url)
          if (error.kind === 'auth') unauthorizedHandler(error)
          toastForError(error, options.showError)
          reject(error)
        } catch (err) {
          if (err instanceof ApiError) {
            toastForError(err, options.showError)
            reject(err)
            return
          }
          reject(err)
        }
      },
      fail: (err: UniApp.GeneralCallbackResult) => {
        const error = new ApiError({
          kind: 'network',
          message: err.errMsg || '网络连接失败',
          details: err,
          url,
        })
        toastForError(error, options.showError)
        reject(error)
      },
    })
  })
}

export function unwrapEnvelope<T>(response: T | ApiEnvelope<T>, fallbackMessage = '响应缺少 data'): T {
  if (isRecord(response) && 'data' in response && ('success' in response || 'message' in response)) {
    const envelope = response as ApiEnvelope<T>
    if (envelope.data === undefined || envelope.data === null) {
      throw new ApiError({ kind: 'unknown', message: envelope.message || fallbackMessage, details: response })
    }
    return envelope.data
  }
  return response as T
}

export const http = {
  get: <T = any>(url: string, data?: unknown, options: Omit<RequestOptions, 'url' | 'method' | 'data'> = {}) =>
    request<T>({ ...options, url, method: 'GET', data }),
  post: <T = any>(url: string, data?: unknown, options: Omit<RequestOptions, 'url' | 'method' | 'data'> = {}) =>
    request<T>({ ...options, url, method: 'POST', data }),
  put: <T = any>(url: string, data?: unknown, options: Omit<RequestOptions, 'url' | 'method' | 'data'> = {}) =>
    request<T>({ ...options, url, method: 'PUT', data }),
  del: <T = any>(url: string, data?: unknown, options: Omit<RequestOptions, 'url' | 'method' | 'data'> = {}) =>
    request<T>({ ...options, url, method: 'DELETE', data }),
}

export default http
