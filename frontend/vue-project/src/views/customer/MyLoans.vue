<template>
  <div class="my-loans-container">
    <div class="page-header">
      <h1 class="page-title">我的贷款</h1>
      <p class="page-subtitle">查看您的贷款申请和还款情况</p>
    </div>

    <!-- 标签页切换 -->
    <div class="tabs">
      <button 
        class="tab-btn" 
        :class="{ active: activeTab === 'applications' }"
        @click="activeTab = 'applications'"
      >
        贷款申请
      </button>
      <button 
        class="tab-btn" 
        :class="{ active: activeTab === 'loans' }"
        @click="activeTab = 'loans'"
      >
        已放款贷款
      </button>
    </div>

    <!-- 贷款申请列表 -->
    <div v-if="activeTab === 'applications'" class="loans-section">
      <div v-if="loading" class="loading">加载中...</div>
      <div v-else-if="applications.length === 0" class="empty-state">
        <p>暂无贷款申请</p>
      </div>
      <div v-else class="applications-list">
        <div v-for="app in applications" :key="app.application_id" class="application-card">
          <div class="card-header">
            <h3>{{ app.project_name }}</h3>
            <span class="status-badge" :class="getStatusClass(app.status)">
              {{ getStatusText(app.status) }}
            </span>
          </div>
          <div class="card-body">
            <div class="info-grid">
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
                <span class="value">{{ app.application_date }}</span>
              </div>
              <div v-if="app.approval_details" class="info-item">
                <span class="label">审批结果：</span>
                <span class="value">{{ app.approval_details.approval_result === 'Approved' ? '已批准' : '已驳回' }}</span>
              </div>
            </div>
            <div class="card-actions">
              <button 
                v-if="app.status === 'Pending'" 
                class="btn btn-sm btn-outline"
                @click="cancelApplication(app.application_id)"
              >
                取消申请
              </button>
              <button 
                v-if="app.status === 'Approved' && app.contract_status === 'Generated'"
                class="btn btn-sm btn-primary"
                @click="openSignContractModal(app)"
              >
                签署合同
              </button>
              <button 
                v-if="app.status === 'Approved'"
                class="btn btn-sm btn-outline"
                @click="downloadContract(app.application_id)"
              >
                下载合同
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 已放款贷款列表 -->
    <div v-if="activeTab === 'loans'" class="loans-section">
      <div v-if="loading" class="loading">加载中...</div>
      <div v-else-if="loans.length === 0" class="empty-state">
        <p>暂无已放款贷款</p>
      </div>
      <div v-else class="loans-list">
        <div v-for="loan in loans" :key="loan.loan_id" class="loan-card">
          <div class="card-header">
            <h3>贷款编号：{{ loan.loan_id }}</h3>
            <span class="status-badge" :class="loan.is_settled ? 'settled' : 'active'">
              {{ loan.is_settled ? '已结清' : '还款中' }}
            </span>
          </div>
          <div class="card-body">
            <div class="info-grid">
              <div class="info-item">
                <span class="label">贷款金额：</span>
                <span class="value">¥{{ formatMoney(loan.loan_amount) }}</span>
              </div>
              <div class="info-item">
                <span class="label">年化利率：</span>
                <span class="value">{{ (loan.annual_rate * 100).toFixed(2) }}%</span>
              </div>
              <div class="info-item">
                <span class="label">总期数：</span>
                <span class="value">{{ loan.total_terms }} 期</span>
              </div>
              <div class="info-item">
                <span class="label">已还期数：</span>
                <span class="value">{{ loan.paid_terms }} 期</span>
              </div>
              <div class="info-item">
                <span class="label">剩余本金：</span>
                <span class="value">¥{{ formatMoney(loan.remaining_principal) }}</span>
              </div>
              <div class="info-item">
                <span class="label">已还金额：</span>
                <span class="value">¥{{ formatMoney(loan.total_paid) }}</span>
              </div>
            </div>
            <div class="card-actions">
              <button class="btn btn-sm btn-primary" @click="viewLoanDetail(loan.loan_id)">
                查看详情
              </button>
              <button 
                v-if="!loan.is_settled"
                class="btn btn-sm btn-primary"
                @click="openRepayModal(loan)"
              >
                还款
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 签署合同模态框 -->
    <div v-if="showSignModal" class="modal-overlay" @click="showSignModal = false">
      <div class="modal-content" @click.stop>
        <div class="modal-header">
          <h3>签署贷款合同</h3>
          <button class="modal-close" @click="showSignModal = false">×</button>
        </div>
        <div class="modal-body">
          <div v-if="signLoading" class="loading">加载中...</div>
          <div v-else>
            <div class="contract-info">
              <p><strong>贷款金额：</strong>¥{{ formatMoney(signData.approved_amount) }}</p>
              <p><strong>还款期限：</strong>{{ signData.approved_term_months }} 个月</p>
              <p><strong>年化利率：</strong>{{ (signData.approved_rate * 100).toFixed(2) }}%</p>
            </div>
            <form @submit.prevent="confirmSignContract">
              <div class="form-group">
                <label>收款账户</label>
                <select v-model="signForm.receive_account_id" required>
                  <option value="">请选择</option>
                  <option 
                    v-for="acc in availableAccounts" 
                    :key="acc.account_id" 
                    :value="acc.account_id"
                  >
                    {{ acc.display_name }} (余额：¥{{ formatMoney(acc.deposit_balance) }})
                  </option>
                </select>
              </div>
              <div class="form-group">
                <label>自动还款账户</label>
                <select v-model="signForm.auto_repay_account_id" required>
                  <option value="">请选择</option>
                  <option 
                    v-for="acc in availableAccounts" 
                    :key="acc.account_id" 
                    :value="acc.account_id"
                  >
                    {{ acc.display_name }} (余额：¥{{ formatMoney(acc.deposit_balance) }})
                  </option>
                </select>
              </div>
              <div class="form-actions">
                <button type="button" class="btn btn-outline" @click="showSignModal = false">取消</button>
                <button type="submit" class="btn btn-primary" :disabled="signing">
                  {{ signing ? '签署中...' : '确认签署' }}
                </button>
              </div>
            </form>
          </div>
        </div>
      </div>
    </div>

    <!-- 还款模态框 -->
    <div v-if="showRepayModal" class="modal-overlay" @click="showRepayModal = false">
      <div class="modal-content" @click.stop>
        <div class="modal-header">
          <h3>还款</h3>
          <button class="modal-close" @click="showRepayModal = false">×</button>
        </div>
        <div class="modal-body">
          <form @submit.prevent="handleRepay">
            <div class="form-group">
              <label>还款类型</label>
              <select v-model="repayForm.repay_type" required>
                <option value="full">全额还款</option>
                <option value="partial">部分还款</option>
              </select>
            </div>
            <div v-if="repayForm.repay_type === 'partial'" class="form-group">
              <label>还款金额（元）</label>
              <input v-model.number="repayForm.repay_amount" type="number" min="0.01" step="0.01" />
            </div>
            <div class="form-group">
              <label>还款账户</label>
              <select v-model="repayForm.account_id" required>
                <option value="">请选择</option>
                <option 
                  v-for="acc in repayAccounts" 
                  :key="acc.account_id" 
                  :value="acc.account_id"
                >
                  {{ acc.bank_name }} - {{ acc.card_number.slice(-4) }} (余额：¥{{ formatMoney(acc.deposit_balance) }})
                </option>
              </select>
            </div>
            <div class="form-actions">
              <button type="button" class="btn btn-outline" @click="showRepayModal = false">取消</button>
              <button type="submit" class="btn btn-primary" :disabled="repaying">
                {{ repaying ? '还款中...' : '确认还款' }}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>

    <!-- 贷款详情模态框 -->
    <div v-if="showDetailModal" class="modal-overlay large" @click="showDetailModal = false">
      <div class="modal-content large" @click.stop>
        <div class="modal-header">
          <h3>贷款详情</h3>
          <button class="modal-close" @click="showDetailModal = false">×</button>
        </div>
        <div class="modal-body">
          <div v-if="detailLoading" class="loading">加载中...</div>
          <div v-else-if="loanDetail">
            <div class="detail-section">
              <h4>贷款信息</h4>
              <div class="info-grid">
                <div class="info-item">
                  <span class="label">贷款金额：</span>
                  <span class="value">¥{{ formatMoney(loanDetail.loan.loan_amount) }}</span>
                </div>
                <div class="info-item">
                  <span class="label">年化利率：</span>
                  <span class="value">{{ (loanDetail.loan.annual_rate * 100).toFixed(2) }}%</span>
                </div>
                <div class="info-item">
                  <span class="label">总期数：</span>
                  <span class="value">{{ loanDetail.loan.total_terms }} 期</span>
                </div>
                <div class="info-item">
                  <span class="label">已还期数：</span>
                  <span class="value">{{ loanDetail.loan.paid_terms }} 期</span>
                </div>
              </div>
            </div>
            <div class="detail-section">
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
                      <th>状态</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="plan in loanDetail.repayment_plans" :key="plan.plan_id">
                      <td>第{{ plan.term }}期</td>
                      <td>{{ plan.due_date }}</td>
                      <td>¥{{ formatMoney(plan.principal) }}</td>
                      <td>¥{{ formatMoney(plan.interest) }}</td>
                      <td>¥{{ formatMoney(plan.total_due) }}</td>
                      <td>
                        <span class="status-badge" :class="plan.status.toLowerCase()">
                          {{ getPlanStatusText(plan.status) }}
                        </span>
                      </td>
                    </tr>
                  </tbody>
                </table>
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
import '../../styles/customer/common.css'

const activeTab = ref('applications')
const loading = ref(false)
const applications = ref([])
const loans = ref([])
const showSignModal = ref(false)
const showRepayModal = ref(false)
const showDetailModal = ref(false)
const signLoading = ref(false)
const signing = ref(false)
const repaying = ref(false)
const detailLoading = ref(false)

const signData = ref({})
const signForm = ref({
  receive_account_id: '',
  auto_repay_account_id: ''
})
const availableAccounts = ref([])

const currentLoan = ref(null)
const repayForm = ref({
  loan_id: null,
  repay_type: 'full',
  repay_amount: 0,
  account_id: ''
})
const repayAccounts = ref([])

const loanDetail = ref(null)

// 格式化金额
const formatMoney = (amount) => {
  return Number(amount || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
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

// 获取还款计划状态文本
const getPlanStatusText = (status) => {
  const statusMap = {
    'Pending': '待还',
    'Paid': '已还',
    'Overdue': '逾期'
  }
  return statusMap[status] || status
}

// 加载贷款申请
const loadApplications = async () => {
  loading.value = true
  try {
    const response = await api.get('/customer/loan-applications')
    applications.value = response.data.loan_applications || []
  } catch (error) {
    console.error('加载贷款申请失败:', error)
  } finally {
    loading.value = false
  }
}

// 加载已放款贷款
const loadLoans = async () => {
  loading.value = true
  try {
    const response = await api.get('/customer/loans', { params: { type: 'loan' } })
    loans.value = response.data.loans || []
  } catch (error) {
    console.error('加载贷款失败:', error)
  } finally {
    loading.value = false
  }
}

// 取消申请
const cancelApplication = async (applicationId) => {
  if (!confirm('确定要取消该贷款申请吗？')) return
  
  try {
    await api.post(`/customer/loan-applications/${applicationId}/cancel`)
    alert('申请已取消')
    await loadApplications()
  } catch (error) {
    alert(error.response?.data?.error || '取消申请失败')
  }
}

// 打开签署合同模态框
const openSignContractModal = async (application) => {
  signLoading.value = true
  showSignModal.value = true
  try {
    // 获取可签署的合同信息
    const contractsResponse = await api.get('/customer/loans/contracts/available')
    const contract = contractsResponse.data.data.contracts.find(c => c.application_id === application.application_id)
    
    if (contract) {
      const prepareResponse = await api.get(`/customer/loans/contracts/${contract.contract_id}/prepare`)
      signData.value = prepareResponse.data.data.contract_info
      availableAccounts.value = prepareResponse.data.data.available_accounts || []
      signForm.value.contract_id = contract.contract_id
    }
  } catch (error) {
    console.error('加载合同信息失败:', error)
    alert(error.response?.data?.message || '加载合同信息失败')
    showSignModal.value = false
  } finally {
    signLoading.value = false
  }
}

// 确认签署合同
const confirmSignContract = async () => {
  signing.value = true
  try {
    await api.post(`/customer/loans/contracts/${signForm.value.contract_id}/sign`, {
      receive_account_id: signForm.value.receive_account_id,
      auto_repay_account_id: signForm.value.auto_repay_account_id
    })
    alert('合同签署成功，贷款已发放！')
    showSignModal.value = false
    await loadApplications()
    await loadLoans()
  } catch (error) {
    alert(error.response?.data?.message || '签署合同失败')
  } finally {
    signing.value = false
  }
}

// 下载合同
const downloadContract = async (applicationId) => {
  try {
    const response = await api.get(`/customer/loan-applications/${applicationId}/contract/download`, {
      responseType: 'blob'
    })
    const url = window.URL.createObjectURL(new Blob([response.data]))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `贷款合同_${applicationId}.pdf`)
    document.body.appendChild(link)
    link.click()
    link.remove()
  } catch (error) {
    alert(error.response?.data?.error || '下载合同失败')
  }
}

// 打开还款模态框
const openRepayModal = async (loan) => {
  currentLoan.value = loan
  repayForm.value = {
    loan_id: loan.loan_id,
    repay_type: 'full',
    repay_amount: 0,
    account_id: ''
  }
  
  // 加载还款账户
  try {
    const response = await api.get('/customer/accounts', { params: { repayable: 'true' } })
    repayAccounts.value = response.data.data || []
  } catch (error) {
    console.error('加载账户失败:', error)
  }
  
  showRepayModal.value = true
}

// 还款
const handleRepay = async () => {
  repaying.value = true
  try {
    await api.post('/customer/loans/repay', repayForm.value)
    alert('还款成功！')
    showRepayModal.value = false
    await loadLoans()
  } catch (error) {
    alert(error.response?.data?.message || error.response?.data?.error || '还款失败')
  } finally {
    repaying.value = false
  }
}

// 查看贷款详情
const viewLoanDetail = async (loanId) => {
  detailLoading.value = true
  showDetailModal.value = true
  try {
    const response = await api.get(`/customer/loans/${loanId}`)
    loanDetail.value = response.data.data
  } catch (error) {
    console.error('加载贷款详情失败:', error)
    alert(error.response?.data?.message || '加载贷款详情失败')
    showDetailModal.value = false
  } finally {
    detailLoading.value = false
  }
}

onMounted(() => {
  loadApplications()
  loadLoans()
})
</script>

<style scoped>
.my-loans-container {
  padding: 20px;
}

.tabs {
  display: flex;
  gap: 10px;
  margin-bottom: 20px;
  border-bottom: 2px solid #f0f0f0;
}

.tab-btn {
  padding: 10px 20px;
  background: none;
  border: none;
  border-bottom: 2px solid transparent;
  cursor: pointer;
  font-size: 16px;
  color: #666;
  margin-bottom: -2px;
}

.tab-btn.active {
  color: #1890ff;
  border-bottom-color: #1890ff;
}

.applications-list,
.loans-list {
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.application-card,
.loan-card {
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

.status-badge.active {
  background: #e6f7ff;
  color: #1890ff;
}

.status-badge.settled {
  background: #f6ffed;
  color: #52c41a;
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
  max-width: 1000px;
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

.form-actions {
  display: flex;
  gap: 10px;
  justify-content: flex-end;
  margin-top: 20px;
}

.contract-info {
  background: #f5f5f5;
  padding: 15px;
  border-radius: 8px;
  margin-bottom: 20px;
}

.contract-info p {
  margin: 8px 0;
}

.detail-section {
  margin-bottom: 30px;
}

.detail-section h4 {
  margin-bottom: 15px;
  padding-bottom: 10px;
  border-bottom: 1px solid #f0f0f0;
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
</style>
