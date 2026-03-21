<template>
  <view class="register-page">
    <view class="register-header">
      <text class="brand-title">AC_FS32</text>
      <text class="brand-subtitle">创建新账号</text>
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
        confirmType="next"
      />

      <view style="height: 24rpx" />

      <tm-input
        v-model="form.confirmPassword"
        placeholder="确认密码"
        password
        showEye
        :maxlength="64"
        showClear
        lefticon="lock-2-line"
        confirmType="done"
        @confirm="handleRegister"
      />

      <view style="height: 40rpx" />

      <tm-button
        :loading="loading"
        :disabled="!canRegister"
        block
        color="primary"
        :round="6"
        :shadow="4"
        :fontSize="32"
        :height="88"
        @click="handleRegister"
      >注册</tm-button>

      <view class="login-link" @click="goLogin">
        <text class="link-text">已有账号？返回登录</text>
      </view>
    </tm-sheet>
  </view>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { authApi } from '@/api/modules/auth'

const loading = ref(false)

const form = ref({
  username: '',
  password: '',
  confirmPassword: '',
})

const canRegister = computed(() =>
  form.value.username.length > 0 &&
  form.value.password.length > 0 &&
  form.value.confirmPassword.length > 0 &&
  form.value.password === form.value.confirmPassword
)

async function handleRegister() {
  if (!canRegister.value || loading.value) return

  if (form.value.password !== form.value.confirmPassword) {
    uni.showToast({ title: '两次密码输入不一致', icon: 'none' })
    return
  }

  loading.value = true
  try {
    await authApi.register({
      username: form.value.username,
      password: form.value.password,
    })
    uni.showToast({ title: '注册成功', icon: 'success' })
    setTimeout(() => {
      goLogin()
    }, 1500)
  } catch (e: any) {
    const msg = e.message || '注册失败'
    if (msg.includes('已存在') || msg.includes('duplicate') || msg.includes('exist')) {
      uni.showToast({ title: '用户名已存在', icon: 'none' })
    } else {
      uni.showToast({ title: msg, icon: 'none' })
    }
  } finally {
    loading.value = false
  }
}

function goLogin() {
  const pages = getCurrentPages()
  if (pages.length > 1) {
    uni.navigateBack()
  } else {
    uni.navigateTo({ url: '/pages/login/login' })
  }
}
</script>

<style scoped>
.register-page {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60rpx;
  background: linear-gradient(135deg, #4361ee 0%, #6b83f2 100%);
}

.register-header {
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

.login-link {
  margin-top: 24rpx;
  text-align: center;
}

.link-text {
  font-size: 26rpx;
  color: #4361ee;
}
</style>
