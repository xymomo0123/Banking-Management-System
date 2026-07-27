// import axios from 'axios'

// const api = axios.create({
//   baseURL: 'http://127.0.0.1:5000', // Flask 后端地址
//   timeout: 5000,
// })

// export default api


// import axios from 'axios'

// const api = axios.create({
//   baseURL: 'http://127.0.0.1:5000', // Flask 后端地址
//   timeout: 5000,
// })

// // 请求拦截器：每次发送请求前，检查有没有 token，有就带上
// api.interceptors.request.use(
//   (config) => {
//     const token = localStorage.getItem('token')
//     if (token) {
//       // Flask JWT Extended 默认需要 Bearer Token
//       config.headers.Authorization = `Bearer ${token}`
//     }
//     return config
//   },
//   (error) => {
//     return Promise.reject(error)
//   }
// )

// export default api

// import axios from 'axios'

// const api = axios.create({
//   baseURL: 'http://127.0.0.1:5000/api',  // 添加 /api 前缀
//   timeout: 5000,
// })

// // 添加请求拦截器，自动携带 token
// api.interceptors.request.use(
//   config => {
//     const token = localStorage.getItem('token')
//     if (token) {
//       config.headers.Authorization = `Bearer ${token}`
//     }
//     return config
//   },
//   error => {
//     return Promise.reject(error)
//   }
// )

// export default api

// src/api.js
import axios from 'axios'
import { useRouter } from 'vue-router'

// 创建axios实例
const api = axios.create({
  baseURL: 'http://127.0.0.1:5050/api',
  timeout: 10000,
})

// 添加请求拦截器：自动携带token
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// 添加响应拦截器：处理错误和token过期
api.interceptors.response.use(
  (response) => {
    return response
  },
  (error) => {
    if (error.response) {
      // 401未授权，清除token并跳转登录
      if (error.response.status === 401) {
        localStorage.removeItem('token')
        localStorage.removeItem('role')
        localStorage.removeItem('user_id')
        localStorage.removeItem('username')
        window.location.href = '/login'
      }
      console.error(`错误响应: ${error.response.status}`, error.response.data)
    } else {
      console.error('网络错误:', error.message)
    }
    return Promise.reject(error)
  }
)

export default api