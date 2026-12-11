import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { resolve } from 'path'
import { readFileSync } from 'fs'

// 从上层 config.json 读取端口配置
let serverConfig: Record<string, any> = {}
try {
  const configPath = resolve(__dirname, '..', 'config.json')
  const raw = JSON.parse(readFileSync(configPath, 'utf-8'))
  serverConfig = raw.server || {}
} catch {
  // 配置文件不存在时使用默认值
}

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': resolve(__dirname, 'src'),
    },
  },
  build: {
    rollupOptions: {
      output: {
      /**
       * 按依赖拆包（按 node_modules 路径归组，不做跨组散列）。
       *
       * - element-plus 是全量注册（main.ts 里 app.use(ElementPlus)），整包约 0.9 MB。
       *   实测按组件名散列成多个 chunk 会产生 "Circular chunk" 警告（组件之间互相 import，
       *   跨 chunk 成环，运行时有 TDZ 风险），所以保持单 chunk。
       * - echarts 已改为按需引入（src/utils/echarts.ts），并与 zrender 分开成两个 chunk：
       *   echarts → zrender 是单向依赖，不会成环。
       * - 仍然会有一条 "Some chunks are larger than 500 kB" 警告，来自上面那个 element-plus 单 chunk。
       */
      manualChunks(id) {
        if (!id.includes('node_modules')) return
        const p = id.replace(/\\/g, '/')
        if (p.includes('/@element-plus/icons-vue/')) return 'element-plus-icons'
        if (p.includes('/element-plus/')) return 'element-plus'
        if (p.includes('/zrender/')) return 'zrender'
        if (p.includes('/echarts/')) return 'echarts'
        if (p.includes('/vue/') || p.includes('/@vue/') || p.includes('/vue-router/') || p.includes('/pinia/')) return 'vue'
                if (p.includes('/wavesurfer.js/')) return 'wavesurfer'
      }
      },
    },
  },
  server: {
    port: serverConfig.user_frontend_port || 15200,
    strictPort: true,
    proxy: {
      // 支付服务路由必须在 /api 之前，否则会被 /api 规则拦截
      '/api/payment': {
        target: `http://localhost:${serverConfig.payment_port || 8002}`,
        changeOrigin: true,
      },
      '/api/orders': {
        target: `http://localhost:${serverConfig.payment_port || 8002}`,
        changeOrigin: true,
      },
      '/api/refunds': {
        target: `http://localhost:${serverConfig.payment_port || 8002}`,
        changeOrigin: true,
      },
      '/api/notify': {
        target: `http://localhost:${serverConfig.payment_port || 8002}`,
        changeOrigin: true,
      },
      '/api': {
        target: `http://localhost:${serverConfig.api_port || 8001}`,
        changeOrigin: true,
      },
    },
  },
  css: {
    preprocessorOptions: {
      scss: {
        additionalData: `@use "@/styles/variables" as *;`,
      },
    },
  },
})
