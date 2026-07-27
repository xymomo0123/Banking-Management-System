<template>
  <div class="clerk-dashboard">
    <!-- 顶部导航栏 -->
    <div class="top-bar">
      <div class="top-bar-left">
        <!-- Logo -->
        <div class="logo">智投存贷</div>
        
        <!-- 欢迎信息 -->
        <div class="welcome-info" v-if="currentUsername">
          <span>欢迎！</span>
          <span class="user-role">营业员</span>
          <span class="username">{{ currentUsername }}</span>
        </div>
      </div>

      <div class="top-bar-right">
        <button class="logout-btn" @click="handleLogout">
          退出登录
        </button>
      </div>
    </div>

    <!-- 主体内容 -->
    <div class="dashboard-body">
      <!-- 侧边栏 -->
      <nav class="sidebar" :class="{ open: sidebarOpen }">
        <ul class="sidebar-menu">
          
          <!-- 1. 客户筛选  -->
          <li class="menu-item">
            <router-link 
              to="/clerk/customer-filter" 
              class="menu-link"
              active-class="active"
            >
              客户筛选
            </router-link>
          </li>

          <!-- 2. 贷款推荐 -->
          <li class="menu-item">
            <router-link 
              to="/clerk/loan-recommendation" 
              class="menu-link"
              active-class="active"
            >
              贷款推荐
            </router-link>
          </li>

          <!-- 3. 逾期管理 -->
          <li class="menu-item">
            <router-link 
              to="/clerk/overdue-management" 
              class="menu-link"
              active-class="active"
            >
              逾期管理
            </router-link>
          </li>

        </ul>
      </nav>

      <!-- 主内容区 -->
      <main class="main-content">
        <router-view />
      </main>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '../../stores/user.js'

// 引入营业员专属样式
import '../../styles/clerk/common.css'
import '../../styles/clerk/dashboard.css'

const router = useRouter()
const userStore = useUserStore()
const sidebarOpen = ref(false)

const currentUsername = computed(() => {
  return userStore.userInfo.value?.username || userStore.userInfo.username || ''
})

onMounted(() => {
  userStore.initUserFromStorage()
  
  if (!userStore.isLoggedIn.value || userStore.userInfo.value.role !== 'clerk') {
    router.push('/login')
  }
})

const handleLogout = () => {
  if (confirm('确定要退出登录吗？')) {
    userStore.clearUserInfo()
    router.push('/login')
  }
}
</script>