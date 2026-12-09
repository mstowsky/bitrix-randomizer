import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import bitrix24UIPluginVite from '@bitrix24/b24ui-nuxt/vite'

export default defineConfig(({ command }) => ({
  base: command === 'build' ? '/randomizer/static/frontend/' : '/',

  plugins: [
    vue(),
    bitrix24UIPluginVite({
      colorMode: true,
      colorModeInitialValue: 'auto',
      colorModeStorageKey: null
    })
  ],

  server: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      }
    }
  },

  build: {
    outDir: '../app/static/frontend',
    emptyOutDir: true
  }
}))
