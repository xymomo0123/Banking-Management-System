<template>
  <div class="discount-setting-container">
    <div class="page-header">
      <h1 class="page-title">优惠管理</h1>
      <p class="page-subtitle">设置贷款优惠</p>
      <button class="btn btn-primary" @click="openCreateModal">
        <span class="icon">+</span>
        创建优惠策略
      </button>
    </div>

    <!-- 错误/成功提示 -->
    <div v-if="errorMsg" class="alert alert-error">{{ errorMsg }}</div>
    <div v-if="successMsg" class="alert alert-success">{{ successMsg }}</div>

    <!-- 优惠策略列表 -->
    <div v-if="loading" class="loading">加载中...</div>
    <div v-else-if="discounts.length === 0" class="empty-state">暂无优惠策略</div>
    <div v-else class="discounts-list">
      <div v-for="discount in discounts" :key="discount.policy_id" class="discount-card">
        <div class="card-header">
          <h3>优惠策略 #{{ discount.policy_id }}</h3>
          <button class="btn btn-sm btn-danger" @click="deleteDiscount(discount.policy_id)">删除</button>
        </div>
        <div class="card-body">
          <div class="info-grid">
            <div class="info-item">
              <span class="label">所属项目：</span>
              <span class="value">{{ getProjectName(discount.project_id) }}</span>
            </div>
            <div class="info-item">
              <span class="label">折扣率：</span>
              <span class="value highlight">{{ (discount.discount_rate * 100).toFixed(2) }}%</span>
            </div>
            <div class="info-item">
              <span class="label">生效日期：</span>
              <span class="value">{{ discount.start_date || '无限制' }}</span>
            </div>
            <div class="info-item">
              <span class="label">失效日期：</span>
              <span class="value">{{ discount.end_date || '无限制' }}</span>
            </div>
          </div>
          <div v-if="discount.conditions && discount.conditions.length > 0" class="conditions-section">
            <h4>优惠条件：</h4>
            <div class="conditions-list">
              <div v-for="(condition, idx) in discount.conditions" :key="idx" class="condition-item">
                <span class="condition-text">
                  {{ condition.field_name }} {{ condition.operator }} {{ condition.condition_value }}
                </span>
              </div>
            </div>
          </div>
          <div v-else class="conditions-section">
            <p class="text-muted">无特定条件（适用于所有客户）</p>
          </div>
          <button class="btn btn-sm" @click="openAddConditionModal(discount)">添加条件</button>
        </div>
      </div>
    </div>

    <!-- 创建优惠策略模态框 -->
    <div v-if="showCreateModal" class="modal-overlay" @click="showCreateModal = false">
      <div class="modal-content" @click.stop>
        <div class="modal-header">
          <h3>创建优惠策略</h3>
          <button class="modal-close" @click="showCreateModal = false">×</button>
        </div>
        <div class="modal-body">
          <form @submit.prevent="createDiscount">
            <div class="form-group">
              <label>所属项目 *</label>
              <select v-model="discountForm.project_id" required>
                <option value="">请选择</option>
                <option v-for="project in projects" :key="project.project_id" :value="project.project_id">
                  {{ project.project_name }}
                </option>
              </select>
            </div>
            <div class="form-group">
              <label>折扣率 *</label>
              <input 
                v-model.number="discountForm.discount_rate" 
                type="number" 
                min="0" 
                max="1" 
                step="0.0001" 
                required 
              />
              <small>例如：0.05 表示利率减免5%</small>
            </div>
            <div class="form-group">
              <label>生效日期</label>
              <input v-model="discountForm.start_date" type="date" />
              <small>留空表示立即生效</small>
            </div>
            <div class="form-group">
              <label>失效日期</label>
              <input v-model="discountForm.end_date" type="date" />
              <small>留空表示永久有效</small>
            </div>
            <div class="form-actions">
              <button type="button" class="btn btn-outline" @click="showCreateModal = false">取消</button>
              <button type="submit" class="btn btn-primary" :disabled="submitting">
                {{ submitting ? '创建中...' : '创建' }}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>

    <!-- 添加条件模态框 -->
    <div v-if="showConditionModal" class="modal-overlay" @click="showConditionModal = false">
      <div class="modal-content" @click.stop>
        <div class="modal-header">
          <h3>添加优惠条件</h3>
          <button class="modal-close" @click="showConditionModal = false">×</button>
        </div>
        <div class="modal-body">
          <form @submit.prevent="addCondition">
            <div class="form-group">
              <label>字段名 *</label>
              <select v-model="conditionForm.field_name" required>
                <option value="">请选择</option>
                <option value="gender">性别</option>
                <option value="occupation">职业</option>
                <option value="title">职称</option>
                <option value="annual_income">年收入</option>
                <option value="employment_years">就职年限</option>
                <option value="marital_status">婚姻状况</option>
              </select>
            </div>
            <div class="form-group">
              <label>操作符 *</label>
              <select v-model="conditionForm.operator" required>
                <option value="">请选择</option>
                <option value="=">等于 (=)</option>
                <option value=">=">大于等于 (>=)</option>
                <option value="<=">小于等于 (<=)</option>
                <option value=">">大于 (>)</option>
                <option value="<">小于 (<)</option>
              </select>
            </div>
            <div class="form-group">
              <label>条件值 *</label>
              <input v-model="conditionForm.condition_value" type="text" required />
              <small>例如：教师、100000、5等</small>
            </div>
            <div class="form-actions">
              <button type="button" class="btn btn-outline" @click="showConditionModal = false">取消</button>
              <button type="submit" class="btn btn-primary" :disabled="submitting">
                {{ submitting ? '添加中...' : '添加' }}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import api from '../../api'
import '../../styles/admin/common.css'

const loading = ref(false)
const discounts = ref([])
const projects = ref([])
const errorMsg = ref('')
const successMsg = ref('')
const showCreateModal = ref(false)
const showConditionModal = ref(false)
const submitting = ref(false)
const currentPolicyId = ref(null)

const discountForm = ref({
  project_id: '',
  discount_rate: 0,
  start_date: '',
  end_date: ''
})

const conditionForm = ref({
  field_name: '',
  operator: '',
  condition_value: ''
})

// 获取项目名称
const getProjectName = (projectId) => {
  const project = projects.value.find(p => p.project_id === projectId)
  return project ? project.project_name : `项目 #${projectId}`
}

// 加载优惠策略
const loadDiscounts = async () => {
  loading.value = true
  errorMsg.value = ''
  try {
    const response = await api.get('/admin/discounts')
    discounts.value = response.data.discounts || []
  } catch (error) {
    console.error('加载优惠策略失败:', error)
    errorMsg.value = error.response?.data?.error || '加载优惠策略失败'
  } finally {
    loading.value = false
  }
}

// 加载项目列表
const loadProjects = async () => {
  try {
    const response = await api.get('/admin/projects', { params: { active: 'all' } })
    projects.value = response.data.projects || []
  } catch (error) {
    console.error('加载项目失败:', error)
  }
}

// 打开创建模态框
const openCreateModal = () => {
  discountForm.value = {
    project_id: '',
    discount_rate: 0,
    start_date: '',
    end_date: ''
  }
  showCreateModal.value = true
}

// 创建优惠策略
const createDiscount = async () => {
  submitting.value = true
  errorMsg.value = ''
  successMsg.value = ''
  try {
    const data = {
      project_id: discountForm.value.project_id,
      discount_rate: discountForm.value.discount_rate,
      start_date: discountForm.value.start_date || null,
      end_date: discountForm.value.end_date || null
    }
    await api.post('/admin/discounts/create', data)
    successMsg.value = '优惠策略创建成功！'
    showCreateModal.value = false
    await loadDiscounts()
    setTimeout(() => {
      successMsg.value = ''
    }, 3000)
  } catch (error) {
    console.error('创建优惠策略失败:', error)
    errorMsg.value = error.response?.data?.error || '创建优惠策略失败'
  } finally {
    submitting.value = false
  }
}

// 打开添加条件模态框
const openAddConditionModal = (discount) => {
  currentPolicyId.value = discount.policy_id
  conditionForm.value = {
    field_name: '',
    operator: '',
    condition_value: ''
  }
  showConditionModal.value = true
}

// 添加条件
const addCondition = async () => {
  submitting.value = true
  errorMsg.value = ''
  successMsg.value = ''
  try {
    await api.post('/admin/discounts/conditions/add', {
      policy_id: currentPolicyId.value,
      ...conditionForm.value
    })
    successMsg.value = '条件添加成功！'
    showConditionModal.value = false
    await loadDiscounts()
    setTimeout(() => {
      successMsg.value = ''
    }, 3000)
  } catch (error) {
    console.error('添加条件失败:', error)
    errorMsg.value = error.response?.data?.error || '添加条件失败'
  } finally {
    submitting.value = false
  }
}

// 删除优惠策略
const deleteDiscount = async (policyId) => {
  if (!confirm('确定要删除该优惠策略吗？')) return
  
  try {
    await api.post('/admin/discounts/delete', { policy_id: policyId })
    successMsg.value = '优惠策略删除成功！'
    await loadDiscounts()
    setTimeout(() => {
      successMsg.value = ''
    }, 3000)
  } catch (error) {
    errorMsg.value = error.response?.data?.error || '删除失败'
  }
}

onMounted(async () => {
  await loadProjects()
  await loadDiscounts()
})
</script>

<style scoped>
.discount-setting-container {
  padding: 20px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.discounts-list {
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.discount-card {
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  padding: 20px;
  background: white;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 15px;
  padding-bottom: 15px;
  border-bottom: 1px solid #f0f0f0;
}

.card-header h3 {
  margin: 0;
  font-size: 18px;
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 15px;
  margin-bottom: 15px;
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

.info-item .value.highlight {
  color: #fa8c16;
  font-size: 16px;
}

.conditions-section {
  margin-top: 15px;
  padding-top: 15px;
  border-top: 1px solid #f0f0f0;
}

.conditions-section h4 {
  margin: 0 0 10px 0;
  font-size: 14px;
}

.conditions-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.condition-item {
  padding: 6px 12px;
  background: #f5f5f5;
  border-radius: 4px;
  font-size: 12px;
}

.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.modal-content {
  background: white;
  border-radius: 8px;
  width: 90%;
  max-width: 600px;
  max-height: 90vh;
  overflow-y: auto;
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 20px;
  border-bottom: 1px solid #f0f0f0;
}

.modal-header h3 {
  margin: 0;
}

.modal-close {
  background: none;
  border: none;
  font-size: 24px;
  cursor: pointer;
  color: #999;
}

.modal-body {
  padding: 20px;
}

.form-group {
  margin-bottom: 15px;
}

.form-group label {
  display: block;
  margin-bottom: 5px;
  color: #333;
  font-weight: 500;
}

.form-group input,
.form-group select {
  width: 100%;
  padding: 8px 12px;
  border: 1px solid #d9d9d9;
  border-radius: 4px;
  font-size: 14px;
}

.form-group small {
  display: block;
  margin-top: 5px;
  color: #999;
  font-size: 12px;
}

.form-actions {
  display: flex;
  gap: 10px;
  justify-content: flex-end;
  margin-top: 20px;
}

.btn {
  padding: 8px 16px;
  border-radius: 4px;
  border: 1px solid #d9d9d9;
  cursor: pointer;
  font-size: 14px;
}

.btn-sm {
  padding: 6px 12px;
  font-size: 12px;
}

.btn-primary {
  background: #1890ff;
  color: white;
  border-color: #1890ff;
}

.btn-outline {
  background: white;
  color: #1890ff;
  border-color: #1890ff;
}

.btn-danger {
  background: #ff4d4f;
  color: white;
  border-color: #ff4d4f;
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

.text-muted {
  color: #999;
  font-size: 14px;
}
</style>
