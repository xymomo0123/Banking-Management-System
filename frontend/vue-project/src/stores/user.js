// 用户状态管理 - 使用 Vue 的 reactive API
import { ref, computed } from 'vue'

// 用户信息状态
const userInfo = ref({
  user_id: null,
  username: '',
  role: '',
  token: ''
})

// 从 localStorage 初始化用户信息
export function initUserFromStorage() {
  const token = localStorage.getItem('token')
  const role = localStorage.getItem('role')
  const user_id = localStorage.getItem('user_id')
  const username = localStorage.getItem('username')

  if (token) {
    userInfo.value = {
      token,
      role,
      user_id: parseInt(user_id),
      username
    }
  }
}

// 设置用户信息
export function setUserInfo(data) {
  userInfo.value = data
  // 同步到 localStorage
  localStorage.setItem('token', data.token)
  localStorage.setItem('role', data.role)
  localStorage.setItem('user_id', data.user_id)
  localStorage.setItem('username', data.username)
}

// 清除用户信息（登出）
export function clearUserInfo() {
  userInfo.value = {
    user_id: null,
    username: '',
    role: '',
    token: ''
  }
  localStorage.removeItem('token')
  localStorage.removeItem('role')
  localStorage.removeItem('user_id')
  localStorage.removeItem('username')
}

// 导出一个 store 对象
export function useUserStore() {
  return {
    userInfo: computed(() => userInfo.value),
    isLoggedIn: computed(() => !!userInfo.value.token),
    setUserInfo,
    clearUserInfo,
    initUserFromStorage
  }
}