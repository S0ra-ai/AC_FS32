import { createSSRApp } from 'vue'
import * as Pinia from 'pinia'
import App from './App.vue'
import tmUi from './uni_modules/tm-ui'
import { logError } from './utils/error'
import { errorToastFromError } from './utils/toast'

// DS-01/DS-02 设计令牌（CSS 变量入口 + Dark Mode + Type Ramp 工具类）
import './theme/tokens.scss'
import './theme/dark.scss'
import './theme/typography.scss'

export function createApp() {
  const app = createSSRApp(App)
  const pinia = Pinia.createPinia()
  app.config.errorHandler = (err, _instance, info) => {
    logError(err, `Vue:${info}`)
    errorToastFromError(err, '页面发生错误，请稍后重试')
  }
  app.use(pinia)
  app.use(tmUi)
  return { app, Pinia }
}
