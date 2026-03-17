// 本脚本负责前端路由的配置，与后端 API 的 URL 对应。
// 比如/api/pipeline/tasks/ 对应 /pipeline/
import { createRouter, createWebHistory } from 'vue-router'
import store from '../store'

const routes = [
  { path: '/', name: 'home', component: () => import('../views/HomeView.vue'), meta: { requireLogin: true } },
  { path: '/login', name: 'Login', component: () => import('../views/Login.vue') },
  {
    path: '/discussions/student/mine',
    name: 'StudentMine',
    component: () => import('../views/discussions/DiscussionList.vue'),
    meta: { requireLogin: true, apiBase: '/api/discussions/student/mine/', emptyMsg: '暂无参与的讨论。', forbiddenMsg: '仅学生可查看参与的讨论。' }
  },
  {
    path: '/discussions/student/mine/:id',
    name: 'StudentDiscussionDetail',
    component: () => import('../views/discussions/DiscussionDetail.vue'),
    meta: { requireLogin: true, role: 'student' }
  },
  {
    path: '/discussions/teacher/mine',
    name: 'TeacherMine',
    component: () => import('../views/discussions/DiscussionList.vue'),
    meta: { requireLogin: true, apiBase: '/api/discussions/teacher/mine/', emptyMsg: '暂无相关讨论。', forbiddenMsg: '仅教师可查看。' }
  },
  {
    path: '/discussions/teacher/mine/:id',
    name: 'TeacherDiscussionDetail',
    component: () => import('../views/discussions/DiscussionDetail.vue'),
    meta: { requireLogin: true, role: 'teacher', canEdit: true }
  },
  {
    path: '/discussions/teacher/all',
    name: 'TeacherAll',
    component: () => import('../views/discussions/DiscussionList.vue'),
    meta: { requireLogin: true, apiBase: '/api/discussions/teacher/all/', emptyMsg: '暂无其他教师相关讨论。', forbiddenMsg: '仅教师可查看。' }
  },
  {
    path: '/discussions/teacher/all/:id',
    name: 'TeacherAllDiscussionDetail',
    component: () => import('../views/discussions/DiscussionDetail.vue'),
    meta: { requireLogin: true, role: 'teacherAll' }
  },
  {
    path: '/browse-history',
    name: 'BrowseHistory',
    component: () => import('../views/BrowseHistory.vue'),
    meta: { requireLogin: true }
  },
  {
    path: '/voice-upload',
    name: 'VoiceUpload',
    component: () => import('../views/VoiceUpload.vue'),
    meta: { requireLogin: true }
  },
  {
    path: '/profile',
    name: 'Profile',
    component: () => import('../views/Profile.vue'),
    meta: { requireLogin: true }
  },
  {
    path: '/pipeline',
    name: 'PipelineList',
    component: () => import('../views/PipelineList.vue'),
    meta: { requireLogin: true }
  },
  {
    path: '/pipeline/live',
    name: 'DeepPipelineLive',
    component: () => import('../views/DeepPipelineLive.vue'),
    meta: { requireLogin: true }
  },
  {
    path: '/pipeline/:id',
    name: 'PipelineTaskDetail',
    component: () => import('../views/PipelineTaskDetail.vue'),
    meta: { requireLogin: true }
  },
  {
    path: '/docs',
    name: 'ReferenceDocs',
    component: () => import('../views/ReferenceDocs.vue'),
    meta: { requireLogin: true }
  },
  {
    path: '/discussions/teacher/search',
    name: 'TeacherSearch',
    component: () => import('../views/TeacherSearch.vue'),
    meta: { requireLogin: true }
  }
]

const router = createRouter({
  history: createWebHistory(process.env.BASE_URL),
  routes
})

router.beforeEach((to, from, next) => {
  if (store.state.isLogin && to.name === 'Login') {
    next({ path: '/' })
  } else if (to.matched.some(r => r.meta.requireLogin) && !store.state.isLogin) {
    next({ name: 'Login', query: { jump: to.fullPath } })
  } else {
    next()
  }
})

export default router
