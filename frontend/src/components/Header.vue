<template>
  <header class="bg-primary-nav text-white shadow-md">
    <nav class="max-w-6xl mx-auto px-6 py-0 flex items-center justify-between">
      <router-link to="/" class="font-bold text-lg tracking-tight hover:opacity-90 transition py-4">
        咖缪智能课堂讨论
      </router-link>
      <ul class="flex items-center gap-0 text-sm">
        <li>
          <router-link
            to="/"
            exact-active-class="header-tab-active"
            class="header-tab"
          >首页</router-link>
        </li>
        <li>
          <router-link
            to="/pipeline"
            active-class="header-tab-active"
            class="header-tab"
            :class="{ 'header-tab-active': $route.path.startsWith('/pipeline') }"
          >流水线</router-link>
        </li>
        <li>
          <router-link to="/docs" active-class="header-tab-active" class="header-tab">参考文档</router-link>
        </li>
        <li>
          <router-link to="/browse-history" active-class="header-tab-active" class="header-tab">浏览历史</router-link>
        </li>
        <li class="ml-4 border-l border-white/20 pl-4">
          <router-link to="/profile" active-class="header-tab-active" class="header-tab flex items-center gap-2">
            <img v-if="avatarUrl" :src="fullAvatarUrl(avatarUrl)" alt="" class="w-8 h-8 rounded-full object-cover ring-2 ring-white/30" />
            <span v-else class="w-8 h-8 rounded-full bg-white/20 flex items-center justify-center text-xs font-medium">{{ displayName.charAt(0) || '?' }}</span>
            <span>{{ displayName }}</span>
          </router-link>
        </li>
        <li>
          <button type="button" @click="logout" class="header-tab py-4">退出</button>
        </li>
      </ul>
    </nav>
  </header>
</template>

<script>
import axios from 'axios'

export default {
  name: 'Header',
  data() {
    return { displayName: '加载中…', avatarUrl: '' }
  },
  computed: {
    djangoBase() {
      return process.env.VUE_APP_DJANGO_URL || ''
    }
  },
  mounted() {
    this.refreshLogin()
  },
  methods: {
    refreshLogin() {
      const refreshToken = localStorage.getItem('refreshToken')
      const token = localStorage.getItem('accessToken')
      if (!token && !refreshToken) {
        this.$store.commit('setLoginStatus', false)
        this.displayName = '未登录'
        this.avatarUrl = ''
        return
      }
      axios
        .get('/api/users/me/')
        .then(res => {
          this.$store.commit('setLoginStatus', true)
          this.displayName = res.data.display_name || res.data.username || '用户'
          this.avatarUrl = res.data.avatar_url || ''
        })
        .catch(() => {
          if (refreshToken) {
            axios
              .post('/api/jwt/refresh/', { refresh: refreshToken })
              .then(r => {
                localStorage.setItem('accessToken', r.data.access)
                axios.defaults.headers.common['Authorization'] = 'JWT ' + r.data.access
                this.$store.commit('setLoginStatus', true)
                return axios.get('/api/users/me/')
              })
              .then(res => {
                this.displayName = res.data.display_name || res.data.username || '用户'
                this.avatarUrl = res.data.avatar_url || ''
              })
              .catch(() => {
                this.$store.commit('setLoginStatus', false)
                localStorage.removeItem('accessToken')
                localStorage.removeItem('refreshToken')
                this.displayName = '未登录'
                this.avatarUrl = ''
              })
          } else {
            this.$store.commit('setLoginStatus', false)
            this.displayName = '未登录'
            this.avatarUrl = ''
          }
        })
    },
    fullAvatarUrl(url) {
      if (!url || url.startsWith('http')) return url || ''
      return (process.env.VUE_APP_DJANGO_URL || '') + (url.startsWith('/') ? '' : '/media/') + url
    },
    logout() {
      localStorage.removeItem('accessToken')
      localStorage.removeItem('refreshToken')
      this.$store.commit('setLoginStatus', false)
      this.$router.push('/login')
    }
  }
}
</script>

<!-- 样式定义 -->
<style scoped>
.header-tab {
  @apply inline-block px-5 py-4 opacity-90 hover:opacity-100 transition border-b-2 border-transparent;
}
.header-tab-active {
  @apply opacity-100 border-white font-medium;
}
</style>
