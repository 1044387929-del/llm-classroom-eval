<template>
  <div class="chat-page">
    <div class="chat-page__inner">
      <router-link to="/" class="chat-back">
        <span class="chat-back__icon" aria-hidden="true">←</span>
        <span>返回工作台</span>
      </router-link>

      <header class="chat-page__intro">
        <span class="chat-page__rule" aria-hidden="true" />
        <div class="chat-page__intro-copy">
          <p class="chat-page__eyebrow">教师助手 · ASSISTANT</p>
          <h1 class="chat-page__title">智能对话</h1>
          <p class="chat-page__lead">
            与咖缪教师助手协作：自然语言查库、可选思考链与联网检索，输出流式呈现。
          </p>
        </div>
      </header>

      <div v-if="loading" class="chat-panel chat-panel--muted chat-panel--center">
        <p class="chat-muted">加载中…</p>
      </div>

      <div v-else-if="userType !== 'teacher'" class="chat-panel chat-panel--muted chat-panel--center">
        <p class="chat-muted">智能对话仅对教师开放，请使用教师账号登录。</p>
        <router-link to="/" class="chat-link">返回工作台</router-link>
      </div>

      <template v-else>
        <div v-if="sessionsLoading" class="chat-panel chat-panel--muted chat-panel--center chat-panel--compact">
          <p class="chat-muted">加载会话列表…</p>
        </div>

        <template v-else>
          <div class="chat-welcome">
            <div class="chat-welcome__mascot-wrap">
              <img class="chat-welcome__mascot" :src="kamiuMascot" width="48" height="48" alt="" />
            </div>
            <div class="chat-welcome__body">
              <span class="chat-welcome__pill">教师专属</span>
              <p class="chat-welcome__hint">
                支持讨论数据检索与教学场景问答；左侧可切换历史会话或新建对话，历史由服务端保存。
              </p>
            </div>
          </div>

          <div class="chat-layout">
            <aside class="chat-sidebar" aria-label="会话列表">
              <button
                type="button"
                class="chat-new-btn"
                :disabled="sending"
                @click="onNewSession"
              >
                新建对话
              </button>
              <ul class="chat-session-list">
                <li
                  v-for="s in sessions"
                  :key="s.id"
                  class="chat-session-item"
                  :class="{ 'chat-session-item--active': s.id === currentSessionId }"
                >
                  <button type="button" class="chat-session-item__btn" @click="selectSession(s.id)">
                    <span class="chat-session-item__title">{{ s.title || '新对话' }}</span>
                    <span class="chat-session-item__time">{{ formatSessionTime(s.updated_at) }}</span>
                  </button>
                </li>
              </ul>
            </aside>

            <div class="chat-main">
              <div class="chat-toolbar">
                <label class="chat-toolbar__item">
                  <input v-model="enableThinking" type="checkbox" class="chat-toolbar__check" />
                  <span>思考模式</span>
                </label>
                <label class="chat-toolbar__item">
                  <input v-model="enableWebSearch" type="checkbox" class="chat-toolbar__check" />
                  <span>联网搜索</span>
                </label>
                <div class="chat-toolbar__item chat-toolbar__item--grow">
                  <label class="chat-toolbar__select-label" for="chat-model-select">模型</label>
                  <select id="chat-model-select" v-model="selectedModel" class="chat-toolbar__select">
                    <option value="">默认模型</option>
                    <option v-for="m in models" :key="m" :value="m">{{ m }}</option>
                  </select>
                </div>
              </div>

              <section class="chat-shell" aria-label="对话窗口">
          <div class="chat-shell__head">
            <span class="chat-shell__head-title">当前会话</span>
            <span class="chat-shell__head-meta">流式输出 · SSE · 服务端记录</span>
          </div>

          <div ref="messagesContainer" class="chat-shell__messages">
            <div v-if="messages.length === 0" class="chat-empty">
              <p class="chat-empty__title">开始一段对话</p>
              <p class="chat-empty__desc">输入问题后，助手将逐字流式回复，并可在上方调整能力开关。</p>
              <ul class="chat-empty__badges" aria-label="能力标签">
                <li>讨论数据</li>
                <li>自然语言</li>
                <li>工具调用</li>
              </ul>
            </div>

            <div
              v-for="(msg, idx) in messages"
              :key="idx"
              class="chat-row"
              :class="msg.role === 'user' ? 'chat-row--user' : 'chat-row--assistant'"
            >
              <div
                class="chat-row__avatar"
                :class="{ 'chat-row__avatar--user-photo': msg.role === 'user' && userAvatarSrc }"
                aria-hidden="true"
              >
                <template v-if="msg.role === 'user'">
                  <img
                    v-if="userAvatarSrc"
                    class="chat-row__avatar-photo"
                    :src="userAvatarSrc"
                    alt=""
                  />
                  <span v-else class="chat-row__avatar-label">{{ userAvatarInitial }}</span>
                </template>
                <img v-else class="chat-row__avatar-img" :src="kamiuMascot" width="36" height="36" alt="" />
              </div>
              <div class="chat-row__bubble-wrap">
                <span class="chat-row__role">{{ msg.role === 'user' ? '我' : '教师助手' }}</span>
                <div
                  class="chat-bubble"
                  :class="msg.role === 'user' ? 'chat-bubble--user' : 'chat-bubble--assistant'"
                >
                  <template v-if="msg.role === 'assistant'">
                    <div v-if="msg.reasoning" class="chat-reasoning">
                      <span class="chat-reasoning__label">思考</span>
                      <span class="chat-reasoning__text">{{ msg.reasoning }}</span>
                    </div>
                    <div v-if="msg.execEvents?.length" class="chat-exec">
                      <div
                        v-for="(ev, i) in msg.execEvents"
                        :key="i"
                        class="chat-exec__line"
                      >
                        <span v-if="ev.type === 'exec'">{{ ev.name || '执行工具' }}</span>
                        <span v-else-if="ev.type === 'exec_result'">{{ ev.result || '完成' }}</span>
                      </div>
                    </div>
                    <div class="chat-bubble__content">
                      {{ msg.content }}
                      <span
                        v-if="msg.streaming"
                        class="chat-caret"
                        aria-hidden="true"
                      />
                    </div>
                  </template>
                  <div v-else class="chat-bubble__content">{{ msg.content }}</div>
                </div>
              </div>
            </div>
          </div>

          <form class="chat-composer" @submit.prevent="sendMessage">
            <input
              v-model="inputText"
              type="text"
              class="chat-composer__input"
              placeholder="输入问题，Enter 或点击发送…"
              :disabled="sending"
              autocomplete="off"
            />
            <button
              type="submit"
              class="chat-composer__send"
              :disabled="sending || !inputText.trim() || !currentSessionId"
            >
              {{ sending ? '发送中…' : '发送' }}
            </button>
          </form>
              </section>
            </div>
          </div>
        </template>
      </template>
    </div>
  </div>
</template>

<script>
import axios from 'axios'
import { kamiuMascot } from '@/assets/brandAssets.js'
import { resolveMediaUrl } from '@/utils/mediaUrl'

export default {
  name: 'TeacherSearch',
  data() {
    return {
      kamiuMascot,
      loading: true,
      userType: '',
      teacherId: '',
      avatarUrl: '',
      displayName: '',
      messages: [],
      inputText: '',
      sending: false,
      enableThinking: false,
      enableWebSearch: false,
      selectedModel: '',
      models: [],
      sessions: [],
      currentSessionId: null,
      sessionsLoading: false
    }
  },
  mounted() {
    this.fetchUser()
    this.fetchModels()
  },
  computed: {
    userAvatarSrc() {
      if (!this.avatarUrl) return ''
      return resolveMediaUrl(this.avatarUrl, process.env.VUE_APP_DJANGO_URL)
    },
    userAvatarInitial() {
      const n = (this.displayName || this.teacherId || '我').trim()
      return n ? n.charAt(0) : '我'
    }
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
        this.teacherId = data.username || ''
        this.avatarUrl = data.avatar_url || ''
        this.displayName = data.display_name || data.username || ''
        this.$store.commit('setLoginStatus', true)
      } catch (err) {
        if (err.response?.status === 401) {
          localStorage.removeItem('accessToken')
          localStorage.removeItem('refreshToken')
          this.$router.push('/login')
        }
      } finally {
        this.loading = false
        if (this.userType === 'teacher') {
          await this.initChatSessions()
        }
      }
    },
    async fetchModels() {
      try {
        const { data } = await axios.get('/api/agent/models')
        this.models = data.models || []
      } catch {
        this.models = []
      }
    },
    formatSessionTime(iso) {
      if (!iso) return ''
      try {
        const d = new Date(iso)
        return `${d.getMonth() + 1}/${d.getDate()} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
      } catch {
        return ''
      }
    },
    mapApiMessageToUi(m) {
      if (m.role === 'assistant') {
        const meta = m.metadata || {}
        return {
          role: 'assistant',
          content: m.content || '',
          reasoning: meta.reasoning || '',
          execEvents: meta.exec_events || [],
          streaming: false
        }
      }
      return { role: m.role, content: m.content || '' }
    },
    async initChatSessions() {
      this.sessionsLoading = true
      try {
        const { data } = await axios.get('/api/agent/sessions/')
        const list = Array.isArray(data) ? data : data.results || []
        this.sessions = list
        if (this.sessions.length === 0) {
          await this.createNewSession()
        } else {
          const first = this.sessions[0].id
          if (!this.currentSessionId || !this.sessions.some(s => s.id === this.currentSessionId)) {
            this.currentSessionId = first
          }
          await this.loadSessionMessages(this.currentSessionId)
        }
      } catch (e) {
        console.warn('加载会话失败', e)
        this.sessions = []
        await this.createNewSession()
      } finally {
        this.sessionsLoading = false
      }
    },
    async refreshSessionsList() {
      try {
        const { data } = await axios.get('/api/agent/sessions/')
        this.sessions = Array.isArray(data) ? data : data.results || []
      } catch {
        /* ignore */
      }
    },
    async createNewSession() {
      const { data } = await axios.post('/api/agent/sessions/', { title: '新对话' })
      this.sessions = [data, ...this.sessions.filter(s => s.id !== data.id)]
      this.currentSessionId = data.id
      this.messages = []
    },
    async onNewSession() {
      if (this.sending) return
      try {
        await this.createNewSession()
      } catch (e) {
        console.warn('新建会话失败', e)
      }
    },
    async selectSession(id) {
      if (this.sending || id === this.currentSessionId) return
      this.currentSessionId = id
      await this.loadSessionMessages(id)
    },
    async loadSessionMessages(sessionId) {
      if (!sessionId) return
      try {
        const { data } = await axios.get(`/api/agent/sessions/${sessionId}/messages/`)
        this.messages = (data || []).map(m => this.mapApiMessageToUi(m))
        this.$nextTick(() => this.scrollToBottom())
      } catch {
        this.messages = []
      }
    },
    async sendMessage() {
      const text = this.inputText.trim()
      if (!text || this.sending || !this.currentSessionId) return
      this.inputText = ''
      this.messages.push({ role: 'user', content: text })
      const assistantIdx = this.messages.length
      this.messages.push({
        role: 'assistant',
        content: '',
        reasoning: '',
        execEvents: [],
        streaming: true
      })
      this.sending = true
      this.$nextTick(() => this.scrollToBottom())

      const body = {
        session_id: this.currentSessionId,
        message: text,
        teacher_id: this.teacherId,
        enable_thinking: this.enableThinking,
        enable_web_search: this.enableWebSearch,
        model: this.selectedModel || null
      }

      const token = localStorage.getItem('accessToken')
      const headers = { 'Content-Type': 'application/json' }
      if (token) headers.Authorization = 'JWT ' + token

      try {
        const res = await fetch('/api/agent/chat/stream', {
          method: 'POST',
          headers,
          body: JSON.stringify(body)
        })
        if (!res.ok) {
          let errMsg = res.statusText || '请求失败'
          try {
            const j = await res.json()
            if (j.error) errMsg = j.error
          } catch (_) {
            /* not json */
          }
          throw new Error(errMsg)
        }
        const reader = res.body.getReader()
        const decoder = new TextDecoder()
        let buffer = ''
        while (true) {
          const { done, value } = await reader.read()
          if (done) break
          buffer += decoder.decode(value, { stream: true })
          const events = buffer.split('\n\n')
          buffer = events.pop() || ''
          for (const eventText of events) {
            const eventLines = eventText.split('\n')
            const dataLine = eventLines.find(line => line.startsWith('data:'))
            if (!dataLine) continue
            const payload = dataLine.slice(5).trim()
            if (!payload) continue
            try {
              const json = JSON.parse(payload)
              const cur = this.messages[assistantIdx]
              if (!cur || cur.role !== 'assistant') continue
              if (json.type === 'content') {
                const next = {
                  ...cur,
                  content: (cur.content || '') + (json.content || '')
                }
                this.messages.splice(assistantIdx, 1, next)
                this.$nextTick(() => this.scrollToBottom())
              } else if (json.type === 'reasoning') {
                this.messages.splice(assistantIdx, 1, {
                  ...cur,
                  reasoning: (cur.reasoning || '') + (json.content || '')
                })
              } else if (json.type === 'exec' || json.type === 'exec_result') {
                const evs = [...(cur.execEvents || []), { type: json.type, ...json }]
                this.messages.splice(assistantIdx, 1, { ...cur, execEvents: evs })
              } else if (json.type === 'done') {
                this.messages.splice(assistantIdx, 1, { ...cur, streaming: false })
              }
            } catch (_) {
              // 忽略单个坏事件
            }
          }
        }
        const last = this.messages[assistantIdx]
        if (last && last.role === 'assistant') {
          this.messages.splice(assistantIdx, 1, { ...last, streaming: false })
        }
      } catch (err) {
        const cur = this.messages[assistantIdx]
        if (cur && cur.role === 'assistant') {
          this.messages.splice(assistantIdx, 1, {
            ...cur,
            content: '请求出错：' + (err.message || '未知错误'),
            streaming: false
          })
        }
      } finally {
        this.sending = false
        this.refreshSessionsList()
      }
    },
    scrollToBottom() {
      this.$nextTick(() => {
        const el = this.$refs.messagesContainer
        if (el) el.scrollTop = el.scrollHeight
      })
    }
  }
}
</script>

<style scoped>
.chat-page {
  min-height: 100%;
  font-family: 'Noto Sans SC', system-ui, sans-serif;
  background: linear-gradient(180deg, #eef1f6 0%, #f8fafc 40%, #f1f5f9 100%);
}

.chat-page__inner {
  max-width: 88rem;
  margin: 0 auto;
  padding: clamp(1rem, 3vw, 1.75rem) clamp(1rem, 3vw, 2rem) 2.5rem;
}

.chat-layout {
  display: grid;
  grid-template-columns: 1fr;
  gap: 1rem;
  align-items: stretch;
}
@media (min-width: 900px) {
  .chat-layout {
    grid-template-columns: 15rem minmax(0, 1fr);
    gap: 1.15rem;
  }
}

.chat-sidebar {
  border-radius: 1rem;
  border: 1px solid rgba(15, 23, 42, 0.08);
  background: linear-gradient(165deg, #ffffff 0%, #f8fafc 100%);
  box-shadow: 0 4px 6px -1px rgba(15, 23, 42, 0.05);
  padding: 0.75rem;
  max-height: min(70vh, 560px);
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.chat-new-btn {
  width: 100%;
  padding: 0.55rem 0.75rem;
  margin-bottom: 0.65rem;
  font-size: 0.8125rem;
  font-weight: 700;
  color: #fff;
  border: none;
  border-radius: 0.65rem;
  cursor: pointer;
  background: linear-gradient(145deg, #5b21b6 0%, #7c3aed 100%);
  box-shadow: 0 4px 12px rgba(91, 33, 182, 0.22);
}
.chat-new-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.chat-session-list {
  list-style: none;
  margin: 0;
  padding: 0;
  overflow-y: auto;
  flex: 1;
  min-height: 0;
}

.chat-session-item {
  margin-bottom: 0.35rem;
}

.chat-session-item__btn {
  width: 100%;
  text-align: left;
  padding: 0.5rem 0.55rem;
  border-radius: 0.5rem;
  border: 1px solid transparent;
  background: transparent;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  transition: background 0.15s ease, border-color 0.15s ease;
}
.chat-session-item__btn:hover {
  background: rgba(124, 58, 237, 0.06);
}
.chat-session-item--active .chat-session-item__btn {
  background: rgba(124, 58, 237, 0.12);
  border-color: rgba(124, 58, 237, 0.25);
}

.chat-session-item__title {
  font-size: 0.8125rem;
  font-weight: 700;
  color: #0f172a;
  line-height: 1.3;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.chat-session-item__time {
  font-size: 0.6875rem;
  color: #94a3b8;
  font-weight: 600;
}

.chat-main {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.chat-panel--compact {
  padding: 1rem;
  margin-bottom: 0.75rem;
}

.chat-back {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  font-size: 0.875rem;
  font-weight: 600;
  color: #64748b;
  text-decoration: none;
  margin-bottom: 1.25rem;
  transition: color 0.2s ease;
}
.chat-back:hover {
  color: #5b21b6;
}
.chat-back__icon {
  font-size: 1rem;
  opacity: 0.85;
}

.chat-page__intro {
  display: flex;
  align-items: flex-start;
  gap: 1rem;
  margin-bottom: 1.5rem;
}

.chat-page__rule {
  width: 4px;
  flex-shrink: 0;
  min-height: 4.5rem;
  border-radius: 9999px;
  background: linear-gradient(180deg, #5b21b6 0%, #7c3aed 45%, #a78bfa 100%);
  box-shadow: 0 4px 14px rgba(91, 33, 182, 0.35);
}

.chat-page__eyebrow {
  font-size: 0.6875rem;
  font-weight: 700;
  letter-spacing: 0.22em;
  text-transform: uppercase;
  color: #7c3aed;
  margin: 0 0 0.5rem;
}

.chat-page__title {
  font-size: clamp(1.5rem, 2.8vw, 2rem);
  font-weight: 800;
  color: #020617;
  letter-spacing: -0.03em;
  margin: 0 0 0.45rem;
  line-height: 1.2;
}

.chat-page__lead {
  font-size: clamp(0.875rem, 1.4vw, 1rem);
  color: #475569;
  line-height: 1.6;
  max-width: 42rem;
  margin: 0;
}

/* 教师欢迎条：对齐 home-welcome-panel 教师紫系 */
.chat-welcome {
  display: flex;
  align-items: flex-start;
  gap: 1rem;
  padding: 1.15rem 1.25rem;
  margin-bottom: 1.15rem;
  border-radius: 1.125rem;
  border: 1px solid rgba(124, 58, 237, 0.22);
  background:
    radial-gradient(ellipse 80% 80% at 0% 0%, rgba(167, 139, 250, 0.2) 0%, transparent 55%),
    linear-gradient(165deg, #fdfcff 0%, #faf5ff 40%, #ffffff 100%);
  box-shadow:
    0 4px 6px -1px rgba(67, 56, 202, 0.07),
    0 16px 36px -14px rgba(49, 46, 129, 0.12);
}

.chat-welcome__mascot-wrap {
  flex-shrink: 0;
  width: 3.25rem;
  height: 3.25rem;
  border-radius: 1rem;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(145deg, #fff 0%, rgba(255, 255, 255, 0.88) 100%);
  box-shadow:
    0 0 0 1px rgba(124, 58, 237, 0.15),
    0 8px 22px rgba(91, 33, 182, 0.1);
}

.chat-welcome__mascot {
  width: 2.5rem;
  height: 2.5rem;
  object-fit: contain;
}

.chat-welcome__pill {
  display: inline-block;
  font-size: 0.625rem;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: #5b21b6;
  background: linear-gradient(145deg, rgba(237, 233, 254, 0.95) 0%, rgba(221, 214, 254, 0.65) 100%);
  border: 1px solid rgba(124, 58, 237, 0.25);
  padding: 0.3rem 0.65rem;
  border-radius: 9999px;
  margin-bottom: 0.45rem;
}

.chat-welcome__hint {
  margin: 0;
  font-size: 0.8125rem;
  line-height: 1.65;
  color: #475569;
  padding: 0.55rem 0.75rem;
  border-radius: 0.65rem;
  border-left: 3px solid #7c3aed;
  background: rgba(255, 255, 255, 0.72);
  border-top: 1px solid rgba(15, 23, 42, 0.05);
  border-right: 1px solid rgba(15, 23, 42, 0.05);
  border-bottom: 1px solid rgba(15, 23, 42, 0.05);
}

.chat-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem 1.25rem;
  padding: 0.9rem 1.15rem;
  margin-bottom: 1rem;
  border-radius: 1rem;
  border: 1px solid rgba(15, 23, 42, 0.08);
  background: linear-gradient(165deg, #ffffff 0%, #f8fafc 100%);
  box-shadow: 0 4px 6px -1px rgba(15, 23, 42, 0.05);
}

.chat-toolbar__item {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  font-size: 0.8125rem;
  font-weight: 600;
  color: #334155;
  cursor: pointer;
  user-select: none;
}

.chat-toolbar__item--grow {
  flex: 1;
  min-width: 10rem;
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.chat-toolbar__check {
  width: 1rem;
  height: 1rem;
  accent-color: #7c3aed;
  cursor: pointer;
}

.chat-toolbar__select-label {
  font-size: 0.75rem;
  font-weight: 700;
  color: #64748b;
  text-transform: uppercase;
  letter-spacing: 0.06em;
}

.chat-toolbar__select {
  flex: 1;
  max-width: 16rem;
  padding: 0.45rem 0.65rem;
  font-size: 0.8125rem;
  font-weight: 600;
  color: #0f172a;
  border-radius: 0.5rem;
  border: 1px solid rgba(15, 23, 42, 0.12);
  background: #fff;
  box-shadow: inset 0 1px 2px rgba(15, 23, 42, 0.04);
}
.chat-toolbar__select:focus {
  outline: none;
  border-color: rgba(124, 58, 237, 0.45);
  box-shadow: 0 0 0 3px rgba(124, 58, 237, 0.15);
}

/* 主对话壳：对齐 entry-card--grand 级阴影 */
.chat-shell {
  display: flex;
  flex-direction: column;
  min-height: min(72vh, 640px);
  border-radius: 1.125rem;
  border: 1px solid rgba(15, 23, 42, 0.08);
  background: #fff;
  box-shadow:
    0 4px 6px -1px rgba(15, 23, 42, 0.06),
    0 18px 38px -14px rgba(15, 23, 42, 0.12);
  overflow: hidden;
}

.chat-shell__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 0.5rem;
  padding: 0.85rem 1.25rem;
  border-bottom: 1px solid rgba(15, 23, 42, 0.06);
  background: linear-gradient(180deg, #fafafa 0%, #ffffff 100%);
}

.chat-shell__head-title {
  font-size: 0.8125rem;
  font-weight: 800;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #0f172a;
}

.chat-shell__head-meta {
  font-size: 0.75rem;
  font-weight: 600;
  color: #94a3b8;
}

.chat-shell__messages {
  flex: 1;
  overflow-y: auto;
  padding: 1.25rem 1.15rem;
  background:
    linear-gradient(180deg, #f8fafc 0%, #f1f5f9 100%);
  min-height: 280px;
}

.chat-empty {
  text-align: center;
  padding: 2.5rem 1rem 2rem;
  max-width: 26rem;
  margin: 0 auto;
}

.chat-empty__title {
  font-size: 1.05rem;
  font-weight: 800;
  color: #0f172a;
  margin: 0 0 0.5rem;
  letter-spacing: -0.02em;
}

.chat-empty__desc {
  font-size: 0.875rem;
  color: #64748b;
  line-height: 1.6;
  margin: 0 0 1.25rem;
}

.chat-empty__badges {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 0.5rem;
}

.chat-empty__badges li {
  font-size: 0.75rem;
  font-weight: 600;
  padding: 0.4rem 0.85rem;
  border-radius: 9999px;
  background: rgba(255, 255, 255, 0.85);
  border: 1px solid rgba(15, 23, 42, 0.08);
  color: #475569;
}

.chat-row {
  display: flex;
  gap: 0.65rem;
  margin-bottom: 1.25rem;
  align-items: flex-start;
}

.chat-row--user {
  flex-direction: row-reverse;
}

.chat-row__avatar {
  flex-shrink: 0;
  width: 2.25rem;
  height: 2.25rem;
  border-radius: 0.65rem;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.6875rem;
  font-weight: 800;
  color: #fff;
  background: linear-gradient(145deg, #6d28d9 0%, #7c3aed 100%);
  box-shadow: 0 4px 12px rgba(91, 33, 182, 0.25);
}

.chat-row--assistant .chat-row__avatar {
  background: #fff;
  border: 1px solid rgba(15, 23, 42, 0.08);
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.06);
}

.chat-row__avatar--user-photo {
  border-radius: 50%;
  background: #fff;
  border: 2px solid rgba(124, 58, 237, 0.35);
  box-shadow: 0 4px 14px rgba(91, 33, 182, 0.18);
  padding: 0;
  overflow: hidden;
}

.chat-row__avatar-photo {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.chat-row__avatar-img {
  width: 1.65rem;
  height: 1.65rem;
  object-fit: contain;
}

.chat-row__avatar-label {
  letter-spacing: 0.02em;
}

.chat-row__bubble-wrap {
  max-width: min(100%, 42rem);
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.chat-row--user .chat-row__bubble-wrap {
  align-items: flex-end;
}

.chat-row__role {
  font-size: 0.6875rem;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: #94a3b8;
  padding: 0 0.15rem;
}

.chat-bubble {
  border-radius: 1rem;
  padding: 0.85rem 1.05rem;
  line-height: 1.65;
  font-size: 0.9375rem;
}

.chat-bubble--user {
  background: linear-gradient(145deg, #5b21b6 0%, #7c3aed 55%, #8b5cf6 100%);
  color: #fafafa;
  box-shadow: 0 8px 24px rgba(91, 33, 182, 0.28);
  border: 1px solid rgba(255, 255, 255, 0.12);
}

.chat-bubble--assistant {
  background: #fff;
  color: #0f172a;
  border: 1px solid rgba(15, 23, 42, 0.08);
  box-shadow: 0 4px 14px rgba(15, 23, 42, 0.06);
}

.chat-bubble__content {
  white-space: pre-wrap;
  word-break: break-word;
}

.chat-reasoning {
  font-size: 0.75rem;
  color: #92400e;
  background: linear-gradient(180deg, #fffbeb 0%, #fef3c7 100%);
  border: 1px solid rgba(245, 158, 11, 0.25);
  border-radius: 0.65rem;
  padding: 0.55rem 0.65rem;
  margin-bottom: 0.65rem;
}

.chat-reasoning__label {
  font-weight: 800;
  margin-right: 0.35rem;
}

.chat-reasoning__text {
  white-space: pre-wrap;
}

.chat-exec {
  margin-bottom: 0.55rem;
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}

.chat-exec__line {
  font-size: 0.6875rem;
  font-weight: 600;
  color: #475569;
  padding: 0.35rem 0.5rem;
  border-radius: 0.45rem;
  background: #f1f5f9;
  border: 1px solid rgba(15, 23, 42, 0.06);
}

.chat-caret {
  display: inline-block;
  width: 2px;
  height: 1em;
  margin-left: 2px;
  vertical-align: text-bottom;
  background: #7c3aed;
  animation: chat-caret-pulse 1s ease-in-out infinite;
}

@keyframes chat-caret-pulse {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.25;
  }
}

@media (prefers-reduced-motion: reduce) {
  .chat-caret {
    animation: none;
    opacity: 0.85;
  }
}

.chat-composer {
  display: flex;
  gap: 0.65rem;
  padding: 1rem 1.15rem;
  border-top: 1px solid rgba(15, 23, 42, 0.06);
  background: linear-gradient(180deg, #fafafa 0%, #ffffff 100%);
}

.chat-composer__input {
  flex: 1;
  min-width: 0;
  padding: 0.75rem 1rem;
  font-size: 0.9375rem;
  border-radius: 0.75rem;
  border: 1px solid rgba(15, 23, 42, 0.1);
  background: #fff;
  color: #0f172a;
  box-shadow: inset 0 1px 2px rgba(15, 23, 42, 0.04);
}
.chat-composer__input::placeholder {
  color: #94a3b8;
}
.chat-composer__input:focus {
  outline: none;
  border-color: rgba(124, 58, 237, 0.45);
  box-shadow: 0 0 0 3px rgba(124, 58, 237, 0.12);
}
.chat-composer__input:disabled {
  background: #f1f5f9;
  cursor: not-allowed;
}

.chat-composer__send {
  flex-shrink: 0;
  padding: 0.75rem 1.35rem;
  font-size: 0.875rem;
  font-weight: 700;
  letter-spacing: 0.02em;
  color: #fff;
  border: none;
  border-radius: 0.75rem;
  cursor: pointer;
  background: linear-gradient(145deg, #5b21b6 0%, #7c3aed 100%);
  box-shadow: 0 6px 18px rgba(91, 33, 182, 0.3);
  transition: transform 0.15s ease, box-shadow 0.15s ease, opacity 0.15s ease;
}
.chat-composer__send:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 10px 26px rgba(91, 33, 182, 0.35);
}
.chat-composer__send:disabled {
  opacity: 0.45;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
}

.chat-panel {
  border-radius: 1.125rem;
  border: 1px solid rgba(15, 23, 42, 0.08);
  background: #fff;
  box-shadow: 0 4px 6px -1px rgba(15, 23, 42, 0.06);
  padding: 2rem 1.5rem;
}

.chat-panel--muted {
  color: #64748b;
  font-size: 0.9375rem;
}

.chat-panel--center {
  text-align: center;
}

.chat-muted {
  margin: 0 0 0.75rem;
}

.chat-link {
  display: inline-block;
  font-weight: 700;
  color: #7c3aed;
  text-decoration: none;
}
.chat-link:hover {
  text-decoration: underline;
}
</style>
