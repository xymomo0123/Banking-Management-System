<template>
  <div class="approval-record-container">
    <div class="page-header">
      <h1 class="page-title">查看审批记录</h1>
      <p class="page-subtitle">审批记录页</p>
    </div>

    <!-- 错误提示 -->
    <div v-if="errorMsg" class="alert alert-error">{{ errorMsg }}</div>

    <!-- 审批记录列表 -->
    <div v-if="loading" class="loading">加载中...</div>
    <div v-else-if="records.length === 0" class="empty-state">暂无审批记录</div>
    <div v-else class="records-table">
      <table>
        <thead>
          <tr>
            <th>审批ID</th>
            <th>申请ID</th>
            <th>审批时间</th>
            <th>审批结果</th>
            <th>批准金额</th>
            <th>批准期限</th>
            <th>批准利率</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="record in records" :key="record.approval_id">
            <td>{{ record.approval_id }}</td>
            <td>{{ record.application_id }}</td>
            <td>{{ formatDateTime(record.approval_time) }}</td>
            <td>
              <span class="status-badge" :class="record.approval_result === 'Approved' ? 'approved' : 'rejected'">
                {{ record.approval_result === 'Approved' ? '已批准' : '已驳回' }}
              </span>
            </td>
            <td>{{ record.approved_amount ? '¥' + formatMoney(record.approved_amount) : '-' }}</td>
            <td>{{ record.approved_term_months ? record.approved_term_months + ' 个月' : '-' }}</td>
            <td>{{ record.approved_rate ? (record.approved_rate * 100).toFixed(2) + '%' : '-' }}</td>
            <td>
              <button class="btn btn-sm" @click="viewDetail(record)">查看详情</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 详情模态框 -->
    <div v-if="showDetailModal" class="modal-overlay" @click="showDetailModal = false">
      <div class="modal-content" @click.stop>
        <div class="modal-header">
          <h3>审批详情</h3>
          <button class="modal-close" @click="showDetailModal = false">×</button>
        </div>
        <div class="modal-body">
          <div v-if="currentRecord">
            <div class="detail-section">
              <h4>审批信息</h4>
              <div class="info-grid">
                <div class="info-item">
                  <span class="label">审批ID：</span>
                  <span class="value">{{ currentRecord.approval_id }}</span>
                </div>
                <div class="info-item">
                  <span class="label">申请ID：</span>
                  <span class="value">{{ currentRecord.application_id }}</span>
                </div>
                <div class="info-item">
                  <span class="label">审批时间：</span>
                  <span class="value">{{ formatDateTime(currentRecord.approval_time) }}</span>
                </div>
                <div class="info-item">
                  <span class="label">审批结果：</span>
                  <span class="value">
                    <span class="status-badge" :class="currentRecord.approval_result === 'Approved' ? 'approved' : 'rejected'">
                      {{ currentRecord.approval_result === 'Approved' ? '已批准' : '已驳回' }}
                    </span>
                  </span>
                </div>
                <div v-if="currentRecord.approved_amount" class="info-item">
                  <span class="label">批准金额：</span>
                  <span class="value">¥{{ formatMoney(currentRecord.approved_amount) }}</span>
                </div>
                <div v-if="currentRecord.approved_term_months" class="info-item">
                  <span class="label">批准期限：</span>
                  <span class="value">{{ currentRecord.approved_term_months }} 个月</span>
                </div>
                <div v-if="currentRecord.approved_rate" class="info-item">
                  <span class="label">批准利率：</span>
                  <span class="value">{{ (currentRecord.approved_rate * 100).toFixed(2) }}%</span>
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
import '../../styles/auditor/common.css'

const loading = ref(false)
const records = ref([])
const showDetailModal = ref(false)
const currentRecord = ref(null)
const errorMsg = ref('')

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

// 加载审批记录
const loadRecords = async () => {
  loading.value = true
  try {
    const response = await api.get('/auditor/approval-records')
    records.value = response.data.records || []
  } catch (error) {
    console.error('加载审批记录失败:', error)
    errorMsg.value = error.response?.data?.error || '加载审批记录失败'
  } finally {
    loading.value = false
  }
}

// 查看详情
const viewDetail = (record) => {
  currentRecord.value = record
  showDetailModal.value = true
}

onMounted(() => {
  loadRecords()
})
</script>

<style scoped>
.approval-record-container {
  padding: 20px;
}

.records-table {
  background: white;
  border-radius: 8px;
  overflow: hidden;
}

.records-table table {
  width: 100%;
  border-collapse: collapse;
}

.records-table th,
.records-table td {
  padding: 12px;
  text-align: left;
  border-bottom: 1px solid #f0f0f0;
}

.records-table th {
  background: #fafafa;
  font-weight: 500;
}

.status-badge {
  padding: 4px 12px;
  border-radius: 12px;
  font-size: 12px;
  font-weight: 500;
}

.status-badge.approved {
  background: #f6ffed;
  color: #52c41a;
}

.status-badge.rejected {
  background: #fff2f0;
  color: #ff4d4f;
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

.detail-section {
  margin-bottom: 20px;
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

.loading, .empty-state {
  text-align: center;
  padding: 40px;
  color: #999;
}
</style>
