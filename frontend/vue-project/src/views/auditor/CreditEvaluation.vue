<template>
  <div class="credit-evaluation-container">
    <div class="page-header">
      <h1 class="page-title">查询用户征信</h1>
      <p class="page-subtitle">查询该客户的征信报告</p>
    </div>

    <!-- 查询表单 -->
    <div class="search-section">
      <form @submit.prevent="searchCreditReport">
        <div class="form-group">
          <label>客户ID</label>
          <input v-model.number="searchForm.customer_id" type="number" placeholder="请输入客户ID" required />
        </div>
        <button type="submit" class="btn btn-primary" :disabled="searching">
          {{ searching ? '查询中...' : '查询征信' }}
        </button>
      </form>
    </div>

    <!-- 错误提示 -->
    <div v-if="errorMsg" class="alert alert-error">{{ errorMsg }}</div>

    <!-- 征信报告 -->
    <div v-if="creditReport" class="credit-report">
      <!-- 客户信息 -->
      <div class="report-section">
        <h3>客户基本信息</h3>
        <div class="info-grid">
          <div class="info-item">
            <span class="label">客户ID：</span>
            <span class="value">{{ creditReport.customer_info.customer_id }}</span>
          </div>
          <div class="info-item">
            <span class="label">姓名：</span>
            <span class="value">{{ creditReport.customer_info.name }}</span>
          </div>
          <div class="info-item">
            <span class="label">身份证号：</span>
            <span class="value">{{ creditReport.customer_info.id_card }}</span>
          </div>
          <div class="info-item">
            <span class="label">手机号：</span>
            <span class="value">{{ creditReport.customer_info.phone }}</span>
          </div>
          <div class="info-item">
            <span class="label">年收入：</span>
            <span class="value">¥{{ formatMoney(creditReport.customer_info.annual_income) }}</span>
          </div>
        </div>
      </div>

      <!-- 征信报告信息 -->
      <div v-if="creditReport.credit_report" class="report-section">
        <h3>征信报告</h3>
        <div class="info-grid">
          <div class="info-item">
            <span class="label">报告ID：</span>
            <span class="value">{{ creditReport.credit_report.report_id }}</span>
          </div>
          <div class="info-item">
            <span class="label">报告日期：</span>
            <span class="value">{{ creditReport.credit_report.report_date }}</span>
          </div>
          <div class="info-item highlight">
            <span class="label">负债总额：</span>
            <span class="value">¥{{ formatMoney(creditReport.credit_report.total_debt) }}</span>
          </div>
        </div>
      </div>

      <!-- 历史贷款记录 -->
      <div class="report-section">
        <h3>历史贷款记录</h3>
        <div v-if="creditReport.loan_history && creditReport.loan_history.length > 0" class="history-table">
          <table>
            <thead>
              <tr>
                <th>贷款日期</th>
                <th>贷款金额</th>
                <th>结清日期</th>
                <th>逾期次数</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(history, idx) in creditReport.loan_history" :key="idx">
                <td>{{ history.loan_date || '-' }}</td>
                <td>¥{{ formatMoney(history.loan_amount) }}</td>
                <td>{{ history.settled_date || '未结清' }}</td>
                <td>{{ history.overdue_count || 0 }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="empty-state">暂无历史贷款记录</div>
      </div>

      <!-- 信用卡记录 -->
      <div class="report-section">
        <h3>信用卡记录</h3>
        <div v-if="creditReport.credit_cards && creditReport.credit_cards.length > 0" class="cards-list">
          <div v-for="(card, idx) in creditReport.credit_cards" :key="idx" class="card-item">
            <div class="card-info">
              <div class="info-row">
                <span class="label">开卡行：</span>
                <span class="value">{{ card.bank_name || '-' }}</span>
              </div>
              <div class="info-row">
                <span class="label">卡号尾号：</span>
                <span class="value">{{ card.card_tail || '-' }}</span>
              </div>
              <div class="info-row">
                <span class="label">货币种类：</span>
                <span class="value">{{ card.currency || '人民币' }}</span>
              </div>
              <div class="info-row">
                <span class="label">信用额度：</span>
                <span class="value">¥{{ formatMoney(card.credit_limit) }}</span>
              </div>
              <div class="info-row">
                <span class="label">已用额度：</span>
                <span class="value">¥{{ formatMoney(card.used_limit) }}</span>
              </div>
              <div class="info-row">
                <span class="label">逾期状态：</span>
                <span class="value" :class="card.is_overdue ? 'overdue' : 'normal'">
                  {{ card.overdue_status }}
                </span>
              </div>
            </div>
          </div>
        </div>
        <div v-else class="empty-state">暂无信用卡记录</div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import api from '../../api'
import '../../styles/auditor/common.css'

const route = useRoute()
const searching = ref(false)
const errorMsg = ref('')
const creditReport = ref(null)

const searchForm = ref({
  customer_id: null
})

// 从URL参数中读取customer_id
onMounted(() => {
  const customerId = route.query.customer_id
  if (customerId) {
    searchForm.value.customer_id = parseInt(customerId)
    // 自动查询
    searchCreditReport()
  }
})

// 格式化金额
const formatMoney = (amount) => {
  return Number(amount || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

// 查询征信报告
const searchCreditReport = async () => {
  if (!searchForm.value.customer_id) {
    errorMsg.value = '请输入客户ID'
    return
  }
  
  searching.value = true
  errorMsg.value = ''
  creditReport.value = null
  
  try {
    const response = await api.get(`/auditor/credit-report/${searchForm.value.customer_id}`)
    creditReport.value = response.data
  } catch (error) {
    console.error('查询征信报告失败:', error)
    errorMsg.value = error.response?.data?.error || '查询征信报告失败'
  } finally {
    searching.value = false
  }
}
</script>

<style scoped>
.credit-evaluation-container {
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

.credit-report {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.report-section {
  background: white;
  padding: 20px;
  border-radius: 8px;
}

.report-section h3 {
  margin: 0 0 15px 0;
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

.info-item.highlight .value {
  color: #ff4d4f;
  font-size: 18px;
}

.history-table {
  overflow-x: auto;
}

.history-table table {
  width: 100%;
  border-collapse: collapse;
}

.history-table th,
.history-table td {
  padding: 12px;
  text-align: left;
  border-bottom: 1px solid #f0f0f0;
}

.history-table th {
  background: #fafafa;
  font-weight: 500;
}

.cards-list {
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.card-item {
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  padding: 15px;
  background: #fafafa;
}

.card-info {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 10px;
}

.info-row {
  display: flex;
  justify-content: space-between;
}

.info-row .label {
  color: #666;
  font-size: 14px;
}

.info-row .value {
  font-weight: 500;
  color: #333;
}

.info-row .value.overdue {
  color: #ff4d4f;
}

.info-row .value.normal {
  color: #52c41a;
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

.empty-state {
  text-align: center;
  padding: 20px;
  color: #999;
}
</style>
