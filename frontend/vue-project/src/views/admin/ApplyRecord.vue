<template>
  <div class="apply-record-container">
    <div class="page-header">
      <h1 class="page-title">查看申请记录</h1>
      <p class="page-subtitle">查询所有贷款项目的申请数据</p>
    </div>

    <!-- 筛选条件 -->
    <div class="filter-section">
      <div class="filter-group">
        <label>状态：</label>
        <select v-model="filters.status" @change="loadApplications">
          <option value="">全部状态</option>
          <option value="Pending">待审核</option>
          <option value="Approved">已批准</option>
          <option value="Rejected">已驳回</option>
          <option value="Cancelled">已取消</option>
        </select>
      </div>
      <div class="filter-group">
        <label>项目：</label>
        <select v-model="filters.project_id" @change="loadApplications">
          <option value="">全部项目</option>
          <option v-for="project in projects" :key="project.project_id" :value="project.project_id">
            {{ project.project_name }}
          </option>
        </select>
      </div>
      <div class="filter-group">
        <label>开始日期：</label>
        <input type="date" v-model="filters.date_from" @change="loadApplications" />
      </div>
      <div class="filter-group">
        <label>结束日期：</label>
        <input type="date" v-model="filters.date_to" @change="loadApplications" />
      </div>
      <button class="btn btn-outline" @click="resetFilters">重置</button>
    </div>

    <!-- 申请记录列表 -->
    <div v-if="loading" class="loading">加载中...</div>
    <div v-else-if="applications.length === 0" class="empty-state">暂无申请记录</div>
    <div v-else class="applications-table">
      <table>
        <thead>
          <tr>
            <th>申请ID</th>
            <th>客户姓名</th>
            <th>项目名称</th>
            <th>申请金额</th>
            <th>申请期限</th>
            <th>申请日期</th>
            <th>状态</th>
            <th>审批结果</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="app in applications" :key="app.application_id">
            <td>{{ app.application_id }}</td>
            <td>{{ app.customer_name || '-' }}</td>
            <td>{{ app.project_name || '-' }}</td>
            <td>¥{{ formatMoney(app.applied_amount) }}</td>
            <td>{{ app.applied_term_months }} 个月</td>
            <td>{{ formatDateTime(app.application_date) }}</td>
            <td>
              <span class="status-badge" :class="getStatusClass(app.status)">
                {{ getStatusText(app.status) }}
              </span>
            </td>
            <td>
              <span v-if="app.approval_result" class="status-badge" :class="app.approval_result === 'Approved' ? 'approved' : 'rejected'">
                {{ app.approval_result === 'Approved' ? '已批准' : '已驳回' }}
              </span>
              <span v-else>-</span>
            </td>
            <td>
              <button class="btn btn-sm" @click="viewDetail(app)">查看详情</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 详情模态框 -->
    <div v-if="showDetailModal" class="modal-overlay" @click="showDetailModal = false">
      <div class="modal-content large" @click.stop>
        <div class="modal-header">
          <h3>申请详情</h3>
          <button class="modal-close" @click="showDetailModal = false">×</button>
        </div>
        <div class="modal-body">
          <div v-if="detailLoading" class="loading">加载中...</div>
          <div v-else-if="applicationDetail">
            <div class="detail-section">
              <h4>申请信息</h4>
              <div class="info-grid">
                <div class="info-item">
                  <span class="label">申请ID：</span>
                  <span class="value">{{ applicationDetail.application_id }}</span>
                </div>
                <div class="info-item">
                  <span class="label">客户姓名：</span>
                  <span class="value">{{ applicationDetail.customer_name || '-' }}</span>
                </div>
                <div class="info-item">
                  <span class="label">项目名称：</span>
                  <span class="value">{{ applicationDetail.project_name || '-' }}</span>
                </div>
                <div class="info-item">
                  <span class="label">申请金额：</span>
                  <span class="value">¥{{ formatMoney(applicationDetail.applied_amount) }}</span>
                </div>
                <div class="info-item">
                  <span class="label">申请期限：</span>
                  <span class="value">{{ applicationDetail.applied_term_months }} 个月</span>
                </div>
                <div class="info-item">
                  <span class="label">申请日期：</span>
                  <span class="value">{{ formatDateTime(applicationDetail.application_date) }}</span>
                </div>
                <div class="info-item">
                  <span class="label">状态：</span>
                  <span class="value">
                    <span class="status-badge" :class="getStatusClass(applicationDetail.status)">
                      {{ getStatusText(applicationDetail.status) }}
                    </span>
                  </span>
                </div>
              </div>
            </div>
            <div v-if="applicationDetail.approval_details" class="detail-section">
              <h4>审批信息</h4>
              <div class="info-grid">
                <div class="info-item">
                  <span class="label">审批结果：</span>
                  <span class="value">
                    <span class="status-badge" :class="applicationDetail.approval_details.approval_result === 'Approved' ? 'approved' : 'rejected'">
                      {{ applicationDetail.approval_details.approval_result === 'Approved' ? '已批准' : '已驳回' }}
                    </span>
                  </span>
                </div>
                <div v-if="applicationDetail.approval_details.approved_amount" class="info-item">
                  <span class="label">批准金额：</span>
                  <span class="value">¥{{ formatMoney(applicationDetail.approval_details.approved_amount) }}</span>
                </div>
                <div v-if="applicationDetail.approval_details.approved_term_months" class="info-item">
                  <span class="label">批准期限：</span>
                  <span class="value">{{ applicationDetail.approval_details.approved_term_months }} 个月</span>
                </div>
                <div v-if="applicationDetail.approval_details.approved_rate" class="info-item">
                  <span class="label">批准利率：</span>
                  <span class="value">{{ (applicationDetail.approval_details.approved_rate * 100).toFixed(2) }}%</span>
                </div>
                <div v-if="applicationDetail.approval_details.approval_time" class="info-item">
                  <span class="label">审批时间：</span>
                  <span class="value">{{ formatDateTime(applicationDetail.approval_details.approval_time) }}</span>
                </div>
              </div>
            </div>
          </div>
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
const applications = ref([])
const projects = ref([])
const errorMsg = ref('')
const showDetailModal = ref(false)
const detailLoading = ref(false)
const applicationDetail = ref(null)

const filters = ref({
  status: '',
  project_id: '',
  date_from: '',
  date_to: ''
})

// 格式化金额
const formatMoney = (amount) => {
  return Number(amount || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

// 格式化日期时间
const formatDateTime = (dateStr) => {
  if (!dateStr) return ''
  const date = new Date(dateStr)
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

// 获取状态文本
const getStatusText = (status) => {
  const statusMap = {
    'Pending': '待审核',
    'Approved': '已批准',
    'Rejected': '已驳回',
    'Cancelled': '已取消'
  }
  return statusMap[status] || status
}

// 获取状态样式类
const getStatusClass = (status) => {
  const classMap = {
    'Pending': 'pending',
    'Approved': 'approved',
    'Rejected': 'rejected',
    'Cancelled': 'cancelled'
  }
  return classMap[status] || ''
}

// 加载申请记录
const loadApplications = async () => {
  loading.value = true
  errorMsg.value = ''
  try {
    const params = {}
    if (filters.value.status) params.status = filters.value.status
    if (filters.value.project_id) params.project_id = filters.value.project_id
    if (filters.value.date_from) params.date_from = filters.value.date_from
    if (filters.value.date_to) params.date_to = filters.value.date_to

    const response = await api.get('/admin/applications', { params })
    applications.value = response.data.applications || []
  } catch (error) {
    console.error('加载申请记录失败:', error)
    errorMsg.value = error.response?.data?.error || '加载申请记录失败'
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

// 重置筛选条件
const resetFilters = () => {
  filters.value = {
    status: '',
    project_id: '',
    date_from: '',
    date_to: ''
  }
  loadApplications()
}

// 查看详情
const viewDetail = async (app) => {
  detailLoading.value = true
  showDetailModal.value = true
  applicationDetail.value = app
  detailLoading.value = false
}

onMounted(async () => {
  await loadProjects()
  await loadApplications()
})
</script>

<style scoped>
.apply-record-container {
  padding: 20px;
}

.filter-section {
  display: flex;
  gap: 15px;
  align-items: flex-end;
  margin-bottom: 20px;
  padding: 15px;
  background: #f5f5f5;
  border-radius: 8px;
  flex-wrap: wrap;
}

.filter-group {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.filter-group label {
  font-size: 14px;
  color: #666;
}

.filter-group select,
.filter-group input {
  padding: 8px 12px;
  border: 1px solid #d9d9d9;
  border-radius: 4px;
  font-size: 14px;
}

.applications-table {
  background: white;
  border-radius: 8px;
  overflow: hidden;
}

.applications-table table {
  width: 100%;
  border-collapse: collapse;
}

.applications-table th,
.applications-table td {
  padding: 12px;
  text-align: left;
  border-bottom: 1px solid #f0f0f0;
}

.applications-table th {
  background: #fafafa;
  font-weight: 500;
}

.status-badge {
  padding: 4px 12px;
  border-radius: 12px;
  font-size: 12px;
  font-weight: 500;
}

.status-badge.pending {
  background: #fff7e6;
  color: #fa8c16;
}

.status-badge.approved {
  background: #f6ffed;
  color: #52c41a;
}

.status-badge.rejected {
  background: #fff2f0;
  color: #ff4d4f;
}

.status-badge.cancelled {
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
  max-width: 900px;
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

.detail-section {
  margin-bottom: 30px;
}

.detail-section h4 {
  margin-bottom: 15px;
  padding-bottom: 10px;
  border-bottom: 1px solid #f0f0f0;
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

.btn-outline {
  background: white;
  color: #1890ff;
  border-color: #1890ff;
}

.loading, .empty-state {
  text-align: center;
  padding: 40px;
  color: #999;
}
</style>
