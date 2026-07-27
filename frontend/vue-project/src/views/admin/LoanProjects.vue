<template>
  <div class="loan-projects-container">
    <div class="page-header">
      <h1 class="page-title">贷款项目管理</h1>
      <p class="page-subtitle">管理全部贷款项目</p>
      <button class="btn btn-primary" @click="openCreateModal">
        <span class="icon">+</span>
        创建新项目
      </button>
    </div>

    <!-- 筛选 -->
    <div class="filter-section">
      <select v-model="filterActive" @change="loadProjects">
        <option value="true">仅显示启用项目</option>
        <option value="false">仅显示禁用项目</option>
        <option value="all">显示全部</option>
      </select>
    </div>

    <!-- 错误/成功提示 -->
    <div v-if="errorMsg" class="alert alert-error">{{ errorMsg }}</div>
    <div v-if="successMsg" class="alert alert-success">{{ successMsg }}</div>

    <!-- 项目列表 -->
    <div v-if="loading" class="loading">加载中...</div>
    <div v-else-if="projects.length === 0" class="empty-state">暂无贷款项目</div>
    <div v-else class="projects-table">
      <table>
        <thead>
          <tr>
            <th>项目名称</th>
            <th>还款方式</th>
            <th>额度范围</th>
            <th>期限范围</th>
            <th>利率范围</th>
            <th>逾期利率</th>
            <th>状态</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="project in projects" :key="project.project_id">
            <td>{{ project.project_name }}</td>
            <td>{{ project.repayment_method }}</td>
            <td>¥{{ formatMoney(project.min_amount) }} - ¥{{ formatMoney(project.max_amount) }}</td>
            <td>{{ project.min_term_months }} - {{ project.max_term_months }} 个月</td>
            <td>{{ (project.min_annual_rate * 100).toFixed(2) }}% - {{ (project.max_annual_rate * 100).toFixed(2) }}%</td>
            <td>{{ (project.overdue_rate * 100).toFixed(2) }}%</td>
            <td>
              <span class="status-badge" :class="project.active ? 'active' : 'inactive'">
                {{ project.active ? '启用' : '禁用' }}
              </span>
            </td>
            <td>
              <button class="btn btn-sm" @click="openEditModal(project)">编辑</button>
              <button 
                class="btn btn-sm btn-danger" 
                @click="deleteProject(project.project_id)"
                v-if="project.active"
              >
                下架
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 创建/编辑模态框 -->
    <div v-if="showModal" class="modal-overlay" @click="showModal = false">
      <div class="modal-content large" @click.stop>
        <div class="modal-header">
          <h3>{{ isEdit ? '编辑项目' : '创建新项目' }}</h3>
          <button class="modal-close" @click="showModal = false">×</button>
        </div>
        <div class="modal-body">
          <form @submit.prevent="handleSubmit">
            <div class="form-group">
              <label>项目名称 *</label>
              <input v-model="formData.project_name" type="text" required />
            </div>
            <div class="form-group">
              <label>还款方式 *</label>
              <select v-model="formData.repayment_method" required>
                <option value="等额本息">等额本息</option>
                <option value="等额本金">等额本金</option>
              </select>
            </div>
            <div class="form-row">
              <div class="form-group">
                <label>最低额度（元） *</label>
                <input v-model.number="formData.min_amount" type="number" min="0" step="1000" required />
              </div>
              <div class="form-group">
                <label>最高额度（元） *</label>
                <input v-model.number="formData.max_amount" type="number" min="0" step="1000" required />
              </div>
            </div>
            <div class="form-row">
              <div class="form-group">
                <label>最短期限（月） *</label>
                <input v-model.number="formData.min_term_months" type="number" min="3" step="3" required />
              </div>
              <div class="form-group">
                <label>最长期限（月） *</label>
                <input v-model.number="formData.max_term_months" type="number" min="3" step="3" required />
              </div>
            </div>
            <div class="form-row">
              <div class="form-group">
                <label>最低年化利率 *</label>
                <input v-model.number="formData.min_annual_rate" type="number" min="0" max="1" step="0.0001" required />
              </div>
              <div class="form-group">
                <label>最高年化利率 *</label>
                <input v-model.number="formData.max_annual_rate" type="number" min="0" max="1" step="0.0001" required />
              </div>
            </div>
            <div class="form-group">
              <label>逾期利率 *</label>
              <input v-model.number="formData.overdue_rate" type="number" min="0" max="1" step="0.0001" required />
            </div>
            <div v-if="isEdit" class="form-group">
              <label>状态</label>
              <select v-model="formData.active">
                <option :value="true">启用</option>
                <option :value="false">禁用</option>
              </select>
            </div>
            <div class="form-actions">
              <button type="button" class="btn btn-outline" @click="showModal = false">取消</button>
              <button type="submit" class="btn btn-primary" :disabled="submitting">
                {{ submitting ? '提交中...' : '确认' }}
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
const projects = ref([])
const errorMsg = ref('')
const successMsg = ref('')
const showModal = ref(false)
const isEdit = ref(false)
const submitting = ref(false)
const filterActive = ref('true')

const formData = ref({
  project_name: '',
  repayment_method: '等额本息',
  min_amount: 0,
  max_amount: 0,
  min_term_months: 3,
  max_term_months: 60,
  min_annual_rate: 0,
  max_annual_rate: 0,
  overdue_rate: 0.3,
  active: true
})

// 格式化金额
const formatMoney = (amount) => {
  return Number(amount || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

// 加载项目列表
const loadProjects = async () => {
  loading.value = true
  errorMsg.value = ''
  try {
    const params = {}
    if (filterActive.value !== 'all') {
      params.active = filterActive.value
    }
    const response = await api.get('/admin/projects', { params })
    projects.value = response.data.projects || []
  } catch (error) {
    console.error('加载项目失败:', error)
    errorMsg.value = error.response?.data?.error || '加载项目失败'
  } finally {
    loading.value = false
  }
}

// 打开创建模态框
const openCreateModal = () => {
  isEdit.value = false
  formData.value = {
    project_name: '',
    repayment_method: '等额本息',
    min_amount: 0,
    max_amount: 0,
    min_term_months: 3,
    max_term_months: 60,
    min_annual_rate: 0,
    max_annual_rate: 0,
    overdue_rate: 0.3,
    active: true
  }
  showModal.value = true
}

// 打开编辑模态框
const openEditModal = (project) => {
  isEdit.value = true
  formData.value = {
    project_id: project.project_id,
    project_name: project.project_name,
    repayment_method: project.repayment_method,
    min_amount: project.min_amount,
    max_amount: project.max_amount,
    min_term_months: project.min_term_months,
    max_term_months: project.max_term_months,
    min_annual_rate: project.min_annual_rate,
    max_annual_rate: project.max_annual_rate,
    overdue_rate: project.overdue_rate,
    active: project.active
  }
  showModal.value = true
}

// 提交表单
const handleSubmit = async () => {
  submitting.value = true
  errorMsg.value = ''
  successMsg.value = ''
  try {
    if (isEdit.value) {
      await api.post('/admin/projects/update', formData.value)
      successMsg.value = '项目更新成功！'
    } else {
      await api.post('/admin/projects/create', formData.value)
      successMsg.value = '项目创建成功！'
    }
    showModal.value = false
    await loadProjects()
    setTimeout(() => {
      successMsg.value = ''
    }, 3000)
  } catch (error) {
    console.error('操作失败:', error)
    errorMsg.value = error.response?.data?.error || '操作失败'
  } finally {
    submitting.value = false
  }
}

// 删除项目（下架）
const deleteProject = async (projectId) => {
  if (!confirm('确定要下架该项目吗？')) return
  
  try {
    await api.post('/admin/projects/delete', { project_id: projectId })
    successMsg.value = '项目已下架！'
    await loadProjects()
    setTimeout(() => {
      successMsg.value = ''
    }, 3000)
  } catch (error) {
    errorMsg.value = error.response?.data?.error || '下架失败'
  }
}

onMounted(() => {
  loadProjects()
})
</script>

<style scoped>
.loan-projects-container {
  padding: 20px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.filter-section {
  margin-bottom: 20px;
}

.filter-section select {
  padding: 8px 12px;
  border: 1px solid #d9d9d9;
  border-radius: 4px;
}

.projects-table {
  background: white;
  border-radius: 8px;
  overflow: hidden;
}

.projects-table table {
  width: 100%;
  border-collapse: collapse;
}

.projects-table th,
.projects-table td {
  padding: 12px;
  text-align: left;
  border-bottom: 1px solid #f0f0f0;
}

.projects-table th {
  background: #fafafa;
  font-weight: 500;
}

.status-badge {
  padding: 4px 12px;
  border-radius: 12px;
  font-size: 12px;
  font-weight: 500;
}

.status-badge.active {
  background: #f6ffed;
  color: #52c41a;
}

.status-badge.inactive {
  background: #f5f5f5;
  color: #999;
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

.modal-content.large {
  max-width: 800px;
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

.form-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 15px;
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
</style>
