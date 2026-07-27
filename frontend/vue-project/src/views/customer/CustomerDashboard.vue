<template>
  <div class="customer-dashboard">
    <!-- 顶部导航栏 -->
    <div class="top-bar">
      <div class="top-bar-left">
        <!-- Logo -->
        <div class="logo">智投存贷</div>
        
        <!-- 欢迎信息 -->
        <!-- 去掉了 .value！！！ -->
      <div class="welcome-info" v-if="currentUsername">
        <span>欢迎！</span>
        <span class="user-role">客户</span>
        <span class="username">{{ currentUsername }}</span>
      </div>
      </div>

      <div class="top-bar-right">
        <!-- 退出登录按钮 -->
        <button class="logout-btn" @click="handleLogout">
          <!-- <span class="icon">🚪</span> -->
          退出登录
        </button>
      </div>
    </div>

    <!-- 主体内容 -->
    <div class="dashboard-body">
      <!-- 侧边栏 -->
      <nav class="sidebar" :class="{ open: sidebarOpen }">
        <ul class="sidebar-menu">
          
          <!-- 1. 个人中心  -->
          <li class="menu-section">
            <div class="menu-section-title">
              <span class="icon">📊</span>
              个人中心
            </div>
            <!-- 二级菜单 -->
            <ul>
              <li class="menu-item">
                <router-link 
                  to="/customer/profile" 
                  class="menu-link"
                  active-class="active"
                >
                  管理个人信息
                </router-link>
              </li>
            </ul>
          </li>

          <!-- 2. 账户管理 -->
          <li class="menu-section">
            <div class="menu-section-title">
              <span class="icon">💳</span>
              账户管理
            </div>
            <ul>
              <li class="menu-item">
                <router-link 
                  to="/customer/accounts" 
                  class="menu-link"
                  active-class="active"
                >
                  我的账户
                </router-link>
              </li>
              <li class="menu-item">
                <router-link 
                  to="/customer/transactions" 
                  class="menu-link"
                  active-class="active"
                >
                  银行流水
                </router-link>
              </li>
            </ul>
          </li>

          <!-- 3. 贷款服务 -->
          <li class="menu-section">
            <div class="menu-section-title">
              <span class="icon">💰</span>
              贷款服务
            </div>
            <ul>
              <li class="menu-item">
                <router-link 
                  to="/customer/loan-products" 
                  class="menu-link"
                  active-class="active"
                >
                  贷款项目
                </router-link>
              </li>
              <li class="menu-item">
                <router-link 
                  to="/customer/my-loans" 
                  class="menu-link"
                  active-class="active"
                >
                  我的贷款
                </router-link>
              </li>
            </ul>
          </li>

          <!-- 4. 账户设置 -->
          <li class="menu-section">
            <div class="menu-section-title">
              <span class="icon">⚙️</span>
              账户设置
            </div>
            <ul>
              <li class="menu-item">
                <router-link 
                  to="/customer/settings" 
                  class="menu-link"
                  active-class="active"
                >
                  修改密码
                </router-link>
              </li>
            </ul>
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
import { ref, onMounted, computed} from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '../../stores/user.js'

import '../../styles/customer/common.css'
import '../../styles/customer/dashboard.css'

const router = useRouter()
const userStore = useUserStore()
const sidebarOpen = ref(false)

const currentUsername = computed(() => {
  // 尝试多种可能获取用户名，确保万无一失
  return userStore.userInfo.value?.username || userStore.userInfo.username || ''
})

onMounted(() => {
  userStore.initUserFromStorage()
  
  // 注意：在 script 中访问 computed 需要 .value，这是正确的
  if (!userStore.isLoggedIn.value || userStore.userInfo.value.role !== 'customer') {
    router.push('/login')
  }
})

const handleLogout = () => {
  if (confirm('确定要退出登录吗？')) {
    userStore.clearUserInfo()
    router.push('/login')
  }
}

const toggleSidebar = () => {
  sidebarOpen.value = !sidebarOpen.value
}
</script>