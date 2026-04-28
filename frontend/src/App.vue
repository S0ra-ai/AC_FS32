<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { onLaunch, onShow, onHide } from '@dcloudio/uni-app'
import { useAuthStore } from '@/store/auth'
import { useSystemStore } from '@/store/system'
import Toast from '@/components/Toast.vue'
import { initToast, loadingToast, removeToast, warningToast, errorToastFromError } from '@/utils/toast'
import { applyTheme, getThemePreference } from '@/theme'
import { setUnauthorizedHandler } from '@/api/request'

// Toast 组件引用
const toastRef = ref()
let routeLoadingToastId = ''
let routeLoadingTimer: ReturnType<typeof setTimeout> | null = null

// 不需要登录即可访问的页面
const PUBLIC_PAGES = ['/pages/login/login', '/pages/register/register']

onMounted(() => {
  // 初始化 Toast 实例
  if (toastRef.value) {
    initToast(toastRef.value)
  }
})

onLaunch(() => {
  applyTheme(getThemePreference())
  console.log('[App] Launch')
  const auth = useAuthStore()
  auth.initFromStorage()
  setUnauthorizedHandler((error) => {
    warningToast(error.message || '登录已过期，请重新登录', 2200)
    auth.logout({ redirect: false })
    uni.reLaunch({ url: '/pages/login/login' })
  })

  const startRouteLoading = () => {
    if (routeLoadingTimer) clearTimeout(routeLoadingTimer)
    routeLoadingTimer = setTimeout(() => {
      routeLoadingToastId = loadingToast('正在打开...')
    }, 250)
  }
  const stopRouteLoading = () => {
    if (routeLoadingTimer) {
      clearTimeout(routeLoadingTimer)
      routeLoadingTimer = null
    }
    if (routeLoadingToastId) {
      removeToast(routeLoadingToastId)
      routeLoadingToastId = ''
    }
  }

  // 路由守卫：未登录重定向
  const interceptor: UniApp.InterceptorOptions = {
    invoke(args: any) {
      const url: string = args.url || ''
      const path = url.split('?')[0]
      if (!PUBLIC_PAGES.includes(path) && !auth.token) {
        stopRouteLoading()
        uni.reLaunch({ url: '/pages/login/login' })
        return false
      }
      startRouteLoading()
    },
    fail(err: unknown) {
      stopRouteLoading()
      errorToastFromError(err, '页面跳转失败')
    },
    complete() {
      stopRouteLoading()
    },
  }
  uni.addInterceptor('navigateTo', interceptor)
  uni.addInterceptor('redirectTo', interceptor)
  uni.addInterceptor('reLaunch', interceptor)
  uni.addInterceptor('switchTab', interceptor)

  // 如果已登录，初始化系统状态
  if (auth.token) {
    const system = useSystemStore()
    system.init()
  }
})

onShow(() => {
  console.log('[App] Show')
})

onHide(() => {
  console.log('[App] Hide')
  const system = useSystemStore()
  system.disconnect()
})
</script>

<template>
  <Toast ref="toastRef" />
</template>

<style>
@import url(@/uni_modules/tm-ui/css/remixicon.min.css);
@import url(@/uni_modules/tm-ui/css/tmui.css);
@import '@/theme/variables.css';
@import '@/styles/global.css';
@import '@/styles/utilities.css';
@import '@/styles/responsive.css';

/* Hide native H5 tabbar; custom DS-04 tabs preserve H5/mobile and desktop surfaces. */
uni-tabbar, .uni-tabbar {
  display: none !important;
}

page {
  font-family: var(--font-family-base);
  font-size: var(--font-size-body-md);
  color: var(--color-text);
  background-color: var(--color-bg);
}

.container {
  padding: 24rpx;
}

.page-title {
  font-size: 40rpx;
  font-weight: bold;
  color: #1a1d23;
  margin-bottom: 24rpx;
}

.card {
  background-color: #ffffff;
  border-radius: 16rpx;
  padding: 24rpx;
  margin-bottom: 20rpx;
  box-shadow: 0 2rpx 12rpx rgba(0, 0, 0, 0.06);
}

.flex-row {
  display: flex;
  flex-direction: row;
  align-items: center;
}

.flex-col {
  display: flex;
  flex-direction: column;
}

.flex-1 {
  flex: 1;
}

.text-primary {
  color: #4361ee;
}

.text-success {
  color: #10b981;
}

.text-warning {
  color: #f59e0b;
}

.text-danger {
  color: #ef4444;
}

.text-muted {
  color: #999999;
}

.text-center {
  text-align: center;
}

.mt-20 {
  margin-top: 20rpx;
}

.mb-20 {
  margin-bottom: 20rpx;
}

.gap-20 {
  gap: 20rpx;
}

/* Desktop responsive layout */
@media screen and (min-width: 768px) {
  /* Native H5 tabbar is hidden; user-facing navigation uses DS-04 Lucide tabs. */
  uni-tabbar, .uni-tabbar {
    display: none !important;
  }

  /* Add left padding for sidebar on all pages */
  uni-page-body {
    margin-left: 200px !important;
    width: calc(100vw - 200px) !important;
    box-sizing: border-box;
    overflow-x: hidden;
  }

  /* Limit content width for readability */
  .desktop-content {
    max-width: 960px;
    margin: 0 auto;
  }
}

@media screen and (max-width: 767px) {
  /* Hide sidebar on mobile */
  .desktop-sidebar {
    display: none !important;
  }
}
</style>
