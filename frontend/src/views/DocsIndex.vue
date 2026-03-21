<template>
  <div class="docs-hub">
    <div class="docs-hub__ambient" aria-hidden="true">
      <div class="docs-hub__blob docs-hub__blob--a" />
      <div class="docs-hub__blob docs-hub__blob--b" />
      <div class="docs-hub__blob docs-hub__blob--c" />
      <div class="docs-hub__gridline" />
    </div>

    <div class="docs-hub__shell">
      <header class="docs-hub__hero">
        <p class="docs-hub__eyebrow">帮助中心 · DOCUMENTATION</p>
        <h1 class="docs-hub__title">文档中心</h1>
        <p class="docs-hub__lead">
          产品说明、操作指引与合规文本集中呈现。按角色与场景选择文档，随时回到工作台继续任务。
        </p>
      </header>

      <ul class="docs-hub__list" role="list">
        <li v-for="(item, index) in items" :key="item.to">
          <router-link
            :to="item.to"
            class="docs-hub__card"
            :class="'docs-hub__card--' + item.variant"
          >
            <div class="docs-hub__card-inner">
              <div class="docs-hub__card-head">
                <span class="docs-hub__index" aria-hidden="true">{{ String(index + 1).padStart(2, '0') }}</span>
                <div class="docs-hub__icon" aria-hidden="true" v-html="item.iconSvg" />
              </div>
              <span class="docs-hub__tag">{{ item.tag }}</span>
              <h2 class="docs-hub__card-title">{{ item.title }}</h2>
              <p class="docs-hub__card-desc">{{ item.desc }}</p>
              <span class="docs-hub__cta">
                <span>进入全文</span>
                <svg class="docs-hub__cta-arrow" width="18" height="18" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
                  <path d="M5 12h14M13 6l6 6-6 6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
              </span>
            </div>
            <div class="docs-hub__card-shine" aria-hidden="true" />
          </router-link>
        </li>
      </ul>

      <footer class="docs-hub__foot">
        <router-link to="/" class="docs-hub__back">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
            <path d="M19 12H5M12 19l-7-7 7-7" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
          返回工作台
        </router-link>
      </footer>
    </div>
  </div>
</template>

<script>
const ICON_TSE = `<svg viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M10 38V14l14-8 14 8v24" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"/><path d="M18 22h12v16H18V22z" stroke="currentColor" stroke-width="2.2"/><path d="M24 14v8" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>`
const ICON_GUIDE = `<svg viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M14 10h26v28H14a4 4 0 0 1-4-4V14a4 4 0 0 1 4-4z" stroke="currentColor" stroke-width="2.2"/><path d="M14 10v28a4 4 0 0 0 4 4h22" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/><path d="M22 18h12M22 24h8" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>`
const ICON_LEGAL = `<svg viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M24 6l14 6v14c0 9-6 16-14 18-8-2-14-9-14-18V12l14-6z" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"/><path d="M18 22l4 4 8-8" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>`

export default {
  name: 'DocsIndex',
  data() {
    return {
      items: [
        {
          to: '/docs/t-seda',
          variant: 'tse',
          tag: '评价方法',
          title: '基于 T-SEDA 的课堂讨论自动评价 — 说明与指标',
          desc: '理论背景、10 类编码、发言与认知指标、信息熵及系统处理流程。',
          iconSvg: ICON_TSE
        },
        {
          to: '/docs/guide',
          variant: 'guide',
          tag: '使用说明',
          title: '网站使用指南（教师 / 学生）',
          desc: '导航与权限、讨论与流水线、声纹与资料等常见操作说明。',
          iconSvg: ICON_GUIDE
        },
        {
          to: '/docs/privacy-legal',
          variant: 'legal',
          tag: '合规',
          title: '隐私保护措施与违规后果（含法律依据）',
          desc: '信息收集与保护、教师/学生义务，以及相关法律条文与责任提示。',
          iconSvg: ICON_LEGAL
        }
      ]
    }
  }
}
</script>

<style scoped>
.docs-hub {
  position: relative;
  min-height: min(70vh, 900px);
  overflow: hidden;
  background: linear-gradient(180deg, #f8fafc 0%, #f1f5f9 45%, #eef2f7 100%);
}

.docs-hub__ambient {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 0;
}

.docs-hub__blob {
  position: absolute;
  border-radius: 50%;
  filter: blur(80px);
  opacity: 0.55;
}
.docs-hub__blob--a {
  width: 420px;
  height: 420px;
  top: -120px;
  right: -80px;
  background: radial-gradient(circle, rgba(244, 63, 94, 0.35) 0%, transparent 70%);
}
.docs-hub__blob--b {
  width: 380px;
  height: 380px;
  bottom: 10%;
  left: -100px;
  background: radial-gradient(circle, rgba(59, 130, 246, 0.28) 0%, transparent 70%);
}
.docs-hub__blob--c {
  width: 300px;
  height: 300px;
  top: 40%;
  left: 45%;
  background: radial-gradient(circle, rgba(16, 185, 129, 0.2) 0%, transparent 70%);
}

.docs-hub__gridline {
  position: absolute;
  inset: 0;
  opacity: 0.04;
  background-image:
    linear-gradient(90deg, #0f172a 1px, transparent 1px),
    linear-gradient(#0f172a 1px, transparent 1px);
  background-size: 48px 48px;
  mask-image: radial-gradient(ellipse 80% 60% at 50% 30%, black 10%, transparent 75%);
}

.docs-hub__shell {
  position: relative;
  z-index: 1;
  max-width: 72rem;
  margin: 0 auto;
  padding: clamp(2rem, 5vw, 3.25rem) clamp(1rem, 3vw, 2rem) clamp(2.5rem, 6vw, 4rem);
}

.docs-hub__hero {
  margin-bottom: clamp(2rem, 4vw, 2.75rem);
  max-width: 42rem;
}

.docs-hub__eyebrow {
  font-size: 0.6875rem;
  font-weight: 700;
  letter-spacing: 0.32em;
  text-transform: uppercase;
  color: #94a3b8;
  margin: 0 0 0.75rem;
}

.docs-hub__title {
  font-size: clamp(2rem, 4.5vw, 2.75rem);
  font-weight: 800;
  letter-spacing: -0.035em;
  line-height: 1.15;
  margin: 0 0 0.85rem;
  background: linear-gradient(120deg, #0f172a 0%, #334155 55%, #0f172a 100%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.docs-hub__lead {
  font-size: clamp(0.9375rem, 1.5vw, 1.0625rem);
  line-height: 1.65;
  color: #64748b;
  margin: 0;
  max-width: 38rem;
}

.docs-hub__list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 1.25rem;
}

@media (min-width: 900px) {
  .docs-hub__list {
    grid-template-columns: repeat(3, 1fr);
    gap: 1.35rem;
    align-items: stretch;
  }
}

@media (min-width: 640px) and (max-width: 899px) {
  .docs-hub__list {
    grid-template-columns: repeat(2, 1fr);
  }
}

.docs-hub__card {
  position: relative;
  display: block;
  text-decoration: none;
  color: inherit;
  border-radius: 1.25rem;
  overflow: hidden;
  min-height: 100%;
  transition:
    transform 0.28s cubic-bezier(0.22, 1, 0.36, 1),
    box-shadow 0.28s ease;
}

.docs-hub__card:hover {
  transform: translateY(-6px);
}

.docs-hub__card:hover .docs-hub__cta-arrow {
  transform: translateX(4px);
}

.docs-hub__card-inner {
  position: relative;
  z-index: 2;
  display: flex;
  flex-direction: column;
  height: 100%;
  padding: 1.5rem 1.45rem 1.35rem;
  border-radius: 1.25rem;
  border: 1px solid rgba(15, 23, 42, 0.07);
  background: rgba(255, 255, 255, 0.82);
  backdrop-filter: blur(12px);
  box-shadow:
    0 1px 0 rgba(255, 255, 255, 0.9) inset,
    0 4px 6px -1px rgba(15, 23, 42, 0.05),
    0 22px 44px -18px rgba(15, 23, 42, 0.18);
}

.docs-hub__card-shine {
  position: absolute;
  inset: 0;
  z-index: 1;
  opacity: 0;
  transition: opacity 0.35s ease;
  pointer-events: none;
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.45) 0%, transparent 45%);
}

.docs-hub__card:hover .docs-hub__card-shine {
  opacity: 1;
}

/* 主题色：左边线 + 图标色 + hover 外发光 */
.docs-hub__card--tse .docs-hub__card-inner {
  border-left: 3px solid #fb7185;
}
.docs-hub__card--tse:hover {
  box-shadow: 0 24px 50px -20px rgba(244, 63, 94, 0.35);
}
.docs-hub__card--tse .docs-hub__icon {
  color: #e11d48;
  background: linear-gradient(145deg, #fff1f2, #ffe4e6);
}

.docs-hub__card--guide .docs-hub__card-inner {
  border-left: 3px solid #60a5fa;
}
.docs-hub__card--guide:hover {
  box-shadow: 0 24px 50px -20px rgba(37, 99, 235, 0.3);
}
.docs-hub__card--guide .docs-hub__icon {
  color: #2563eb;
  background: linear-gradient(145deg, #eff6ff, #dbeafe);
}

.docs-hub__card--legal .docs-hub__card-inner {
  border-left: 3px solid #34d399;
}
.docs-hub__card--legal:hover {
  box-shadow: 0 24px 50px -20px rgba(16, 185, 129, 0.28);
}
.docs-hub__card--legal .docs-hub__icon {
  color: #059669;
  background: linear-gradient(145deg, #ecfdf5, #d1fae5);
}

.docs-hub__card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
  margin-bottom: 1rem;
}

.docs-hub__index {
  font-size: 2rem;
  font-weight: 800;
  line-height: 1;
  letter-spacing: -0.04em;
  color: rgba(15, 23, 42, 0.08);
  font-variant-numeric: tabular-nums;
  user-select: none;
}

.docs-hub__icon {
  flex-shrink: 0;
  width: 3.25rem;
  height: 3.25rem;
  border-radius: 1rem;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.06);
}
.docs-hub__icon :deep(svg) {
  width: 1.75rem;
  height: 1.75rem;
}

.docs-hub__tag {
  align-self: flex-start;
  font-size: 0.6875rem;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: #64748b;
  background: rgba(241, 245, 249, 0.95);
  border: 1px solid rgba(148, 163, 184, 0.25);
  padding: 0.3rem 0.55rem;
  border-radius: 0.375rem;
  margin-bottom: 0.65rem;
}

.docs-hub__card-title {
  font-size: 1.0625rem;
  font-weight: 700;
  line-height: 1.4;
  color: #0f172a;
  margin: 0 0 0.5rem;
  letter-spacing: -0.02em;
}

.docs-hub__card-desc {
  flex: 1;
  font-size: 0.875rem;
  line-height: 1.6;
  color: #64748b;
  margin: 0;
}

.docs-hub__cta {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  margin-top: 1.25rem;
  font-size: 0.875rem;
  font-weight: 700;
  color: #0f172a;
}
.docs-hub__card--tse .docs-hub__cta {
  color: #be123c;
}
.docs-hub__card--guide .docs-hub__cta {
  color: #1d4ed8;
}
.docs-hub__card--legal .docs-hub__cta {
  color: #047857;
}

.docs-hub__cta-arrow {
  transition: transform 0.25s ease;
  flex-shrink: 0;
}

.docs-hub__foot {
  margin-top: clamp(2.25rem, 5vw, 3rem);
  padding-top: 1.75rem;
  border-top: 1px solid rgba(148, 163, 184, 0.25);
}

.docs-hub__back {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.65rem 1.15rem;
  font-size: 0.9375rem;
  font-weight: 600;
  color: #475569;
  text-decoration: none;
  background: rgba(255, 255, 255, 0.75);
  border: 1px solid rgba(148, 163, 184, 0.35);
  border-radius: 9999px;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
  transition: background 0.2s ease, border-color 0.2s ease, color 0.2s ease;
}
.docs-hub__back:hover {
  background: #fff;
  border-color: #94a3b8;
  color: #0f172a;
}
</style>
