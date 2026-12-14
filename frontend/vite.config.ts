import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import path from 'path'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src')
    }
  },
  server: {
    port: 3000,
    proxy: {
      // 用正则精确匹配 /api/ 前缀，避免把前端路由 /api-keys 也代理到后端
      '^/api/': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      }
    }
  }
})
