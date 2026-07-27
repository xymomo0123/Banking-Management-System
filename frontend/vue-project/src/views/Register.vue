<template>
  <div class="auth-container">
    <!-- 顶部欢迎横幅 -->
    <div class="welcome-banner">
      <h1>智投存贷欢迎您</h1>
      <p>安全理财从这里开始</p>
    </div>

    <!-- 注册表单区域 -->
    <div class="auth-content">
      <div class="auth-card">
        <!-- 标题 -->
        <div class="auth-title">
          <h2>注册新账户</h2>
          <p>填写以下信息完成注册</p>
        </div>

        <!-- 错误/成功提示 -->
        <div v-if="errorMsg" class="error-message">
          {{ errorMsg }}
        </div>
        <div v-if="successMsg" class="success-message">
          {{ successMsg }}
        </div>

        <!-- 注册表单 -->
        <form @submit.prevent="handleRegister">
          <!-- 用户名输入 -->
          <div class="form-group">
            <label for="username">用户名</label>
            <input
              type="text"
              id="username"
              v-model="username"
              class="form-input"
              placeholder="请设置用户名"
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
              placeholder="请设置密码（至少6位）"
              required
              minlength="6"
            />
          </div>

          <!-- 确认密码 -->
          <div class="form-group">
            <label for="confirmPassword">确认密码</label>
            <input
              type="password"
              id="confirmPassword"
              v-model="confirmPassword"
              class="form-input"
              placeholder="请再次输入密码"
              required
            />
          </div>

          <!-- 角色选择 -->
          <div class="form-group">
            <label for="role">选择角色</label>
            <select
              id="role"
              v-model="role"
              class="form-select"
              required
            >
              <option value="customer">客户（普通用户）</option>
              <option value="clerk">职员（业务办理）</option>
              <option value="auditor">审计员（审核监督）</option>
              <option value="admin">管理员（系统管理）</option>
            </select>
            <p class="role-hint">请根据实际身份选择对应角色</p>
          </div>

          <!-- 提交按钮 -->
          <button type="submit" class="submit-btn">
            立即注册
          </button>
        </form>

        <!-- 底部登录链接 -->
        <div class="auth-footer">
          <p>
            已有账户？
            <router-link to="/login" class="auth-link">
              立即登录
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
const confirmPassword = ref('')
const role = ref('customer') // 默认角色为客户
const errorMsg = ref('')
const successMsg = ref('')

// 注册处理函数
const handleRegister = async () => {
  errorMsg.value = ''
  successMsg.value = ''

  // 前端验证：密码一致性
  if (password.value !== confirmPassword.value) {
    errorMsg.value = '两次输入的密码不一致'
    return
  }

  try {
    // 调用后端注册接口
    await api.post('/auth/register', {
      username: username.value,
      password: password.value,
      role: role.value
    })

    // 注册成功
    successMsg.value = '注册成功！2秒后跳转到登录页面...'
    
    // 2秒后跳转到登录页
    setTimeout(() => {
      router.push('/login')
    }, 2000)

  } catch (error) {
    // 处理注册错误
    if (error.response && error.response.data) {
      errorMsg.value = error.response.data.error || '注册失败'
    } else {
      errorMsg.value = '网络错误，请稍后重试'
    }
  }
}
</script>