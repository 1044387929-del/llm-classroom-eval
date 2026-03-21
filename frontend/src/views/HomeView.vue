<template>
  <div class="home-page">
    <!-- Hero：大图 + 渐变遮罩（配图来自 Unsplash，可商用许可） -->
    <section class="home-hero">
      <div class="home-hero__media" aria-hidden="true">
        <img
          class="home-hero__img"
          :src="assets.hero"
          alt=""
          width="1920"
          height="900"
          fetchpriority="high"
        />
        <div class="home-hero__scrim" />
        <div class="home-hero__vignette" aria-hidden="true" />
        <div class="home-hero__grain" aria-hidden="true" />
      </div>
      <div class="home-hero__shell">
        <div class="home-hero__inner">
          <p class="home-hero__eyebrow">工作台 · WORKBENCH</p>
          <h1 class="home-hero__title">咖缪智能课堂讨论</h1>
          <p class="home-hero__lead">面向课堂讨论的数据采集与教学评价基础设施</p>
          <p class="home-hero__subtitle">
            讨论采集、声纹与流水线工具；帮助与说明请使用顶部「文档」。
          </p>
          <ul class="home-hero__stats" aria-label="产品要点">
            <li class="home-hero__stat">
              <span class="home-hero__stat-num">01</span>
              <span class="home-hero__stat-label">采集与转写</span>
            </li>
            <li class="home-hero__stat">
              <span class="home-hero__stat-num">02</span>
              <span class="home-hero__stat-label">声纹与分离</span>
            </li>
            <li class="home-hero__stat">
              <span class="home-hero__stat-num">03</span>
              <span class="home-hero__stat-label">指标与评价</span>
            </li>
          </ul>
          <div class="home-hero__badges">
            <span class="home-hero__badge">T-SEDA 指标</span>
            <span class="home-hero__badge">说话人分离</span>
            <span class="home-hero__badge">AI 与教师评价</span>
          </div>
        </div>
      </div>
    </section>

    <div class="home-main">
      <div v-if="loading" class="home-welcome-panel home-welcome-panel--loading">加载中…</div>
      <div
        v-else
        class="home-welcome-panel"
        :class="{
          'home-welcome-panel--teacher': userType === 'teacher',
          'home-welcome-panel--student': userType === 'student'
        }"
      >
        <div class="home-welcome-panel__main">
          <div class="home-welcome-panel__mascot-wrap">
            <img
              class="home-welcome-panel__mascot"
              :src="kamiuMascot"
              width="80"
              height="80"
              alt=""
              aria-hidden="true"
            />
          </div>
          <div class="home-welcome-panel__copy">
            <span v-if="roleLabel" class="home-welcome-panel__pill">{{ roleLabel }}专属工作台</span>
            <p class="home-welcome-panel__name">{{ welcomeLine }}</p>
            <p class="home-welcome-panel__hint">{{ welcomeHint }}</p>
          </div>
        </div>
        <figure class="home-welcome-panel__art">
          <div class="home-welcome-panel__art-edge" aria-hidden="true" />
          <div class="home-welcome-panel__art-frame">
            <img
              class="home-welcome-panel__art-img"
              :src="welcomeArtSrc"
              :alt="welcomeArtAlt"
              loading="lazy"
              width="800"
              height="520"
            />
            <div class="home-welcome-panel__art-shade" aria-hidden="true" />
          </div>
          <figcaption class="home-welcome-panel__figcap">{{ welcomeArtCaption }}</figcaption>
        </figure>
      </div>

      <section class="home-section home-section--quick" aria-labelledby="quick-title">
        <div class="home-section__head home-section__head--grand">
          <span class="home-section__rule" aria-hidden="true" />
          <div>
            <h2 id="quick-title" class="home-section__title home-section__title--grand">常用入口</h2>
            <p class="home-section__desc home-section__desc--grand">按角色聚合的高频操作，一步直达核心业务。</p>
          </div>
        </div>

        <div v-if="userType === 'student'" class="home-grid home-grid--grand">
          <router-link to="/discussions/student/mine" class="entry-card entry-card--grand">
            <span class="entry-card__thumb-wrap">
              <img class="entry-card__thumb" :src="entryThumb.student.mine" alt="" loading="lazy" decoding="async" width="112" height="112" />
            </span>
            <span class="entry-card__body">
              <span class="entry-card__name">我参与的讨论</span>
              <span class="entry-card__meta">列表与详情、指标与评语</span>
            </span>
            <span class="entry-card__arrow" aria-hidden="true">→</span>
          </router-link>
          <router-link to="/voice-upload" class="entry-card entry-card--grand">
            <span class="entry-card__thumb-wrap">
              <img class="entry-card__thumb" :src="entryThumb.student.voice" alt="" loading="lazy" decoding="async" width="112" height="112" />
            </span>
            <span class="entry-card__body">
              <span class="entry-card__name">上传声纹</span>
              <span class="entry-card__meta">用于说话人区分</span>
            </span>
            <span class="entry-card__arrow" aria-hidden="true">→</span>
          </router-link>
          <router-link to="/pipeline" class="entry-card entry-card--grand">
            <span class="entry-card__thumb-wrap">
              <img class="entry-card__thumb" :src="entryThumb.student.pipeline" alt="" loading="lazy" decoding="async" width="112" height="112" />
            </span>
            <span class="entry-card__body">
              <span class="entry-card__name">流水线任务</span>
              <span class="entry-card__meta">上传录音、批量处理</span>
            </span>
            <span class="entry-card__arrow" aria-hidden="true">→</span>
          </router-link>
          <router-link to="/pipeline/live" class="entry-card entry-card--grand">
            <span class="entry-card__thumb-wrap">
              <img class="entry-card__thumb" :src="entryThumb.student.live" alt="" loading="lazy" decoding="async" width="112" height="112" />
            </span>
            <span class="entry-card__body">
              <span class="entry-card__name">实时转写（深层）</span>
              <span class="entry-card__meta">边说边录、边转写</span>
            </span>
            <span class="entry-card__arrow" aria-hidden="true">→</span>
          </router-link>
        </div>

        <div v-else-if="userType === 'teacher'" class="home-grid home-grid--grand">
          <router-link to="/discussions/teacher/mine" class="entry-card entry-card--grand">
            <span class="entry-card__thumb-wrap">
              <img class="entry-card__thumb" :src="entryThumb.teacher.mine" alt="" loading="lazy" decoding="async" width="112" height="112" />
            </span>
            <span class="entry-card__body">
              <span class="entry-card__name">我相关的讨论</span>
              <span class="entry-card__meta">管理所教班级与评价</span>
            </span>
            <span class="entry-card__arrow" aria-hidden="true">→</span>
          </router-link>
          <router-link to="/discussions/teacher/search" class="entry-card entry-card--grand">
            <span class="entry-card__thumb-wrap">
              <img class="entry-card__thumb" :src="entryThumb.teacher.chat" alt="" loading="lazy" decoding="async" width="112" height="112" />
            </span>
            <span class="entry-card__body">
              <span class="entry-card__name">智能对话</span>
              <span class="entry-card__meta">检索与助手对话</span>
            </span>
            <span class="entry-card__arrow" aria-hidden="true">→</span>
          </router-link>
          <router-link to="/discussions/teacher/all" class="entry-card entry-card--grand">
            <span class="entry-card__thumb-wrap">
              <img class="entry-card__thumb" :src="entryThumb.teacher.all" alt="" loading="lazy" decoding="async" width="112" height="112" />
            </span>
            <span class="entry-card__body">
              <span class="entry-card__name">全部讨论</span>
              <span class="entry-card__meta">其他教师相关班级（只读）</span>
            </span>
            <span class="entry-card__arrow" aria-hidden="true">→</span>
          </router-link>
          <router-link to="/profile" class="entry-card entry-card--grand">
            <span class="entry-card__thumb-wrap">
              <img class="entry-card__thumb" :src="entryThumb.teacher.profile" alt="" loading="lazy" decoding="async" width="112" height="112" />
            </span>
            <span class="entry-card__body">
              <span class="entry-card__name">账号与资料</span>
              <span class="entry-card__meta">头像、信息与密码</span>
            </span>
            <span class="entry-card__arrow" aria-hidden="true">→</span>
          </router-link>
        </div>

        <div v-else class="text-gray-500 text-sm py-6">无法识别用户类型，请重新登录。</div>
      </section>

      <!-- 产品能力：大图卡 + 文案，提升商业站质感 -->
      <section class="home-showcase" aria-labelledby="showcase-title">
        <div class="home-section__head">
          <h2 id="showcase-title" class="home-section__title">产品能力</h2>
          <p class="home-section__desc">从采集到评价的一体化课堂讨论闭环。</p>
        </div>
        <div class="showcase-grid">
          <article v-for="(item, i) in showcaseItems" :key="i" class="showcase-card">
            <div class="showcase-card__media">
              <img :src="item.img" :alt="item.title" class="showcase-card__img" loading="lazy" />
              <div class="showcase-card__shade" />
            </div>
            <div class="showcase-card__body">
              <h3 class="showcase-card__title">{{ item.title }}</h3>
              <p class="showcase-card__desc">{{ item.desc }}</p>
            </div>
          </article>
        </div>
      </section>

      <!-- 产品动态：填充留白，后续可接真实公告接口 -->
      <section class="home-news" aria-labelledby="news-title">
        <div class="home-news__layout">
          <div class="home-news__intro">
            <h2 id="news-title" class="home-section__title">产品动态</h2>
            <p class="home-section__desc home-news__intro-text">版本与能力更新（示例文案，可对接后台公告）。</p>
            <img class="home-news__cover" :src="assets.newsCover" alt="" loading="lazy" />
          </div>
          <ul class="home-news__list">
            <li v-for="(n, i) in newsItems" :key="i" class="home-news__item">
              <span class="home-news__date">{{ n.date }}</span>
              <span class="home-news__tag">{{ n.tag }}</span>
              <p class="home-news__line">{{ n.title }}</p>
            </li>
          </ul>
        </div>
      </section>
    </div>
  </div>
</template>

<script>
import axios from 'axios'
import { kamiuMascot } from '@/assets/brandAssets.js'

/** Unsplash 图片：遵循其免费商用许可；内网不可用时可改为本地 public 图片路径 */
const UNSPLASH = (id, w = 900) =>
  `https://images.unsplash.com/${id}?auto=format&fit=crop&w=${w}&q=80`

/* 欢迎卡右侧：教师/学生场景摄影（与 Hero 错开不同图） */
const WELCOME_PHOTO = {
  teacher: UNSPLASH('photo-1577896851231-70ef18881754', 1200),
  student: UNSPLASH('photo-1522202176988-66273c2fd55f', 1200),
  fallback: UNSPLASH('photo-1523240795612-9a054b0db644', 1200)
}

/** 常用入口：小块配图（不铺满卡片）。chat/profile 曾用 ID 在 CDN 上 404，已换为可用图 */
const ENTRY_THUMB = {
  teacher: {
    mine: UNSPLASH('photo-1522071820081-009f0129c71c', 280),
    chat: UNSPLASH('photo-1552664730-d307ca884978', 280),
    all: UNSPLASH('photo-1456513080510-7bf3a84b82f8', 280),
    profile: UNSPLASH('photo-1560250097-0b93528c311a', 280)
  },
  student: {
    mine: UNSPLASH('photo-1523240795612-9a054b0db644', 280),
    voice: UNSPLASH('photo-1478737270239-2f02b77fc618', 280),
    pipeline: UNSPLASH('photo-1551288049-bebda4e38f71', 280),
    live: UNSPLASH('photo-1517245386807-bb43f82c33c4', 280)
  }
}

export default {
  name: 'HomeView',
  data() {
    return {
      kamiuMascot,
      entryThumb: ENTRY_THUMB,
      loading: true,
      userType: '',
      displayName: '',
      roleLabel: '',
      assets: {
        hero: UNSPLASH('photo-1523240795612-9a054b0db644', 2400),
        newsCover: UNSPLASH('photo-1529390079861-591de354faf5', 800)
      },
      showcaseItems: [
        {
          img: UNSPLASH('photo-1522071820081-009f0129c71c', 900),
          title: '协作式讨论采集',
          desc: '完整保留小组发言与时间轴，支撑课堂过程性数据。'
        },
        {
          img: UNSPLASH('photo-1478737270239-2f02b77fc618', 900),
          title: '声纹与说话人识别',
          desc: '上传声纹样本，自动区分发言人，提升转写与评价准确度。'
        },
        {
          img: UNSPLASH('photo-1551288049-bebda4e38f71', 900),
          title: 'T-SEDA 与 AI 评价',
          desc: '编码、指标与 AI/教师双轨反馈，服务教研与教学改进。'
        }
      ],
      newsItems: [
        { date: '2026.03', tag: '能力', title: '深层流水线支持实时转写，课堂边说边出字。' },
        { date: '2026.02', tag: '体验', title: '工作台改版：导航与快捷入口职责更清晰。' },
        { date: '2026.01', tag: '文档', title: 'T-SEDA 参考与流水线说明持续更新。' }
      ]
    }
  },
  computed: {
    welcomeLine() {
      if (!this.displayName) return '欢迎'
      const r = this.roleLabel
      return r ? `欢迎，${this.displayName}（${r}）` : `欢迎，${this.displayName}`
    },
    welcomeArtSrc() {
      if (this.userType === 'teacher') return WELCOME_PHOTO.teacher
      if (this.userType === 'student') return WELCOME_PHOTO.student
      return WELCOME_PHOTO.fallback
    },
    welcomeArtAlt() {
      if (this.userType === 'teacher') return '课堂与教学场景'
      if (this.userType === 'student') return '小组学习与协作场景'
      return '课堂讨论'
    },
    welcomeArtCaption() {
      if (this.userType === 'teacher') return '教研 · 评价 · 班级管理'
      if (this.userType === 'student') return '参与 · 协作 · 成长记录'
      return '智能课堂讨论'
    },
    welcomeHint() {
      if (this.userType === 'teacher') {
        return '教师侧：下方为高频入口；文档、浏览记录与流水线在顶部导航。'
      }
      if (this.userType === 'student') {
        return '学生侧：参与讨论、声纹与流水线在下方；使用说明见顶部「文档」。'
      }
      return '常用入口在下方；全局导航在顶部。'
    }
  },
  mounted() {
    this.fetchUser()
  },
  methods: {
    async fetchUser() {
      const token = localStorage.getItem('accessToken')
      if (!token) {
        this.$router.push('/login')
        return
      }
      try {
        const { data } = await axios.get('/api/users/me/')
        this.userType = data.user_type || ''
        this.displayName = data.display_name || data.username || '用户'
        this.roleLabel =
          data.user_type === 'teacher' ? '教师' : data.user_type === 'student' ? '学生' : ''
        this.$store.commit('setLoginStatus', true)
      } catch (err) {
        if (err.response?.status === 401) {
          localStorage.removeItem('accessToken')
          localStorage.removeItem('refreshToken')
          this.$router.push('/login')
        }
      } finally {
        this.loading = false
      }
    }
  }
}
</script>

<style scoped>
.home-page {
  min-height: 100%;
  font-family: 'Noto Sans SC', system-ui, sans-serif;
  background: linear-gradient(180deg, #eef1f6 0%, #f8fafc 40%, #f1f5f9 100%);
}

/* ---------- Hero：加高、全宽气势、大字与步骤条 ---------- */
.home-hero {
  position: relative;
  overflow: hidden;
  min-height: min(52vh, 520px);
  border-bottom: 1px solid rgba(15, 23, 42, 0.12);
}
@media (min-width: 1024px) {
  .home-hero {
    min-height: min(58vh, 600px);
  }
}

.home-hero__media {
  position: absolute;
  inset: 0;
}
.home-hero__img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center 32%;
  transform: scale(1.04);
}
.home-hero__scrim {
  position: absolute;
  inset: 0;
  background: linear-gradient(
    115deg,
    rgba(2, 6, 23, 0.88) 0%,
    rgba(15, 23, 42, 0.72) 42%,
    rgba(127, 29, 29, 0.55) 88%,
    rgba(190, 18, 60, 0.35) 100%
  );
}
.home-hero__vignette {
  position: absolute;
  inset: 0;
  background: radial-gradient(ellipse 90% 70% at 50% 100%, rgba(0, 0, 0, 0.55), transparent 62%);
  pointer-events: none;
}
.home-hero__grain {
  position: absolute;
  inset: 0;
  opacity: 0.09;
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
  pointer-events: none;
}

.home-hero__shell {
  position: relative;
  z-index: 2;
  max-width: 88rem;
  margin: 0 auto;
  min-height: inherit;
  display: flex;
  align-items: center;
  padding: clamp(2.5rem, 6vw, 4.5rem) clamp(1.25rem, 4vw, 2.5rem);
}

.home-hero__inner {
  width: 100%;
  text-align: left;
}
@media (min-width: 900px) {
  .home-hero__inner {
    max-width: 48rem;
  }
}

.home-hero__eyebrow {
  font-size: 0.8125rem;
  letter-spacing: 0.28em;
  text-transform: uppercase;
  color: rgba(248, 250, 252, 0.55);
  margin-bottom: 1rem;
  font-weight: 600;
}
.home-hero__title {
  font-size: clamp(2.125rem, 5.2vw, 3.75rem);
  line-height: 1.12;
  font-weight: 800;
  color: #fff;
  letter-spacing: -0.04em;
  margin-bottom: 0.85rem;
  text-shadow: 0 4px 40px rgba(0, 0, 0, 0.45);
}
.home-hero__lead {
  font-size: clamp(1.05rem, 2.1vw, 1.35rem);
  line-height: 1.45;
  font-weight: 600;
  color: rgba(254, 242, 242, 0.98);
  margin-bottom: 1rem;
  max-width: 36rem;
  text-shadow: 0 2px 16px rgba(0, 0, 0, 0.35);
}
.home-hero__subtitle {
  font-size: clamp(0.9rem, 1.35vw, 1.05rem);
  line-height: 1.7;
  color: rgba(226, 232, 240, 0.9);
  max-width: 38rem;
  margin: 0 0 1.75rem;
}

.home-hero__stats {
  list-style: none;
  margin: 0 0 1.75rem;
  padding: 0;
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem 1.5rem;
}
@media (min-width: 640px) {
  .home-hero__stats {
    gap: 0 2rem;
  }
}
.home-hero__stat {
  display: flex;
  align-items: baseline;
  gap: 0.65rem;
  padding: 0.65rem 0;
  border-bottom: 2px solid rgba(251, 113, 133, 0.65);
  min-width: 8.5rem;
}
.home-hero__stat-num {
  font-size: 1.75rem;
  font-weight: 800;
  color: #fda4af;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.03em;
  line-height: 1;
}
.home-hero__stat-label {
  font-size: 0.9375rem;
  font-weight: 600;
  color: #f1f5f9;
}

.home-hero__badges {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
}
.home-hero__badge {
  font-size: 0.8125rem;
  font-weight: 600;
  padding: 0.45rem 1rem;
  border-radius: 9999px;
  background: rgba(255, 255, 255, 0.1);
  border: 1px solid rgba(255, 255, 255, 0.28);
  color: #f8fafc;
  backdrop-filter: blur(8px);
}

/* ---------- Main：与 Hero 分离，避免重叠交叉 ---------- */
.home-main {
  max-width: 88rem;
  margin: 0 auto;
  padding: clamp(1.25rem, 3vw, 1.75rem) clamp(1rem, 3vw, 2rem) 2.5rem;
  position: relative;
  z-index: 1;
}

/* 欢迎区：左侧主题底 + 右侧摄影；--welcome-edge-fade 用于与照片衔接 */
.home-welcome-panel {
  --welcome-edge-fade: #ffffff;
  display: grid;
  grid-template-columns: 1fr;
  margin-bottom: 2.5rem;
  border-radius: 1.35rem;
  overflow: hidden;
  border: 1px solid rgba(15, 23, 42, 0.08);
  background: #f8fafc;
  box-shadow:
    0 4px 6px -1px rgba(15, 23, 42, 0.06),
    0 20px 40px -16px rgba(15, 23, 42, 0.1);
}
@media (min-width: 768px) {
  .home-welcome-panel {
    grid-template-columns: 1.02fr 1fr;
    align-items: stretch;
    min-height: 220px;
  }
}

.home-welcome-panel--teacher {
  --welcome-edge-fade: #faf5ff;
  border-color: rgba(67, 56, 202, 0.25);
  box-shadow:
    0 4px 6px -1px rgba(67, 56, 202, 0.08),
    0 20px 40px -16px rgba(49, 46, 129, 0.15);
}
.home-welcome-panel--student {
  --welcome-edge-fade: #f0f9ff;
  border-color: rgba(2, 132, 199, 0.28);
  box-shadow:
    0 4px 6px -1px rgba(2, 132, 199, 0.08),
    0 20px 40px -16px rgba(3, 105, 161, 0.14);
}

.home-welcome-panel--loading {
  display: flex;
  align-items: center;
  justify-content: center;
  color: #64748b;
  min-height: 5.5rem;
  margin-bottom: 2.5rem;
}

.home-welcome-panel__main {
  display: flex;
  align-items: center;
  gap: 1.25rem;
  padding: clamp(1.5rem, 3vw, 2.25rem) clamp(1.35rem, 3vw, 2rem);
  min-height: 100%;
  position: relative;
  overflow: hidden;
  border-radius: 0;
  background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
}
.home-welcome-panel--teacher .home-welcome-panel__main {
  background:
    radial-gradient(ellipse 90% 70% at 0% 0%, rgba(167, 139, 250, 0.18) 0%, transparent 58%),
    radial-gradient(ellipse 55% 45% at 100% 100%, rgba(196, 181, 253, 0.12) 0%, transparent 55%),
    linear-gradient(165deg, #fdfcff 0%, #faf5ff 38%, #ffffff 100%);
}
.home-welcome-panel--student .home-welcome-panel__main {
  background:
    radial-gradient(ellipse 90% 70% at 0% 0%, rgba(56, 189, 248, 0.16) 0%, transparent 58%),
    linear-gradient(165deg, #f8fcff 0%, #f0f9ff 42%, #ffffff 100%);
}
.home-welcome-panel__main::after {
  content: '';
  position: absolute;
  right: 0;
  top: 0;
  bottom: 0;
  width: min(52%, 14rem);
  background: linear-gradient(270deg, rgba(255, 255, 255, 0) 0%, rgba(255, 255, 255, 0.45) 100%);
  pointer-events: none;
}
@media (min-width: 768px) {
  .home-welcome-panel__main {
    flex-direction: row;
    align-items: center;
  }
}

.home-welcome-panel__mascot-wrap {
  flex-shrink: 0;
  width: 5.25rem;
  height: 5.25rem;
  border-radius: 1.25rem;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(145deg, #ffffff 0%, rgba(255, 255, 255, 0.85) 100%);
  box-shadow:
    0 0 0 1px rgba(124, 58, 237, 0.12),
    0 10px 28px rgba(91, 33, 182, 0.12);
  position: relative;
  z-index: 1;
}
.home-welcome-panel--teacher .home-welcome-panel__mascot-wrap {
  box-shadow:
    0 0 0 1px rgba(124, 58, 237, 0.2),
    0 12px 32px rgba(91, 33, 182, 0.12),
    inset 0 1px 0 rgba(255, 255, 255, 0.9);
}
.home-welcome-panel--student .home-welcome-panel__mascot-wrap {
  box-shadow:
    0 0 0 1px rgba(2, 132, 199, 0.2),
    0 12px 32px rgba(3, 105, 161, 0.14),
    inset 0 1px 0 rgba(255, 255, 255, 0.9);
}

.home-welcome-panel__mascot {
  width: 4.25rem;
  height: 4.25rem;
  border-radius: 0.75rem;
  object-fit: contain;
  background: transparent;
  animation: home-mascot-float 6s ease-in-out infinite;
}
@media (prefers-reduced-motion: reduce) {
  .home-welcome-panel__mascot {
    animation: none;
  }
}
@keyframes home-mascot-float {
  0%,
  100% {
    transform: translateY(0);
  }
  50% {
    transform: translateY(-4px);
  }
}

.home-welcome-panel__copy {
  position: relative;
  z-index: 1;
  flex: 1;
  min-width: 0;
}

.home-welcome-panel__pill {
  display: inline-block;
  font-size: 0.6875rem;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: #be123c;
  background: rgba(225, 29, 72, 0.08);
  border: 1px solid rgba(225, 29, 72, 0.2);
  padding: 0.35rem 0.75rem;
  border-radius: 9999px;
  margin-bottom: 0.5rem;
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}
@media (hover: hover) {
  .home-welcome-panel:hover .home-welcome-panel__pill {
    transform: translateY(-1px);
    box-shadow: 0 4px 12px rgba(15, 23, 42, 0.06);
  }
}
.home-welcome-panel--teacher .home-welcome-panel__pill {
  color: #5b21b6;
  background: linear-gradient(145deg, rgba(237, 233, 254, 0.95) 0%, rgba(221, 214, 254, 0.65) 100%);
  border-color: rgba(124, 58, 237, 0.25);
}
.home-welcome-panel--student .home-welcome-panel__pill {
  color: #0369a1;
  background: linear-gradient(145deg, rgba(224, 242, 254, 0.95) 0%, rgba(186, 230, 253, 0.65) 100%);
  border-color: rgba(2, 132, 199, 0.28);
}

.home-welcome-panel__name {
  font-size: clamp(1.2rem, 2.1vw, 1.45rem);
  font-weight: 800;
  color: #0f172a;
  margin-bottom: 0.55rem;
  letter-spacing: -0.03em;
  line-height: 1.3;
}
.home-welcome-panel__hint {
  font-size: clamp(0.8125rem, 1.35vw, 0.9375rem);
  line-height: 1.65;
  color: #475569;
  max-width: 40rem;
  margin: 0;
  padding: 0.75rem 1rem;
  border-radius: 0.75rem;
  background: rgba(255, 255, 255, 0.6);
  border: 1px solid rgba(15, 23, 42, 0.06);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.9);
}
.home-welcome-panel--teacher .home-welcome-panel__hint {
  border-left: 3px solid #7c3aed;
  background: rgba(255, 255, 255, 0.75);
}
.home-welcome-panel--student .home-welcome-panel__hint {
  border-left: 3px solid #0284c7;
  background: rgba(255, 255, 255, 0.75);
}

/* 右侧：全幅摄影 + 底部渐变与说明；左侧柔边衔接 */
.home-welcome-panel__art {
  position: relative;
  margin: 0;
  padding: 0;
  min-height: 200px;
  background: #e2e8f0;
}
.home-welcome-panel__art-edge {
  display: none;
}
@media (min-width: 768px) {
  .home-welcome-panel__art-edge {
    display: block;
    position: absolute;
    left: 0;
    top: 0;
    bottom: 0;
    width: 3.5rem;
    z-index: 4;
    pointer-events: none;
    background: linear-gradient(90deg, var(--welcome-edge-fade) 0%, transparent 100%);
  }
}
@media (min-width: 768px) {
  .home-welcome-panel__art {
    min-height: 100%;
  }
}

.home-welcome-panel__art-frame {
  position: relative;
  height: 100%;
  min-height: 200px;
  overflow: hidden;
}
@media (min-width: 768px) {
  .home-welcome-panel__art-frame {
    min-height: 240px;
  }
}

.home-welcome-panel__art-img {
  width: 100%;
  height: 100%;
  min-height: 200px;
  object-fit: cover;
  object-position: center;
  display: block;
  transform: scale(1);
  transition: transform 0.7s cubic-bezier(0.25, 0.46, 0.45, 0.94);
}
@media (min-width: 768px) {
  .home-welcome-panel:hover .home-welcome-panel__art-img {
    transform: scale(1.05);
  }
}
@media (prefers-reduced-motion: reduce) {
  .home-welcome-panel__art-img {
    transition: none;
  }
  .home-welcome-panel:hover .home-welcome-panel__art-img {
    transform: none;
  }
}

.home-welcome-panel__art-shade {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background: linear-gradient(
    180deg,
    rgba(15, 23, 42, 0) 0%,
    rgba(15, 23, 42, 0.15) 45%,
    rgba(15, 23, 42, 0.75) 100%
  );
}

.home-welcome-panel__figcap {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  padding: 1.25rem 1.15rem 1.1rem;
  font-size: 0.8125rem;
  font-weight: 600;
  letter-spacing: 0.06em;
  color: rgba(248, 250, 252, 0.95);
  text-shadow: 0 1px 8px rgba(0, 0, 0, 0.35);
  z-index: 2;
  pointer-events: none;
}
.home-welcome-panel--teacher .home-welcome-panel__figcap {
  color: #f5f3ff;
}
.home-welcome-panel--student .home-welcome-panel__figcap {
  color: #e0f2fe;
}

/* 通用区块标题（产品能力 / 产品动态） */
.home-section__head {
  margin-bottom: 1.1rem;
}
.home-section__title {
  font-size: 1.2rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.02em;
  margin-bottom: 0.35rem;
}
.home-section__desc {
  font-size: 0.8125rem;
  color: #64748b;
  line-height: 1.5;
}

/* 常用入口：大标题 + 纵向大卡 */
.home-section--quick {
  margin-bottom: 0.5rem;
}
.home-section__head--grand {
  display: flex;
  align-items: flex-start;
  gap: 1rem;
  margin-bottom: 1.5rem;
}
.home-section__rule {
  width: 4px;
  flex-shrink: 0;
  min-height: 3.25rem;
  border-radius: 9999px;
  background: linear-gradient(180deg, #e11d48 0%, #fb7185 50%, #fda4af 100%);
  box-shadow: 0 4px 14px rgba(225, 29, 72, 0.4);
}
.home-section__title--grand {
  font-size: clamp(1.5rem, 2.8vw, 2rem);
  font-weight: 800;
  color: #020617;
  letter-spacing: -0.03em;
  margin-bottom: 0.4rem;
}
.home-section__desc--grand {
  font-size: clamp(0.875rem, 1.4vw, 1rem);
  color: #475569;
  line-height: 1.55;
  max-width: 40rem;
}

.home-grid--grand {
  display: grid;
  gap: 1rem;
}
@media (min-width: 640px) {
  .home-grid--grand {
    grid-template-columns: repeat(2, 1fr);
    gap: 1.15rem;
  }
}
@media (min-width: 1100px) {
  .home-grid--grand {
    grid-template-columns: repeat(4, 1fr);
    gap: 1.25rem;
  }
}

.entry-card {
  display: flex;
  text-decoration: none;
  color: inherit;
  transition: border-color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease;
}
.entry-card__body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}
.entry-card__arrow {
  flex-shrink: 0;
  width: 1.5rem;
  text-align: right;
  color: #cbd5e1;
  transition: color 0.2s ease, transform 0.2s ease;
}

.entry-card--grand {
  flex-direction: column;
  align-items: stretch;
  justify-content: space-between;
  min-height: clamp(168px, 20vw, 220px);
  padding: 1.35rem 1.35rem 1.15rem;
  background: linear-gradient(165deg, #ffffff 0%, #f8fafc 100%);
  border-radius: 1.125rem;
  border: 1px solid rgba(15, 23, 42, 0.08);
  box-shadow:
    0 4px 6px -1px rgba(15, 23, 42, 0.06),
    0 18px 38px -14px rgba(15, 23, 42, 0.12);
}
.entry-card--grand:hover {
  border-color: rgba(244, 63, 94, 0.35);
  box-shadow:
    0 20px 40px -12px rgba(15, 23, 42, 0.18),
    0 0 0 1px rgba(244, 63, 94, 0.12);
  transform: translateY(-5px);
}

.entry-card--grand .entry-card__thumb-wrap {
  flex-shrink: 0;
  width: 4.25rem;
  height: 4.25rem;
  border-radius: 1.125rem;
  overflow: hidden;
  background: #f1f5f9;
  border: 1px solid rgba(15, 23, 42, 0.08);
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.1);
}
.entry-card--grand .entry-card__thumb {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.35s ease;
}
.entry-card--grand:hover .entry-card__thumb {
  transform: scale(1.08);
}
.entry-card--grand .entry-card__body {
  flex: 1;
  padding-top: 0.75rem;
}
.entry-card--grand .entry-card__name {
  font-size: clamp(1.02rem, 1.5vw, 1.125rem);
  font-weight: 700;
}
.entry-card--grand .entry-card__meta {
  font-size: 0.8125rem;
  line-height: 1.5;
  margin-top: 0.25rem;
}
.entry-card--grand .entry-card__arrow {
  align-self: flex-end;
  margin-top: 0.5rem;
  font-size: 1.35rem;
  font-weight: 300;
}

.entry-card:hover .entry-card__arrow {
  color: #e11d48;
  transform: translateX(4px);
}

/* ---------- Showcase ---------- */
.home-showcase {
  margin-top: 2.5rem;
  padding-top: 2rem;
  border-top: 1px solid rgba(15, 23, 42, 0.06);
}

.showcase-grid {
  display: grid;
  gap: 1rem;
}
@media (min-width: 900px) {
  .showcase-grid {
    grid-template-columns: repeat(3, 1fr);
    gap: 1.25rem;
  }
}

.showcase-card {
  background: #fff;
  border-radius: 1rem;
  overflow: hidden;
  border: 1px solid rgba(15, 23, 42, 0.07);
  box-shadow: 0 4px 20px rgba(15, 23, 42, 0.06);
  transition: transform 0.22s ease, box-shadow 0.22s ease;
}
.showcase-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 16px 40px rgba(15, 23, 42, 0.12);
}

.showcase-card__media {
  position: relative;
  aspect-ratio: 16 / 10;
  overflow: hidden;
}
.showcase-card__img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.5s ease;
}
.showcase-card:hover .showcase-card__img {
  transform: scale(1.05);
}
.showcase-card__shade {
  position: absolute;
  inset: 0;
  background: linear-gradient(to top, rgba(15, 23, 42, 0.55), transparent 55%);
  pointer-events: none;
}

.showcase-card__body {
  padding: 1.1rem 1.2rem 1.25rem;
}
.showcase-card__title {
  font-size: 1rem;
  font-weight: 700;
  color: #0f172a;
  margin-bottom: 0.4rem;
}
.showcase-card__desc {
  font-size: 0.8125rem;
  line-height: 1.55;
  color: #64748b;
}

/* ---------- News ---------- */
.home-news {
  margin-top: 2.5rem;
  margin-bottom: 1rem;
  padding: 1.5rem 1.25rem 1.6rem;
  background: #fff;
  border-radius: 1.125rem;
  border: 1px solid rgba(15, 23, 42, 0.07);
  box-shadow: 0 4px 24px rgba(15, 23, 42, 0.05);
}

.home-news__layout {
  display: grid;
  gap: 1.5rem;
}
@media (min-width: 900px) {
  .home-news__layout {
    grid-template-columns: 1fr 1.15fr;
    align-items: start;
    gap: 2rem;
  }
}

.home-news__intro-text {
  margin-bottom: 1rem;
}
.home-news__cover {
  width: 100%;
  max-height: 200px;
  object-fit: cover;
  border-radius: 0.75rem;
  box-shadow: 0 8px 24px rgba(15, 23, 42, 0.1);
}

.home-news__list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 0;
}
.home-news__item {
  display: grid;
  grid-template-columns: auto auto 1fr;
  gap: 0.5rem 0.75rem;
  align-items: baseline;
  padding: 1rem 0;
  border-bottom: 1px solid rgba(15, 23, 42, 0.06);
}
.home-news__item:last-child {
  border-bottom: none;
  padding-bottom: 0;
}
.home-news__date {
  font-size: 0.75rem;
  font-weight: 600;
  color: #94a3b8;
  font-variant-numeric: tabular-nums;
}
.home-news__tag {
  font-size: 0.65rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  padding: 0.15rem 0.45rem;
  border-radius: 0.25rem;
  background: rgba(225, 29, 72, 0.08);
  color: #be123c;
}
.home-news__line {
  grid-column: 1 / -1;
  margin: 0;
  font-size: 0.9rem;
  line-height: 1.5;
  color: #334155;
}
@media (min-width: 640px) {
  .home-news__line {
    grid-column: auto;
  }
  .home-news__item {
    grid-template-columns: 5.5rem 3.5rem 1fr;
  }
}
</style>
