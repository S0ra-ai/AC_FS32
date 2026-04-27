import { ref, computed, type Ref } from 'vue'
import { getErrorMessage } from '@/utils/error'
import { errorToast } from '@/utils/toast'

export interface LoadingState {
  isLoading: boolean
  error: Error | null
  retryCount: number
  maxRetries: number
}

export interface ExecuteOptions<T> {
  onSuccess?: (result: T) => void
  errorMessage?: string
  toast?: boolean
  rethrow?: boolean
}

/**
 * 通用加载态管理 hook
 */
export function useLoading(initialState = false) {
  const loading = ref(initialState)
  const error = ref<Error | null>(null)
  const data = ref<any>(null)
  const retryCount = ref(0)
  const maxRetries = ref(3)

  const isLoading = computed(() => loading.value)
  const hasError = computed(() => !!error.value)
  const canRetry = computed(() => retryCount.value < maxRetries.value)

  /**
   * 执行异步操作
   */
  async function execute<T>(
    fn: () => Promise<T>,
    onSuccessOrOptions?: ((result: T) => void) | ExecuteOptions<T>,
  ): Promise<T | null> {
    loading.value = true
    error.value = null
    const options: ExecuteOptions<T> = typeof onSuccessOrOptions === 'function'
      ? { onSuccess: onSuccessOrOptions }
      : onSuccessOrOptions || {}
    try {
      const result = await fn()
      data.value = result
      if (options.onSuccess) {
        options.onSuccess(result)
      }
      retryCount.value = 0
      return result
    } catch (e) {
      error.value = e instanceof Error ? e : new Error(String(e))
      console.error('[useLoading]', error.value)
      if (options.toast !== false) {
        errorToast(getErrorMessage(e, options.errorMessage || '加载失败，请稍后重试'))
      }
      if (options.rethrow) throw e
      return null
    } finally {
      loading.value = false
    }
  }

  /**
   * 重试执行
   */
  async function retry<T>(fn: () => Promise<T>): Promise<T | null> {
    if (!canRetry.value) {
      console.warn('[useLoading] 超过最大重试次数')
      return null
    }

    retryCount.value++
    // 指数退避: 1s, 2s, 4s
    const delay = Math.pow(2, retryCount.value - 1) * 1000
    await new Promise(resolve => setTimeout(resolve, delay))

    return execute(fn)
  }

  /**
   * 重置状态
   */
  function reset() {
    loading.value = false
    error.value = null
    data.value = null
    retryCount.value = 0
  }

  /**
   * 清除错误
   */
  function clearError() {
    error.value = null
  }

  return {
    loading: isLoading,
    error,
    data,
    hasError,
    retryCount,
    maxRetries,
    canRetry,
    execute,
    retry,
    reset,
    clearError,
  }
}

/**
 * 分页加载 hook
 */
export function usePaginatedLoading<T>(pageSize = 20) {
  const page = ref(1)
  const items = ref<T[]>([]) as Ref<T[]>
  const total = ref(0)
  const loading = ref(false)
  const hasMore = computed(() => items.value.length < total.value)

  async function loadMore<R extends { data: T[]; total?: number }>(
    fn: (page: number, pageSize: number) => Promise<R>,
  ) {
    if (loading.value) return
    
    loading.value = true
    try {
      const result = await fn(page.value, pageSize)
      items.value.push(...result.data)
      total.value = result.total || 0
      page.value++
    } catch (e) {
      console.error('[usePaginatedLoading]', e)
      throw e
    } finally {
      loading.value = false
    }
  }

  function reset() {
    page.value = 1
    items.value = []
    total.value = 0
  }

  return {
    items,
    total,
    page,
    loading,
    hasMore,
    loadMore,
    reset,
  }
}
