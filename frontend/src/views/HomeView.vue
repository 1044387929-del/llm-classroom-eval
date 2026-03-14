<template>
  <div class="home-page">
    <section class="relative overflow-hidden rounded-b-xl mb-8">
      <div
        v-for="(slide, i) in carouselSlides"
        :key="i"
        :class="['absolute inset-0 transition-opacity duration-500', currentSlide === i ? 'opacity-100 z-10' : 'opacity-0']"
      >
        <div :style="{ background: slide.bg }" class="absolute inset-0" />
        <div class="relative z-10 max-w-4xl mx-auto px-6 py-16 text-center text-white">
          <h2 class="text-2xl md:text-3xl font-bold mb-2">{{ slide.title }}</h2>
          <p class="text-lg opacity-90">{{ slide.desc }}</p>
        </div>
      </div>
      <div class="absolute bottom-4 left-0 right-0 z-20 flex justify-center gap-2">
        <button
          v-for="(_, i) in carouselSlides"
          :key="i"
          :aria-label="`第${i + 1}页`"
          :class="['w-2 h-2 rounded-full transition', currentSlide === i ? 'bg-white' : 'bg-white/50 hover:bg-white/80']"
          @click="currentSlide = i"
        />
      </div>
    </section>

    <div class="max-w-5xl mx-auto px-4 pb-12">
      <section class="mb-12">
        <h2 class="text-xl font-semibold mb-6">平台特色</h2>
        <div class="grid md:grid-cols-3 gap-6">
          <div class="bg-white rounded-lg p-6 shadow">
            <span class="inline-block px-3 py-1 rounded bg-blue-100 text-blue-700 text-sm mb-2">讨论</span>
            <h3 class="font-semibold mb-2">参与讨论</h3>
            <p class="text-gray-600 text-sm">在线参与小组讨论，记录完整发言与时间轴。</p>
          </div>
          <div class="bg-white rounded-lg p-6 shadow">
            <span class="inline-block px-3 py-1 rounded bg-green-100 text-green-700 text-sm mb-2">声纹</span>
            <h3 class="font-semibold mb-2">声纹识别</h3>
            <p class="text-gray-600 text-sm">上传个人声纹，录音自动区分说话人，提升识别准确度。</p>
          </div>
          <div class="bg-white rounded-lg p-6 shadow">
            <span class="inline-block px-3 py-1 rounded bg-purple-100 text-purple-700 text-sm mb-2">评价</span>
            <h3 class="font-semibold mb-2">AI 与教师评价</h3>
            <p class="text-gray-600 text-sm">查看 AI 生成的小组与个人评价，以及教师的评语与建议。</p>
          </div>
        </div>
      </section>

      <section>
        <p v-if="loading" class="text-gray-500 mb-4">加载中…</p>
        <p v-else class="text-gray-700 mb-6">{{ welcomeText }}</p>
        <h2 class="text-xl font-semibold mb-6">功能入口</h2>

        <div v-if="userType === 'student'" class="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <router-link
            to="/discussions/student/mine"
            class="flex flex-col p-6 rounded-lg shadow hover:shadow-md transition bg-gradient-to-br from-blue-500 to-blue-600 text-white"
          >
            <span class="font-semibold mb-1">我参与的讨论</span>
            <span class="text-sm opacity-90">查看与参与讨论记录</span>
          </router-link>
          <router-link
            to="/voice-upload"
            class="flex flex-col p-6 rounded-lg shadow hover:shadow-md transition bg-gradient-to-br from-green-500 to-green-600 text-white"
          >
            <span class="font-semibold mb-1">上传声纹</span>
            <span class="text-sm opacity-90">录入声纹用于说话人识别</span>
          </router-link>
          <a
            :href="djangoBase + '/pipeline/'"
            class="flex flex-col p-6 rounded-lg shadow hover:shadow-md transition bg-gradient-to-br from-orange-500 to-orange-600 text-white"
          >
            <span class="font-semibold mb-1">流水线</span>
            <span class="text-sm opacity-90">上传录音 → 转录·精修·标注·指标·评价</span>
          </a>
          <a
            :href="djangoBase + '/docs/'"
            class="flex flex-col p-6 rounded-lg shadow hover:shadow-md transition bg-gray-500 text-white"
          >
            <span class="font-semibold mb-1">参考文档</span>
            <span class="text-sm opacity-90">使用说明与参考</span>
          </a>
        </div>

        <div v-else-if="userType === 'teacher'" class="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <router-link
            to="/discussions/teacher/mine"
            class="flex flex-col p-6 rounded-lg shadow hover:shadow-md transition bg-gradient-to-br from-blue-500 to-blue-600 text-white"
          >
            <span class="font-semibold mb-1">我相关的讨论</span>
            <span class="text-sm opacity-90">查看与评价</span>
          </router-link>
          <a
            :href="djangoBase + '/discussions/teacher/search/'"
            class="flex flex-col p-6 rounded-lg shadow hover:shadow-md transition bg-gradient-to-br from-green-500 to-green-600 text-white"
          >
            <span class="font-semibold mb-1">智能对话</span>
            <span class="text-sm opacity-90">搜索与对话</span>
          </a>
          <router-link
            to="/discussions/teacher/all"
            class="flex flex-col p-6 rounded-lg shadow hover:shadow-md transition bg-gradient-to-br from-purple-500 to-purple-600 text-white"
          >
            <span class="font-semibold mb-1">全部讨论</span>
            <span class="text-sm opacity-90">查看其他教师相关讨论</span>
          </router-link>
          <a
            :href="djangoBase + '/docs/'"
            class="flex flex-col p-6 rounded-lg shadow hover:shadow-md transition bg-gray-500 text-white"
          >
            <span class="font-semibold mb-1">参考文档</span>
            <span class="text-sm opacity-90">使用说明与参考</span>
          </a>
        </div>

        <div v-else class="text-gray-500">无法识别用户类型，请重新登录。</div>

        <router-link
          to="/login"
          class="inline-block mt-6 text-gray-500 hover:text-gray-700"
          @click.prevent="handleLogout"
        >
          退出登录
        </router-link>
      </section>
    </div>
  </div>
</template>

<script>
import axios from 'axios'

export default {
  name: 'HomeView',
  data() {
    return {
      loading: true,
      userType: '',
      welcomeText: '加载中…',
      currentSlide: 0,
      carouselSlides: [
        {
          bg: 'linear-gradient(135deg, #1e3a5f 0%, #0d6efd 50%, #0a58ca 100%)',
          title: '欢迎使用 咖缪智能课堂讨论收集与评价系统',
          desc: '支持课堂讨论记录与智能分析'
        },
        {
          bg: 'linear-gradient(135deg, #0d5c3d 0%, #198754 50%, #157347 100%)',
          title: '声纹识别 · 说话人区分',
          desc: '上传声纹，讨论录音自动区分是谁在发言'
        },
        {
          bg: 'linear-gradient(135deg, #4a2c6f 0%, #6f42c1 50%, #5a32a3 100%)',
          title: 'AI 评价与教师评语',
          desc: '查看讨论表现与个性化建议'
        }
      ]
    }
  },
  computed: {
    djangoBase() {
      return process.env.VUE_APP_DJANGO_URL || ''
    }
  },
  mounted() {
    this.fetchUser()
    this.startCarousel()
  },
  beforeUnmount() {
    if (this._carouselTimer) clearInterval(this._carouselTimer)
  },
  methods: {
    startCarousel() {
      this._carouselTimer = setInterval(() => {
        this.currentSlide = (this.currentSlide + 1) % this.carouselSlides.length
      }, 4500)
    },
    async fetchUser() {
      const token = localStorage.getItem('accessToken')
      if (!token) {
        this.$router.push('/login')
        return
      }
      try {
        const { data } = await axios.get('/api/users/me/')
        this.userType = data.user_type || ''
        const name = data.display_name || data.username || '用户'
        const label = data.user_type === 'teacher' ? '教师' : data.user_type === 'student' ? '学生' : ''
        this.welcomeText = `欢迎，${name}${label ? `（${label}）` : ''}`
        this.$store.commit('setLoginStatus', true)
      } catch (err) {
        if (err.response?.status === 401) {
          localStorage.removeItem('accessToken')
          localStorage.removeItem('refreshToken')
          this.$router.push('/login')
        } else {
          this.welcomeText = '获取用户信息失败。'
        }
      } finally {
        this.loading = false
      }
    },
    handleLogout() {
      localStorage.removeItem('accessToken')
      localStorage.removeItem('refreshToken')
      this.$store.commit('setLoginStatus', false)
      this.$router.push('/login')
    }
  }
}
</script>
