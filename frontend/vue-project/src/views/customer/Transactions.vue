<template>
  <div class="transactions-container">
    <div class="page-header">
      <h1 class="page-title">银行流水</h1>
      <p class="page-subtitle">查看您的账户交易记录</p>
    </div>

    <!-- 筛选条件 -->
    <div class="filter-section">
      <div class="filter-group">
        <label>账户：</label>
        <select v-model="filters.account_id" @change="loadTransactions">
          <option value="">全部账户</option>
          <option v-for="acc in accounts" :key="acc.account_id" :value="acc.account_id">
            {{ acc.bank_name }} - {{ acc.card_number }}
          </option>
        </select>
      </div>
      <div class="filter-group">
        <label>交易类型：</label>
        <select v-model="filters.tx_type" @change="loadTransactions">
          <option value="">全部类型</option>
          <option value="Deposit">存款</option>
          <option value="Withdrawal">取款</option>
          <option value="LoanDisbursement">贷款发放</option>
          <option value="LoanPayment">贷款还款</option>
          <option value="Interest">利息</option>
        </select>
      </div>
      <div class="filter-group">
        <label>开始日期：</label>
        <input type="date" v-model="filters.date_from" @change="loadTransactions" />
      </div>
      <div class="filter-group">
        <label>结束日期：</label>
        <input type="date" v-model="filters.date_to" @change="loadTransactions" />
      </div>
      <button class="btn btn-outline" @click="resetFilters">重置</button>
    </div>

    <!-- 交易列表 -->
    <div v-if="loading" class="loading">加载中...</div>
    <div v-else-if="transactions.length === 0" class="empty-state">
      <p>暂无交易记录</p>
    </div>
    <div v-else class="transactions-table">
      <table>
        <thead>
          <tr>
            <th>日期</th>
            <th>类型</th>
            <th>金额</th>
            <th>账户余额</th>
            <th>账户</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="tx in transactions" :key="tx.transaction_id">
            <td>{{ formatDateTime(tx.tx_date) }}</td>
            <td>
              <span class="tx-type" :class="getTxTypeClass(tx.tx_type)">
                {{ getTxTypeText(tx.tx_type) }}
              </span>
            </td>
            <td :class="getAmountClass(tx.amount)">
              {{ formatAmount(tx.amount) }}
            </td>
            <td>¥{{ formatMoney(tx.account_balance) }}</td>
            <td>{{ getAccountName(tx.account_id) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import api from '../../api'
import '../../styles/customer/common.css'

const loading = ref(false)
const transactions = ref([])
const accounts = ref([])
const filters = ref({
  account_id: '',
  tx_type: '',
  date_from: '',
  date_to: ''
})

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

// 格式化金额
const formatMoney = (amount) => {
  return Number(amount).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

// 格式化交易金额（带正负号）
const formatAmount = (amount) => {
  const num = Number(amount)
  const sign = num >= 0 ? '+' : ''
  return `${sign}¥${formatMoney(Math.abs(num))}`
}

// 获取金额样式类
const getAmountClass = (amount) => {
  return Number(amount) >= 0 ? 'amount-positive' : 'amount-negative'
}

// 获取交易类型文本
const getTxTypeText = (type) => {
  const typeMap = {
    'Deposit': '存款',
    'Withdrawal': '取款',
    'LoanDisbursement': '贷款发放',
    'LoanPayment': '贷款还款',
    'Interest': '利息',
    'CreditCardUse': '信用卡消费',
    'CreditCardRepay': '信用卡还款',
    'CreditCardOverduePenalty': '信用卡逾期罚息'
  }
  return typeMap[type] || type
}

// 获取交易类型样式类
const getTxTypeClass = (type) => {
  const classMap = {
    'Deposit': 'type-deposit',
    'Withdrawal': 'type-withdrawal',
    'LoanDisbursement': 'type-loan',
    'LoanPayment': 'type-repay',
    'Interest': 'type-interest'
  }
  return classMap[type] || ''
}

// 获取账户名称
const getAccountName = (accountId) => {
  const account = accounts.value.find(acc => acc.account_id === accountId)
  return account ? `${account.bank_name} - ${account.card_number.slice(-4)}` : '-'
}

// 加载账户列表
const loadAccounts = async () => {
  try {
    const response = await api.get('/customer/accounts')
    accounts.value = response.data.data || []
  } catch (error) {
    console.error('加载账户失败:', error)
  }
}

// 加载交易记录
const loadTransactions = async () => {
  loading.value = true
  try {
    const params = {}
    if (filters.value.account_id) params.account_id = filters.value.account_id
    if (filters.value.tx_type) params.tx_type = filters.value.tx_type
    if (filters.value.date_from) params.date_from = filters.value.date_from
    if (filters.value.date_to) params.date_to = filters.value.date_to

    const response = await api.get('/customer/transactions', { params })
    transactions.value = response.data.transactions || []
  } catch (error) {
    console.error('加载交易记录失败:', error)
  } finally {
    loading.value = false
  }
}

// 重置筛选条件
const resetFilters = () => {
  filters.value = {
    account_id: '',
    tx_type: '',
    date_from: '',
    date_to: ''
  }
  loadTransactions()
}

onMounted(async () => {
  await loadAccounts()
  await loadTransactions()
})
</script>

<style scoped>
.transactions-container {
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

.transactions-table {
  background: white;
  border-radius: 8px;
  overflow: hidden;
}

.transactions-table table {
  width: 100%;
  border-collapse: collapse;
}

.transactions-table thead {
  background: #fafafa;
}

.transactions-table th {
  padding: 12px;
  text-align: left;
  font-weight: 500;
  color: #333;
  border-bottom: 1px solid #f0f0f0;
}

.transactions-table td {
  padding: 12px;
  border-bottom: 1px solid #f0f0f0;
}

.transactions-table tbody tr:hover {
  background: #fafafa;
}

.tx-type {
  padding: 4px 8px;
  border-radius: 4px;
  font-size: 12px;
}

.type-deposit {
  background: #e6f7ff;
  color: #1890ff;
}

.type-withdrawal {
  background: #fff1f0;
  color: #ff4d4f;
}

.type-loan {
  background: #f6ffed;
  color: #52c41a;
}

.type-repay {
  background: #fff7e6;
  color: #fa8c16;
}

.type-interest {
  background: #f9f0ff;
  color: #722ed1;
}

.amount-positive {
  color: #52c41a;
  font-weight: 500;
}

.amount-negative {
  color: #ff4d4f;
  font-weight: 500;
}

.loading, .empty-state {
  text-align: center;
  padding: 40px;
  color: #999;
}
</style>
