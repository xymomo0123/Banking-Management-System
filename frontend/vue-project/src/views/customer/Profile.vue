<template>
  <div class="profile-container">
    <div class="page-header">
      <h1 class="page-title">管理个人信息</h1>
      <p class="page-subtitle">维护和更新您的个人基础信息</p>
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
        <h3 class="card-title">基本信息</h3>
      </div>
      
      <div class="card-body">
        <form @submit.prevent="handleSubmit" class="profile-form">
          <!-- 姓名 -->
          <div class="form-group required-field">
            <label class="form-label">姓名</label>
            <input
              type="text"
              v-model="formData.name"
              class="form-input"
              placeholder="请输入真实姓名"
              required
            />
          </div>

          <!-- 性别 -->
          <div class="form-group required-field">
            <label class="form-label">性别</label>
            <div class="gender-selector">
              <label class="gender-option">
                <input
                  type="radio"
                  v-model="formData.gender"
                  value="M"
                />
                <span>男</span>
              </label>
              <label class="gender-option">
                <input
                  type="radio"
                  v-model="formData.gender"
                  value="F"
                />
                <span>女</span>
              </label>
            </div>
          </div>

          <!-- 出生日期 -->
          <div class="form-group">
            <label class="form-label">出生日期</label>
            <input
              type="date"
              v-model="formData.birth_date"
              class="form-input"
            />
          </div>

          <!-- 身份证号 -->
          <div class="form-group required-field">
            <label class="form-label">身份证号</label>
            <input
              type="text"
              v-model="formData.id_card"
              class="form-input"
              placeholder="请输入18位身份证号"
              maxlength="18"
              required
            />
          </div>

          <!-- 手机号 -->
          <div class="form-group required-field">
            <label class="form-label">手机号</label>
            <input
              type="tel"
              v-model="formData.phone"
              class="form-input"
              placeholder="请输入11位手机号"
              maxlength="11"
              required
            />
          </div>

          <!-- 职业 -->
          <div class="form-group">
            <label class="form-label">职业</label>
            <input
              type="text"
              v-model="formData.occupation"
              class="form-input"
              placeholder="如：教师、工程师、医生等"
            />
          </div>

          <!-- 职称 -->
          <div class="form-group">
            <label class="form-label">职称</label>
            <input
              type="text"
              v-model="formData.title"
              class="form-input"
              placeholder="如：高级工程师、主治医师等"
            />
          </div>

          <!-- 工作单位 -->
          <div class="form-group">
            <label class="form-label">工作单位</label>
            <input
              type="text"
              v-model="formData.employer"
              class="form-input"
              placeholder="请输入工作单位名称"
            />
          </div>

          <!-- 年收入 -->
          <div class="form-group">
            <label class="form-label">年收入（元）</label>
            <input
              type="number"
              v-model="formData.annual_income"
              class="form-input"
              placeholder="请输入年收入"
              min="0"
              step="1000"
            />
          </div>

          <!-- 就职年限 -->
          <div class="form-group">
            <label class="form-label">就职年限（年）</label>
            <input
              type="number"
              v-model="formData.employment_years"
              class="form-input"
              placeholder="请输入就职年限"
              min="0"
              max="50"
            />
          </div>

          <!-- 婚姻状况 -->
          <div class="form-group">
            <label class="form-label">婚姻状况</label>
            <div class="marital-selector">
              <label class="marital-option">
                <input
                  type="radio"
                  v-model="formData.marital_status"
                  value="未婚"
                />
                <span>未婚</span>
              </label>
              <label class="marital-option">
                <input
                  type="radio"
                  v-model="formData.marital_status"
                  value="已婚"
                />
                <span>已婚</span>
              </label>
              <label class="marital-option">
                <input
                  type="radio"
                  v-model="formData.marital_status"
                  value="离异"
                />
                <span>离异</span>
              </label>
              <label class="marital-option">
                <input
                  type="radio"
                  v-model="formData.marital_status"
                  value="丧偶"
                />
                <span>丧偶</span>
              </label>
            </div>
          </div>

          <!-- 地址 -->
          <div class="form-group full-width">
            <label class="form-label">联系地址</label>
            <input
              type="text"
              v-model="formData.address"
              class="form-input"
              placeholder="请输入详细地址"
            />
          </div>

          <!-- 提交按钮 -->
          <div class="form-actions full-width">
            <button
              type="button"
              class="btn btn-outline"
              @click="loadProfile"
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
              {{ loading ? '保存中...' : '保存信息' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import api from '../../api'
import '../../styles/customer/profile.css'

// 响应式数据
const loading = ref(false)
const successMsg = ref('')
const errorMsg = ref('')
const isInitialLoad = ref(true)  // 新增：标记是否为初始加载

// 表单数据
const formData = ref({
  name: '',
  gender: '',
  birth_date: '',
  id_card: '',
  phone: '',
  address: '',
  occupation: '',
  title: '',
  employer: '',
  annual_income: '',
  employment_years: '',
  marital_status: '未婚'
})

// 加载个人信息
const loadProfile = async () => {
  loading.value = true
  if (!isInitialLoad.value) {
    errorMsg.value = ''  // 只在非初始加载时清除错误信息
  }
  
  try {
    const response = await api.get('/customer/profile')
    
    // 填充表单数据
    Object.keys(formData.value).forEach(key => {
      if (response.data[key] !== null && response.data[key] !== undefined && response.data[key] !== '') {
        formData.value[key] = response.data[key]
      }
    })
    
    // 如果是初始加载且没有数据，不显示错误
    if (isInitialLoad.value) {
      isInitialLoad.value = false
    }
    
  } catch (error) {
    console.error('加载个人信息失败:', error)
    
    // 只在非初始加载时显示错误，或者初始加载时有网络问题才显示
    if (!isInitialLoad.value || (error.code && error.code !== 'ERR_NETWORK')) {
      if (error.response?.status === 404) {
        // 404 表示用户还没有个人信息，这是正常的
        console.log('用户尚未完善个人信息')
      } else {
        errorMsg.value = '加载个人信息失败，请检查网络连接'
      }
    }
    
    if (isInitialLoad.value) {
      isInitialLoad.value = false
    }
  } finally {
    loading.value = false
  }
}

// 提交表单
const handleSubmit = async () => {
  loading.value = true
  successMsg.value = ''
  errorMsg.value = ''
  
  try {
    // 数据验证
    if (!formData.value.name.trim()) {
      throw new Error('姓名不能为空')
    }
    if (!formData.value.gender) {
      throw new Error('请选择性别')
    }
    if (!formData.value.id_card.trim()) {
      throw new Error('身份证号不能为空')
    }
    if (!formData.value.phone.trim()) {
      throw new Error('手机号不能为空')
    }
    
    // 身份证号格式验证
    const idCardRegex = /^[1-9]\d{5}(18|19|20)\d{2}((0[1-9])|(1[0-2]))(([0-2][1-9])|10|20|30|31)\d{3}[0-9Xx]$/
    if (!idCardRegex.test(formData.value.id_card)) {
      throw new Error('身份证号格式不正确')
    }
    
    // 手机号格式验证
    const phoneRegex = /^1[3-9]\d{9}$/
    if (!phoneRegex.test(formData.value.phone)) {
      throw new Error('手机号格式不正确')
    }
    
    // 提交数据
    const response = await api.post('/customer/profile/update', formData.value)
    
    successMsg.value = response.data.message || '个人信息保存成功！'
    
    // 3秒后清除成功提示
    setTimeout(() => {
      successMsg.value = ''
    }, 3000)
    
  } catch (error) {
    console.error('保存个人信息失败:', error)
    
    if (error.message) {
      errorMsg.value = error.message
    } else if (error.response?.data?.message) {
      errorMsg.value = error.response.data.message
    } else if (error.response?.data?.error) {
      errorMsg.value = error.response.data.error
    } else {
      errorMsg.value = '保存失败，请检查网络连接后重试'
    }
  } finally {
    loading.value = false
  }
}

// 页面加载时获取个人信息
onMounted(() => {
  loadProfile()
})
</script>