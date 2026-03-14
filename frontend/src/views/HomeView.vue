<template>
  <div class="home-page">
    <section class="relative overflow-hidden rounded-b-2xl mb-10 shadow-lg">
      <div
        v-for="(slide, i) in carouselSlides"
        :key="i"
        :class="['absolute inset-0 transition-opacity duration-600', currentSlide === i ? 'opacity-100 z-10' : 'opacity-0']"
      >
        <div :style="{ background: slide.bg }" class="absolute inset-0" />
        <div class="absolute inset-0 bg-gradient-to-t from-black/30 to-transparent" />
        <div class="relative z-10 max-w-4xl mx-auto px-8 py-20 text-center text-white">
          <h2 class="text-2xl md:text-4xl font-bold mb-3 tracking-tight">{{ slide.title }}</h2>
          <p class="text-lg md:text-xl opacity-95">{{ slide.desc }}</p>
        </div>
      </div>
      <div class="absolute bottom-6 left-0 right-0 z-20 flex justify-center gap-3">
        <button
          v-for="(_, i) in carouselSlides"
          :key="i"
          :aria-label="`第${i + 1}页`"
          :class="['w-2.5 h-2.5 rounded-full transition-all', currentSlide === i ? 'bg-white scale-125' : 'bg-white/60 hover:bg-white/90']"
          @click="currentSlide = i"
        />
      </div>
    </section>

    <div class="max-w-5xl mx-auto px-6 pb-16">
      <section class="mb-14">
        <h2 class="section-header mb-6">平台特色</h2>
        <div class="grid md:grid-cols-3 gap-6">
          <div class="card-base p-6 hover:shadow-card-hover transition">
            <span class="inline-block px-3 py-1.5 rounded-lg bg-primary-100 text-primary-700 text-sm font-medium mb-3">讨论</span>
            <h3 class="font-semibold text-gray-900 mb-2">参与讨论</h3>
            <p class="text-gray-600 text-sm leading-relaxed">在线参与小组讨论，记录完整发言与时间轴。</p>
          </div>
          <div class="card-base p-6 hover:shadow-card-hover transition">
            <span class="inline-block px-3 py-1.5 rounded-lg bg-teal-100 text-teal-700 text-sm font-medium mb-3">声纹</span>
            <h3 class="font-semibold text-gray-900 mb-2">声纹识别</h3>
            <p class="text-gray-600 text-sm leading-relaxed">上传个人声纹，录音自动区分说话人，提升识别准确度。</p>
          </div>
          <div class="card-base p-6 hover:shadow-card-hover transition">
            <span class="inline-block px-3 py-1.5 rounded-lg bg-accent-blue/10 text-accent-blue text-sm font-medium mb-3">评价</span>
            <h3 class="font-semibold text-gray-900 mb-2">AI 与教师评价</h3>
            <p class="text-gray-600 text-sm leading-relaxed">查看 AI 生成的小组与个人评价，以及教师的评语与建议。</p>
          </div>
        </div>
      </section>

      <section>
        <p v-if="loading" class="text-gray-500 mb-4">加载中…</p>
        <p v-else class="text-gray-700 mb-6 text-base">{{ welcomeText }}</p>
        <h2 class="section-header mb-6">功能入口</h2>

        <div v-if="userType === 'student'" class="grid sm:grid-cols-2 lg:grid-cols-4 gap-5 home-actions-cards">
          <router-link to="/discussions/student/mine" class="home-action-card home-action-card--primary flex flex-col items-center p-6 rounded-xl shadow-card hover:shadow-card-hover hover:-translate-y-1 transition text-white">
            <img src="/images/icons/icon_teacher_mine.svg" alt="" class="home-action-card-icon w-12 h-12 mb-2 object-contain" />
            <span class="font-semibold mb-1">我参与的讨论</span>
            <span class="text-sm opacity-90">查看与参与讨论记录</span>
          </router-link>
          <router-link to="/voice-upload" class="home-action-card home-action-card--teal flex flex-col items-center p-6 rounded-xl shadow-card hover:shadow-card-hover hover:-translate-y-1 transition text-white">
            <img src="/images/icons/icon_teacher_docs.svg" alt="" class="home-action-card-icon w-12 h-12 mb-2 object-contain" />
            <span class="font-semibold mb-1">上传声纹</span>
            <span class="text-sm opacity-90">录入声纹用于说话人识别</span>
          </router-link>
          <router-link to="/pipeline" class="home-action-card home-action-card--accent flex flex-col items-center p-6 rounded-xl shadow-card hover:shadow-card-hover hover:-translate-y-1 transition text-white">
            <img src="/images/icons/icon_teacher_search.svg" alt="" class="home-action-card-icon w-12 h-12 mb-2 object-contain" />
            <span class="font-semibold mb-1">流水线</span>
            <span class="text-sm opacity-90">上传录音 → 转录·精修·标注·指标·评价</span>
          </router-link>
          <router-link to="/docs" class="home-action-card home-action-card--gray flex flex-col items-center p-6 rounded-xl shadow-card hover:shadow-card-hover hover:-translate-y-1 transition text-white">
            <img src="/images/icons/icon_teacher_docs.svg" alt="" class="home-action-card-icon w-12 h-12 mb-2 object-contain" />
            <span class="font-semibold mb-1">参考文档</span>
            <span class="text-sm opacity-90">使用说明与参考</span>
          </router-link>
        </div>

        <div v-else-if="userType === 'teacher'" class="grid sm:grid-cols-2 lg:grid-cols-4 gap-5 home-actions-cards">
          <router-link to="/discussions/teacher/mine" class="home-action-card home-action-card--primary flex flex-col items-center p-6 rounded-xl shadow-card hover:shadow-card-hover hover:-translate-y-1 transition text-white">
            <img src="/images/icons/icon_teacher_mine.svg" alt="" class="home-action-card-icon w-12 h-12 mb-2 object-contain" />
            <span class="font-semibold mb-1">我相关的讨论</span>
            <span class="text-sm opacity-90">查看与评价</span>
          </router-link>
          <router-link to="/discussions/teacher/search" class="home-action-card home-action-card--teal flex flex-col items-center p-6 rounded-xl shadow-card hover:shadow-card-hover hover:-translate-y-1 transition text-white">
            <img src="/images/icons/icon_teacher_search.svg" alt="" class="home-action-card-icon w-12 h-12 mb-2 object-contain" />
            <span class="font-semibold mb-1">智能对话</span>
            <span class="text-sm opacity-90">搜索与对话</span>
          </router-link>
          <router-link to="/discussions/teacher/all" class="home-action-card home-action-card--accent flex flex-col items-center p-6 rounded-xl shadow-card hover:shadow-card-hover hover:-translate-y-1 transition text-white">
            <img src="/images/icons/icon_teacher_all.svg" alt="" class="home-action-card-icon w-12 h-12 mb-2 object-contain" />
            <span class="font-semibold mb-1">全部讨论</span>
            <span class="text-sm opacity-90">查看其他教师相关讨论</span>
          </router-link>
          <router-link to="/docs" class="home-action-card home-action-card--gray flex flex-col items-center p-6 rounded-xl shadow-card hover:shadow-card-hover hover:-translate-y-1 transition text-white">
            <img src="/images/icons/icon_teacher_docs.svg" alt="" class="home-action-card-icon w-12 h-12 mb-2 object-contain" />
            <span class="font-semibold mb-1">参考文档</span>
            <span class="text-sm opacity-90">使用说明与参考</span>
          </router-link>
        </div>

        <div v-else class="text-gray-500">无法识别用户类型，请重新登录。</div>

        <router-link
          to="/login"
          class="inline-block mt-8 text-gray-500 hover:text-primary-600 transition"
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
          bg: 'linear-gradient(135deg, #1a1d24 0%, #c41e3a 50%, #991b1b 100%)',
          title: '咖缪智能课堂讨论收集与评价系统',
          desc: '让简单参与融入每一次课堂讨论'
        },
        {
          bg: 'linear-gradient(135deg, #0d5c3d 0%, #0d9488 50%, #115e59 100%)',
          title: '声纹识别 · 说话人区分',
          desc: '上传声纹，讨论录音自动区分是谁在发言'
        },
        {
          bg: 'linear-gradient(135deg, #1e3a5f 0%, #0284c7 50%, #0369a1 100%)',
          title: 'AI 评价与教师评语',
          desc: '查看讨论表现与个性化建议'
        }
      ]
    }
  },
  computed: {},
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

<style scoped>
.home-action-card--primary { background: linear-gradient(145deg, #c41e3a 0%, #991b1b 100%); }
.home-action-card--teal { background: linear-gradient(145deg, #0d9488 0%, #0f766e 100%); }
.home-action-card--accent { background: linear-gradient(145deg, #0284c7 0%, #0369a1 100%); }
.home-action-card--gray { background: linear-gradient(145deg, #475569 0%, #334155 100%); }
.home-action-card-icon { filter: brightness(0) invert(1); }
</style>
