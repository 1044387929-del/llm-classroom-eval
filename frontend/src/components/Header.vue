<template>
  <header class="bg-primary-nav text-white shadow-md">
    <nav class="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
      <router-link to="/" class="font-bold text-lg tracking-tight hover:opacity-90 transition">
        咖缪智能课堂讨论
      </router-link>
      <ul class="flex items-center gap-6 text-sm">
        <li><router-link to="/" class="opacity-90 hover:opacity-100 transition">首页</router-link></li>
        <li><router-link to="/pipeline" class="opacity-90 hover:opacity-100 transition">流水线</router-link></li>
        <li><router-link to="/docs" class="opacity-90 hover:opacity-100 transition">参考文档</router-link></li>
        <li><router-link to="/browse-history" class="opacity-90 hover:opacity-100 transition">浏览历史</router-link></li>
        <li><router-link to="/profile" class="opacity-90 hover:opacity-100 transition">{{ displayName }}</router-link></li>
        <li><button type="button" @click="logout" class="opacity-90 hover:opacity-100 transition">退出</button></li>
      </ul>
    </nav>
  </header>
</template>

<script>
import axios from 'axios'

export default {
  name: 'Header',
  data() {
    return { displayName: '加载中…' }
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
        return
      }
      axios
        .get('/api/users/me/')
        .then(res => {
          this.$store.commit('setLoginStatus', true)
          this.displayName = res.data.display_name || res.data.username || '用户'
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
              })
              .catch(() => {
                this.$store.commit('setLoginStatus', false)
                localStorage.removeItem('accessToken')
                localStorage.removeItem('refreshToken')
                this.displayName = '未登录'
              })
          } else {
            this.$store.commit('setLoginStatus', false)
            this.displayName = '未登录'
          }
        })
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
