import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import bitrix24UIPluginVite from '@bitrix24/b24ui-nuxt/vite'

export default defineConfig(({ command }) => ({
  // В режиме разработки используем корень Vite,
  // в production — путь статических файлов FastAPI.
  base: command === 'build' ? '/static/frontend/' : '/',

  plugins: [
    vue(),
    bitrix24UIPluginVite({
      colorMode: true,
      colorModeInitialValue: 'auto',
      colorModeStorageKey: null
    })
  ],

  build: {
    // Собираем frontend непосредственно в каталог FastAPI.
    outDir: '../app/static/frontend',
    emptyOutDir: true
  }
}))