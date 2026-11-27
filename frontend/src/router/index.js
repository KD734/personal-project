import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/auth',
    name: 'auth',
    component: () => import('../views/AuthView.vue'),
    meta: { title: '登录', guest: true },
  },
  {
    path: '/',
    name: 'home',
    component: () => import('../views/HomeView.vue'),
    meta: { title: '对话学习', icon: '💬', requiresAuth: true },
  },
  {
    path: '/onboarding',
    name: 'onboarding',
    component: () => import('../views/OnboardingView.vue'),
    meta: { title: '初始化画像', requiresAuth: true },
  },
  {
    path: '/profile',
    name: 'profile',
    component: () => import('../views/ProfileView.vue'),
    meta: { title: '我的画像', icon: '👤', requiresAuth: true },
  },
  {
    path: '/resources',
    name: 'resources',
    component: () => import('../views/ResourcesView.vue'),
    meta: { title: '学习资源', icon: '📚', requiresAuth: true },
  },
  {
    path: '/learning-path',
    name: 'learning-path',
    component: () => import('../views/LearningPathView.vue'),
    meta: { title: '学习路径', icon: '🗺️', requiresAuth: true },
  },
  {
    path: '/evaluation',
    name: 'evaluation',
    component: () => import('../views/EvaluationView.vue'),
    meta: { title: '学习评估', icon: '📊', requiresAuth: true },
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// 登录守卫：未登录自动跳转 /auth
router.beforeEach((to) => {
  const userId = localStorage.getItem('userId')
  const requiresAuth = to.meta.requiresAuth
  const isGuest = to.meta.guest

  if (requiresAuth && !userId) {
    return { name: 'auth' }
  }
  if (isGuest && userId) {
    return { name: 'home' }
  }
})

export default router
