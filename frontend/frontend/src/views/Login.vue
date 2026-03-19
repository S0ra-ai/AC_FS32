<template>
  <div class="login-wrapper">
    <div class="ambient-glow glow-1"></div>
    <div class="ambient-glow glow-2"></div>
    
    <div class="login-box premium-card">
      <div class="header">
        <div class="logo-icon">🐾</div>
        <h1 class="title">PuppyFit 家校互联</h1>
        <p class="subtitle">连接家庭与校园，共筑健康未来</p>
      </div>

      <!-- Segmented Control -->
      <div class="segmented-control">
        <div 
          class="segment-bg" 
          :style="`transform: translateX(${activeTab === 'parent' ? '0%' : '100%'})`"
        ></div>
        <button 
          class="segment-btn" 
          :class="{ active: activeTab === 'parent' }" 
          @click="activeTab = 'parent'"
        >
          我是家长
        </button>
        <button 
          class="segment-btn" 
          :class="{ active: activeTab === 'teacher' }" 
          @click="activeTab = 'teacher'"
        >
          我是老师
        </button>
      </div>

      <form @submit.prevent="handleLogin" class="login-form">
        <div class="form-group soft-group">
          <label>账号</label>
          <input 
            v-model="form.username" 
            type="text" 
            class="soft-input"
            placeholder="请输入账号"
            required
          />
        </div>
        
        <div class="form-group soft-group">
          <label>密码</label>
          <input 
            v-model="form.password" 
            type="password" 
            class="soft-input"
            placeholder="请输入密码"
            required
          />
        </div>

        <button type="submit" class="premium-submit-btn" :disabled="loading">
          {{ loading ? '登录中...' : '立 即 登 录' }}
        </button>
        
        <div v-if="errorMsg" class="error-toast">
          <span class="error-icon">⚠️</span>
          {{ errorMsg }}
        </div>
      </form>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '../stores/user'

const router = useRouter()
const userStore = useUserStore()
const activeTab = ref('parent')
const loading = ref(false)
const errorMsg = ref('')

const form = reactive({
  username: '',
  password: ''
})

const handleLogin = async () => {
  loading.value = true
  errorMsg.value = ''
  
  try {

    const response = await fetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        username: form.username,
        password: form.password,
        type: activeTab.value
      })
    })
    
    const res = await response.json()
    const { code, data, message } = res
    
    if (code === 200) {
      userStore.login(data.user, data.token)
      
      router.push('/dashboard')
    } else {
      errorMsg.value = message || '登录失败'
    }
  } catch (err) {
    errorMsg.value = '登录请求失败，请检查网络'
    console.error(err)
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-wrapper {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background-color: #f7f8fa;
  position: relative;
  overflow: hidden;
  font-family: "Inter", -apple-system, sans-serif;
}

/* Ambient Background Glows */
.ambient-glow {
  position: absolute;
  border-radius: 50%;
  filter: blur(80px);
  z-index: 0;
  opacity: 0.6;
}
.glow-1 {
  width: 400px;
  height: 400px;
  background: rgba(255, 107, 107, 0.15); /* Brand red weak glow */
  top: -100px;
  left: -100px;
}
.glow-2 {
  width: 500px;
  height: 500px;
  background: rgba(255, 107, 107, 0.08); /* Brand red fainter glow */
  bottom: -150px;
  right: -100px;
}

/* Premium Login Box */
.login-box {
  position: relative;
  z-index: 10;
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(20px);
  padding: 48px 40px;
  border-radius: 32px;
  box-shadow: 0 24px 64px rgba(0,0,0,0.04), 0 0 0 1px rgba(255,255,255,0.6) inset;
  width: 100%;
  max-width: 440px;
  animation: fadeUpPop 0.6s cubic-bezier(0.16, 1, 0.3, 1) forwards;
  opacity: 0;
  transform: translateY(20px);
}

@keyframes fadeUpPop {
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.header {
  text-align: center;
  margin-bottom: 36px;
}

.logo-icon {
  font-size: 48px;
  margin-bottom: 12px;
  animation: bounce 2s infinite ease-in-out;
  display: inline-block;
}

@keyframes bounce {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-6px); }
}

.title {
  font-size: 26px;
  font-weight: 800;
  color: #2c3e50;
  margin: 0 0 8px;
  letter-spacing: -0.02em;
}

.subtitle {
  font-size: 14px;
  color: #7f8c8d;
  margin: 0;
}

/* Segmented Control aligned to Profile.vue */
.segmented-control {
  display: flex;
  position: relative;
  background: #f1f5f9;
  padding: 6px;
  border-radius: 999px;
  box-shadow: inset 0 2px 4px rgba(0,0,0,0.02);
  margin-bottom: 32px;
  width: 100%;
}
.segment-bg {
  position: absolute;
  top: 6px;
  bottom: 6px;
  left: 6px;
  width: calc((100% - 12px) / 2);
  background: white;
  border-radius: 999px;
  box-shadow: 0 4px 12px rgba(0,0,0,0.08);
  transition: transform 0.4s cubic-bezier(0.18, 0.89, 0.32, 1.28);
  pointer-events: none;
}
.segment-btn {
  flex: 1;
  background: transparent;
  border: none;
  padding: 14px 16px;
  font-size: 15px;
  font-weight: 600;
  color: #7f8c8d;
  cursor: pointer;
  position: relative;
  z-index: 1;
  transition: color 0.3s;
}
.segment-btn.active {
  color: #ff6b6b; /* Brand Red */
}

/* Soft Forms aligned to Profile.vue */
.login-form {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.soft-group {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.soft-group label {
  font-size: 13px;
  font-weight: 600;
  color: #7f8c8d;
  padding-left: 4px;
}

.soft-input {
  width: 100%;
  padding: 16px;
  background: #F8FAFC;
  border: 1px solid transparent;
  border-radius: 16px;
  font-size: 15px;
  color: #2c3e50;
  font-weight: 500;
  outline: none;
  transition: all 0.3s;
  box-sizing: border-box;
}
.soft-input:focus {
  background: white;
  border-color: #ff6b6b;
  box-shadow: 0 4px 20px rgba(255, 107, 107, 0.1);
}

.premium-submit-btn {
  width: 100%;
  padding: 18px;
  background: #ff6b6b;
  color: white;
  border: none;
  border-radius: 1000px;
  font-size: 16px;
  font-weight: 700;
  cursor: pointer;
  box-shadow: 0 8px 24px rgba(255, 107, 107, 0.3);
  transition: all 0.2s cubic-bezier(0.18, 0.89, 0.32, 1.28);
  margin-top: 12px;
  letter-spacing: 0.05em;
}

.premium-submit-btn:active:not(:disabled) {
  transform: scale(0.97);
  box-shadow: 0 4px 12px rgba(255, 107, 107, 0.2);
}

.premium-submit-btn:disabled {
  opacity: 0.6;
  box-shadow: none;
  cursor: not-allowed;
}

/* Error Toast */
.error-toast {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  margin-top: 16px;
  padding: 12px 16px;
  background: #FEF2F2;
  border-radius: 12px;
  color: #EF4444;
  font-size: 14px;
  font-weight: 500;
  animation: slideShake 0.4s cubic-bezier(0.36, 0.07, 0.19, 0.97) both;
}

@keyframes slideShake {
  0%, 100% { transform: translateX(0); }
  25% { transform: translateX(-4px); }
  75% { transform: translateX(4px); }
}

@media (max-width: 600px) {
  .login-wrapper {
    background: white;
  }
  
  .ambient-glow {
    display: none;
  }

  .login-box {
    box-shadow: none;
    border: none;
    padding: 32px 24px;
    border-radius: 0;
    max-width: 100%;
    height: 100vh;
    display: flex;
    flex-direction: column;
    justify-content: center;
  }
}
</style>
