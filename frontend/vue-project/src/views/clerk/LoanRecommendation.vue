<template>
  <div class="loan-recommendation-container">
    <div class="page-header">
      <h1 class="page-title">贷款项目推荐</h1>
      <p class="page-subtitle">推荐匹配的贷款项目</p>
    </div>

    <!-- 查询客户 -->
    <div class="search-section">
      <form @submit.prevent="searchCustomer">
        <div class="form-group">
          <label>客户ID或手机号</label>
          <input v-model="searchKeyword" type="text" placeholder="请输入客户ID或手机号" required />
        </div>
        <button type="submit" class="btn btn-primary" :disabled="searching">
          {{ searching ? '查询中...' : '查询客户' }}
        </button>
      </form>
    </div>

    <!-- 客户信息 -->
    <div v-if="customer" class="customer-info">
      <h3>客户信息</h3>
      <div class="info-grid">
        <div class="info-item">
          <span class="label">客户ID：</span>
          <span class="value">{{ customer.customer_id }}</span>
        </div>
        <div class="info-item">
          <span class="label">姓名：</span>
          <span class="value">{{ customer.name }}</span>
        </div>
        <div class="info-item">
          <span class="label">性别：</span>
          <span class="value">{{ customer.gender === 'M' ? '男' : '女' }}</span>
        </div>
        <div class="info-item">
          <span class="label">职业：</span>
          <span class="value">{{ customer.occupation || '-' }}</span>
        </div>
        <div class="info-item">
          <span class="label">年收入：</span>
          <span class="value">¥{{ formatMoney(customer.annual_income) }}</span>
        </div>
        <div class="info-item">
          <span class="label">手机号：</span>
          <span class="value">{{ customer.phone }}</span>
        </div>
      </div>
    </div>

    <!-- 贷款项目列表 -->
    <div v-if="customer" class="projects-section">
      <h3>可推荐项目</h3>
      <div v-if="loading" class="loading">加载中...</div>
      <div v-else-if="projects.length === 0" class="empty-state">暂无可用项目</div>
      <div v-else class="projects-list">
        <div v-for="project in projects" :key="project.project_id" class="project-card">
          <div class="card-header">
            <h4>{{ project.project_name }}</h4>
            <span class="repayment-method">{{ project.repayment_method }}</span>
          </div>
          <div class="card-body">
            <div class="project-info">
              <div class="info-row">
                <span class="label">额度范围：</span>
                <span class="value">¥{{ formatMoney(project.min_amount) }} - ¥{{ formatMoney(project.max_amount) }}</span>
              </div>
              <div class="info-row">
                <span class="label">期限范围：</span>
                <span class="value">{{ project.min_term_months }} - {{ project.max_term_months }} 个月</span>
              </div>
              <div class="info-row">
                <span class="label">利率范围：</span>
                <span class="value">{{ (project.min_annual_rate * 100).toFixed(2) }}% - {{ (project.max_annual_rate * 100).toFixed(2) }}%</span>
              </div>
            </div>
            <button 
              class="btn btn-primary" 
              @click="recommendProject(project.project_id)"
              :disabled="recommending || !canRecommend"
            >
              {{ recommending ? '推荐中...' : '推荐此项目' }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- 错误/成功提示 -->
    <div v-if="errorMsg" class="alert alert-error">{{ errorMsg }}</div>
    <div v-if="successMsg" class="alert alert-success">{{ successMsg }}</div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import api from '../../api'
import '../../styles/clerk/common.css'

const searching = ref(false)
const loading = ref(false)
const recommending = ref(false)
const searchKeyword = ref('')
const customer = ref(null)
const projects = ref([])
const errorMsg = ref('')
const successMsg = ref('')

// 计算是否可以推荐
const canRecommend = computed(() => {
  return customer.value && customer.value.customer_id
})

// 格式化金额
const formatMoney = (amount) => {
  return Number(amount || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

// 查询客户
const searchCustomer = async () => {
  if (!searchKeyword.value || !searchKeyword.value.trim()) {
    errorMsg.value = '请输入客户ID或手机号'
    return
  }
  
  searching.value = true
  errorMsg.value = ''
  customer.value = null
  projects.value = []
  
  try {
    const keyword = searchKeyword.value.trim()
    // 判断是手机号还是客户ID
    // 手机号：11位数字
    // 客户ID：数字，但不是11位
    const isPhone = /^1[3-9]\d{9}$/.test(keyword) // 11位数字且以1开头
    const isCustomerId = /^\d+$/.test(keyword) && !isPhone // 纯数字但不是手机号格式
    
    let requestData = {}
    if (isPhone) {
      requestData = { phone: keyword }
    } else if (isCustomerId) {
      requestData = { customer_id: parseInt(keyword) }
    } else {
      // 既不是手机号也不是纯数字，尝试按手机号查询
      requestData = { phone: keyword }
    }
    
    const response = await api.post('/clerk/customers/filter', requestData)
    
    if (response.data.customers && response.data.customers.length > 0) {
      customer.value = response.data.customers[0]
      await loadProjects()
    } else {
      errorMsg.value = '未找到该客户，请检查输入的客户ID或手机号是否正确'
    }
  } catch (error) {
    console.error('查询客户失败:', error)
    errorMsg.value = error.response?.data?.error || '查询客户失败'
  } finally {
    searching.value = false
  }
}

// 加载项目列表
const loadProjects = async () => {
  loading.value = true
  try {
    const response = await api.get('/clerk/projects', { params: { active: 'true' } })
    projects.value = response.data.projects || []
  } catch (error) {
    console.error('加载项目失败:', error)
    errorMsg.value = error.response?.data?.error || '加载项目失败'
  } finally {
    loading.value = false
  }
}

// 推荐项目
const recommendProject = async (projectId) => {
  if (!customer.value) {
    errorMsg.value = '请先查询客户信息'
    return
  }
  
  if (!customer.value.customer_id) {
    errorMsg.value = '客户ID不存在，请重新查询客户'
    return
  }
  
  recommending.value = true
  errorMsg.value = ''
  successMsg.value = ''
  
  try {
    console.log('推荐项目:', {
      customer_id: customer.value.customer_id,
      project_id: projectId
    })
    
    const response = await api.post(`/clerk/customers/${customer.value.customer_id}/recommend`, {
      project_ids: [projectId]
    })
    
    console.log('推荐成功:', response.data)
    successMsg.value = response.data.message || '推荐成功！'
    
    // 清除成功消息
    setTimeout(() => {
      successMsg.value = ''
    }, 3000)
  } catch (error) {
    console.error('推荐失败:', error)
    console.error('错误详情:', error.response?.data)
    errorMsg.value = error.response?.data?.error || '推荐失败，请稍后重试'
    
    // 清除错误消息
    setTimeout(() => {
      errorMsg.value = ''
    }, 5000)
  } finally {
    recommending.value = false
  }
}
</script>

<style scoped>
.loan-recommendation-container {
  padding: 20px;
}

.search-section {
  background: white;
  padding: 20px;
  border-radius: 8px;
  margin-bottom: 20px;
}

.search-section form {
  display: flex;
  gap: 15px;
  align-items: flex-end;
}

.form-group {
  flex: 1;
}

.form-group label {
  display: block;
  margin-bottom: 5px;
  color: #333;
  font-weight: 500;
}

.form-group input {
  width: 100%;
  padding: 8px 12px;
  border: 1px solid #d9d9d9;
  border-radius: 4px;
  font-size: 14px;
}

.customer-info {
  background: white;
  padding: 20px;
  border-radius: 8px;
  margin-bottom: 20px;
}

.customer-info h3 {
  margin: 0 0 15px 0;
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 15px;
}

.info-item {
  display: flex;
  flex-direction: column;
}

.info-item .label {
  color: #666;
  font-size: 12px;
  margin-bottom: 4px;
}

.info-item .value {
  font-weight: 500;
  color: #333;
}

.projects-section {
  background: white;
  padding: 20px;
  border-radius: 8px;
}

.projects-section h3 {
  margin: 0 0 20px 0;
}

.projects-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
  gap: 20px;
}

.project-card {
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 15px;
  padding-bottom: 15px;
  border-bottom: 1px solid #f0f0f0;
}

.card-header h4 {
  margin: 0;
  font-size: 16px;
}

.repayment-method {
  padding: 4px 12px;
  background: #f0f0f0;
  border-radius: 4px;
  font-size: 12px;
}

.project-info {
  margin-bottom: 15px;
}

.info-row {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
  font-size: 14px;
}

.info-row .label {
  color: #666;
}

.info-row .value {
  font-weight: 500;
  color: #333;
}

.btn {
  padding: 8px 16px;
  border-radius: 4px;
  border: 1px solid #d9d9d9;
  cursor: pointer;
  font-size: 14px;
}

.btn-primary {
  background: #1890ff;
  color: white;
  border-color: #1890ff;
}

.alert {
  padding: 12px 16px;
  border-radius: 4px;
  margin-bottom: 20px;
}

.alert-error {
  background: #fff2f0;
  border: 1px solid #ffccc7;
  color: #ff4d4f;
}

.alert-success {
  background: #f6ffed;
  border: 1px solid #b7eb8f;
  color: #52c41a;
}

.loading, .empty-state {
  text-align: center;
  padding: 40px;
  color: #999;
}
</style>
