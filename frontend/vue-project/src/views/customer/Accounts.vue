<template>
  <div class="accounts-container">
    <div class="page-header">
      <h1 class="page-title">我的账户</h1>
      <p class="page-subtitle">查看和管理您的银行账户和信用卡信息</p>
      <button 
        v-if="activeTab === 'accounts'"
        class="btn btn-primary" 
        @click="showCreateModal = true"
      >
        <span class="icon">+</span>
        创建新账户
      </button>
      <button 
        v-if="activeTab === 'creditCards'"
        class="btn btn-primary" 
        @click="showCreateCardModal = true"
      >
        <span class="icon">+</span>
        申请信用卡
      </button>
    </div>

    <!-- 标签页切换 -->
    <div class="tabs">
      <button 
        class="tab-btn" 
        :class="{ active: activeTab === 'accounts' }"
        @click="activeTab = 'accounts'"
      >
        银行账户
      </button>
      <button 
        class="tab-btn" 
        :class="{ active: activeTab === 'creditCards' }"
        @click="activeTab = 'creditCards'"
      >
        信用卡
      </button>
    </div>

    <!-- 成功/错误提示 -->
    <div v-if="successMsg" class="alert alert-success">
      {{ successMsg }}
    </div>
    <div v-if="errorMsg" class="alert alert-error">
      {{ errorMsg }}
    </div>

    <!-- 银行账户列表 -->
    <div v-if="activeTab === 'accounts'">
      <div v-if="loading" class="loading">加载中...</div>
      <div v-else-if="accounts.length === 0" class="empty-state">
        <p>您还没有账户，请先创建账户</p>
      </div>
      <div v-else class="accounts-grid">
      <div v-for="account in accounts" :key="account.account_id" class="account-card">
        <div class="account-header">
          <h3>{{ account.bank_name }}</h3>
          <span class="account-type">{{ account.account_type === 'I' ? 'I类账户' : 'II类账户' }}</span>
        </div>
        <div class="account-body">
          <div class="account-info">
            <div class="info-item">
              <span class="label">卡号：</span>
              <span class="value">{{ account.card_number }}</span>
            </div>
            <div class="info-item">
              <span class="label">账户名：</span>
              <span class="value">{{ account.account_name }}</span>
            </div>
            <div class="info-item">
              <span class="label">存款余额：</span>
              <span class="value amount">¥{{ formatMoney(account.deposit_balance) }}</span>
            </div>
            <div class="info-item">
              <span class="label">贷款余额：</span>
              <span class="value amount">¥{{ formatMoney(account.loan_balance) }}</span>
            </div>
            <div class="info-item">
              <span class="label">账户状态：</span>
              <span class="value status" :class="account.account_status.toLowerCase()">
                {{ getStatusText(account.account_status) }}
              </span>
            </div>
          </div>
          <div class="account-actions">
            <button class="btn btn-sm" @click="handleDeposit(account)">存款</button>
            <button class="btn btn-sm" @click="handleWithdraw(account)">取款</button>
            <button 
              v-if="account.account_status === 'Normal' && account.deposit_balance == 0 && account.loan_balance == 0"
              class="btn btn-sm btn-danger" 
              @click="handleCloseAccount(account)"
            >
              关闭账户
            </button>
          </div>
        </div>
      </div>
      </div>
    </div>

    <!-- 信用卡列表 -->
    <div v-if="activeTab === 'creditCards'">
      <div v-if="loadingCards" class="loading">加载中...</div>
      <div v-else-if="creditCards.length === 0" class="empty-state">
        <p>您还没有信用卡，请先申请信用卡</p>
      </div>
      <div v-else class="credit-cards-grid">
        <div v-for="card in creditCards" :key="card.card_id" class="credit-card-item">
          <div class="card-header">
            <h3>{{ card.bank_name }}</h3>
            <span class="card-status" :class="card.is_overdue ? 'overdue' : 'normal'">
              {{ card.is_overdue ? '逾期' : '正常' }}
            </span>
          </div>
          <div class="card-body">
            <div class="card-info">
              <div class="info-item">
                <span class="label">卡号尾号：</span>
                <span class="value">****{{ card.card_tail }}</span>
              </div>
              <div class="info-item">
                <span class="label">货币种类：</span>
                <span class="value">{{ card.currency || '人民币' }}</span>
              </div>
              <div class="info-item">
                <span class="label">信用额度：</span>
                <span class="value amount">¥{{ formatMoney(card.credit_limit) }}</span>
              </div>
              <div class="info-item">
                <span class="label">已用额度：</span>
                <span class="value amount">¥{{ formatMoney(card.used_limit) }}</span>
              </div>
              <div class="info-item">
                <span class="label">可用额度：</span>
                <span class="value amount available">¥{{ formatMoney(card.remaining_limit) }}</span>
              </div>
            </div>
            <div class="card-actions">
              <button 
                class="btn btn-sm" 
                @click="handleUseCard(card)"
                :disabled="card.remaining_limit <= 0"
              >
                使用信用卡
              </button>
              <button 
                class="btn btn-sm btn-primary" 
                @click="handleRepayCard(card)"
                :disabled="card.used_limit <= 0"
              >
                还款
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 创建账户模态框 -->
    <div v-if="showCreateModal" class="modal-overlay" @click="showCreateModal = false">
      <div class="modal-content" @click.stop>
        <div class="modal-header">
          <h3>创建新账户</h3>
          <button class="modal-close" @click="showCreateModal = false">×</button>
        </div>
        <div class="modal-body">
          <form @submit.prevent="handleCreateAccount">
            <div class="form-group">
              <label>开户行名称</label>
              <input v-model="createForm.bank_name" type="text" required placeholder="如：中国工商银行" />
            </div>
            <div class="form-group">
              <label>账户名</label>
              <input v-model="createForm.account_name" type="text" required />
            </div>
            <div class="form-group">
              <label>账户类型</label>
              <select v-model="createForm.account_type" required>
                <option value="I">I类账户</option>
                <option value="II">II类账户</option>
              </select>
            </div>
            <div class="form-group">
              <label>初始存款（元）</label>
              <input v-model.number="createForm.deposit_balance" type="number" min="0" step="0.01" />
            </div>
            <div class="form-actions">
              <button type="button" class="btn btn-outline" @click="showCreateModal = false">取消</button>
              <button type="submit" class="btn btn-primary" :disabled="creating">创建</button>
            </div>
          </form>
        </div>
      </div>
    </div>

    <!-- 存款/取款模态框 -->
    <div v-if="showTransactionModal" class="modal-overlay" @click="showTransactionModal = false">
      <div class="modal-content" @click.stop>
        <div class="modal-header">
          <h3>{{ transactionType === 'deposit' ? '存款' : '取款' }}</h3>
          <button class="modal-close" @click="showTransactionModal = false">×</button>
        </div>
        <div class="modal-body">
          <form @submit.prevent="handleTransaction">
            <div class="form-group">
              <label>账户：{{ currentAccount.bank_name }} ({{ currentAccount.card_number }})</label>
            </div>
            <div class="form-group">
              <label>金额（元）</label>
              <input v-model.number="transactionAmount" type="number" min="0.01" step="0.01" required />
            </div>
            <div class="form-actions">
              <button type="button" class="btn btn-outline" @click="showTransactionModal = false">取消</button>
              <button type="submit" class="btn btn-primary" :disabled="processing">
                {{ processing ? '处理中...' : '确认' }}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>

    <!-- 创建信用卡模态框 -->
    <div v-if="showCreateCardModal" class="modal-overlay" @click="showCreateCardModal = false">
      <div class="modal-content" @click.stop>
        <div class="modal-header">
          <h3>申请信用卡</h3>
          <button class="modal-close" @click="showCreateCardModal = false">×</button>
        </div>
        <div class="modal-body">
          <form @submit.prevent="handleCreateCard">
            <div class="form-group">
              <label>银行名称 *</label>
              <input v-model="createCardForm.bank_name" type="text" required placeholder="如：招商银行" />
            </div>
            <div class="form-group">
              <label>卡号尾号（4位数字） *</label>
              <input 
                v-model="createCardForm.card_tail" 
                type="text" 
                maxlength="4" 
                pattern="[0-9]{4}"
                required 
                placeholder="如：1234"
              />
            </div>
            <div class="form-group">
              <label>货币种类 *</label>
              <select v-model="createCardForm.currency" required>
                <option value="CNY">人民币</option>
                <option value="USD">美元</option>
                <option value="EUR">欧元</option>
              </select>
            </div>
            <div class="form-group">
              <label>信用额度（元） *</label>
              <input 
                v-model.number="createCardForm.credit_limit" 
                type="number" 
                min="1000" 
                step="1000" 
                required 
              />
            </div>
            <div class="form-group">
              <label>还款账户 *</label>
              <select v-model.number="createCardForm.repay_account_id" required>
                <option value="">请选择还款账户</option>
                <option 
                  v-for="account in accounts.filter(a => a.account_status === 'Normal')" 
                  :key="account.account_id" 
                  :value="account.account_id"
                >
                  {{ account.bank_name }} - {{ account.card_number }} (余额: ¥{{ formatMoney(account.deposit_balance) }})
                </option>
              </select>
              <small v-if="accounts.filter(a => a.account_status === 'Normal').length === 0" class="form-hint">
                您需要先创建一个正常状态的银行账户才能申请信用卡
              </small>
            </div>
            <div class="form-group">
              <label>账单日（1-28号） *</label>
              <input 
                v-model.number="createCardForm.bill_day" 
                type="number" 
                min="1" 
                max="28" 
                required 
              />
            </div>
            <div class="form-group">
              <label>还款日（1-28号，需晚于账单日） *</label>
              <input 
                v-model.number="createCardForm.due_day" 
                type="number" 
                min="1" 
                max="28" 
                required 
              />
            </div>
            <div class="form-actions">
              <button type="button" class="btn btn-outline" @click="showCreateCardModal = false">取消</button>
              <button type="submit" class="btn btn-primary" :disabled="creatingCard">申请</button>
            </div>
          </form>
        </div>
      </div>
    </div>

    <!-- 使用信用卡模态框 -->
    <div v-if="showUseCardModal" class="modal-overlay" @click="showUseCardModal = false">
      <div class="modal-content" @click.stop>
        <div class="modal-header">
          <h3>使用信用卡</h3>
          <button class="modal-close" @click="showUseCardModal = false">×</button>
        </div>
        <div class="modal-body">
          <form @submit.prevent="handleUseCardSubmit">
            <div class="form-group">
              <label>信用卡：{{ currentCard.bank_name }} ****{{ currentCard.card_tail }}</label>
            </div>
            <div class="form-group">
              <label>可用额度：¥{{ formatMoney(currentCard.remaining_limit) }}</label>
            </div>
            <div class="form-group">
              <label>消费金额（元） *</label>
              <input 
                v-model.number="useCardAmount" 
                type="number" 
                min="0.01" 
                :max="currentCard.remaining_limit"
                step="0.01" 
                required 
              />
            </div>
            <div class="form-actions">
              <button type="button" class="btn btn-outline" @click="showUseCardModal = false">取消</button>
              <button type="submit" class="btn btn-primary" :disabled="processingCard">
                {{ processingCard ? '处理中...' : '确认' }}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>

    <!-- 信用卡还款模态框 -->
    <div v-if="showRepayCardModal" class="modal-overlay" @click="showRepayCardModal = false">
      <div class="modal-content" @click.stop>
        <div class="modal-header">
          <h3>信用卡还款</h3>
          <button class="modal-close" @click="showRepayCardModal = false">×</button>
        </div>
        <div class="modal-body">
          <form @submit.prevent="handleRepayCardSubmit">
            <div class="form-group">
              <label>信用卡：{{ currentCard.bank_name }} ****{{ currentCard.card_tail }}</label>
            </div>
            <div class="form-group">
              <label>已用额度：¥{{ formatMoney(currentCard.used_limit) }}</label>
            </div>
            <div class="form-group">
              <label>还款金额（元） *</label>
              <input 
                v-model.number="repayCardAmount" 
                type="number" 
                min="0.01" 
                :max="currentCard.used_limit"
                step="0.01" 
                required 
              />
            </div>
            <div class="form-actions">
              <button type="button" class="btn btn-outline" @click="showRepayCardModal = false">取消</button>
              <button type="submit" class="btn btn-primary" :disabled="processingCard">
                {{ processingCard ? '处理中...' : '确认还款' }}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch } from 'vue'
import api from '../../api'
import '../../styles/customer/common.css'

const loading = ref(false)
const accounts = ref([])
const errorMsg = ref('')
const successMsg = ref('')
const showCreateModal = ref(false)
const showTransactionModal = ref(false)
const transactionType = ref('deposit')
const currentAccount = ref({})
const transactionAmount = ref(0)
const creating = ref(false)
const processing = ref(false)

// 信用卡相关
const activeTab = ref('accounts') // 'accounts' 或 'creditCards'
const creditCards = ref([])
const loadingCards = ref(false)
const showCreateCardModal = ref(false)
const showUseCardModal = ref(false)
const showRepayCardModal = ref(false)
const currentCard = ref({})
const useCardAmount = ref(0)
const repayCardAmount = ref(0)
const creatingCard = ref(false)
const processingCard = ref(false)

const createForm = ref({
  bank_name: '',
  account_name: '',
  account_type: 'I',
  deposit_balance: 0
})

const createCardForm = ref({
  bank_name: '',
  card_tail: '',
  currency: 'CNY',
  credit_limit: 10000,
  repay_account_id: null,
  bill_day: 5,
  due_day: 25
})

// 格式化金额
const formatMoney = (amount) => {
  return Number(amount).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

// 获取状态文本
const getStatusText = (status) => {
  const statusMap = {
    'Normal': '正常',
    'Frozen': '冻结',
    'Closed': '销户',
    'Restricted': '受限'
  }
  return statusMap[status] || status
}

// 加载账户列表
const loadAccounts = async () => {
  loading.value = true
  errorMsg.value = ''
  try {
    const response = await api.get('/customer/accounts')
    accounts.value = response.data.data || []
  } catch (error) {
    console.error('加载账户失败:', error)
    errorMsg.value = error.response?.data?.message || error.response?.data?.error || '加载账户失败'
  } finally {
    loading.value = false
  }
}

// 创建账户
const handleCreateAccount = async () => {
  creating.value = true
  errorMsg.value = ''
  successMsg.value = ''
  try {
    const response = await api.post('/customer/accounts/create', createForm.value)
    successMsg.value = '账户创建成功！'
    showCreateModal.value = false
    createForm.value = {
      bank_name: '',
      account_name: '',
      account_type: 'I',
      deposit_balance: 0
    }
    await loadAccounts()
    setTimeout(() => {
      successMsg.value = ''
    }, 3000)
  } catch (error) {
    errorMsg.value = error.response?.data?.message || error.response?.data?.error || '创建账户失败'
  } finally {
    creating.value = false
  }
}

// 存款
const handleDeposit = (account) => {
  currentAccount.value = account
  transactionType.value = 'deposit'
  transactionAmount.value = 0
  showTransactionModal.value = true
}

// 取款
const handleWithdraw = (account) => {
  currentAccount.value = account
  transactionType.value = 'withdraw'
  transactionAmount.value = 0
  showTransactionModal.value = true
}

// 执行交易
const handleTransaction = async () => {
  processing.value = true
  errorMsg.value = ''
  successMsg.value = ''
  try {
    const endpoint = transactionType.value === 'deposit' 
      ? `/customer/accounts/${currentAccount.value.account_id}/deposit`
      : `/customer/accounts/${currentAccount.value.account_id}/withdraw`
    
    const response = await api.post(endpoint, { amount: transactionAmount.value })
    successMsg.value = response.data.message || `${transactionType.value === 'deposit' ? '存款' : '取款'}成功！`
    showTransactionModal.value = false
    await loadAccounts()
    setTimeout(() => {
      successMsg.value = ''
    }, 3000)
  } catch (error) {
    errorMsg.value = error.response?.data?.message || error.response?.data?.error || '操作失败'
  } finally {
    processing.value = false
  }
}

// 关闭账户
const handleCloseAccount = async (account) => {
  if (!confirm(`确定要关闭账户 ${account.card_number} 吗？`)) {
    return
  }
  errorMsg.value = ''
  successMsg.value = ''
  try {
    const response = await api.post(`/customer/accounts/${account.account_id}/close`)
    successMsg.value = response.data.message || '账户关闭成功！'
    await loadAccounts()
    setTimeout(() => {
      successMsg.value = ''
    }, 3000)
  } catch (error) {
    errorMsg.value = error.response?.data?.message || error.response?.data?.error || '关闭账户失败'
  }
}

// 加载信用卡列表
const loadCreditCards = async () => {
  loadingCards.value = true
  errorMsg.value = ''
  try {
    const response = await api.get('/customer/credit_card/list')
    if (response.data.code === 200) {
      creditCards.value = response.data.data?.cards || []
    } else {
      errorMsg.value = response.data.error || '加载信用卡失败'
    }
  } catch (error) {
    console.error('加载信用卡失败:', error)
    errorMsg.value = error.response?.data?.error || error.response?.data?.message || '加载信用卡失败'
  } finally {
    loadingCards.value = false
  }
}

// 创建信用卡
const handleCreateCard = async () => {
  // 验证还款日需晚于账单日
  if (createCardForm.value.due_day <= createCardForm.value.bill_day) {
    errorMsg.value = '还款日需晚于账单日'
    return
  }

  creatingCard.value = true
  errorMsg.value = ''
  successMsg.value = ''
  try {
    const response = await api.post('/customer/credit_card/create', createCardForm.value)
    if (response.data.code === 201) {
      successMsg.value = response.data.message || '信用卡申请成功！'
      showCreateCardModal.value = false
      createCardForm.value = {
        bank_name: '',
        card_tail: '',
        currency: 'CNY',
        credit_limit: 10000,
        repay_account_id: null,
        bill_day: 5,
        due_day: 25
      }
      await loadCreditCards()
      setTimeout(() => {
        successMsg.value = ''
      }, 3000)
    } else {
      errorMsg.value = response.data.error || '申请信用卡失败'
    }
  } catch (error) {
    console.error('申请信用卡失败:', error)
    errorMsg.value = error.response?.data?.error || error.response?.data?.message || '申请信用卡失败'
  } finally {
    creatingCard.value = false
  }
}

// 使用信用卡
const handleUseCard = (card) => {
  currentCard.value = card
  useCardAmount.value = 0
  showUseCardModal.value = true
}

const handleUseCardSubmit = async () => {
  if (useCardAmount.value <= 0 || useCardAmount.value > currentCard.value.remaining_limit) {
    errorMsg.value = '消费金额无效'
    return
  }

  processingCard.value = true
  errorMsg.value = ''
  successMsg.value = ''
  try {
    const response = await api.post(`/customer/credit_card/${currentCard.value.card_id}/use`, {
      amount: useCardAmount.value
    })
    if (response.data.code === 200) {
      successMsg.value = response.data.message || '信用卡使用成功！'
      showUseCardModal.value = false
      await loadCreditCards()
      setTimeout(() => {
        successMsg.value = ''
      }, 3000)
    } else {
      errorMsg.value = response.data.error || '使用信用卡失败'
    }
  } catch (error) {
    console.error('使用信用卡失败:', error)
    errorMsg.value = error.response?.data?.error || error.response?.data?.message || '使用信用卡失败'
  } finally {
    processingCard.value = false
  }
}

// 信用卡还款
const handleRepayCard = (card) => {
  currentCard.value = card
  repayCardAmount.value = Math.min(card.used_limit, card.used_limit)
  showRepayCardModal.value = true
}

const handleRepayCardSubmit = async () => {
  if (repayCardAmount.value <= 0 || repayCardAmount.value > currentCard.value.used_limit) {
    errorMsg.value = '还款金额无效'
    return
  }

  processingCard.value = true
  errorMsg.value = ''
  successMsg.value = ''
  try {
    const response = await api.post(`/customer/credit_card/${currentCard.value.card_id}/repay`, {
      amount: repayCardAmount.value
    })
    if (response.data.code === 200) {
      successMsg.value = response.data.message || '还款成功！'
      showRepayCardModal.value = false
      await loadCreditCards()
      await loadAccounts() // 刷新账户余额
      setTimeout(() => {
        successMsg.value = ''
      }, 3000)
    } else {
      errorMsg.value = response.data.error || '还款失败'
    }
  } catch (error) {
    console.error('还款失败:', error)
    errorMsg.value = error.response?.data?.error || error.response?.data?.message || '还款失败'
  } finally {
    processingCard.value = false
  }
}

// 监听标签页切换
watch(activeTab, (newTab) => {
  if (newTab === 'creditCards' && creditCards.value.length === 0) {
    loadCreditCards()
  }
})

onMounted(() => {
  loadAccounts()
})
</script>

<style scoped>
.accounts-container {
  padding: 20px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.page-header .btn {
  display: flex;
  align-items: center;
  gap: 8px;
}

.accounts-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
  gap: 20px;
}

.account-card {
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  padding: 20px;
  background: white;
}

.account-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 15px;
  padding-bottom: 15px;
  border-bottom: 1px solid #f0f0f0;
}

.account-header h3 {
  margin: 0;
  font-size: 18px;
}

.account-type {
  padding: 4px 12px;
  background: #f0f0f0;
  border-radius: 4px;
  font-size: 12px;
}

.account-info {
  margin-bottom: 15px;
}

.info-item {
  display: flex;
  justify-content: space-between;
  margin-bottom: 10px;
}

.info-item .label {
  color: #666;
}

.info-item .value {
  font-weight: 500;
}

.info-item .amount {
  color: #1890ff;
  font-size: 16px;
}

.status.normal {
  color: #52c41a;
}

.status.frozen {
  color: #ff4d4f;
}

.status.closed {
  color: #999;
}

.account-actions {
  display: flex;
  gap: 10px;
  margin-top: 15px;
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
  max-width: 500px;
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

.alert-success {
  background: #f6ffed;
  border: 1px solid #b7eb8f;
  color: #52c41a;
}

.alert-error {
  background: #fff2f0;
  border: 1px solid #ffccc7;
  color: #ff4d4f;
}

/* 标签页样式 */
.tabs {
  display: flex;
  gap: 10px;
  margin-bottom: 20px;
  border-bottom: 2px solid #f0f0f0;
}

.tab-btn {
  padding: 12px 24px;
  background: none;
  border: none;
  border-bottom: 2px solid transparent;
  cursor: pointer;
  font-size: 14px;
  color: #666;
  transition: all 0.3s;
}

.tab-btn:hover {
  color: #1890ff;
}

.tab-btn.active {
  color: #1890ff;
  border-bottom-color: #1890ff;
  font-weight: 500;
}

/* 信用卡样式 */
.credit-cards-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
  gap: 20px;
}

.credit-card-item {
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

.card-status {
  padding: 4px 12px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 500;
}

.card-status.normal {
  background: #f6ffed;
  color: #52c41a;
}

.card-status.overdue {
  background: #fff2f0;
  color: #ff4d4f;
}

.card-body {
  margin-top: 15px;
}

.card-info {
  margin-bottom: 15px;
}

.card-info .info-item {
  display: flex;
  justify-content: space-between;
  margin-bottom: 10px;
}

.card-info .info-item .value.available {
  color: #52c41a;
  font-weight: 600;
}

.card-actions {
  display: flex;
  gap: 10px;
  margin-top: 15px;
  padding-top: 15px;
  border-top: 1px solid #f0f0f0;
}

.btn-sm {
  padding: 6px 12px;
  font-size: 12px;
}

.form-hint {
  display: block;
  margin-top: 5px;
  color: #ff4d4f;
  font-size: 12px;
}
</style>
