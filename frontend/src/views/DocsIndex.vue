<template>
  <div class="docs-index max-w-4xl mx-auto px-4 py-8">
    <header class="docs-index__head mb-10 pb-6 border-b border-slate-200">
      <h1 class="text-2xl font-bold text-slate-900 mb-2">文档中心</h1>
      <p class="text-slate-600 leading-relaxed">
        以下为系统说明与合规相关文档，请教师、学生按需阅读。点击卡片进入全文。
      </p>
    </header>

    <ul class="docs-index__grid" role="list">
      <li v-for="item in items" :key="item.to">
        <router-link :to="item.to" class="docs-index__card">
          <span class="docs-index__tag">{{ item.tag }}</span>
          <h2 class="docs-index__title">{{ item.title }}</h2>
          <p class="docs-index__desc">{{ item.desc }}</p>
          <span class="docs-index__more" aria-hidden="true">阅读全文 →</span>
        </router-link>
      </li>
    </ul>

    <footer class="mt-12 pt-6 border-t border-slate-200">
      <router-link to="/" class="inline-block px-5 py-2.5 rounded-lg bg-slate-100 text-slate-800 font-medium hover:bg-slate-200 transition-colors">
        返回工作台
      </router-link>
    </footer>
  </div>
</template>

<script>
export default {
  name: 'DocsIndex',
  data() {
    return {
      items: [
        {
          to: '/docs/t-seda',
          tag: '评价方法',
          title: '基于 T-SEDA 的课堂讨论自动评价 — 说明与指标',
          desc: '理论背景、10 类编码、发言与认知指标、信息熵及系统处理流程。'
        },
        {
          to: '/docs/guide',
          tag: '使用说明',
          title: '网站使用指南（教师 / 学生）',
          desc: '导航与权限、讨论与流水线、声纹与资料等常见操作说明。'
        },
        {
          to: '/docs/privacy-legal',
          tag: '合规',
          title: '隐私保护措施与违规后果（含法律依据）',
          desc: '信息收集与保护、教师/学生义务，以及相关法律条文与责任提示。'
        }
      ]
    }
  }
}
</script>

<style scoped>
.docs-index__grid {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 1rem;
}
@media (min-width: 640px) {
  .docs-index__grid {
    grid-template-columns: repeat(2, 1fr);
  }
}
@media (min-width: 900px) {
  .docs-index__grid {
    grid-template-columns: repeat(3, 1fr);
  }
}
.docs-index__card {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 200px;
  padding: 1.35rem 1.35rem 1.15rem;
  text-decoration: none;
  color: inherit;
  background: linear-gradient(165deg, #ffffff 0%, #f8fafc 100%);
  border-radius: 1.125rem;
  border: 1px solid rgba(15, 23, 42, 0.08);
  box-shadow:
    0 4px 6px -1px rgba(15, 23, 42, 0.06),
    0 18px 38px -14px rgba(15, 23, 42, 0.1);
  transition: border-color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease;
}
.docs-index__card:hover {
  border-color: rgba(59, 130, 246, 0.35);
  box-shadow:
    0 20px 40px -12px rgba(15, 23, 42, 0.15),
    0 0 0 1px rgba(59, 130, 246, 0.1);
  transform: translateY(-3px);
}
.docs-index__tag {
  align-self: flex-start;
  font-size: 0.75rem;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: #2563eb;
  background: #eff6ff;
  padding: 0.25rem 0.6rem;
  border-radius: 9999px;
  margin-bottom: 0.75rem;
}
.docs-index__title {
  font-size: 1.05rem;
  font-weight: 700;
  color: #0f172a;
  line-height: 1.35;
  margin: 0 0 0.5rem;
}
.docs-index__desc {
  flex: 1;
  font-size: 0.875rem;
  color: #64748b;
  line-height: 1.55;
  margin: 0;
}
.docs-index__more {
  margin-top: 1rem;
  font-size: 0.875rem;
  font-weight: 600;
  color: #3b82f6;
}
</style>
