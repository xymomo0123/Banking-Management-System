// import { createRouter, createWebHistory } from 'vue-router'
// import Login from '../views/Login.vue'

// const routes = [
//   { path: '/', redirect: '/login' },
//   { path: '/login', component: Login }
// ]

// const router = createRouter({
//   history: createWebHistory(),
//   routes
// })

// export default router
// 
// const routes = [
//   { path: '/', redirect: '/login' }, // 根路径默认跳转到登录页
//   { path: '/login', component: Login },
//   { path: '/register', component: Register },
//   { path: '/register', component: Register },
//   { path: '/admin-dashboard', component: AdminDashboard },
//   { path: '/auditor-dashboard', component: AuditorDashboard },
//   { path: '/clerk-dashboard', component: ClerkDashboard },
//   { path: '/customer-dashboard', component: CustomerDashboard }
// ]

// const router = createRouter({
//   history: createWebHistory(),
//   routes
// })

// export default router
import { createRouter, createWebHistory } from 'vue-router'
import Login from '../views/Login.vue'
import Register from '../views/Register.vue'
import AdminDashboard from '../views/admin/AdminDashboard.vue'
import AuditorDashboard from '../views/auditor/AuditorDashboard.vue'
import ClerkDashboard from '../views/clerk/ClerkDashboard.vue'
import CustomerDashboard from '../views/customer/CustomerDashboard.vue'


const routes = [
  {
    path: '/',
    redirect: '/login'
  },
  {
    path: '/login',
    name: 'Login',
    component: Login
  },
  {
    path: '/register',
    name: 'Register',
    component: Register
  },
  
  // 客户路由
  {
    path: '/customer',
    component: CustomerDashboard,
    meta: { requiresAuth: true, role: 'customer' },
    children: [
      {
        path: '',
        redirect: '/customer/profile'
      },
      {
        path: 'profile',
        name: 'CustomerProfile',
        component: () => import('../views/customer/Profile.vue')
      },
      {
        path: 'accounts',
        name: 'CustomerAccounts',
        component: () => import('../views/customer/Accounts.vue')
      },
      {
        path: 'transactions',
        name: 'CustomerTransactions',
        component: () => import('../views/customer/Transactions.vue')
      },
      {
        path: 'loan-products',
        name: 'CustomerLoanProducts',
        component: () => import('../views/customer/LoanProducts.vue')
      },
      {
        path: 'my-loans',
        name: 'CustomerMyLoans',
        component: () => import('../views/customer/MyLoans.vue')
      },
      {
        path: 'settings',
        name: 'CustomerSettings',
        component: () => import('../views/customer/Settings.vue')
      }
    ]
  },

  // 管理员路由
//   {
//     path: '/admin',
//     name: 'AdminDashboard',
//     component: () => import('../views/admin/AdminDashboard.vue'),
//     meta: { requiresAuth: true, role: 'admin' }
//   },

// {
//   path: '/admin/dashboard',
//   component: () => import('../views/admin/AdminDashboard.vue')
// },
// {
//   path: '/admin/loan-projects',
//   component: () => import('../views/admin/LoanProjects.vue')
// },
// {
//   path: '/admin/loan-discount-setting',
//   component: () => import('../views/admin/LoanDiscountSetting.vue')
// },
// {
//   path: '/admin/apply-record',
//   component: () => import('../views/admin/ApplyRecord.vue')
// },
{
    path: '/admin',
    component: AdminDashboard, 
    meta: { requiresAuth: true, role: 'admin' },
    children: [
      {
        path: '',
        redirect: '/admin/loan-projects' // 默认跳转到第一个页面
      },
      {
        path: 'loan-projects',
        name: 'LoanProjects',
        component: () => import('../views/admin/LoanProjects.vue')
      },
      {
        path: 'loan-discount-setting',
        name: 'LoanDiscountSetting',
        component: () => import('../views/admin/LoanDiscountSetting.vue')
      },
      {
        path: 'apply-record',
        name: 'ApplyRecord',
        component: () => import('../views/admin/ApplyRecord.vue')
      }
    ]
  },


  // {
  //   path: '/auditor',
  //   name: 'AuditorDashboard',
  //   component: () => import('../views/auditor/AuditorDashboard.vue'),
  //   meta: { requiresAuth: true, role: 'auditor' }
  // },
   {
    path: '/auditor',
    component: AuditorDashboard, 
    meta: { requiresAuth: true, role: 'auditor' },
    children: [
      {
        path: '',
        redirect: '/auditor/loan-audit' // 默认跳转到第一个页面
      },
      {
        path: 'loan-audit',
        name: 'LoanAudit',
        component: () => import('../views/auditor/LoanAudit.vue')
      },
      {
        path: 'creditevaluation',
        name: 'CreditEvaluation',
        component: () => import('../views/auditor/CreditEvaluation.vue')
      },
      {
        path: 'approval-record',
        name: 'ApprovalRecord',
        component: () => import('../views/auditor/ApprovalRecord.vue')
      }
    ]
  },

  // {
  //   path: '/clerk',
  //   name: 'ClerkDashboard',
  //   component: () => import('../views/clerk/ClerkDashboard.vue'),
  //   meta: { requiresAuth: true, role: 'clerk' }
  // }
  // 营业员路由
  {
    path: '/clerk',
    component: ClerkDashboard, 
    meta: { requiresAuth: true, role: 'clerk' },
    children: [
      {
        path: '',
        redirect: '/clerk/customer-filter' // 默认跳转到第一个页面
      },
      {
        path: 'customer-filter',
        name: 'ClerkCustomerFilter',
        component: () => import('../views/clerk/CustomerFilter.vue')
      },
      {
        path: 'loan-recommendation',
        name: 'ClerkLoanRecommendation',
        component: () => import('../views/clerk/LoanRecommendation.vue')
      },
      {
        path: 'overdue-management',
        name: 'ClerkOverdueManagement',
        component: () => import('../views/clerk/OverdueManagement.vue')
      }
    ]
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

// 路由守卫
router.beforeEach((to, from, next) => {
  const token = localStorage.getItem('token')
  const role = localStorage.getItem('role')
  
  // 需要认证的路由
  if (to.meta.requiresAuth) {
    if (!token) {
      next('/login')
      return
    }
    
    // 检查角色权限
    if (to.meta.role && to.meta.role !== role) {
      // 角色不匹配，跳转到对应角色的首页
      switch (role) {
        case 'customer':
          next('/customer')
          break
        case 'admin':
          next('/admin')
          break
        case 'auditor':
          next('/auditor')
          break
        case 'clerk':
          next('/clerk')
          break
        default:
          next('/login')
      }
      return
    }
  }
  
  next()
})

export default router
