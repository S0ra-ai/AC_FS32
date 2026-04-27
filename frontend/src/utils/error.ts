/**
 * 统一错误处理工具
 * 提供错误分类、消息转换、用户友好提示
 */

export enum ErrorType {
  NETWORK = 'network',
  AUTH = 'auth',
  PERMISSION = 'permission',
  NOT_FOUND = 'not_found',
  VALIDATION = 'validation',
  SERVER = 'server',
  TIMEOUT = 'timeout',
  UNKNOWN = 'unknown',
}

export interface ErrorInfo {
  type: ErrorType
  code?: string | number
  message: string
  detail?: string
  statusCode?: number
  originalError?: Error
}

export class AppError extends Error {
  type: ErrorType
  code?: string | number
  detail?: string
  statusCode?: number

  constructor(message: string, type: ErrorType = ErrorType.UNKNOWN, code?: string | number, statusCode?: number) {
    super(message)
    this.name = 'AppError'
    this.type = type
    this.code = code
    this.statusCode = statusCode
  }
}

/**
 * 解析网络请求错误
 */
export function parseNetworkError(error: any): ErrorInfo {
  if (!error) {
    return {
      type: ErrorType.NETWORK,
      message: '未知网络错误',
    }
  }

  // 处理 uni.request 失败回调
  if (error.errMsg) {
    if (error.errMsg.includes('timeout')) {
      return {
        type: ErrorType.TIMEOUT,
        message: '请求超时，请检查网络连接',
        detail: error.errMsg,
      }
    }
    return {
      type: ErrorType.NETWORK,
      message: '网络连接失败，请检查网络',
      detail: error.errMsg,
    }
  }

  // 处理 HTTP 状态码
  const statusCode = error.statusCode || error.status
  if (statusCode === 401) {
    return {
      type: ErrorType.AUTH,
      statusCode,
      message: '登录已过期，请重新登录',
      code: 'AUTH_EXPIRED',
    }
  }

  if (statusCode === 403) {
    return {
      type: ErrorType.PERMISSION,
      statusCode,
      message: '权限不足，无法执行此操作',
      code: 'PERMISSION_DENIED',
    }
  }

  if (statusCode === 404) {
    return {
      type: ErrorType.NOT_FOUND,
      statusCode,
      message: '请求的资源不存在',
      code: 'NOT_FOUND',
    }
  }

  if (statusCode === 429) {
    return {
      type: ErrorType.NETWORK,
      statusCode,
      message: '请求过于频繁，请稍后再试',
      code: 'RATE_LIMIT',
    }
  }

  if (statusCode === 422 || statusCode === 400) {
    return {
      type: ErrorType.VALIDATION,
      statusCode,
      message: error.message || '请求参数错误',
      detail: error.detail,
      code: 'INVALID_PARAM',
    }
  }

  if (statusCode && statusCode >= 500) {
    return {
      type: ErrorType.SERVER,
      statusCode,
      message: '服务器出错，请稍后再试',
      detail: error.detail || error.message,
      code: `SERVER_${statusCode}`,
    }
  }

  if (error.message) {
    return {
      type: ErrorType.UNKNOWN,
      message: error.message,
      originalError: error,
    }
  }

  return {
    type: ErrorType.UNKNOWN,
    message: '发生未知错误',
    originalError: error,
  }
}

/**
 * 获取用户友好的错误提示
 */
export function getErrorTip(errorInfo: ErrorInfo): string {
  switch (errorInfo.type) {
    case ErrorType.AUTH:
      return '登录已过期，请重新登录'
    case ErrorType.PERMISSION:
      return '您没有权限执行此操作'
    case ErrorType.NOT_FOUND:
      return '请求的资源不存在'
    case ErrorType.VALIDATION:
      return '请求参数错误，请检查输入'
    case ErrorType.TIMEOUT:
      return '请求超时，请检查网络后重试'
    case ErrorType.SERVER:
      return `服务器错误 (${errorInfo.statusCode})，请稍后再试`
    case ErrorType.NETWORK:
      return '网络连接失败，请检查网络'
    default:
      return errorInfo.message || '发生未知错误'
  }
}

/**
 * 判断是否为可重试的错误
 */
export function isRetryableError(errorInfo: ErrorInfo): boolean {
  return [
    ErrorType.NETWORK,
    ErrorType.TIMEOUT,
    ErrorType.SERVER,
  ].includes(errorInfo.type)
}

/**
 * 日志记录
 */
export function logError(error: any, context: string = '') {
  const prefix = context ? `[${context}]` : '[Error]'
  console.error(`${prefix}`, error)
  
  // 可以在此处添加错误上报服务
  // reportError(error, context)
}

export function getErrorMessage(error: unknown, fallback = '操作失败，请稍后重试'): string {
  if (error instanceof Error && error.message) return error.message
  if (typeof error === 'string' && error.trim()) return error
  if (error && typeof error === 'object') {
    const maybe = error as { message?: unknown; errMsg?: unknown }
    if (typeof maybe.message === 'string' && maybe.message.trim()) return maybe.message
    if (typeof maybe.errMsg === 'string' && maybe.errMsg.trim()) return maybe.errMsg
  }
  return fallback
}
