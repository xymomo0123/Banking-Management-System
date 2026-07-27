<template>
  <div class="overdue-management-container">
    <div class="page-header">
      <h1 class="page-title">逾期管理</h1>
      <p class="page-subtitle">跟进处理逾期贷款</p>
    </div>

    <!-- 筛选条件 -->
    <div class="filter-section">
      <div class="filter-group">
        <label>逾期天数：</label>
        <input v-model.number="filterDays" type="number" min="0" placeholder="筛选逾期N天以上" />
      </div>
      <div class="filter-group">
        <label>测试日期（可选）：</label>
        <input v-model="testDate" type="date" placeholder="YYYY-MM-DD" />
        <span class="test-hint" v-if="testDate">测试模式：使用 {{ testDate }} 作为当前日期</span>
      </div>
      <div class="filter-group" v-if="testDate">
        <label class="checkbox-label">
          <input v-model="updateDb" type="checkbox" />
          <span>更新数据库记录（测试模式）</span>
        </label>
        <span class="test-hint">勾选后将自动更新逾期状态、逾期次数和负债总额</span>
      </div>
      <div class="filter-group">
        <button class="btn btn-outline" @click="loadOverdueAlerts">筛选</button>
        <button class="btn btn-outline" @click="clearTestDate" v-if="testDate">清除测试日期</button>
      </div>
    </div>

    <!-- 错误/成功提示 -->
    <div v-if="errorMsg" class="alert alert-error">{{ errorMsg }}</div>
    <div v-if="successMsg" class="alert alert-success">{{ successMsg }}</div>

    <!-- 逾期报警列表 -->
    <div v-if="loading" class="loading">加载中...</div>
    <div v-else-if="overdueAlerts.length === 0" class="empty-state">暂无逾期报警</div>
    <div v-else class="alerts-list">
      <div v-for="alert in overdueAlerts" :key="alert.loan_id" class="alert-card">
        <div class="card-header">
          <h3>贷款 #{{ alert.loan_id }}</h3>
          <span class="overdue-badge">逾期 {{ alert.repayment.overdue_days }} 天</span>
        </div>
        <div class="card-body">
          <div class="info-grid">
            <div class="info-item">
              <span class="label">客户姓名：</span>
              <span class="value">{{ alert.customer.name }}</span>
            </div>
            <div class="info-item">
              <span class="label">客户电话：</span>
              <span class="value">{{ alert.customer.phone }}</span>
            </div>
            <div class="info-item">
              <span class="label">期数：</span>
              <span class="value">第{{ alert.repayment.term }}期</span>
            </div>
            <div class="info-item">
              <span class="label">还款日：</span>
              <span class="value">{{ alert.repayment.due_date }}</span>
            </div>
            <div class="info-item highlight">
              <span class="label">应还金额：</span>
              <span class="value">¥{{ formatMoney(alert.repayment.should_pay) }}</span>
            </div>
            <div class="info-item highlight">
              <span class="label">逾期金额：</span>
              <span class="value">¥{{ formatMoney(alert.repayment.overdue_amount) }}</span>
            </div>
          </div>
          <div class="card-actions">
            <button class="btn btn-primary" @click="openFollowModal(alert)">跟进记录</button>
          </div>
        </div>
      </div>
    </div>

    <!-- 跟进记录模态框 -->
    <div v-if="showFollowModal" class="modal-overlay" @click="showFollowModal = false">
      <div class="modal-content" @click.stop>
        <div class="modal-header">
          <h3>跟进逾期客户</h3>
          <button class="modal-close" @click="showFollowModal = false">×</button>
        </div>
        <div class="modal-body">
          <div v-if="currentAlert" class="alert-info">
            <p><strong>客户：</strong>{{ currentAlert.customer.name }} ({{ currentAlert.customer.phone }})</p>
            <p><strong>贷款ID：</strong>#{{ currentAlert.loan_id }}</p>
            <p><strong>逾期天数：</strong>{{ currentAlert.repayment.overdue_days }} 天</p>
            <p><strong>逾期金额：</strong>¥{{ formatMoney(currentAlert.repayment.overdue_amount) }}</p>
          </div>
          <form @submit.prevent="submitFollow">
            <div class="form-group">
              <label>跟进内容 *</label>
              <textarea 
                v-model="followForm.follow_content" 
                rows="4" 
                placeholder="如：已联系客户，客户承诺3日内还款"
                required
              ></textarea>
            </div>
            <div class="form-group">
              <label>跟进结果 *</label>
              <select v-model="followForm.follow_result" required>
                <option value="">请选择</option>
                <option value="未接通">未接通</option>
                <option value="承诺还款">承诺还款</option>
                <option value="拒绝还款">拒绝还款</option>
                <option value="其他">其他</option>
              </select>
            </div>
            <div class="form-actions">
              <button type="button" class="btn btn-outline" @click="showFollowModal = false">取消</button>
              <button type="submit" class="btn btn-primary" :disabled="submitting">
                {{ submitting ? '提交中...' : '提交跟进记录' }}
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
import '../../styles/clerk/common.css'

const loading = ref(false)
const overdueAlerts = ref([])
const errorMsg = ref('')
const successMsg = ref('')
const filterDays = ref(0)
const testDate = ref('')  // 测试日期
const updateDb = ref(false)  // 是否更新数据库
const showFollowModal = ref(false)
const submitting = ref(false)
const currentAlert = ref(null)

const followForm = ref({
  follow_content: '',
  follow_result: ''
})

// 格式化金额
const formatMoney = (amount) => {
  return Number(amount || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

// 加载逾期报警
const loadOverdueAlerts = async () => {
  loading.value = true
  errorMsg.value = ''
  try {
    const params = {}
    if (filterDays.value > 0) {
      params.days = filterDays.value
    }
    if (testDate.value) {
      params.test_date = testDate.value  // 添加测试日期参数
      if (updateDb.value) {
        params.update_db = 'true'  // 添加更新数据库参数
      }
    }
    const response = await api.get('/clerk/overdue/alerts', { params })
    overdueAlerts.value = response.data.overdue_alerts || []
    
    // 如果有测试日期，显示提示信息
    if (testDate.value) {
      if (response.data.test_mode && response.data.message) {
        successMsg.value = response.data.message
      } else if (overdueAlerts.value.length > 0) {
        successMsg.value = `测试模式：使用 ${testDate.value} 作为当前日期，查询到 ${overdueAlerts.value.length} 条逾期记录`
      } else {
        successMsg.value = `测试模式：使用 ${testDate.value} 作为当前日期，未查询到逾期记录`
      }
      setTimeout(() => {
        successMsg.value = ''
      }, 8000)
    }
  } catch (error) {
    console.error('加载逾期报警失败:', error)
    errorMsg.value = error.response?.data?.error || '加载逾期报警失败'
  } finally {
    loading.value = false
  }
}

// 清除测试日期
const clearTestDate = () => {
  testDate.value = ''
  updateDb.value = false
  loadOverdueAlerts()  // 重新加载数据
}

// 打开跟进模态框
const openFollowModal = (alert) => {
  currentAlert.value = alert
  followForm.value = {
    follow_content: '',
    follow_result: ''
  }
  showFollowModal.value = true
}

// 提交跟进记录
const submitFollow = async () => {
  submitting.value = true
  errorMsg.value = ''
  successMsg.value = ''
  try {
    await api.post(`/clerk/overdue/${currentAlert.value.loan_id}/follow`, followForm.value)
    successMsg.value = '跟进记录提交成功！'
    showFollowModal.value = false
    await loadOverdueAlerts()
    setTimeout(() => {
      successMsg.value = ''
    }, 3000)
  } catch (error) {
    console.error('提交跟进记录失败:', error)
    errorMsg.value = error.response?.data?.error || '提交跟进记录失败'
  } finally {
    submitting.value = false
  }
}

onMounted(() => {
  loadOverdueAlerts()
})
</script>

<style scoped>
.overdue-management-container {
  padding: 20px;
}

.filter-section {
  background: white;
  padding: 15px;
  border-radius: 8px;
  margin-bottom: 20px;
}

.filter-section {
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.filter-group {
  display: flex;
  gap: 10px;
  align-items: flex-end;
  flex-wrap: wrap;
}

.filter-group label {
  font-size: 14px;
  color: #666;
  white-space: nowrap;
}

.filter-group input {
  padding: 8px 12px;
  border: 1px solid #d9d9d9;
  border-radius: 4px;
  font-size: 14px;
  width: 200px;
}

.test-hint {
  font-size: 12px;
  color: #1890ff;
  font-style: italic;
  margin-left: 10px;
}

.checkbox-label {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  font-size: 14px;
}

.checkbox-label input[type="checkbox"] {
  width: auto;
  cursor: pointer;
  margin: 0;
}

.checkbox-label {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
}

.checkbox-label input[type="checkbox"] {
  width: auto;
  cursor: pointer;
}

.alerts-list {
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.alert-card {
  border: 1px solid #ffccc7;
  border-radius: 8px;
  padding: 20px;
  background: #fff2f0;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 15px;
  padding-bottom: 15px;
  border-bottom: 1px solid #ffccc7;
}

.card-header h3 {
  margin: 0;
  font-size: 18px;
}

.overdue-badge {
  padding: 4px 12px;
  background: #ff4d4f;
  color: white;
  border-radius: 12px;
  font-size: 12px;
  font-weight: 500;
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

.info-item.highlight .value {
  color: #ff4d4f;
  font-size: 16px;
}

.card-actions {
  display: flex;
  gap: 10px;
  padding-top: 15px;
  border-top: 1px solid #ffccc7;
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

.alert-info {
  background: #f5f5f5;
  padding: 15px;
  border-radius: 8px;
  margin-bottom: 20px;
}

.alert-info p {
  margin: 8px 0;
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

.form-group textarea,
.form-group select {
  width: 100%;
  padding: 8px 12px;
  border: 1px solid #d9d9d9;
  border-radius: 4px;
  font-size: 14px;
}

.form-group textarea {
  resize: vertical;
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
