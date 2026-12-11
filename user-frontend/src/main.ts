import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
// Element Plus 暗色主题变量（依赖 html.dark，需与 index.css 一同引入）
import 'element-plus/theme-chalk/dark/css-vars.css'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'
import router from './router'
import App from './App.vue'
import { useThemeStore } from '@/store'
import './styles/main.scss'

const app = createApp(App)
const pinia = createPinia()

// 注册所有 Element Plus 图标
for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component)
}

app.use(pinia)

// 挂载前同步主题，避免首屏明暗闪烁
useThemeStore(pinia)

app.use(router)
app.use(ElementPlus, { locale: undefined }) // 中文语言包由 App.vue 的 el-config-provider 提供

app.mount('#app')
