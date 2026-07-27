<template>
  <div class="auth-container">
    <!-- 顶部欢迎横幅 -->
    <div class="welcome-banner">
      <h1>智投存贷欢迎您</h1>
      <p>安全理财从这里开始</p>
    </div>

    <!-- 登录表单区域 -->
    <div class="auth-content">
      <div class="auth-card">
        <!-- 标题 -->
        <div class="auth-title">
          <h2>登录账户</h2>
          <p>请输入您的账户信息</p>
        </div>

        <!-- 错误提示 -->
        <div v-if="errorMsg" class="error-message">
          {{ errorMsg }}
        </div>

        <!-- 登录表单 -->
        <form @submit.prevent="handleLogin">
          <!-- 用户名输入 -->
          <div class="form-group">
            <label for="username">用户名</label>
            <input
              type="text"
              id="username"
              v-model="username"
              class="form-input"
              placeholder="请输入用户名"
              required
            />
          </div>

          <!-- 密码输入 -->
          <div class="form-group">
            <label for="password">密码</label>
            <input
              type="password"
              id="password"
              v-model="password"
              class="form-input"
              placeholder="请输入密码"
              required
            />
          </div>

          <!-- 提交按钮 -->
          <button type="submit" class="submit-btn">
            立即登录
          </button>
        </form>

        <!-- 底部注册链接 -->
        <div class="auth-footer">
          <p>
            还没有账户？
            <router-link to="/register" class="auth-link">
              立即注册
            </router-link>
          </p>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import api from '../api'
import '../styles/auth.css' // 引入独立样式

const router = useRouter()

// 表单数据
const username = ref('')
const password = ref('')
const errorMsg = ref('')

// 登录处理函数
const handleLogin = async () => {
  errorMsg.value = '' // 清空之前的错误信息

  try {
    // 调用后端登录接口
    const response = await api.post('/auth/login', {
      username: username.value,
      password: password.value
    })

    // 登录成功，保存token和用户信息
    const { token, role, user_id, username: uname } = response.data
    localStorage.setItem('token', token)
    localStorage.setItem('role', role)
    localStorage.setItem('user_id', user_id)
    localStorage.setItem('username', uname)

    // 配置后续请求的token
    api.defaults.headers.common['Authorization'] = `Bearer ${token}`

    // 根据角色跳转到对应页面
    const roleRoutes = {
      admin: '/admin',
      auditor: '/auditor',
      clerk: '/clerk',
      customer: '/customer'
    }

    router.push(roleRoutes[role] || '/customer-dashboard')
  } catch (error) {
    // 处理登录错误
    if (error.response && error.response.data) {
      errorMsg.value = error.response.data.error || '登录失败'
    } else {
      errorMsg.value = '网络错误，请稍后重试'
    }
  }
}
</script>