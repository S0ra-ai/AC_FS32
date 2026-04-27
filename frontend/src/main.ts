import { createSSRApp } from 'vue'
import * as Pinia from 'pinia'
import App from './App.vue'
import tmUi from './uni_modules/tm-ui'

// DS-01 设计令牌（CSS 变量入口 + Dark Mode 覆盖）
import './theme/tokens.scss'
import './theme/dark.scss'

export function createApp() {
  const app = createSSRApp(App)
  const pinia = Pinia.createPinia()
  app.use(pinia)
  app.use(tmUi)
  return { app, Pinia }
}
