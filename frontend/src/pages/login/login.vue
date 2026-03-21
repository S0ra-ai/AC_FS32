<template>
  <view class="login-page">
    <view class="login-header">
      <text class="brand-title">AC_FS32</text>
      <text class="brand-subtitle">智能机器人控制系统</text>
    </view>

    <tm-sheet :round="12" :margin="[32, 0]" :padding="[40, 48]" :shadow="10" color="white">
      <tm-input
        v-model="form.username"
        placeholder="请输入用户名"
        :maxlength="32"
        showClear
        lefticon="user-line"
        confirmType="next"
      />

      <view style="height: 24rpx" />

      <tm-input
        v-model="form.password"
        placeholder="请输入密码"
        password
        showEye
        :maxlength="64"
        showClear
        lefticon="lock-2-line"
        confirmType="done"
        @confirm="handleLogin"
      />

      <view class="options-row">
        <view class="remember-me" @click="rememberMe = !rememberMe">
          <tm-icon :name="rememberMe ? 'checkbox-fill' : 'checkbox-blank-line'" :font-size="36" :color="rememberMe ? '#4361ee' : '#cccccc'" />
          <text class="remember-text">记住密码</text>
        </view>
        <text class="forgot-link" @click="showForgotTip">忘记密码？</text>
      </view>

      <view style="height: 24rpx" />

      <tm-button
        :loading="loading"
        :disabled="!canLogin"
        block
        color="primary"
        :round="6"
        :shadow="4"
        :fontSize="32"
        :height="88"
        @click="handleLogin"
      >登录</tm-button>

      <view class="server-config" @click="showServerConfig = true">
        <text class="config-text">服务器: {{ serverUrl }}</text>
      </view>

      <view class="register-link" @click="goRegister">
        <text class="link-text">没有账号？立即注册</text>
      </view>
    </tm-sheet>

    <!-- 服务器地址配置弹窗 -->
    <tm-modal
      :show="showServerConfig"
      title="服务器配置"
      @confirm="saveServerUrl"
      @close="showServerConfig = false"
      @update:show="showServerConfig = $event"
    >
      <tm-input
        v-model="serverUrl"
        placeholder="http://192.168.x.x:9090"
        showClear
      />
    </tm-modal>
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useAuthStore } from '@/store/auth'
import { setBaseUrl } from '@/api/request'

const auth = useAuthStore()
const loading = ref(false)
const showServerConfig = ref(false)
const serverUrl = ref(uni.getStorageSync('api_base_url') || 'http://localhost:9090')

const rememberMe = ref(false)

const form = ref({
  username: '',
  password: '',
})

const canLogin = computed(() => form.value.username.length > 0 && form.value.password.length > 0)

onMounted(() => {
  const saved = uni.getStorageSync('remembered_credentials')
  if (saved) {
    try {
      const creds = typeof saved === 'string' ? JSON.parse(saved) : saved
      form.value.username = creds.username || ''
      form.value.password = creds.password || ''
      rememberMe.value = true
    } catch (_) {}
  }
})

async function handleLogin() {
  if (!canLogin.value || loading.value) return
  loading.value = true
  try {
    await auth.login(form.value)
    if (rememberMe.value) {
      uni.setStorageSync('remembered_credentials', JSON.stringify({
        username: form.value.username,
        password: form.value.password
      }))
    } else {
      uni.removeStorageSync('remembered_credentials')
    }
    uni.switchTab({ url: '/pages/index/index' })
  } catch (e: any) {
    uni.showToast({ title: e.message || '登录失败', icon: 'none' })
  } finally {
    loading.value = false
  }
}

function goRegister() {
  uni.navigateTo({ url: '/pages/register/register' })
}

function showForgotTip() {
  uni.showModal({
    title: '忘记密码',
    content: '请联系系统管理员重置密码',
    showCancel: false,
    confirmText: '知道了'
  })
}

function saveServerUrl() {
  setBaseUrl(serverUrl.value)
  showServerConfig.value = false
  uni.showToast({ title: '服务器地址已保存', icon: 'success' })
}
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60rpx;
  background: linear-gradient(135deg, #4361ee 0%, #6b83f2 100%);
}

.login-header {
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-bottom: 80rpx;
}

.brand-title {
  font-size: 56rpx;
  font-weight: bold;
  color: #ffffff;
  letter-spacing: 4rpx;
}

.brand-subtitle {
  font-size: 28rpx;
  color: rgba(255, 255, 255, 0.8);
  margin-top: 12rpx;
}

.options-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 8rpx;
}

.remember-me {
  display: flex;
  align-items: center;
  gap: 8rpx;
}

.remember-text {
  font-size: 26rpx;
  color: #666666;
}

.forgot-link {
  font-size: 26rpx;
  color: #4361ee;
}

.server-config {
  margin-top: 32rpx;
  text-align: center;
}

.config-text {
  font-size: 24rpx;
  color: #999999;
}

.register-link {
  margin-top: 24rpx;
  text-align: center;
}

.link-text {
  font-size: 26rpx;
  color: #4361ee;
}
</style>
