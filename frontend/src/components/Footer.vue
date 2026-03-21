<template>
  <footer class="site-footer">
    <div class="site-footer__inner">
      <img class="site-footer__mascot" :src="kamiuMascot" width="28" height="28" alt="" aria-hidden="true" />
      <p>© 2026 咖缪智能课堂讨论系统 · 北京师范大学教育学部</p>
    </div>
  </footer>
</template>

<script>
import { kamiuMascot } from '@/assets/brandAssets.js'

export default {
  name: 'Footer',
  data() {
    return { kamiuMascot }
  }
}
</script>

<style scoped>
.site-footer {
  margin-top: auto;
  padding: 1.5rem 1rem;
  text-align: center;
  font-size: 0.8125rem;
  color: #94a3b8;
  background: #f8fafc;
  border-top: 1px solid rgba(15, 23, 42, 0.06);
}
.site-footer__inner {
  max-width: 72rem;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.5rem;
}
.site-footer__mascot {
  opacity: 0.85;
  border-radius: 0.4rem;
}
</style>
