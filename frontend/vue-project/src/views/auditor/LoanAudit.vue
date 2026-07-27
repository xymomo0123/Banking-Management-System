<template>
  <div class="loan-audit-container">
    <div class="page-header">
      <h1 class="page-title">审核贷款</h1>
      <p class="page-subtitle">审批贷款信息</p>
    </div>

    <!-- 错误/成功提示 -->
    <div v-if="errorMsg" class="alert alert-error">{{ errorMsg }}</div>
    <div v-if="successMsg" class="alert alert-success">{{ successMsg }}</div>

    <!-- 待审核申请列表 -->
    <div v-if="loading" class="loading">加载中...</div>
    <div v-else-if="pendingApplications.length === 0" class="empty-state">暂无待审核申请</div>
    <div v-else class="applications-list">
      <div v-for="app in pendingApplications" :key="app.application_id" class="application-card">
        <div class="card-header">
          <h3>{{ app.project_name }}</h3>
          <span class="status-badge pending">待审核</span>
        </div>
        <div class="card-body">
          <div class="info-grid">
            <div class="info-item">
              <span class="label">申请ID：</span>
              <span class="value">#{{ app.application_id }}</span>
            </div>
            <div class="info-item">
              <span class="label">客户姓名：</span>
              <span class="value">{{ app.customer_name }}</span>
            </div>
            <div class="info-item">
              <span class="label">申请金额：</span>
              <span class="value">¥{{ formatMoney(app.applied_amount) }}</span>
            </div>
            <div class="info-item">
              <span class="label">申请期限：</span>
              <span class="value">{{ app.applied_term_months }} 个月</span>
            </div>
            <div class="info-item">
              <span class="label">申请日期：</span>
              <span class="value">{{ formatDateTime(app.application_date) }}</span>
            </div>
          </div>
          <div class="card-actions">
            <button class="btn btn-primary" @click="openAuditModal(app)">审核</button>
            <button class="btn btn-outline" @click="viewCreditReport(app.customer_id)">查看征信</button>
          </div>
        </div>
      </div>
    </div>

    <!-- 审核模态框 -->
    <div v-if="showAuditModal" class="modal-overlay" @click="showAuditModal = false">
      <div class="modal-content large" @click.stop>
        <div class="modal-header">
          <h3>审核贷款申请</h3>
          <button class="modal-close" @click="showAuditModal = false">×</button>
        </div>
        <div class="modal-body">
          <div v-if="auditLoading" class="loading">加载中...</div>
          <div v-else-if="currentApplication">
            <div class="application-info">
              <h4>申请信息</h4>
              <div class="info-grid">
                <div class="info-item">
                  <span class="label">客户：</span>
                  <span class="value">{{ currentApplication.customer_name }}</span>
                </div>
                <div class="info-item">
                  <span class="label">项目：</span>
                  <span class="value">{{ currentApplication.project_name }}</span>
                </div>
                <div class="info-item">
                  <span class="label">申请金额：</span>
                  <span class="value">¥{{ formatMoney(currentApplication.applied_amount) }}</span>
                </div>
                <div class="info-item">
                  <span class="label">申请期限：</span>
                  <span class="value">{{ currentApplication.applied_term_months }} 个月</span>
                </div>
                <div class="info-item">
                  <span class="label">额度范围：</span>
                  <span class="value">¥{{ formatMoney(projectInfo.min_amount) }} - ¥{{ formatMoney(projectInfo.max_amount) }}</span>
                </div>
                <div class="info-item">
                  <span class="label">期限范围：</span>
                  <span class="value">{{ projectInfo.min_term_months }} - {{ projectInfo.max_term_months }} 个月</span>
                </div>
                <div class="info-item">
                  <span class="label">利率范围：</span>
                  <span class="value">{{ (projectInfo.min_annual_rate * 100).toFixed(2) }}% - {{ (projectInfo.max_annual_rate * 100).toFixed(2) }}%</span>
                </div>
              </div>
            </div>
            <form @submit.prevent="submitAudit">
              <div class="form-group">
                <label>审核结果 *</label>
                <select v-model="auditForm.approval_result" required @change="onApprovalResultChange">
                  <option value="">请选择</option>
                  <option value="Approved">批准</option>
                  <option value="Rejected">驳回</option>
                </select>
              </div>
              <div v-if="auditForm.approval_result === 'Approved'" class="approval-fields">
                <div class="form-group">
                  <label>批准金额（元） *</label>
                  <input 
                    v-model.number="auditForm.approved_amount" 
                    type="number" 
                    :min="projectInfo.min_amount" 
                    :max="projectInfo.max_amount"
                    step="1000"
                    required 
                  />
                  <small>范围：¥{{ formatMoney(projectInfo.min_amount) }} - ¥{{ formatMoney(projectInfo.max_amount) }}</small>
                </div>
                <div class="form-group">
                  <label>批准期限（月） *</label>
                  <select v-model.number="auditForm.approved_term_months" required>
                    <option value="">请选择</option>
                    <option v-for="term in validTerms" :key="term" :value="term">
                      {{ term }} 个月
                    </option>
                  </select>
                  <small>可选：{{ validTerms.join(', ') }} 个月</small>
                </div>
                <div class="form-group">
                  <label>批准利率 *</label>
                  <input 
                    v-model.number="auditForm.approved_rate" 
                    type="number" 
                    :min="projectInfo.min_annual_rate" 
                    :max="projectInfo.max_annual_rate"
                    step="0.0001"
                    required 
                  />
                  <small>范围：{{ (projectInfo.min_annual_rate * 100).toFixed(2) }}% - {{ (projectInfo.max_annual_rate * 100).toFixed(2) }}%</small>
                </div>
                <div class="form-group">
                  <label>优惠政策ID（可选）</label>
                  <input v-model.number="auditForm.policy_id" type="number" />
                  <small>如果客户符合优惠政策，可填写政策ID</small>
                </div>
              </div>
              <div class="form-actions">
                <button type="button" class="btn btn-outline" @click="showAuditModal = false">取消</button>
                <button type="submit" class="btn btn-primary" :disabled="submitting">
                  {{ submitting ? '提交中...' : '确认审核' }}
                </button>
              </div>
            </form>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import api from '../../api'
import '../../styles/auditor/common.css'

const router = useRouter()

const loading = ref(false)
const pendingApplications = ref([])
const errorMsg = ref('')
const successMsg = ref('')
const showAuditModal = ref(false)
const auditLoading = ref(false)
const submitting = ref(false)
const currentApplication = ref(null)
const projectInfo = ref({})

const auditForm = ref({
  approval_result: '',
  approved_amount: 0,
  approved_term_months: null,
  approved_rate: 0,
  policy_id: null
})

const validTerms = [3, 6, 12, 24, 36, 48, 60]

// 计算有效期限
const computedValidTerms = computed(() => {
  if (!projectInfo.value.min_term_months) return []
  const min = projectInfo.value.min_term_months
  const max = projectInfo.value.max_term_months
  return validTerms.filter(term => term >= min && term <= max)
})

// 格式化金额
const formatMoney = (amount) => {
  return Number(amount || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

// 格式化日期时间
const formatDateTime = (dateStr) => {
  if (!dateStr) return ''
  try {
    // 处理各种日期格式
    let date
    if (typeof dateStr === 'string') {
      // 如果是字符串，尝试解析
      // 处理 "YYYY-MM-DD HH:MM:SS" 格式
      date = new Date(dateStr.replace(/-/g, '/'))
    } else {
      date = new Date(dateStr)
    }
    
    // 检查日期是否有效
    if (isNaN(date.getTime())) {
      return dateStr // 如果无法解析，返回原始字符串
    }
    
    return date.toLocaleString('zh-CN', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit'
    })
  } catch (error) {
    console.error('日期格式化失败:', error, dateStr)
    return dateStr || ''
  }
}

// 加载待审核申请
const loadPendingApplications = async () => {
  loading.value = true
  errorMsg.value = ''
  try {
    const response = await api.get('/auditor/loan-applications/pending')
    pendingApplications.value = response.data.pending_applications || []
  } catch (error) {
    console.error('加载待审核申请失败:', error)
    errorMsg.value = error.response?.data?.error || '加载待审核申请失败'
  } finally {
    loading.value = false
  }
}

// 打开审核模态框
const openAuditModal = async (application) => {
  auditLoading.value = true
  showAuditModal.value = true
  currentApplication.value = application
  
  // 加载项目信息
  try {
    const projectsResponse = await api.get('/auditor/projects', { params: { active: 'all' } })
    const project = projectsResponse.data.projects.find(p => p.project_id === application.project_id)
    if (project) {
      projectInfo.value = project
      auditForm.value = {
        approval_result: '',
        approved_amount: application.applied_amount,
        approved_term_months: application.applied_term_months,
        approved_rate: project.min_annual_rate,
        policy_id: null
      }
    }
  } catch (error) {
    console.error('加载项目信息失败:', error)
  } finally {
    auditLoading.value = false
  }
}

// 审核结果变化
const onApprovalResultChange = () => {
  if (auditForm.value.approval_result === 'Approved') {
    // 默认值
    auditForm.value.approved_amount = currentApplication.value.applied_amount
    auditForm.value.approved_term_months = currentApplication.value.applied_term_months
    auditForm.value.approved_rate = projectInfo.value.min_annual_rate
  }
}

// 提交审核
const submitAudit = async () => {
  submitting.value = true
  errorMsg.value = ''
  successMsg.value = ''
  try {
    const data = {
      approval_result: auditForm.value.approval_result,
      approved_amount: auditForm.value.approved_amount,
      approved_term_months: auditForm.value.approved_term_months,
      approved_rate: auditForm.value.approved_rate,
      policy_id: auditForm.value.policy_id || null
    }
    
    const response = await api.post(`/auditor/loan-applications/${currentApplication.value.application_id}/approve`, data)
    successMsg.value = response.data.message || '审核成功！'
    showAuditModal.value = false
    await loadPendingApplications()
    setTimeout(() => {
      successMsg.value = ''
    }, 3000)
  } catch (error) {
    console.error('审核失败:', error)
    errorMsg.value = error.response?.data?.error || '审核失败'
  } finally {
    submitting.value = false
  }
}

// 查看征信报告
const viewCreditReport = (customerId) => {
  // 跳转到信用评估页面，传递customerId
  router.push({ path: '/auditor/creditevaluation', query: { customer_id: customerId } })
}

onMounted(() => {
  loadPendingApplications()
})
</script>

<style scoped>
.loan-audit-container {
  padding: 20px;
}

.applications-list {
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.application-card {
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

.card-actions {
  display: flex;
  gap: 10px;
  padding-top: 15px;
  border-top: 1px solid #f0f0f0;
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

.application-info {
  margin-bottom: 20px;
  padding: 15px;
  background: #f5f5f5;
  border-radius: 8px;
}

.application-info h4 {
  margin: 0 0 15px 0;
}

.approval-fields {
  margin-top: 20px;
  padding-top: 20px;
  border-top: 1px solid #f0f0f0;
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
