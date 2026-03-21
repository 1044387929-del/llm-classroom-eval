<template>
  <div class="min-h-screen flex justify-center items-center bg-primary-100">
    <div class="w-full max-w-2xl mx-4 flex rounded-lg overflow-hidden shadow-xl bg-white">
      <div class="hidden md:block flex-1 p-6 overflow-y-auto max-h-[560px] bg-gray-50">
        <h3 class="font-semibold text-lg mb-4">隐私保护协议</h3>
        <div class="text-sm text-gray-600 space-y-3">
          <p>欢迎使用本系统。本协议依据《中华人民共和国个人信息保护法》《中华人民共和国网络安全法》《中华人民共和国数据安全法》等法律法规制定。使用前请您完整阅读并同意以下条款。</p>
          <p><strong>一、信息收集与使用</strong></p>
          <p>我们收集的信息包括：账号（学号/工号）、姓名、所属班级/院系、登录与使用记录、讨论与评价相关数据等，用于身份验证、教学管理、学习分析与质量评价。</p>
          <p><strong>二、信息存储与安全</strong></p>
          <p>我们采取技术与管理措施保障个人信息安全，防止泄露、篡改或丢失。</p>
          <p><strong>三、您的权利</strong></p>
          <p>您有权查询、复制、更正、补充本人信息；如不同意本协议，将无法使用本系统登录及相关功能。</p>
        </div>
        <label class="flex items-center gap-2 mt-4 text-sm">
          <input v-model="agreed" type="checkbox" class="rounded" />
          <span>我已阅读并同意《隐私保护协议》</span>
        </label>
      </div>
      <div class="w-full md:w-96 p-8">
        <div class="flex flex-col items-center mb-6">
          <img
            :src="kamiuMascot"
            width="96"
            height="96"
            alt="咖缪吉祥物小缪"
            class="rounded-2xl drop-shadow-lg bg-gradient-to-br from-rose-50 to-amber-50 p-1"
          />
          <p class="text-xs text-rose-500 font-medium mt-2 tracking-wide">咖缪 · 小缪</p>
        </div>
        <h2 class="text-xl font-semibold mb-2 text-center md:text-left">登录</h2>
        <p class="text-sm text-gray-500 mb-6">
          请输入用户名和密码，用户名是工号或学号。<br />
          <span class="text-primary-200">本页仅供学生、教师登录；管理员请使用 <a href="/manage/login/" class="text-blue-500 underline">管理后台</a> 登录。</span>
        </p>
        <form @submit.prevent="submitForm" class="space-y-4">
          <div>
            <label for="username" class="block text-sm font-medium mb-1">用户名</label>
            <input
              id="username"
              v-model="username"
              type="text"
              class="w-full px-4 py-2 rounded border border-gray-300 focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none"
              placeholder="请输入用户名"
              required
            />
          </div>
          <div>
            <label for="password" class="block text-sm font-medium mb-1">密码</label>
            <input
              id="password"
              v-model="password"
              type="password"
              class="w-full px-4 py-2 rounded border border-gray-300 focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none"
              placeholder="请输入密码"
              required
            />
          </div>
          <button
            type="submit"
            class="w-full py-3 rounded-lg bg-primary-brand text-white font-medium hover:bg-primary-700 focus:ring-2 focus:ring-primary-500 focus:ring-offset-2 transition"
          >
            登录
          </button>
        </form>
      </div>
    </div>
  </div>
</template>

<script>
import axios from 'axios'
import showMessage from '@/utils/message'
import { kamiuMascot } from '@/assets/brandAssets.js'

export default {
  name: 'Login',
  data() {
    return {
      kamiuMascot,
      username: '',
      password: '',
      agreed: true
    }
  },
  methods: {
    async submitForm() {
      if (!this.agreed) {
        showMessage('请先阅读并勾选同意《隐私保护协议》')
        return
      }
      if (!this.username.trim() || !this.password) {
        showMessage('用户名和密码不能为空')
        return
      }
      try {
        const { data } = await axios.post('/api/jwt/create/', {
          username: this.username.trim(),
          password: this.password
        })
        if (data.access) localStorage.setItem('accessToken', data.access)
        if (data.refresh) localStorage.setItem('refreshToken', data.refresh)
        axios.defaults.headers.common['Authorization'] = 'JWT ' + data.access

        const meRes = await axios.get('/api/users/me/')
        if (meRes.data && meRes.data.is_staff) {
          showMessage('本页不允许管理员登录，请使用管理后台登录', 'error')
          setTimeout(() => { window.location.href = '/manage/login/' }, 1500)
          return
        }

        this.$store.commit('setLoginStatus', true)
        showMessage('登录成功', 'info', () => {
          this.$router.push(this.$route.query.jump || '/')
        })
      } catch (err) {
        const msg = err.response?.data?.detail || (typeof err.response?.data === 'object' ? Object.values(err.response.data).flat().join(' ') : null) || '用户名或密码错误'
        showMessage(msg)
      }
    }
  }
}
</script>
