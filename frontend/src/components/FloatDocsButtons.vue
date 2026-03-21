<template>
  <div>
    <a
      href="javascript:void(0)"
      ref="privacyBtn"
      class="float-docs-btn float-privacy-btn"
      title="隐私与法律责任（完整文档）"
      @click.prevent="openPrivacy"
    ><span class="float-docs-btn-icon">隐私</span></a>
    <a
      href="javascript:void(0)"
      ref="docsBtn"
      class="float-docs-btn"
      title="文档中心"
      @click.prevent="openDocs"
    ><span class="float-docs-btn-icon">文档</span></a>
  </div>
</template>

<script>
const STORAGE_KEY_DOCS = 'floatDocsBtnPos'
const STORAGE_KEY_PRIVACY = 'floatPrivacyBtnPos'

export default {
  name: 'FloatDocsButtons',
  data() {
    return { privacyJustDragged: false, docsJustDragged: false }
  },
  mounted() {
    this.applySavedPosition('privacyBtn', STORAGE_KEY_PRIVACY)
    this.applySavedPosition('docsBtn', STORAGE_KEY_DOCS)
    this.makeDraggable(this.$refs.privacyBtn, STORAGE_KEY_PRIVACY, () => { this.privacyJustDragged = false })
    this.makeDraggable(this.$refs.docsBtn, STORAGE_KEY_DOCS, () => { this.docsJustDragged = false })
  },
  methods: {
    openPrivacy() {
      if (this.privacyJustDragged) return
      if (this.$router) this.$router.push('/docs/privacy-legal')
    },
    openDocs() {
      if (this.docsJustDragged) return
      if (this.$router) this.$router.push('/docs')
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
</style>
