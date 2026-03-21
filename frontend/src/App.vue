<script setup lang="ts">
import { onLaunch, onShow, onHide } from '@dcloudio/uni-app'
import { useAuthStore } from '@/store/auth'
import { useSystemStore } from '@/store/system'

// 不需要登录即可访问的页面
const PUBLIC_PAGES = ['/pages/login/login', '/pages/register/register']

onLaunch(() => {
  console.log('[App] Launch')
  const auth = useAuthStore()
  auth.initFromStorage()

  // 路由守卫：未登录重定向
  const interceptor: UniApp.InterceptorOptions = {
    invoke(args: any) {
      const url: string = args.url || ''
      const path = url.split('?')[0]
      if (!PUBLIC_PAGES.includes(path) && !auth.token) {
        uni.reLaunch({ url: '/pages/login/login' })
        return false
      }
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

<style>
@import url(@/uni_modules/tm-ui/css/remixicon.min.css);
@import url(@/uni_modules/tm-ui/css/tmui.css);

page {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto,
    'Helvetica Neue', Arial, sans-serif;
  font-size: 28rpx;
  color: #333333;
  background-color: #f5f5f5;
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
  /* Hide mobile tabBar on desktop */
  uni-tabbar, .uni-tabbar {
    display: none !important;
  }

  /* Add left padding for sidebar on all pages */
  uni-page-body {
    margin-left: 200px !important;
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
