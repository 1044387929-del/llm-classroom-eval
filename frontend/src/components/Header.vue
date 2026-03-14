<template>
  <header class="bg-primary-100 text-white shadow">
    <nav class="max-w-6xl mx-auto px-4 py-3 flex items-center justify-between">
      <router-link to="/" class="font-semibold text-lg hover:opacity-90">咖缪智能课堂讨论收集与评价系统</router-link>
      <ul class="flex items-center gap-4">
        <li><router-link to="/" class="hover:opacity-90">首页</router-link></li>
        <li><a :href="djangoBase + '/pipeline/'" class="hover:opacity-90">流水线</a></li>
        <li><router-link to="/browse-history" class="hover:opacity-90">浏览历史</router-link></li>
        <li>
          <router-link to="/profile" class="hover:opacity-90">{{ displayName }}</router-link>
        </li>
        <li>
          <button type="button" @click="logout" class="hover:opacity-90">退出登录</button>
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
