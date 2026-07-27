<template>
  <div class="profile-container">
    <div class="page-header">
      <h1 class="page-title">账户设置</h1>
      <p class="page-subtitle">修改密码和其他账户设置</p>
    </div>

    <!-- 成功提示 -->
    <div v-if="successMsg" class="success-message">
      <span class="icon">✅</span>
      {{ successMsg }}
    </div>

    <!-- 错误提示 -->
    <div v-if="errorMsg" class="error-message">
      <span class="icon">❌</span>
      {{ errorMsg }}
    </div>

    <div class="card" :class="{ 'loading-overlay': loading }">
      <div class="card-header">
        <h3 class="card-title">修改密码</h3>
      </div>
      
      <div class="card-body">
        <form @submit.prevent="handleResetPassword" class="profile-form">
          <!-- 身份证号验证 -->
          <div class="form-group required-field">
            <label class="form-label">身份证号</label>
            <input
              type="text"
              v-model="passwordForm.id_card"
              class="form-input"
              placeholder="请输入身份证号进行身份验证"
              maxlength="18"
              required
            />
          </div>

          <!-- 手机号验证 -->
          <div class="form-group required-field">
            <label class="form-label">手机号</label>
            <input
              type="tel"
              v-model="passwordForm.phone"
              class="form-input"
              placeholder="请输入手机号进行身份验证"
              maxlength="11"
              required
            />
          </div>

          <!-- 新密码 -->
          <div class="form-group required-field full-width">
            <label class="form-label">新密码</label>
            <input
              type="password"
              v-model="passwordForm.new_password"
              class="form-input"
              placeholder="请输入新密码（至少6位）"
              minlength="6"
              required
            />
          </div>

          <!-- 确认新密码 -->
          <div class="form-group required-field full-width">
            <label class="form-label">确认新密码</label>
            <input
              type="password"
              v-model="passwordForm.confirm_password"
              class="form-input"
              placeholder="请再次输入新密码"
              minlength="6"
              required
            />
          </div>

          <!-- 提交按钮 -->
          <div class="form-actions full-width">
            <button
              type="button"
              class="btn btn-outline"
              @click="resetForm"
              :disabled="loading"
            >
              重置
            </button>
            <button
              type="submit"
              class="btn btn-primary"
              :class="{ 'btn-loading': loading }"
              :disabled="loading"
            >
              {{ loading ? '修改中...' : '修改密码' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import api from '../../api'
import '../../styles/customer/profile.css'

const router = useRouter()

// 响应式数据
const loading = ref(false)
const successMsg = ref('')
const errorMsg = ref('')

// 密码表单数据
const passwordForm = ref({
  id_card: '',
  phone: '',
  new_password: '',
  confirm_password: ''
})

// 重置表单
const resetForm = () => {
  passwordForm.value = {
    id_card: '',
    phone: '',
    new_password: '',
    confirm_password: ''
  }
  errorMsg.value = ''
  successMsg.value = ''
}

// 修改密码
const handleResetPassword = async () => {
  loading.value = true
  successMsg.value = ''
  errorMsg.value = ''
  
  try {
    // 前端验证
    if (!passwordForm.value.id_card.trim()) {
      throw new Error('身份证号不能为空')
    }
    if (!passwordForm.value.phone.trim()) {
      throw new Error('手机号不能为空')
    }
    if (!passwordForm.value.new_password.trim()) {
      throw new Error('新密码不能为空')
    }
    if (passwordForm.value.new_password.length < 6) {
      throw new Error('新密码至少需要6位')
    }
    if (passwordForm.value.new_password !== passwordForm.value.confirm_password) {
      throw new Error('两次输入的密码不一致')
    }
    
    // 身份证号格式验证
    const idCardRegex = /^[1-9]\d{5}(18|19|20)\d{2}((0[1-9])|(1[0-2]))(([0-2][1-9])|10|20|30|31)\d{3}[0-9Xx]$/
    if (!idCardRegex.test(passwordForm.value.id_card)) {
      throw new Error('身份证号格式不正确')
    }
    
    // 手机号格式验证
    const phoneRegex = /^1[3-9]\d{9}$/
    if (!phoneRegex.test(passwordForm.value.phone)) {
      throw new Error('手机号格式不正确')
    }
    
    // 提交修改密码请求
    const response = await api.post('/customer/reset_password', {
      id_card: passwordForm.value.id_card,
      phone: passwordForm.value.phone,
      new_password: passwordForm.value.new_password
    })
    
    successMsg.value = '密码修改成功！3秒后将跳转到登录页面重新登录'
    
    // 清空表单
    resetForm()
    
    // 3秒后跳转到登录页
    setTimeout(() => {
      // 清除本地存储的登录信息
      localStorage.clear()
      // 跳转到登录页
      router.push('/login')
    }, 3000)
    
  } catch (error) {
    console.error('修改密码失败:', error)
    
    if (error.message) {
      errorMsg.value = error.message
    } else if (error.response?.data?.error) {
      errorMsg.value = error.response.data.error
    } else {
      errorMsg.value = '修改密码失败，请检查网络连接后重试'
    }
  } finally {
    loading.value = false
  }
}
</script>