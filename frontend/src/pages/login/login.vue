<template>
  <view class="login-page">
    <view class="login-header">
      <text class="brand-title">AC_FS32</text>
      <text class="brand-subtitle">智能机器人控制系统</text>
    </view>

    <view class="login-form">
      <view class="input-group">
        <text class="input-label">用户名</text>
        <input
          class="input-field"
          v-model="form.username"
          placeholder="请输入用户名"
          :maxlength="32"
        />
      </view>

      <view class="input-group">
        <text class="input-label">密码</text>
        <input
          class="input-field"
          v-model="form.password"
          type="password"
          placeholder="请输入密码"
          :maxlength="64"
        />
      </view>

      <button
        class="login-btn"
        :loading="loading"
        :disabled="!canLogin"
        @click="handleLogin"
      >
        登录
      </button>

      <view class="server-config" @click="showServerConfig = true">
        <text class="config-text">服务器: {{ serverUrl }}</text>
      </view>
    </view>

    <!-- 服务器地址配置弹窗 -->
    <view class="modal-mask" v-if="showServerConfig" @click="showServerConfig = false">
      <view class="modal-content" @click.stop>
        <text class="modal-title">服务器配置</text>
        <input
          class="input-field"
          v-model="serverUrl"
          placeholder="http://192.168.x.x:9090"
        />
        <button class="save-btn" @click="saveServerUrl">保存</button>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useAuthStore } from '@/store/auth'
import { setBaseUrl } from '@/api/request'

const auth = useAuthStore()
const loading = ref(false)
const showServerConfig = ref(false)
const serverUrl = ref(uni.getStorageSync('api_base_url') || 'http://localhost:9090')

const form = ref({
  username: '',
  password: '',
})

const canLogin = computed(() => form.value.username.length > 0 && form.value.password.length > 0)

async function handleLogin() {
  if (!canLogin.value || loading.value) return
  loading.value = true
  try {
    await auth.login(form.value)
    uni.switchTab({ url: '/pages/index/index' })
  } catch (e: any) {
    uni.showToast({ title: e.message || '登录失败', icon: 'none' })
  } finally {
    loading.value = false
  }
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

.login-form {
  width: 100%;
  background: #ffffff;
  border-radius: 24rpx;
  padding: 48rpx 40rpx;
  box-shadow: 0 8rpx 40rpx rgba(0, 0, 0, 0.15);
}

.input-group {
  margin-bottom: 32rpx;
}

.input-label {
  font-size: 28rpx;
  color: #333333;
  font-weight: 500;
  margin-bottom: 12rpx;
  display: block;
}

.input-field {
  width: 100%;
  height: 88rpx;
  background: #f5f5f5;
  border-radius: 12rpx;
  padding: 0 24rpx;
  font-size: 28rpx;
  box-sizing: border-box;
}

.login-btn {
  width: 100%;
  height: 88rpx;
  background: #4361ee;
  color: #ffffff;
  font-size: 32rpx;
  font-weight: 500;
  border-radius: 12rpx;
  margin-top: 20rpx;
  border: none;
  line-height: 88rpx;
}

.login-btn[disabled] {
  opacity: 0.5;
}

.server-config {
  margin-top: 32rpx;
  text-align: center;
}

.config-text {
  font-size: 24rpx;
  color: #999999;
}

.modal-mask {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 999;
}

.modal-content {
  width: 80%;
  background: #ffffff;
  border-radius: 24rpx;
  padding: 40rpx;
}

.modal-title {
  font-size: 32rpx;
  font-weight: bold;
  margin-bottom: 24rpx;
  display: block;
}

.save-btn {
  margin-top: 24rpx;
  background: #4361ee;
  color: #ffffff;
  border: none;
  border-radius: 12rpx;
  height: 80rpx;
  line-height: 80rpx;
  font-size: 28rpx;
}
</style>
