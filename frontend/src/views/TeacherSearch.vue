<template>
  <div class="chat-page">
    <div class="chat-page__inner">
      <router-link to="/" class="chat-back">
        <span class="chat-back__icon" aria-hidden="true">←</span>
        <span>返回工作台</span>
      </router-link>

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

        <div v-else class="chat-app" aria-label="教师助手对话">
          <aside class="chat-side" aria-label="会话列表">
            <div class="chat-side__brand">
              <img class="chat-side__logo" :src="kamiuMascot" width="32" height="32" alt="" />
              <span class="chat-side__brand-text">咖缪教师助手</span>
            </div>
            <button
              type="button"
              class="chat-side__new"
              :disabled="sending"
              @click="onNewSession"
            >
              <span class="chat-side__new-icon" aria-hidden="true">+</span>
              新对话
            </button>
            <ul class="chat-side__list">
              <li
                v-for="s in sessions"
                :key="s.id"
                class="chat-side__item"
                :class="{ 'chat-side__item--active': s.id === currentSessionId }"
              >
                <div v-if="renamingSessionId === s.id" class="chat-side__edit">
                  <input
                    :id="'chat-rename-input-' + s.id"
                    v-model="renameDraft"
                    type="text"
                    class="chat-side__edit-input"
                    maxlength="200"
                    :disabled="renameSaving"
                    @keydown.enter.prevent="commitRenameSession"
                    @keydown.esc.prevent="cancelRenameSession"
                  />
                  <div class="chat-side__edit-row">
                    <button type="button" class="chat-side__edit-btn" :disabled="renameSaving" @click="commitRenameSession">
                      保存
                    </button>
                    <button
                      type="button"
                      class="chat-side__edit-btn chat-side__edit-btn--ghost"
                      :disabled="renameSaving"
                      @click="cancelRenameSession"
                    >
                      取消
                    </button>
                  </div>
                </div>
                <div v-else class="chat-side__item-row">
                  <button type="button" class="chat-side__item-main" @click="selectSession(s.id)">
                    <span class="chat-side__item-title">{{ s.title || '新对话' }}</span>
                    <span class="chat-side__item-time">{{ formatSessionTime(s.updated_at) }}</span>
                  </button>
                  <details class="chat-side__more" @click.stop>
                    <summary class="chat-side__more-btn" title="更多">⋯</summary>
                    <div class="chat-side__more-menu">
                      <button
                        type="button"
                        class="chat-side__more-item"
                        :disabled="sending"
                        @click="openRenameFromMenu(s, $event)"
                      >
                        重命名
                      </button>
                    </div>
                  </details>
                </div>
              </li>
            </ul>
          </aside>

          <main class="chat-stage">
            <header class="chat-stage__header">
              <label class="chat-model-select">
                <span class="chat-model-select__label">{{ modelDisplayName }}</span>
                <span class="chat-model-select__chevron" aria-hidden="true">▾</span>
                <select
                  id="chat-model-select"
                  v-model="selectedModel"
                  class="chat-model-select__native"
                  aria-label="选择模型"
                >
                  <option value="">默认模型</option>
                  <option v-for="m in models" :key="m" :value="m">{{ m }}</option>
                </select>
              </label>
              <span class="chat-stage__hint">流式输出 · 服务端保存记录</span>
            </header>

            <div ref="messagesContainer" class="chat-stage__messages">
              <div v-if="messages.length === 0" class="chat-empty">
                <p class="chat-empty__title">向助手提问</p>
                <p class="chat-empty__desc">
                  支持讨论数据检索与教学场景问答；输入框下方可开启思考链与联网搜索。
                </p>
                <ul class="chat-empty__tags" aria-label="能力">
                  <li>讨论数据</li>
                  <li>自然语言</li>
                  <li>工具调用</li>
                </ul>
              </div>

              <article
                v-for="(msg, idx) in messages"
                :key="idx"
                class="chat-msg"
                :class="msg.role === 'user' ? 'chat-msg--user' : 'chat-msg--assistant'"
              >
                <div
                  class="chat-msg__avatar"
                  :class="{ 'chat-msg__avatar--photo': msg.role === 'user' && userAvatarSrc }"
                  aria-hidden="true"
                >
                  <template v-if="msg.role === 'user'">
                    <img v-if="userAvatarSrc" class="chat-msg__avatar-img" :src="userAvatarSrc" alt="" />
                    <span v-else class="chat-msg__avatar-letter">{{ userAvatarInitial }}</span>
                  </template>
                  <img v-else class="chat-msg__avatar-img chat-msg__avatar-img--bot" :src="kamiuMascot" alt="" />
                </div>
                <div class="chat-msg__body">
                  <div class="chat-msg__meta">{{ msg.role === 'user' ? '我' : '教师助手' }}</div>
                  <div
                    class="chat-msg__card"
                    :class="msg.role === 'user' ? 'chat-msg__card--user' : 'chat-msg__card--bot'"
                  >
                    <template v-if="msg.role === 'assistant'">
                      <div v-if="msg.reasoning" class="chat-reasoning">
                        <span class="chat-reasoning__label">思考</span>
                        <span class="chat-reasoning__text">{{ msg.reasoning }}</span>
                      </div>
                      <div v-if="msg.execEvents?.length" class="chat-exec">
                        <div v-for="(ev, i) in msg.execEvents" :key="i" class="chat-exec__line">
                          <span v-if="ev.type === 'exec'">{{ ev.name || '执行工具' }}</span>
                          <span v-else-if="ev.type === 'exec_result'">{{ ev.result || '完成' }}</span>
                        </div>
                      </div>
                      <div class="chat-msg__md">
                        <div
                          class="chat-msg__text chat-msg__text--md"
                          v-html="assistantMarkdownHtml(msg.content, msg.streaming)"
                        />
                        <span v-if="msg.streaming" class="chat-caret chat-caret--after-md" aria-hidden="true" />
                      </div>
                      <div
                        v-if="msg.content && !msg.streaming"
                        class="chat-msg__actions"
                      >
                        <button type="button" class="chat-msg__action" @click="copyMessage(msg.content)">
                          复制
                        </button>
                      </div>
                    </template>
                    <div v-else class="chat-msg__text">{{ msg.content }}</div>
                  </div>
                </div>
              </article>
            </div>

            <div class="chat-stage__footer">
              <p v-if="sessionError" class="chat-footer__error" role="alert">{{ sessionError }}</p>
              <form class="chat-composer-card" @submit.prevent="sendMessage">
                <textarea
                  v-model="inputText"
                  class="chat-composer-card__field"
                  rows="1"
                  placeholder="向教师助手提问…"
                  :disabled="sending"
                  autocomplete="off"
                  @keydown.enter.exact.prevent="onComposerEnter"
                />
                <div class="chat-composer-card__bar">
                  <div class="chat-composer-card__modes">
                    <button
                      type="button"
                      class="chat-mode-chip"
                      :class="{ 'chat-mode-chip--on': enableThinking }"
                      @click="enableThinking = !enableThinking"
                    >
                      思考模式
                    </button>
                    <button
                      type="button"
                      class="chat-mode-chip"
                      :class="{ 'chat-mode-chip--on': enableWebSearch }"
                      @click="enableWebSearch = !enableWebSearch"
                    >
                      联网搜索
                    </button>
                  </div>
                  <button
                    type="submit"
                    class="chat-send-round"
                    :disabled="sending || !inputText.trim()"
                    :title="sending ? '发送中' : '发送'"
                    aria-label="发送"
                  >
                    <span class="chat-send-round__icon" aria-hidden="true">↑</span>
                  </button>
                </div>
              </form>
            </div>
          </main>
        </div>
      </template>
    </div>
  </div>
</template>

<script>
import axios from 'axios'
import { kamiuMascot } from '@/assets/brandAssets.js'
import { resolveMediaUrl } from '@/utils/mediaUrl'
import { renderAssistantMarkdown as markdownToAssistantHtml } from '@/utils/streamMarkdown'

/** 记住上次打开的会话，刷新后恢复（与 ChatGPT 等行为一致；数据仍在服务端） */
const TEACHER_CHAT_LAST_SESSION_KEY = 'hmxy_teacher_chat_session_id'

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
      sessionsLoading: false,
      sessionError: '',
      renamingSessionId: null,
      renameDraft: '',
      renameSaving: false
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
    },
    modelDisplayName() {
      if (this.selectedModel) return this.selectedModel
      return '默认模型'
    }
  },
  watch: {
    currentSessionId(id) {
      if (!id) return
      try {
        localStorage.setItem(TEACHER_CHAT_LAST_SESSION_KEY, String(id))
      } catch (_) {
        /* ignore quota / private mode */
      }
    }
  },
  methods: {
    syncChatJwtHeader() {
      const token = localStorage.getItem('accessToken')
      if (token) {
        axios.defaults.headers.common.Authorization = 'JWT ' + token
      }
    },
    openRenameFromMenu(s, e) {
      const root = e?.currentTarget?.closest('details')
      if (root) root.open = false
      this.startRenameSession(s)
    },
    copyMessage(text) {
      const t = (text || '').trim()
      if (!t || !navigator.clipboard?.writeText) return
      navigator.clipboard.writeText(t).catch(() => {})
    },
    onComposerEnter() {
      if (!this.sending && this.inputText.trim()) this.sendMessage()
    },
    assistantMarkdownHtml(content, streaming) {
      return markdownToAssistantHtml(content, !!streaming)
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
          this.syncChatJwtHeader()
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
      this.syncChatJwtHeader()
      try {
        const { data } = await axios.get('/api/chat/sessions/')
        const list = Array.isArray(data) ? data : data.results || []
        this.sessions = list
        if (this.sessions.length === 0) {
          try {
            await this.createNewSession()
          } catch (e) {
            const d = e.response?.data
            let msg = d?.detail || d?.error || e.message || '无法新建会话'
            if (typeof msg === 'object') msg = JSON.stringify(msg)
            this.sessionError = String(msg)
          }
        } else {
          let remembered = null
          try {
            remembered = localStorage.getItem(TEACHER_CHAT_LAST_SESSION_KEY)
          } catch (_) {
            remembered = null
          }
          const inList = remembered && this.sessions.some(s => String(s.id) === String(remembered))
          const pick = inList ? String(remembered) : this.sessions[0].id
          if (!this.currentSessionId || !this.sessions.some(s => String(s.id) === String(this.currentSessionId))) {
            this.currentSessionId = pick
          }
          await this.loadSessionMessages(this.currentSessionId)
        }
      } catch (e) {
        console.warn('加载会话失败', e)
        const d = e.response?.data
        let msg =
          (typeof d === 'string' && d) ||
          d?.detail ||
          d?.error ||
          (Array.isArray(d?.detail) && d.detail[0]) ||
          e.message ||
          '无法加载历史会话列表。对话已保存在服务器，请检查网络后刷新重试。'
        if (typeof msg === 'object') msg = JSON.stringify(msg)
        this.sessionError = String(msg)
        // 列表失败时不要自动新建会话，否则会只显示空对话，掩盖库里已有历史
        this.sessions = []
        this.messages = []
        this.currentSessionId = null
      } finally {
        this.sessionsLoading = false
      }
    },
    async refreshSessionsList() {
      this.syncChatJwtHeader()
      try {
        const { data } = await axios.get('/api/chat/sessions/')
        this.sessions = Array.isArray(data) ? data : data.results || []
      } catch {
        /* ignore */
      }
    },
    async createNewSession() {
      this.sessionError = ''
      this.syncChatJwtHeader()
      const { data } = await axios.post('/api/chat/sessions/', { title: '新对话' })
      this.sessions = [data, ...this.sessions.filter(s => s.id !== data.id)]
      this.currentSessionId = data.id
      this.messages = []
    },
    /** 发送前保证有会话；失败时写入 sessionError 供界面提示 */
    async ensureSessionBeforeSend() {
      if (this.currentSessionId) {
        this.sessionError = ''
        return true
      }
      try {
        await this.createNewSession()
        return true
      } catch (e) {
        const d = e.response?.data
        let msg =
          (typeof d === 'string' && d) ||
          d?.detail ||
          d?.error ||
          (Array.isArray(d?.detail) && d.detail[0]) ||
          e.message ||
          '无法创建会话，请检查网络或稍后重试'
        if (typeof msg === 'object') msg = JSON.stringify(msg)
        this.sessionError = String(msg)
        return false
      }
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
      if (this.renamingSessionId) return
      this.currentSessionId = id
      await this.loadSessionMessages(id)
    },
    startRenameSession(s) {
      if (this.sending || !s?.id) return
      this.renamingSessionId = s.id
      this.renameDraft = (s.title || '新对话').trim() || '新对话'
      this.$nextTick(() => {
        const el = document.getElementById(`chat-rename-input-${s.id}`)
        if (el) {
          el.focus()
          el.select()
        }
      })
    },
    cancelRenameSession() {
      this.renamingSessionId = null
      this.renameDraft = ''
      this.renameSaving = false
    },
    async commitRenameSession() {
      const id = this.renamingSessionId
      if (!id || this.renameSaving) return
      const title = (this.renameDraft || '').trim() || '新对话'
      this.renameSaving = true
      try {
        this.syncChatJwtHeader()
        const { data } = await axios.patch(`/api/chat/sessions/${id}/`, { title })
        const idx = this.sessions.findIndex(x => x.id === id)
        if (idx >= 0) {
          this.sessions.splice(idx, 1, { ...this.sessions[idx], ...data })
        }
        this.sessionError = ''
        this.cancelRenameSession()
      } catch (e) {
        console.warn('重命名失败', e)
        const d = e.response?.data
        let msg = d?.detail || d?.error || e.message || '重命名失败'
        if (typeof msg === 'object') msg = JSON.stringify(msg)
        this.sessionError = String(msg)
      } finally {
        this.renameSaving = false
      }
    },
    async loadSessionMessages(sessionId) {
      if (!sessionId) return
      this.syncChatJwtHeader()
      try {
        const { data } = await axios.get(`/api/chat/sessions/${sessionId}/messages/`)
        this.messages = (data || []).map(m => this.mapApiMessageToUi(m))
        this.sessionError = ''
        this.$nextTick(() => this.scrollToBottom())
      } catch (e) {
        console.warn('加载消息失败', e)
        const d = e.response?.data
        let msg =
          d?.detail ||
          d?.error ||
          (typeof d === 'string' && d) ||
          e.message ||
          '无法加载该会话消息（记录仍在服务器，可稍后重试或切换会话）'
        if (typeof msg === 'object') msg = JSON.stringify(msg)
        this.sessionError = String(msg)
        this.messages = []
      }
    },
    async sendMessage() {
      const text = this.inputText.trim()
      if (!text || this.sending) return
      if (!(await this.ensureSessionBeforeSend())) return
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
  min-height: 100dvh;
  font-family:
    'Noto Sans SC',
    'PingFang SC',
    'Microsoft YaHei',
    system-ui,
    sans-serif;
  background: #f4f4f5;
  color: #1a1a1a;
}

.chat-page__inner {
  max-width: 100%;
  margin: 0 auto;
  padding: 0.75rem 1rem 1rem;
  box-sizing: border-box;
}

@media (min-width: 768px) {
  .chat-page__inner {
    padding: 1rem 1.25rem 1.25rem;
  }
}

.chat-back {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.8125rem;
  font-weight: 500;
  color: #6b7280;
  text-decoration: none;
  margin-bottom: 0.75rem;
}
.chat-back:hover {
  color: #111827;
}
.chat-back__icon {
  font-size: 0.95rem;
}

/* —— 主应用：侧栏 + 对话区 —— */
.chat-app {
  display: flex;
  flex-direction: column;
  gap: 0;
  min-height: calc(100dvh - 3.5rem);
  max-height: calc(100dvh - 3.5rem);
  border-radius: 12px;
  border: 1px solid #e5e7eb;
  background: #fff;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.06);
  overflow: hidden;
}

@media (min-width: 900px) {
  .chat-app {
    flex-direction: row;
    max-width: 88rem;
    margin: 0 auto;
  }
}

.chat-side {
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
  border-bottom: 1px solid #e5e7eb;
  background: #fafafa;
  padding: 0.75rem 0.65rem;
  max-height: 38vh;
}

@media (min-width: 900px) {
  .chat-side {
    width: 15.5rem;
    max-height: none;
    border-bottom: none;
    border-right: 1px solid #e5e7eb;
    padding: 1rem 0.75rem;
  }
}

.chat-side__brand {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin-bottom: 0.85rem;
  padding: 0 0.25rem;
}

.chat-side__logo {
  width: 28px;
  height: 28px;
  object-fit: contain;
  border-radius: 8px;
}

.chat-side__brand-text {
  font-size: 0.9375rem;
  font-weight: 600;
  color: #111827;
  letter-spacing: -0.02em;
}

.chat-side__new {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.4rem;
  width: 100%;
  padding: 0.55rem 0.75rem;
  margin-bottom: 0.65rem;
  font-size: 0.875rem;
  font-weight: 500;
  color: #374151;
  background: #f3f4f6;
  border: 1px solid #e5e7eb;
  border-radius: 10px;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease;
}
.chat-side__new:hover:not(:disabled) {
  background: #e5e7eb;
  border-color: #d1d5db;
}
.chat-side__new:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.chat-side__new-icon {
  font-size: 1.15rem;
  font-weight: 300;
  line-height: 1;
  color: #6b7280;
}

.chat-side__list {
  list-style: none;
  margin: 0;
  padding: 0;
  overflow-y: auto;
  flex: 1;
  min-height: 0;
}

.chat-side__item {
  margin-bottom: 2px;
  border-radius: 8px;
}

.chat-side__item--active {
  background: #ececee;
}

.chat-side__item-row {
  display: flex;
  align-items: stretch;
  gap: 0;
  border-radius: 8px;
}

.chat-side__item-main {
  flex: 1;
  min-width: 0;
  text-align: left;
  padding: 0.5rem 0.45rem 0.5rem 0.55rem;
  border: none;
  background: transparent;
  cursor: pointer;
  border-radius: 8px 0 0 8px;
  display: flex;
  flex-direction: column;
  gap: 0.1rem;
}
.chat-side__item-main:hover {
  background: rgba(0, 0, 0, 0.03);
}
.chat-side__item--active .chat-side__item-main:hover {
  background: transparent;
}

.chat-side__item-title {
  font-size: 0.8125rem;
  font-weight: 500;
  color: #111827;
  line-height: 1.35;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.chat-side__item-time {
  font-size: 0.6875rem;
  color: #9ca3af;
}

.chat-side__more {
  position: relative;
  flex-shrink: 0;
}

.chat-side__more-btn {
  list-style: none;
  width: 2rem;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0.5rem 0;
  margin: 0;
  font-size: 1.1rem;
  line-height: 1;
  color: #9ca3af;
  cursor: pointer;
  border-radius: 0 8px 8px 0;
  user-select: none;
}
.chat-side__more-btn::-webkit-details-marker {
  display: none;
}
.chat-side__more-btn:hover {
  color: #4b5563;
  background: rgba(0, 0, 0, 0.04);
}

.chat-side__more-menu {
  position: absolute;
  right: 0;
  top: 100%;
  margin-top: 2px;
  min-width: 6.5rem;
  padding: 0.25rem 0;
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.08);
  z-index: 20;
}

.chat-side__more-item {
  display: block;
  width: 100%;
  padding: 0.45rem 0.75rem;
  font-size: 0.8125rem;
  text-align: left;
  border: none;
  background: transparent;
  color: #374151;
  cursor: pointer;
}
.chat-side__more-item:hover:not(:disabled) {
  background: #f3f4f6;
}
.chat-side__more-item:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.chat-side__edit {
  padding: 0.4rem;
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
}

.chat-side__edit-input {
  width: 100%;
  box-sizing: border-box;
  padding: 0.4rem 0.5rem;
  font-size: 0.8125rem;
  border: 1px solid #d1d5db;
  border-radius: 6px;
  outline: none;
}
.chat-side__edit-input:focus {
  border-color: #3b82f6;
  box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.15);
}

.chat-side__edit-row {
  display: flex;
  gap: 0.35rem;
  margin-top: 0.4rem;
}

.chat-side__edit-btn {
  flex: 1;
  padding: 0.3rem 0.5rem;
  font-size: 0.75rem;
  font-weight: 500;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  background: #2563eb;
  color: #fff;
}
.chat-side__edit-btn:disabled {
  opacity: 0.5;
}
.chat-side__edit-btn--ghost {
  background: #f3f4f6;
  color: #4b5563;
}

/* —— 主舞台 —— */
.chat-stage {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  background: #fff;
  min-height: 0;
}

.chat-stage__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 0.5rem;
  padding: 0.65rem 1rem;
  border-bottom: 1px solid #f0f0f0;
  background: #fff;
}

.chat-stage__hint {
  font-size: 0.6875rem;
  color: #9ca3af;
  font-weight: 400;
}

.chat-model-select {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  cursor: pointer;
  min-height: 2rem;
  padding: 0.2rem 0.35rem 0.2rem 0;
  margin: -0.2rem 0;
  border-radius: 8px;
}
.chat-model-select:hover {
  background: #f3f4f6;
}

.chat-model-select__label {
  font-size: 0.9375rem;
  font-weight: 600;
  color: #111827;
  letter-spacing: -0.02em;
  pointer-events: none;
  max-width: 14rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chat-model-select__chevron {
  font-size: 0.65rem;
  color: #9ca3af;
  pointer-events: none;
  margin-top: 1px;
}

.chat-model-select__native {
  position: absolute;
  inset: 0;
  opacity: 0;
  cursor: pointer;
  width: 100%;
  height: 100%;
  font-size: 1rem;
}

.chat-stage__messages {
  flex: 1;
  overflow-y: auto;
  padding: 1rem 1rem 0.5rem;
  background: #fafafa;
  min-height: 200px;
  display: flex;
  flex-direction: column;
  align-items: stretch;
}

@media (min-width: 900px) {
  .chat-stage__messages {
    padding: 1.25rem 1.5rem 0.75rem;
  }
}

.chat-empty {
  align-self: center;
  text-align: center;
  padding: 3rem 1rem 2rem;
  max-width: 22rem;
  width: 100%;
}

.chat-empty__title {
  font-size: 1.125rem;
  font-weight: 600;
  color: #111827;
  margin: 0 0 0.5rem;
}

.chat-empty__desc {
  font-size: 0.875rem;
  color: #6b7280;
  line-height: 1.65;
  margin: 0 0 1.25rem;
}

.chat-empty__tags {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 0.5rem;
}

.chat-empty__tags li {
  font-size: 0.75rem;
  font-weight: 500;
  padding: 0.35rem 0.75rem;
  border-radius: 9999px;
  background: #fff;
  border: 1px solid #e5e7eb;
  color: #6b7280;
}

/* —— 消息行 —— */
.chat-msg {
  display: flex;
  gap: 0.65rem;
  margin-bottom: 1.35rem;
  align-items: flex-start;
  max-width: min(100%, 42rem);
}

.chat-msg--assistant {
  align-self: flex-start;
}

.chat-msg--user {
  flex-direction: row-reverse;
  align-self: flex-end;
}

.chat-msg__avatar {
  flex-shrink: 0;
  width: 32px;
  height: 32px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #e5e7eb;
  font-size: 0.75rem;
  font-weight: 600;
  color: #4b5563;
  overflow: hidden;
}

.chat-msg--assistant .chat-msg__avatar {
  background: #fff;
  border: 1px solid #e5e7eb;
}

.chat-msg__avatar--photo {
  border-radius: 50%;
  padding: 0;
  border: 1px solid #e5e7eb;
}

.chat-msg__avatar-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.chat-msg__avatar-img--bot {
  object-fit: contain;
  padding: 4px;
}

.chat-msg__body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}

.chat-msg--user .chat-msg__body {
  align-items: flex-end;
}

.chat-msg__meta {
  font-size: 0.6875rem;
  font-weight: 500;
  color: #9ca3af;
  padding: 0 0.15rem;
}

.chat-msg__card {
  border-radius: 12px;
  padding: 0.75rem 0.95rem;
  line-height: 1.65;
  font-size: 0.9375rem;
  max-width: 100%;
}

.chat-msg__card--user {
  background: #f3f4f6;
  color: #111827;
  border: 1px solid #e5e7eb;
}

.chat-msg__card--bot {
  background: #fff;
  color: #1f2937;
  border: 1px solid #e5e7eb;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
}

.chat-msg__text {
  white-space: pre-wrap;
  word-break: break-word;
}

.chat-msg__md {
  position: relative;
  min-width: 0;
}

.chat-msg__text--md {
  white-space: normal;
  word-break: break-word;
}

.chat-msg__text--md :deep(p) {
  margin: 0 0 0.55em;
  line-height: 1.65;
}
.chat-msg__text--md :deep(p:last-child) {
  margin-bottom: 0;
}

.chat-msg__text--md :deep(h1),
.chat-msg__text--md :deep(h2),
.chat-msg__text--md :deep(h3),
.chat-msg__text--md :deep(h4) {
  margin: 0.85em 0 0.4em;
  font-weight: 700;
  line-height: 1.35;
  color: #111827;
}
.chat-msg__text--md :deep(h1) {
  font-size: 1.15rem;
}
.chat-msg__text--md :deep(h2) {
  font-size: 1.05rem;
}
.chat-msg__text--md :deep(h3),
.chat-msg__text--md :deep(h4) {
  font-size: 0.98rem;
}
.chat-msg__text--md :deep(h1:first-child),
.chat-msg__text--md :deep(h2:first-child),
.chat-msg__text--md :deep(h3:first-child) {
  margin-top: 0;
}

.chat-msg__text--md :deep(ul),
.chat-msg__text--md :deep(ol) {
  margin: 0.35em 0 0.55em;
  padding-left: 1.35rem;
}
.chat-msg__text--md :deep(li) {
  margin: 0.2em 0;
}

.chat-msg__text--md :deep(blockquote) {
  margin: 0.5em 0;
  padding: 0.35em 0.75em;
  border-left: 3px solid #cbd5e1;
  color: #475569;
  background: #f8fafc;
  border-radius: 0 6px 6px 0;
}

.chat-msg__text--md :deep(hr) {
  margin: 0.85em 0;
  border: none;
  border-top: 1px solid #e5e7eb;
}

.chat-msg__text--md :deep(a) {
  color: #2563eb;
  text-decoration: none;
}
.chat-msg__text--md :deep(a:hover) {
  text-decoration: underline;
}

.chat-msg__text--md :deep(table) {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.875rem;
  margin: 0.5em 0;
}
.chat-msg__text--md :deep(th),
.chat-msg__text--md :deep(td) {
  border: 1px solid #e5e7eb;
  padding: 0.35em 0.5em;
  text-align: left;
}
.chat-msg__text--md :deep(thead) {
  background: #f9fafb;
}

.chat-msg__text--md :deep(pre) {
  margin: 0.55em 0;
  padding: 0.85rem 1rem;
  border-radius: 10px;
  background: #0f172a;
  color: #e2e8f0;
  overflow-x: auto;
  font-size: 0.8125rem;
  line-height: 1.55;
  border: 1px solid #1e293b;
}

.chat-msg__text--md :deep(pre code) {
  background: transparent;
  padding: 0;
  font-family: ui-monospace, 'Cascadia Code', 'Source Code Pro', Menlo, Consolas, monospace;
  font-size: inherit;
  color: inherit;
  white-space: pre;
  word-break: normal;
}

.chat-msg__text--md :deep(p code),
.chat-msg__text--md :deep(li code) {
  background: #f1f5f9;
  color: #0f172a;
  padding: 0.12em 0.4em;
  border-radius: 5px;
  font-family: ui-monospace, Menlo, Consolas, monospace;
  font-size: 0.88em;
}

.chat-msg__text--md :deep(.chat-md-fallback) {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: inherit;
  font-size: inherit;
}

.chat-caret--after-md {
  display: inline-block;
  vertical-align: text-bottom;
  margin-left: 2px;
}

.chat-msg__actions {
  margin-top: 0.55rem;
  padding-top: 0.45rem;
  border-top: 1px solid #f3f4f6;
}

.chat-msg__action {
  font-size: 0.75rem;
  font-weight: 500;
  color: #6b7280;
  background: transparent;
  border: none;
  padding: 0.15rem 0.25rem;
  cursor: pointer;
  border-radius: 4px;
}
.chat-msg__action:hover {
  color: #2563eb;
  background: #eff6ff;
}

.chat-reasoning {
  font-size: 0.75rem;
  color: #92400e;
  background: #fffbeb;
  border: 1px solid #fde68a;
  border-radius: 8px;
  padding: 0.5rem 0.6rem;
  margin-bottom: 0.55rem;
}

.chat-reasoning__label {
  font-weight: 700;
  margin-right: 0.35rem;
}

.chat-reasoning__text {
  white-space: pre-wrap;
}

.chat-exec {
  margin-bottom: 0.45rem;
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
}

.chat-exec__line {
  font-size: 0.6875rem;
  font-weight: 500;
  color: #6b7280;
  padding: 0.3rem 0.45rem;
  border-radius: 6px;
  background: #f9fafb;
  border: 1px solid #e5e7eb;
}

.chat-caret {
  display: inline-block;
  width: 2px;
  height: 1em;
  margin-left: 2px;
  vertical-align: text-bottom;
  background: #2563eb;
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

/* —— 底部输入（悬浮卡片） —— */
.chat-stage__footer {
  flex-shrink: 0;
  padding: 0.75rem 1rem 1rem;
  background: linear-gradient(180deg, transparent 0%, #fafafa 12%);
}

@media (min-width: 900px) {
  .chat-stage__footer {
    padding: 0.75rem 1.5rem 1.25rem;
  }
}

.chat-footer__error {
  margin: 0 0 0.5rem;
  font-size: 0.8125rem;
  font-weight: 500;
  color: #dc2626;
}

.chat-composer-card {
  max-width: 48rem;
  margin: 0 auto;
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 16px;
  box-shadow: 0 4px 24px rgba(0, 0, 0, 0.06);
  padding: 0.65rem 0.75rem 0.55rem;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.chat-composer-card__field {
  width: 100%;
  box-sizing: border-box;
  min-height: 2.5rem;
  max-height: 8rem;
  padding: 0.45rem 0.35rem;
  font-size: 0.9375rem;
  line-height: 1.5;
  border: none;
  resize: vertical;
  background: transparent;
  color: #111827;
  font-family: inherit;
  outline: none;
}
.chat-composer-card__field::placeholder {
  color: #9ca3af;
}
.chat-composer-card__field:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.chat-composer-card__bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  padding-top: 0.15rem;
  border-top: 1px solid #f3f4f6;
}

.chat-composer-card__modes {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
}

.chat-mode-chip {
  font-size: 0.75rem;
  font-weight: 500;
  padding: 0.3rem 0.55rem;
  border-radius: 9999px;
  border: 1px solid #e5e7eb;
  background: #fafafa;
  color: #6b7280;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}
.chat-mode-chip:hover {
  border-color: #d1d5db;
  color: #374151;
}
.chat-mode-chip--on {
  background: #eff6ff;
  border-color: #bfdbfe;
  color: #1d4ed8;
}

.chat-send-round {
  flex-shrink: 0;
  width: 2.25rem;
  height: 2.25rem;
  border-radius: 50%;
  border: none;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  background: #2563eb;
  color: #fff;
  box-shadow: 0 2px 8px rgba(37, 99, 235, 0.35);
  transition: background 0.15s ease, transform 0.15s ease, opacity 0.15s ease;
}
.chat-send-round:hover:not(:disabled) {
  background: #1d4ed8;
  transform: scale(1.04);
}
.chat-send-round:disabled {
  opacity: 0.38;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
}

.chat-send-round__icon {
  font-size: 1rem;
  font-weight: 600;
  line-height: 1;
}

/* —— 加载 / 非教师 —— */
.chat-panel--compact {
  padding: 1rem;
  margin-bottom: 0.75rem;
}

.chat-panel {
  border-radius: 12px;
  border: 1px solid #e5e7eb;
  background: #fff;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.06);
  padding: 2rem 1.5rem;
}

.chat-panel--muted {
  color: #6b7280;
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
  font-weight: 600;
  color: #2563eb;
  text-decoration: none;
}
.chat-link:hover {
  text-decoration: underline;
}
</style>
