<template>
  <div class="loan-products-container">
    <div class="page-header">
      <h1 class="page-title">贷款项目</h1>
      <p class="page-subtitle">浏览可申请的贷款产品</p>
    </div>

    <!-- 错误提示 -->
    <div v-if="errorMsg" class="alert alert-error">
      {{ errorMsg }}
    </div>

    <!-- 贷款项目列表 -->
    <div v-if="loading" class="loading">加载中...</div>
    <div v-else-if="projects.length === 0" class="empty-state">
      <p>暂无可用贷款项目</p>
    </div>
    <div v-else class="projects-grid">
      <div 
        v-for="project in projects" 
        :key="project.project_id" 
        class="project-card"
        :class="{ 'recommended': project.recommended }"
      >
        <div v-if="project.recommended" class="recommended-badge">
          <span class="badge-icon">⭐</span>
          <span>营业员推荐</span>
        </div>
        <div class="project-header">
          <h3>{{ project.project_name }}</h3>
          <span class="repayment-method">{{ project.repayment_method }}</span>
        </div>
        <div class="project-body">
          <div v-if="project.recommended" class="recommended-notice">
            <span class="notice-icon">💡</span>
            <span>营业员为您特别推荐此项目</span>
          </div>
          <div class="project-info">
            <div class="info-row">
              <span class="label">贷款额度：</span>
              <span class="value">¥{{ formatMoney(project.min_amount) }} - ¥{{ formatMoney(project.max_amount) }}</span>
            </div>
            <div class="info-row">
              <span class="label">还款期限：</span>
              <span class="value">{{ project.min_term_months }} - {{ project.max_term_months }} 个月</span>
            </div>
            <div class="info-row">
              <span class="label">年化利率：</span>
              <span class="value">{{ (project.min_annual_rate * 100).toFixed(2) }}% - {{ (project.max_annual_rate * 100).toFixed(2) }}%</span>
            </div>
            <div v-if="project.discount_policies && project.discount_policies.length > 0" class="discount-info">
              <div class="discount-title">可用优惠：</div>
              <div v-for="discount in project.discount_policies" :key="discount.policy_id" class="discount-item">
                <span class="discount-rate">利率减免 {{ (discount.discount_rate * 100).toFixed(1) }}%</span>
                <span v-if="discount.conditions && discount.conditions.length > 0" class="discount-condition">
                  ({{ discount.conditions.map(c => `${c.field_name} ${c.operator} ${c.condition_value}`).join(', ') }})
                </span>
              </div>
            </div>
          </div>
          <button class="btn btn-primary" @click="openApplyModal(project)">立即申请</button>
        </div>
      </div>
    </div>

    <!-- 申请贷款模态框 -->
    <div v-if="showApplyModal" class="modal-overlay" @click="showApplyModal = false">
      <div class="modal-content large" @click.stop>
        <div class="modal-header">
          <h3>申请贷款 - {{ currentProject?.project_name }}</h3>
          <button class="modal-close" @click="closeApplyModal">×</button>
        </div>
        <div class="modal-body">
          <!-- 第一步：填写申请信息 -->
          <div v-if="applyStep === 1" class="apply-step">
            <form @submit.prevent="previewLoan">
              <div class="form-group">
                <label>贷款金额（元）</label>
                <input 
                  v-model.number="applyForm.applied_amount" 
                  type="number" 
                  :min="currentProject?.min_amount" 
                  :max="currentProject?.max_amount"
                  step="1000"
                  required 
                />
                <small>范围：¥{{ formatMoney(currentProject?.min_amount) }} - ¥{{ formatMoney(currentProject?.max_amount) }}</small>
              </div>
              <div class="form-group">
                <label>还款期限（月）</label>
                <select v-model.number="applyForm.applied_term_months" required>
                  <option value="">请选择</option>
                  <option v-for="term in validTerms" :key="term" :value="term">
                    {{ term }} 个月
                  </option>
                </select>
                <small>可选期限：{{ validTerms.join(', ') }} 个月</small>
              </div>
              <div class="form-actions">
                <button type="button" class="btn btn-outline" @click="closeApplyModal">取消</button>
                <button type="submit" class="btn btn-primary" :disabled="previewing">
                  {{ previewing ? '预览中...' : '预览还款计划' }}
                </button>
              </div>
            </form>
          </div>

          <!-- 第二步：确认还款计划 -->
          <div v-if="applyStep === 2" class="apply-step">
            <div class="preview-summary">
              <h4>贷款信息预览</h4>
              <div class="summary-item">
                <span>贷款金额：</span>
                <strong>¥{{ formatMoney(applyForm.applied_amount) }}</strong>
              </div>
              <div class="summary-item">
                <span>还款期限：</span>
                <strong>{{ applyForm.applied_term_months }} 个月</strong>
              </div>
              <div class="summary-item">
                <span>年化利率：</span>
                <strong>{{ (previewData.preview_rate * 100).toFixed(2) }}%</strong>
              </div>
              <div v-if="previewData.discount_rate > 0" class="summary-item highlight">
                <span>优惠折扣：</span>
                <strong>利率减免 {{ (previewData.discount_rate * 100).toFixed(1) }}%</strong>
              </div>
            </div>

            <div class="repayment-plan">
              <h4>还款计划</h4>
              <div class="plan-table">
                <table>
                  <thead>
                    <tr>
                      <th>期数</th>
                      <th>还款日</th>
                      <th>本金</th>
                      <th>利息</th>
                      <th>应还总额</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="plan in previewData.repayment_plan" :key="plan.period">
                      <td>第{{ plan.period }}期</td>
                      <td>{{ plan.due_date }}</td>
                      <td>¥{{ formatMoney(plan.principal_due) }}</td>
                      <td>¥{{ formatMoney(plan.interest_due) }}</td>
                      <td>¥{{ formatMoney(plan.payment) }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>

            <div class="form-actions">
              <button type="button" class="btn btn-outline" @click="applyStep = 1">返回修改</button>
              <button type="button" class="btn btn-primary" @click="submitApplication" :disabled="submitting">
                {{ submitting ? '提交中...' : '确认申请' }}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import api from '../../api'
import '../../styles/customer/common.css'

const loading = ref(false)
const projects = ref([])
const errorMsg = ref('')
const showApplyModal = ref(false)
const currentProject = ref(null)
const applyStep = ref(1)
const previewing = ref(false)
const submitting = ref(false)

const applyForm = ref({
  applied_amount: 0,
  applied_term_months: null
})

const previewData = ref({
  preview_rate: 0,
  discount_rate: 0,
  repayment_plan: []
})

// 有效的还款期限选项
const validTerms = [3, 6, 12, 24, 36, 48, 60]

// 计算当前项目的有效期限
const computedValidTerms = computed(() => {
  if (!currentProject.value) return []
  const min = currentProject.value.min_term_months
  const max = currentProject.value.max_term_months
  return validTerms.filter(term => term >= min && term <= max)
})

// 格式化金额
const formatMoney = (amount) => {
  return Number(amount || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

// 加载贷款项目
const loadProjects = async () => {
  loading.value = true
  errorMsg.value = ''
  try {
    const response = await api.get('/customer/projects', { params: { active: 'true' } })
    projects.value = response.data.projects || []
  } catch (error) {
    console.error('加载贷款项目失败:', error)
    errorMsg.value = error.response?.data?.error || '加载贷款项目失败'
  } finally {
    loading.value = false
  }
}

// 打开申请模态框
const openApplyModal = (project) => {
  currentProject.value = project
  applyForm.value = {
    applied_amount: project.min_amount,
    applied_term_months: null
  }
  applyStep.value = 1
  previewData.value = {
    preview_rate: 0,
    discount_rate: 0,
    repayment_plan: []
  }
  showApplyModal.value = true
}

// 关闭申请模态框
const closeApplyModal = () => {
  showApplyModal.value = false
  applyStep.value = 1
  currentProject.value = null
}

// 预览还款计划
const previewLoan = async () => {
  previewing.value = true
  errorMsg.value = ''
  try {
    const response = await api.post('/customer/apply', {
      project_id: currentProject.value.project_id,
      applied_amount: applyForm.value.applied_amount,
      applied_term_months: applyForm.value.applied_term_months
    })
    
    previewData.value = {
      preview_rate: response.data.preview_rate || 0,
      discount_rate: response.data.discount_rate || 0,
      repayment_plan: response.data.repayment_plan || []
    }
    
    applyStep.value = 2
  } catch (error) {
    console.error('预览还款计划失败:', error)
    errorMsg.value = error.response?.data?.error || '预览还款计划失败'
  } finally {
    previewing.value = false
  }
}

// 提交申请
const submitApplication = async () => {
  submitting.value = true
  errorMsg.value = ''
  try {
    const response = await api.post('/customer/loan-applications/submit', {
      preview_data: {
        project_id: currentProject.value.project_id,
        applied_amount: applyForm.value.applied_amount,
        applied_term_months: applyForm.value.applied_term_months
      }
    })
    
    alert('贷款申请提交成功！')
    closeApplyModal()
    // 可以跳转到我的贷款页面
    // router.push('/customer/my-loans')
  } catch (error) {
    console.error('提交申请失败:', error)
    errorMsg.value = error.response?.data?.error || '提交申请失败'
  } finally {
    submitting.value = false
  }
}

onMounted(() => {
  loadProjects()
})
</script>

<style scoped>
.loan-products-container {
  padding: 20px;
}

.projects-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(400px, 1fr));
  gap: 20px;
}

.project-card {
  position: relative;
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  padding: 20px;
  background: white;
  transition: all 0.3s;
}

.project-card:hover {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}

.project-card.recommended {
  border: 2px solid #1890ff;
  background: linear-gradient(to bottom, #e6f7ff 0%, #f0f9ff 20%, white 100%);
  box-shadow: 0 4px 16px rgba(24, 144, 255, 0.2);
  transform: translateY(-2px);
  position: relative;
}

.project-card.recommended::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 4px;
  background: linear-gradient(90deg, #1890ff, #40a9ff, #1890ff);
  border-radius: 8px 8px 0 0;
}

.project-card.recommended:hover {
  box-shadow: 0 6px 20px rgba(24, 144, 255, 0.3);
  transform: translateY(-4px);
}

.recommended-badge {
  position: absolute;
  top: 12px;
  right: 12px;
  background: linear-gradient(135deg, #1890ff, #40a9ff);
  color: white;
  padding: 6px 14px;
  border-radius: 16px;
  font-size: 12px;
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 4px;
  box-shadow: 0 2px 8px rgba(24, 144, 255, 0.4);
  z-index: 10;
  animation: pulse 2s infinite;
}

.recommended-badge .badge-icon {
  font-size: 14px;
  animation: rotate 3s linear infinite;
}

@keyframes pulse {
  0%, 100% {
    box-shadow: 0 2px 8px rgba(24, 144, 255, 0.4);
  }
  50% {
    box-shadow: 0 2px 12px rgba(24, 144, 255, 0.6);
  }
}

@keyframes rotate {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

.project-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 15px;
  padding-bottom: 15px;
  border-bottom: 1px solid #f0f0f0;
}

.project-header h3 {
  margin: 0;
  font-size: 18px;
}

.repayment-method {
  padding: 4px 12px;
  background: #f0f0f0;
  border-radius: 4px;
  font-size: 12px;
}

.recommended-notice {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 12px;
  margin-bottom: 12px;
  background: linear-gradient(135deg, #e6f7ff, #f0f9ff);
  border-left: 3px solid #1890ff;
  border-radius: 4px;
  font-size: 13px;
  color: #1890ff;
  font-weight: 500;
}

.recommended-notice .notice-icon {
  font-size: 16px;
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

.discount-info {
  margin-top: 15px;
  padding: 10px;
  background: #fff7e6;
  border-radius: 4px;
}

.discount-title {
  font-weight: 500;
  margin-bottom: 8px;
  color: #fa8c16;
}

.discount-item {
  font-size: 12px;
  margin-bottom: 4px;
}

.discount-rate {
  color: #fa8c16;
  font-weight: 500;
}

.discount-condition {
  color: #666;
  margin-left: 8px;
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

.preview-summary {
  background: #f5f5f5;
  padding: 15px;
  border-radius: 8px;
  margin-bottom: 20px;
}

.preview-summary h4 {
  margin: 0 0 15px 0;
}

.summary-item {
  display: flex;
  justify-content: space-between;
  margin-bottom: 10px;
}

.summary-item.highlight {
  color: #fa8c16;
}

.repayment-plan {
  margin-bottom: 20px;
}

.repayment-plan h4 {
  margin-bottom: 15px;
}

.plan-table {
  overflow-x: auto;
}

.plan-table table {
  width: 100%;
  border-collapse: collapse;
}

.plan-table th,
.plan-table td {
  padding: 10px;
  text-align: left;
  border-bottom: 1px solid #f0f0f0;
}

.plan-table th {
  background: #fafafa;
  font-weight: 500;
}

.loading, .empty-state {
  text-align: center;
  padding: 40px;
  color: #999;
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
</style>
