import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'

// Layouts
import Layout from '@/components/Layout/Layout.vue'

// ============ 音乐评论分析平台（课设业务页面） ============
const OverviewPage = () => import('@/pages/Music/Overview.vue')
const RisingPage = () => import('@/pages/Music/Rising.vue')
const ReplyTreePage = () => import('@/pages/Music/ReplyTree.vue')
const IpMapPage = () => import('@/pages/Music/IpMap.vue')
const TasksPage = () => import('@/pages/Music/Tasks.vue')
const SearchHistoryPage = () => import('@/pages/Music/SearchHistory.vue')

// 个人资料（账户下拉「用户基本信息」入口）
const ProfilePage = () => import('@/pages/Profile/Profile.vue')
const EditProfilePage = () => import('@/pages/Profile/EditProfile/EditProfile.vue')
const ChangePasswordPage = () => import('@/pages/Profile/ChangePassword/ChangePassword.vue')

// 认证 / 错误页
const Login = () => import('@/pages/Login/Login.vue')
const Register = () => import('@/pages/Register/Register.vue')
const ErrorPage = () => import('@/pages/Error/Error.vue')

const routes: RouteRecordRaw[] = [
  { path: '/', redirect: '/app/main/analytics' },
  { path: '/app', redirect: '/app/main/analytics' },
  { path: '/app/main', redirect: '/app/main/analytics' },
  {
    path: '/login',
    name: 'Login',
    component: Login,
  },
  {
    path: '/register',
    name: 'Register',
    component: Register,
  },
  {
    path: '/error',
    name: 'Error',
    component: ErrorPage,
  },
  {
    path: '/app',
    name: 'Layout',
    component: Layout,
    children: [
      // ============ 数据洞察 ============
      { path: 'main/analytics', name: 'OverviewPage', component: OverviewPage },
      { path: 'main/rising', name: 'RisingPage', component: RisingPage },
      { path: 'main/reply-tree', name: 'ReplyTreePage', component: ReplyTreePage },
      { path: 'main/ip-map', name: 'IpMapPage', component: IpMapPage },
      // ============ 用户与采集 ============
      { path: 'crawl/tasks', name: 'TasksPage', component: TasksPage },
      { path: 'search-history', name: 'SearchHistoryPage', component: SearchHistoryPage },
      // ============ 个人资料 ============
      { path: 'profile', name: 'ProfilePage', component: ProfilePage },
      { path: 'profile/edit', name: 'EditProfilePage', component: EditProfilePage },
      { path: 'profile/change-password', name: 'ChangePasswordPage', component: ChangePasswordPage },
    ],
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'NotFound',
    component: ErrorPage,
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})

// Navigation guards（课设演示：不做登录拦截，直接放行）
router.beforeEach((_to, _from, next) => {
  next()
})

export default router
