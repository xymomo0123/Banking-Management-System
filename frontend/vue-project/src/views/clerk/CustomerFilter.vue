<template>
  <div class="customer-filter-container">
    <div class="page-header">
      <h1 class="page-title">客户筛选</h1>
      <p class="page-subtitle">多维度组合条件筛选客户</p>
    </div>

    <!-- 筛选表单 -->
    <div class="filter-section">
      <form @submit.prevent="filterCustomers">
        <div class="form-row">
          <div class="form-group">
            <label>性别</label>
            <select v-model="filters.gender">
              <option value="">全部</option>
              <option value="M">男</option>
              <option value="F">女</option>
            </select>
          </div>
          <div class="form-group">
            <label>出生日期起始</label>
            <input v-model="filters.birth_start" type="date" />
          </div>
          <div class="form-group">
            <label>出生日期结束</label>
            <input v-model="filters.birth_end" type="date" />
          </div>
        </div>
        <div class="form-row">
          <div class="form-group">
            <label>职业</label>
            <input v-model="filters.occupation" type="text" placeholder="如：教师、工程师" />
          </div>
          <div class="form-group">
            <label>职称</label>
            <input v-model="filters.title" type="text" placeholder="如：高级工程师" />
          </div>
          <div class="form-group">
            <label>婚姻状况</label>
            <select v-model="filters.marital_status">
              <option value="">全部</option>
              <option value="未婚">未婚</option>
              <option value="已婚">已婚</option>
              <option value="离异">离异</option>
              <option value="丧偶">丧偶</option>
            </select>
          </div>
        </div>
        <div class="form-row">
          <div class="form-group">
            <label>年收入下限（元）</label>
            <input v-model.number="filters.income_min" type="number" min="0" step="1000" />
          </div>
          <div class="form-group">
            <label>年收入上限（元）</label>
            <input v-model.number="filters.income_max" type="number" min="0" step="1000" />
          </div>
          <div class="form-group">
            <label>就职年限下限（年）</label>
            <input v-model.number="filters.work_years_min" type="number" min="0" />
          </div>
          <div class="form-group">
            <label>就职年限上限（年）</label>
            <input v-model.number="filters.work_years_max" type="number" min="0" />
          </div>
        </div>
        <div class="form-actions">
          <button type="button" class="btn btn-outline" @click="resetFilters">重置</button>
          <button type="submit" class="btn btn-primary" :disabled="filtering">
            {{ filtering ? '筛选中...' : '开始筛选' }}
          </button>
        </div>
      </form>
    </div>

    <!-- 筛选结果 -->
    <div v-if="filteredCustomers.length > 0" class="results-section">
      <div class="results-header">
        <h3>筛选结果（共 {{ filteredCustomers.length }} 人）</h3>
        <button class="btn btn-primary" @click="openRecommendModal">批量推荐</button>
      </div>
      <div class="customers-table">
        <table>
          <thead>
            <tr>
              <th><input type="checkbox" v-model="selectAll" @change="toggleSelectAll" /></th>
              <th>客户ID</th>
              <th>姓名</th>
              <th>性别</th>
              <th>出生日期</th>
              <th>职业</th>
              <th>职称</th>
              <th>年收入</th>
              <th>就职年限</th>
              <th>婚姻状况</th>
              <th>手机号</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="customer in filteredCustomers" :key="customer.customer_id">
              <td><input type="checkbox" v-model="selectedCustomers" :value="customer.customer_id" /></td>
              <td>{{ customer.customer_id }}</td>
              <td>{{ customer.name }}</td>
              <td>{{ customer.gender === 'M' ? '男' : '女' }}</td>
              <td>{{ customer.birth_date || '-' }}</td>
              <td>{{ customer.occupation || '-' }}</td>
              <td>{{ customer.title || '-' }}</td>
              <td>¥{{ formatMoney(customer.annual_income) }}</td>
              <td>{{ customer.work_years }} 年</td>
              <td>{{ customer.marital_status || '-' }}</td>
              <td>{{ customer.phone }}</td>
              <td>
                <button class="btn btn-sm" @click="recommendToCustomer(customer.customer_id)">推荐</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <div v-else-if="hasSearched" class="empty-state">未找到符合条件的客户</div>

    <!-- 推荐模态框 -->
    <div v-if="showRecommendModal" class="modal-overlay" @click="showRecommendModal = false">
      <div class="modal-content" @click.stop>
        <div class="modal-header">
          <h3>推荐贷款项目</h3>
          <button class="modal-close" @click="showRecommendModal = false">×</button>
        </div>
        <div class="modal-body">
          <div class="form-group">
            <label>选择贷款项目 *</label>
            <div class="projects-list">
              <label v-for="project in projects" :key="project.project_id" class="project-checkbox">
                <input 
                  type="checkbox" 
                  v-model="selectedProjects" 
                  :value="project.project_id" 
                />
                <span>{{ project.project_name }}</span>
              </label>
            </div>
          </div>
          <div class="form-actions">
            <button type="button" class="btn btn-outline" @click="showRecommendModal = false">取消</button>
            <button type="button" class="btn btn-primary" @click="batchRecommend" :disabled="recommending">
              {{ recommending ? '推荐中...' : '确认推荐' }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import api from '../../api'
import '../../styles/clerk/common.css'

const filtering = ref(false)
const recommending = ref(false)
const hasSearched = ref(false)
const filteredCustomers = ref([])
const selectedCustomers = ref([])
const selectAll = ref(false)
const showRecommendModal = ref(false)
const selectedProjects = ref([])
const projects = ref([])
const currentCustomerId = ref(null)

const filters = ref({
  gender: '',
  birth_start: '',
  birth_end: '',
  occupation: '',
  title: '',
  income_min: '',
  income_max: '',
  work_years_min: '',
  work_years_max: '',
  marital_status: ''
})

// 格式化金额
const formatMoney = (amount) => {
  return Number(amount || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

// 加载项目列表
const loadProjects = async () => {
  try {
    const response = await api.get('/clerk/projects', { params: { active: 'true' } })
    projects.value = response.data.projects || []
  } catch (error) {
    console.error('加载项目失败:', error)
  }
}

// 筛选客户
const filterCustomers = async () => {
  filtering.value = true
  hasSearched.value = true
  try {
    const response = await api.post('/clerk/customers/filter', filters.value)
    filteredCustomers.value = response.data.customers || []
    selectedCustomers.value = []
    selectAll.value = false
  } catch (error) {
    console.error('筛选客户失败:', error)
    alert(error.response?.data?.error || '筛选客户失败')
  } finally {
    filtering.value = false
  }
}

// 重置筛选条件
const resetFilters = () => {
  filters.value = {
    gender: '',
    birth_start: '',
    birth_end: '',
    occupation: '',
    title: '',
    income_min: '',
    income_max: '',
    work_years_min: '',
    work_years_max: '',
    marital_status: ''
  }
  filteredCustomers.value = []
  selectedCustomers.value = []
  selectAll.value = false
  hasSearched.value = false
}

// 全选/取消全选
const toggleSelectAll = () => {
  if (selectAll.value) {
    selectedCustomers.value = filteredCustomers.value.map(c => c.customer_id)
  } else {
    selectedCustomers.value = []
  }
}

// 打开推荐模态框
const openRecommendModal = () => {
  if (selectedCustomers.value.length === 0) {
    alert('请先选择要推荐的客户')
    return
  }
  selectedProjects.value = []
  showRecommendModal.value = true
}

// 批量推荐
const batchRecommend = async () => {
  if (selectedProjects.value.length === 0) {
    alert('请选择要推荐的贷款项目')
    return
  }
  
  recommending.value = true
  try {
    for (const customerId of selectedCustomers.value) {
      await api.post(`/clerk/customers/${customerId}/recommend`, {
        project_ids: selectedProjects.value
      })
    }
    alert('推荐成功！')
    showRecommendModal.value = false
    selectedCustomers.value = []
    selectAll.value = false
  } catch (error) {
    console.error('推荐失败:', error)
    alert(error.response?.data?.error || '推荐失败')
  } finally {
    recommending.value = false
  }
}

// 向单个客户推荐
const recommendToCustomer = async (customerId) => {
  currentCustomerId.value = customerId
  selectedProjects.value = []
  showRecommendModal.value = true
}

onMounted(() => {
  loadProjects()
})
</script>

<style scoped>
.customer-filter-container {
  padding: 20px;
}

.filter-section {
  background: white;
  padding: 20px;
  border-radius: 8px;
  margin-bottom: 20px;
}

.form-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 15px;
  margin-bottom: 15px;
}

.form-group {
  display: flex;
  flex-direction: column;
}

.form-group label {
  margin-bottom: 5px;
  color: #333;
  font-weight: 500;
  font-size: 14px;
}

.form-group input,
.form-group select {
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

.results-section {
  background: white;
  padding: 20px;
  border-radius: 8px;
}

.results-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.results-header h3 {
  margin: 0;
}

.customers-table {
  overflow-x: auto;
}

.customers-table table {
  width: 100%;
  border-collapse: collapse;
}

.customers-table th,
.customers-table td {
  padding: 12px;
  text-align: left;
  border-bottom: 1px solid #f0f0f0;
}

.customers-table th {
  background: #fafafa;
  font-weight: 500;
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

.projects-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 300px;
  overflow-y: auto;
  padding: 10px;
  border: 1px solid #e0e0e0;
  border-radius: 4px;
}

.project-checkbox {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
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

.empty-state {
  text-align: center;
  padding: 40px;
  color: #999;
}
</style>
