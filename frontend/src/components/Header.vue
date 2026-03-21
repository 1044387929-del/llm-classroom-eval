<template>
  <header class="site-header">
    <nav class="site-header__inner" aria-label="主导航">
      <router-link to="/" class="site-header__brand" title="工作台首页">
        <img
          class="site-header__logo-img"
          :src="kamiuMascot"
          width="40"
          height="40"
          alt=""
          aria-hidden="true"
        />
        <span class="site-header__title">咖缪智能课堂讨论</span>
      </router-link>

      <ul class="site-header__nav">
        <li>
          <router-link
            to="/"
            exact-active-class="site-header__link--active"
            class="site-header__link"
            title="今日入口与快捷操作"
          >工作台</router-link>
        </li>
        <li>
          <router-link
            to="/pipeline"
            class="site-header__link"
            :class="{ 'site-header__link--active': $route.path.startsWith('/pipeline') }"
            title="录音处理与流水线任务"
          >流水线</router-link>
        </li>
        <li>
          <router-link
            to="/docs"
            class="site-header__link"
            :class="{ 'site-header__link--active': $route.path.startsWith('/docs') }"
            title="文档中心：T-SEDA、使用指南、隐私与法律"
          >文档</router-link>
        </li>
        <li>
          <router-link to="/browse-history" class="site-header__link" title="最近浏览的讨论">浏览记录</router-link>
        </li>
      </ul>

      <div class="site-header__user">
        <router-link to="/profile" class="site-header__profile" active-class="site-header__profile--active">
          <img
            v-if="avatarUrl"
            :src="fullAvatarUrl(avatarUrl)"
            alt=""
            class="site-header__avatar"
          />
          <span v-else class="site-header__avatar site-header__avatar--placeholder">{{ displayName.charAt(0) || '?' }}</span>
          <span class="site-header__name">{{ displayName }}</span>
        </router-link>
        <button type="button" class="site-header__logout" @click="logout">退出</button>
      </div>
    </nav>
  </header>
</template>

<script>
import axios from 'axios'
import { kamiuMascot } from '@/assets/brandAssets.js'

export default {
  name: 'Header',
  data() {
    return { kamiuMascot, displayName: '…', avatarUrl: '' }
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

<style scoped>
.site-header {
  position: sticky;
  top: 0;
  z-index: 50;
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  border-bottom: 1px solid rgba(15, 23, 42, 0.08);
  box-shadow: 0 1px 0 rgba(255, 255, 255, 0.8) inset;
}

.site-header__inner {
  max-width: 72rem;
  margin: 0 auto;
  padding: 0 1rem 0 1.25rem;
  min-height: 3.5rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

.site-header__brand {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  text-decoration: none;
  color: #0f172a;
  font-weight: 700;
  font-size: 1.05rem;
  letter-spacing: -0.02em;
  flex-shrink: 0;
}
.site-header__brand:hover {
  color: #be123c;
}

.site-header__logo-img {
  width: 2.25rem;
  height: 2.25rem;
  flex-shrink: 0;
  border-radius: 0.55rem;
  object-fit: contain;
  box-shadow: 0 2px 10px rgba(225, 29, 72, 0.22);
  background: linear-gradient(145deg, #fff7ed 0%, #ffe4e6 100%);
}
.site-header__brand:hover .site-header__logo-img {
  transform: scale(1.04);
  transition: transform 0.2s ease;
}

.site-header__title {
  white-space: nowrap;
}

@media (max-width: 640px) {
  .site-header__title {
    max-width: 9rem;
    overflow: hidden;
    text-overflow: ellipsis;
  }
}

.site-header__nav {
  display: none;
  align-items: center;
  gap: 0.25rem;
  list-style: none;
  margin: 0;
  padding: 0;
}

@media (min-width: 768px) {
  .site-header__nav {
    display: flex;
    position: absolute;
    left: 50%;
    transform: translateX(-50%);
  }
}

.site-header__link {
  display: inline-block;
  padding: 0.5rem 0.85rem;
  font-size: 0.9375rem;
  color: #475569;
  text-decoration: none;
  border-radius: 0.5rem;
  transition: color 0.15s ease, background 0.15s ease;
}
.site-header__link:hover {
  color: #0f172a;
  background: rgba(15, 23, 42, 0.05);
}

.site-header__link--active {
  color: #be123c;
  font-weight: 600;
  background: rgba(225, 29, 72, 0.06);
}

.site-header__user {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex-shrink: 0;
}

.site-header__profile {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.25rem 0.5rem 0.25rem 0.25rem;
  border-radius: 9999px;
  text-decoration: none;
  color: #334155;
  font-size: 0.875rem;
  max-width: 11rem;
  transition: background 0.15s ease;
}
.site-header__profile:hover {
  background: rgba(15, 23, 42, 0.06);
}
.site-header__profile--active {
  background: rgba(15, 23, 42, 0.06);
}

.site-header__avatar {
  width: 2rem;
  height: 2rem;
  border-radius: 9999px;
  object-fit: cover;
  border: 2px solid #fff;
  box-shadow: 0 0 0 1px rgba(15, 23, 42, 0.08);
}
.site-header__avatar--placeholder {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(145deg, #fecdd3 0%, #fda4af 100%);
  color: #9f1239;
  font-size: 0.75rem;
  font-weight: 700;
}

.site-header__name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.site-header__logout {
  padding: 0.35rem 0.65rem;
  font-size: 0.8125rem;
  color: #64748b;
  background: transparent;
  border: 1px solid rgba(15, 23, 42, 0.12);
  border-radius: 0.5rem;
  cursor: pointer;
  transition: color 0.15s ease, border-color 0.15s ease, background 0.15s ease;
}
.site-header__logout:hover {
  color: #0f172a;
  border-color: rgba(15, 23, 42, 0.2);
  background: rgba(15, 23, 42, 0.04);
}

/* 小屏：显示精简导航在品牌下方一行 — 避免完全隐藏 */
@media (max-width: 767px) {
  .site-header__inner {
    flex-wrap: wrap;
    padding-top: 0.5rem;
    padding-bottom: 0.5rem;
  }
  .site-header__nav {
    display: flex;
    order: 3;
    width: 100%;
    justify-content: center;
    flex-wrap: wrap;
    gap: 0.15rem;
    padding-top: 0.35rem;
    border-top: 1px solid rgba(15, 23, 42, 0.06);
  }
  .site-header__link {
    padding: 0.35rem 0.55rem;
    font-size: 0.8125rem;
  }
}
</style>
