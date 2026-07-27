// import { defineConfig } from 'vite'

// import vue from '@vitejs/plugin-vue'

// // https://vitejs.dev/config/
// export default defineConfig({
//   plugins: [vue()],
//   server: {
//     port: 8080, // 前端运行端口
//   },
// })


import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import path from 'path'
import { fileURLToPath } from 'url'

// 获取当前文件的目录路径
const __dirname = path.dirname(fileURLToPath(import.meta.url))

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src')
    },
  },
  server: {
    port: 8080, // 前端运行端口
  },
})

// import { defineConfig } from 'vite'
// import vue from '@vitejs/plugin-vue'
// import path from 'path'
// import { fileURLToPath } from 'url'

// // 获取当前文件的目录路径
// const __dirname = path.dirname(fileURLToPath(import.meta.url))

// // https://vitejs.dev/config/
// export default defineConfig({
//   plugins: [vue()],
//   resolve: {
//     alias: {
//       '@': path.resolve(__dirname, './src')
//     },
//   },
//   server: {
//     port: 8080, // 前端运行端口
//     // 添加代理配置解决跨域
//     proxy: {
//       // 匹配所有以 '/api' 开头的请求
//       '/api': {
//         target: 'http://127.0.0.1:5000',  // 后端API地址
//         changeOrigin: true,  // 开启跨域
//         rewrite: (path) => path.replace(/^\/api/, '/api')  // 路径重写（保持路径不变）
//       }
//     }
//   },
// })