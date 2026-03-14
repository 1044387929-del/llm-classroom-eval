<template>
  <div>
    <!-- 隐私保护协议浮动按钮 -->
    <a
      href="javascript:void(0)"
      ref="privacyBtn"
      class="float-docs-btn float-privacy-btn"
      title="隐私保护协议"
      @click.prevent="openPrivacy"
    ><span class="float-docs-btn-icon">隐私</span></a>
    <!-- 参考文档浮动按钮 -->
    <a
      href="javascript:void(0)"
      ref="docsBtn"
      class="float-docs-btn"
      title="参考文档"
      @click.prevent="openDocs"
    ><span class="float-docs-btn-icon">文档</span></a>

    <!-- 隐私抽屉 -->
    <div
      :class="['docs-drawer-overlay', 'privacy-drawer-overlay', { 'docs-drawer-open': privacyOpen }]"
      aria-hidden="true"
      @click="closePrivacy"
    />
    <div :class="['docs-drawer', 'privacy-drawer', { 'docs-drawer-open': privacyOpen }]" aria-hidden="true">
      <div class="docs-drawer-header">
        <span class="docs-drawer-title">隐私保护协议</span>
        <button type="button" class="docs-drawer-close" aria-label="关闭" @click="closePrivacy">×</button>
      </div>
      <div class="docs-drawer-body" ref="privacyBody">
        <PrivacyContent />
      </div>
    </div>

    <!-- 参考文档抽屉 -->
    <div
      :class="['docs-drawer-overlay', { 'docs-drawer-open': docsOpen }]"
      aria-hidden="true"
      @click="closeDocs"
    />
    <div :class="['docs-drawer', { 'docs-drawer-open': docsOpen }]" aria-hidden="true">
      <div class="docs-drawer-header">
        <span class="docs-drawer-title">参考文档</span>
        <button type="button" class="docs-drawer-close" aria-label="关闭" @click="closeDocs">×</button>
      </div>
      <div class="docs-drawer-body" ref="docsBody">
        <DocsContent @navigate="closeDocs" />
      </div>
    </div>
  </div>
</template>

<script>
import PrivacyContent from './PrivacyContent.vue'
import DocsContent from './DocsContent.vue'

const STORAGE_KEY_DOCS = 'floatDocsBtnPos'
const STORAGE_KEY_PRIVACY = 'floatPrivacyBtnPos'

export default {
  name: 'FloatDocsButtons',
  components: { PrivacyContent, DocsContent },
  data() {
    return { privacyOpen: false, docsOpen: false, privacyJustDragged: false, docsJustDragged: false }
  },
  mounted() {
    this.applySavedPosition('privacyBtn', STORAGE_KEY_PRIVACY)
    this.applySavedPosition('docsBtn', STORAGE_KEY_DOCS)
    this.makeDraggable(this.$refs.privacyBtn, STORAGE_KEY_PRIVACY, () => { this.privacyJustDragged = false })
    this.makeDraggable(this.$refs.docsBtn, STORAGE_KEY_DOCS, () => { this.docsJustDragged = false })
    document.addEventListener('keydown', this.onKeydown)
  },
  beforeUnmount() {
    document.removeEventListener('keydown', this.onKeydown)
  },
  methods: {
    openPrivacy() {
      if (this.privacyJustDragged) return
      this.privacyOpen = true
      this.docsOpen = false
      document.body.classList.add('docs-drawer-body-open')
    },
    closePrivacy() {
      this.privacyOpen = false
      document.body.classList.remove('docs-drawer-body-open')
    },
    openDocs() {
      if (this.docsJustDragged) return
      this.docsOpen = true
      this.privacyOpen = false
      document.body.classList.add('docs-drawer-body-open')
      this.$nextTick(() => this.typesetMath())
    },
    closeDocs() {
      this.docsOpen = false
      document.body.classList.remove('docs-drawer-body-open')
    },
    typesetMath() {
      const el = this.$refs.docsBody
      if (el && window.MathJax && window.MathJax.typesetPromise) {
        window.MathJax.typesetPromise([el]).catch(() => {})
      }
    },
    onKeydown(e) {
      if (e.key === 'Escape') {
        if (this.docsOpen) this.closeDocs()
        else if (this.privacyOpen) this.closePrivacy()
      }
    },
    applySavedPosition(refName, key) {
      const btn = this.$refs[refName]
      if (!btn) return
      try {
        const s = localStorage.getItem(key)
        if (s) {
          const pos = JSON.parse(s)
          if (typeof pos.left === 'number' && typeof pos.top === 'number') {
            btn.style.left = pos.left + 'px'
            btn.style.top = pos.top + 'px'
            btn.style.right = 'auto'
            btn.style.bottom = 'auto'
          }
        }
      } catch (_) {}
    },
    makeDraggable(btn, key, clearDragged) {
      if (!btn) return
      let startX, startY, startLeft, startTop, dragged = false
      const vm = this
      const isPrivacy = key === STORAGE_KEY_PRIVACY
      const getPos = e => (e.touches ? { x: e.touches[0].clientX, y: e.touches[0].clientY } : { x: e.clientX, y: e.clientY })
      const onStart = e => {
        const r = btn.getBoundingClientRect()
        startLeft = r.left
        startTop = r.top
        startX = getPos(e).x
        startY = getPos(e).y
        dragged = false
      }
      const onMove = e => {
        e.preventDefault()
        const p = getPos(e)
        const dx = p.x - startX
        const dy = p.y - startY
        if (Math.abs(dx) > 4 || Math.abs(dy) > 4) {
          dragged = true
          if (isPrivacy) vm.privacyJustDragged = true
          else vm.docsJustDragged = true
        }
        const w = btn.offsetWidth
        const h = btn.offsetHeight
        const left = Math.max(0, Math.min(window.innerWidth - w, startLeft + dx))
        const top = Math.max(0, Math.min(window.innerHeight - h, startTop + dy))
        btn.style.left = left + 'px'
        btn.style.top = top + 'px'
        btn.style.right = 'auto'
        btn.style.bottom = 'auto'
        startLeft = left
        startTop = top
        startX = p.x
        startY = p.y
      }
      const onEnd = () => {
        if (dragged) {
          try {
            const left = parseInt(btn.style.left, 10)
            const top = parseInt(btn.style.top, 10)
            if (!isNaN(left) && !isNaN(top)) localStorage.setItem(key, JSON.stringify({ left, top }))
          } catch (_) {}
        }
        document.removeEventListener('mousemove', onMove)
        document.removeEventListener('mouseup', onEnd)
        document.removeEventListener('touchmove', onMove, { passive: false })
        document.removeEventListener('touchend', onEnd)
        setTimeout(clearDragged, 50)
      }
      btn.addEventListener('mousedown', e => {
        if (e.button !== 0) return
        e.preventDefault()
        onStart(e)
        document.addEventListener('mousemove', onMove)
        document.addEventListener('mouseup', onEnd)
      })
      btn.addEventListener('touchstart', e => {
        onStart(e)
        document.addEventListener('touchmove', onMove, { passive: false })
        document.addEventListener('touchend', onEnd)
      }, { passive: false })
    }
  }
}
</script>

<style scoped>
.float-docs-btn {
  position: fixed;
  right: 28px;
  bottom: 28px;
  z-index: 9999;
  user-select: none;
  width: 56px;
  height: 56px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(145deg, #3b82f6 0%, #2563eb 100%);
  color: #fff;
  text-decoration: none;
  border-radius: 50%;
  cursor: pointer;
  box-shadow: 0 0 0 0 rgba(59, 130, 246, 0.5), 0 0 20px 4px rgba(59, 130, 246, 0.35), 0 4px 14px rgba(59, 130, 246, 0.4);
  transition: transform 0.2s, box-shadow 0.3s, background 0.2s;
}
.float-docs-btn:hover {
  transform: scale(1.05);
  box-shadow: 0 0 0 6px rgba(59, 130, 246, 0.25), 0 0 28px 8px rgba(59, 130, 246, 0.45), 0 6px 20px rgba(59, 130, 246, 0.5);
  background: linear-gradient(145deg, #2563eb 0%, #1d4ed8 100%);
  color: #fff;
}
.float-docs-btn:active { transform: scale(0.98); }
.float-privacy-btn {
  bottom: 96px !important;
  right: 28px !important;
  background: linear-gradient(145deg, #10b981 0%, #059669 100%) !important;
  box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.5), 0 0 20px 4px rgba(16, 185, 129, 0.35), 0 4px 14px rgba(16, 185, 129, 0.4) !important;
}
.float-privacy-btn:hover {
  background: linear-gradient(145deg, #059669 0%, #047857 100%) !important;
  box-shadow: 0 0 0 6px rgba(16, 185, 129, 0.25), 0 0 28px 8px rgba(16, 185, 129, 0.45), 0 6px 20px rgba(16, 185, 129, 0.5) !important;
}
.float-docs-btn-icon { font-size: 22px; font-weight: 700; line-height: 1; }
.docs-drawer-overlay {
  position: fixed;
  inset: 0;
  z-index: 10000;
  background: rgba(0, 0, 0, 0.4);
  opacity: 0;
  visibility: hidden;
  transition: opacity 0.25s, visibility 0.25s;
}
.docs-drawer-overlay.docs-drawer-open {
  opacity: 1;
  visibility: visible;
}
.docs-drawer {
  position: fixed;
  top: 0;
  right: 0;
  bottom: 0;
  z-index: 10001;
  width: 100%;
  max-width: 520px;
  background: #fff;
  box-shadow: -8px 0 32px rgba(0, 0, 0, 0.15);
  transform: translateX(100%);
  visibility: hidden;
  transition: transform 0.3s, visibility 0.3s;
  display: flex;
  flex-direction: column;
}
.docs-drawer.docs-drawer-open {
  transform: translateX(0);
  visibility: visible;
}
.docs-drawer-header {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px;
  border-bottom: 1px solid #e5e7eb;
  background: #fafbfc;
}
.docs-drawer-title { font-size: 18px; font-weight: 600; color: #182235; }
.docs-drawer-close {
  width: 36px; height: 36px; padding: 0; border: none;
  background: rgba(0, 0, 0, 0.06); color: #333; font-size: 22px;
  line-height: 1; border-radius: 50%; cursor: pointer;
}
.docs-drawer-close:hover { background: rgba(0, 0, 0, 0.12); }
.docs-drawer-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
}
</style>
<style>
body.docs-drawer-body-open { overflow: hidden; }
</style>
