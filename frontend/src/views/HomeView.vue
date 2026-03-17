<template>
  <div class="home-page">
    <!-- Hero 滚播图：图片背景 + 左右箭头 + 底部圆点 -->
    <section class="relative overflow-hidden rounded-b-2xl mb-10 shadow-lg hero-carousel">
      <div
        v-for="(slide, i) in carouselSlides"
        :key="i"
        :class="['absolute inset-0 transition-opacity duration-600', currentSlide === i ? 'opacity-100 z-10' : 'opacity-0']"
      >
        <div
          class="absolute inset-0 bg-cover bg-center"
          :style="slide.bgImage ? { backgroundImage: `url(${slide.bgImage})` } : { background: slide.bg }"
        />
        <div class="absolute inset-0 bg-gradient-to-t from-black/50 via-black/20 to-transparent" />
        <div class="relative z-10 max-w-4xl mx-auto px-8 py-20 text-center text-white drop-shadow-lg">
          <h2 class="text-2xl md:text-4xl font-bold mb-3 tracking-tight">{{ slide.title }}</h2>
          <p class="text-lg md:text-xl opacity-95">{{ slide.desc }}</p>
        </div>
      </div>
      <button
        type="button"
        aria-label="上一张"
        class="hero-carousel-arrow hero-carousel-arrow--left"
        @click="prevSlide"
      >
        ‹
      </button>
      <button
        type="button"
        aria-label="下一张"
        class="hero-carousel-arrow hero-carousel-arrow--right"
        @click="nextSlide"
      >
        ›
      </button>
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
        <h2 class="section-header mb-2">平台特色</h2>
        <p class="text-gray-500 text-sm mb-6">让简单参与融入每一次课堂讨论</p>
        <div class="grid md:grid-cols-3 gap-6">
          <router-link
            :to="userType === 'teacher' ? '/discussions/teacher/mine' : '/discussions/student/mine'"
            class="feature-card group overflow-hidden rounded-xl shadow-card hover:shadow-card-hover transition-all duration-300 hover:-translate-y-1"
          >
            <div class="feature-card-bg" style="background-image: url('/images/card-discussion.png')" />
            <div class="feature-card-overlay" />
            <div class="feature-card-content">
              <h3 class="feature-card-title">参与讨论</h3>
              <p class="feature-card-desc">在线参与小组讨论，记录完整发言与时间轴。</p>
              <span class="feature-card-link">了解更多 ›</span>
            </div>
          </router-link>
          <router-link
            to="/voice-upload"
            class="feature-card group overflow-hidden rounded-xl shadow-card hover:shadow-card-hover transition-all duration-300 hover:-translate-y-1"
          >
            <div class="feature-card-bg" style="background-image: url('/images/card-voice.jpg')" />
            <div class="feature-card-overlay" />
            <div class="feature-card-content">
              <h3 class="feature-card-title">声纹识别</h3>
              <p class="feature-card-desc">上传个人声纹，录音自动区分说话人，提升识别准确度。</p>
              <span class="feature-card-link">了解更多 ›</span>
            </div>
          </router-link>
          <router-link
            to="/docs"
            class="feature-card group overflow-hidden rounded-xl shadow-card hover:shadow-card-hover transition-all duration-300 hover:-translate-y-1"
          >
            <div class="feature-card-bg" style="background-image: url('/images/card-evaluation.jpg')" />
            <div class="feature-card-overlay" />
            <div class="feature-card-content">
              <h3 class="feature-card-title">AI 与教师评价</h3>
              <p class="feature-card-desc">查看 AI 生成的小组与个人评价，以及教师的评语与建议。</p>
              <span class="feature-card-link">了解更多 ›</span>
            </div>
          </router-link>
        </div>
      </section>

      <section>
        <p v-if="loading" class="text-gray-500 mb-4">加载中…</p>
        <p v-else class="text-gray-700 mb-6 text-base">{{ welcomeText }}</p>
        <h2 class="section-header mb-6">功能入口</h2>

        <div v-if="userType === 'student'" class="grid sm:grid-cols-2 lg:grid-cols-4 gap-6 home-actions-cards">
          <router-link to="/discussions/student/mine" class="home-action-card home-action-card--primary">
            <span class="home-action-card-inner">
              <img src="/images/icons/icon_teacher_mine.svg" alt="" class="home-action-card-icon" />
              <span class="home-action-card-title">我参与的讨论</span>
              <span class="home-action-card-desc">查看与参与讨论记录</span>
            </span>
          </router-link>
          <router-link to="/voice-upload" class="home-action-card home-action-card--teal">
            <span class="home-action-card-inner">
              <img src="/images/icons/icon_teacher_docs.svg" alt="" class="home-action-card-icon" />
              <span class="home-action-card-title">上传声纹</span>
              <span class="home-action-card-desc">录入声纹用于说话人识别</span>
            </span>
          </router-link>
          <router-link to="/pipeline" class="home-action-card home-action-card--accent">
            <span class="home-action-card-inner">
              <img src="/images/icons/icon_teacher_search.svg" alt="" class="home-action-card-icon" />
              <span class="home-action-card-title">流水线</span>
              <span class="home-action-card-desc">浅层：上传录音一次性处理 · 深层：边说边录实时转写</span>
            </span>
          </router-link>
          <router-link to="/docs" class="home-action-card home-action-card--gray">
            <span class="home-action-card-inner">
              <img src="/images/icons/icon_teacher_docs.svg" alt="" class="home-action-card-icon" />
              <span class="home-action-card-title">参考文档</span>
              <span class="home-action-card-desc">使用说明与参考</span>
            </span>
          </router-link>
        </div>

        <div v-else-if="userType === 'teacher'" class="grid sm:grid-cols-2 lg:grid-cols-4 gap-6 home-actions-cards">
          <router-link to="/discussions/teacher/mine" class="home-action-card home-action-card--primary">
            <span class="home-action-card-inner">
              <img src="/images/icons/icon_teacher_mine.svg" alt="" class="home-action-card-icon" />
              <span class="home-action-card-title">我相关的讨论</span>
              <span class="home-action-card-desc">查看与评价</span>
            </span>
          </router-link>
          <router-link to="/discussions/teacher/search" class="home-action-card home-action-card--teal">
            <span class="home-action-card-inner">
              <img src="/images/icons/icon_teacher_search.svg" alt="" class="home-action-card-icon" />
              <span class="home-action-card-title">智能对话</span>
              <span class="home-action-card-desc">搜索与对话</span>
            </span>
          </router-link>
          <router-link to="/discussions/teacher/all" class="home-action-card home-action-card--accent">
            <span class="home-action-card-inner">
              <img src="/images/icons/icon_teacher_all.svg" alt="" class="home-action-card-icon" />
              <span class="home-action-card-title">全部讨论</span>
              <span class="home-action-card-desc">查看其他教师相关讨论</span>
            </span>
          </router-link>
          <router-link to="/docs" class="home-action-card home-action-card--gray">
            <span class="home-action-card-inner">
              <img src="/images/icons/icon_teacher_docs.svg" alt="" class="home-action-card-icon" />
              <span class="home-action-card-title">参考文档</span>
              <span class="home-action-card-desc">使用说明与参考</span>
            </span>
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
          bgImage: '/images/carousel-1.png',
          title: '咖缪智能课堂讨论收集与评价系统',
          desc: '让简单参与融入每一次课堂讨论'
        },
        {
          bg: 'linear-gradient(135deg, #0d5c3d 0%, #0d9488 50%, #115e59 100%)',
          bgImage: '/images/carousel-2.png',
          title: '声纹识别 · 说话人区分',
          desc: '上传声纹，讨论录音自动区分是谁在发言'
        },
        {
          bg: 'linear-gradient(135deg, #1e3a5f 0%, #0284c7 50%, #0369a1 100%)',
          bgImage: '/images/carousel-3.png',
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
    prevSlide() {
      this.currentSlide = (this.currentSlide - 1 + this.carouselSlides.length) % this.carouselSlides.length
    },
    nextSlide() {
      this.currentSlide = (this.currentSlide + 1) % this.carouselSlides.length
    },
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
.hero-carousel {
  min-height: 320px;
}
.hero-carousel-arrow {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  z-index: 20;
  width: 48px;
  height: 48px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.25);
  color: white;
  font-size: 28px;
  line-height: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  border: none;
  cursor: pointer;
  transition: background 0.2s, color 0.2s;
}
.hero-carousel-arrow:hover {
  background: rgba(255, 255, 255, 0.45);
  color: white;
}
.hero-carousel-arrow--left {
  left: 16px;
}
.hero-carousel-arrow--right {
  right: 16px;
}

.feature-card {
  position: relative;
  display: block;
  min-height: 220px;
  color: white;
  text-decoration: none;
}
.feature-card-bg {
  position: absolute;
  inset: 0;
  background-size: cover;
  background-position: center;
  transition: transform 0.4s ease;
}
.group:hover .feature-card-bg {
  transform: scale(1.05);
}
.feature-card-overlay {
  position: absolute;
  inset: 0;
  background: linear-gradient(to top, rgba(0, 0, 0, 0.75) 0%, rgba(0, 0, 0, 0.2) 50%, transparent 100%);
}
.feature-card-content {
  position: relative;
  z-index: 10;
  padding: 24px;
  height: 100%;
  min-height: 220px;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
}
.feature-card-title {
  font-size: 1.35rem;
  font-weight: 700;
  margin-bottom: 10px;
  letter-spacing: 0.02em;
  text-shadow: 0 1px 3px rgba(0, 0, 0, 0.6), 0 2px 6px rgba(0, 0, 0, 0.4);
}
.feature-card-desc {
  font-size: 0.9375rem;
  line-height: 1.6;
  margin-bottom: 12px;
  opacity: 0.98;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.6);
}
.feature-card-link {
  display: inline-block;
  font-size: 0.9375rem;
  font-weight: 600;
  letter-spacing: 0.02em;
  border: 2px solid rgba(255, 255, 255, 0.9);
  padding: 10px 20px;
  border-radius: 8px;
  width: fit-content;
  transition: background 0.2s, border-color 0.2s;
}
.feature-card:hover .feature-card-link {
  background: rgba(255, 255, 255, 0.25);
  border-color: white;
}

/* 功能入口：卡片式、文字清晰 */
.home-action-card {
  display: block;
  text-decoration: none;
  color: white;
  border-radius: 1rem;
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.12), 0 1px 3px rgba(0, 0, 0, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.15);
  transition: transform 0.2s ease, box-shadow 0.2s ease;
  min-height: 160px;
}
.home-action-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 12px 28px rgba(0, 0, 0, 0.18), 0 4px 8px rgba(0, 0, 0, 0.1);
}
.home-action-card-inner {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 1.75rem 1.25rem;
  height: 100%;
  min-height: 160px;
}
.home-action-card-icon {
  width: 3rem;
  height: 3rem;
  margin-bottom: 0.875rem;
  object-fit: contain;
  filter: brightness(0) invert(1);
}
.home-action-card-title {
  font-size: 1.125rem;
  font-weight: 700;
  margin-bottom: 0.5rem;
  letter-spacing: 0.02em;
  line-height: 1.3;
}
.home-action-card-desc {
  font-size: 0.8125rem;
  line-height: 1.5;
  opacity: 0.95;
}
.home-action-card--primary { background: linear-gradient(145deg, #c41e3a 0%, #991b1b 100%); }
.home-action-card--teal { background: linear-gradient(145deg, #0d9488 0%, #0f766e 100%); }
.home-action-card--accent { background: linear-gradient(145deg, #0284c7 0%, #0369a1 100%); }
.home-action-card--gray { background: linear-gradient(145deg, #475569 0%, #334155 100%); }
</style>
