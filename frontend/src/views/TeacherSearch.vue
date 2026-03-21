<template>
  <div class="min-h-screen bg-gradient-to-br from-slate-50 via-white to-teal-50/30">
    <div class="max-w-4xl mx-auto px-4 py-8">
      <router-link to="/" class="inline-flex items-center gap-1 text-teal-600 hover:text-teal-700 text-sm font-medium mb-6">
        <span>←</span> 返回首页
      </router-link>

      <header class="mb-8">
        <h1 class="text-2xl md:text-3xl font-bold text-gray-900 tracking-tight">智能对话</h1>
        <p class="mt-2 text-gray-600">与教师助手进行对话，支持查库、联网搜索、思考模式。</p>
      </header>

      <!-- 非教师提示 -->
      <div v-if="!loading && userType !== 'teacher'" class="card-base p-8 text-center text-gray-600">
        <p>智能对话仅对教师开放，请使用教师账号登录。</p>
      </div>

      <template v-else-if="userType === 'teacher'">
        <!-- 设置栏 -->
        <div class="flex flex-wrap items-center gap-4 mb-6">
          <label class="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              v-model="enableThinking"
              class="rounded border-gray-300 text-teal-600 focus:ring-teal-500"
            />
            <span class="text-sm text-gray-700">思考模式</span>
          </label>
          <label class="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              v-model="enableWebSearch"
              class="rounded border-gray-300 text-teal-600 focus:ring-teal-500"
            />
            <span class="text-sm text-gray-700">联网搜索</span>
          </label>
          <select
            v-model="selectedModel"
            class="rounded-lg border-gray-300 text-sm focus:ring-teal-500 focus:border-teal-500"
          >
            <option value="">默认模型</option>
            <option v-for="m in models" :key="m" :value="m">{{ m }}</option>
          </select>
        </div>

        <!-- 聊天区域 -->
        <div class="card-base shadow-card overflow-hidden flex flex-col" style="min-height: 480px;">
          <div ref="messagesContainer" class="flex-1 overflow-y-auto p-6 space-y-6">
            <div v-if="messages.length === 0" class="text-center text-gray-500 py-12">
              <p>输入问题开始对话</p>
              <p class="text-sm mt-1">支持自然语言提问、数据库查询、联网搜索</p>
            </div>
            <div
              v-for="(msg, idx) in messages"
              :key="idx"
              :class="[
                'flex',
                msg.role === 'user' ? 'justify-end' : 'justify-start'
              ]"
            >
              <div
                :class="[
                  'max-w-[85%] rounded-2xl px-4 py-3',
                  msg.role === 'user'
                    ? 'bg-teal-600 text-white'
                    : 'bg-gray-100 text-gray-900'
                ]"
              >
                <div v-if="msg.role === 'assistant'" class="space-y-2">
                  <!-- 思考过程 -->
                  <div v-if="msg.reasoning" class="text-xs text-amber-700 bg-amber-50 rounded-lg p-2 mb-2">
                    <span class="font-medium">思考：</span>
                    <span class="whitespace-pre-wrap">{{ msg.reasoning }}</span>
                  </div>
                  <!-- 工具调用 -->
                  <div v-if="msg.execEvents?.length" class="space-y-1 mb-2">
                    <div
                      v-for="(ev, i) in msg.execEvents"
                      :key="i"
                      class="text-xs text-slate-600 bg-slate-100 rounded px-2 py-1"
                    >
                      <span v-if="ev.type === 'exec'">{{ ev.name || '执行工具' }}</span>
                      <span v-else-if="ev.type === 'exec_result'">{{ ev.result || '完成' }}</span>
                    </div>
                  </div>
                  <!-- 流式输出时显示光标 -->
                  <div class="whitespace-pre-wrap break-words">
                    {{ msg.content }}
                    <span v-if="msg.streaming" class="inline-block w-2 h-4 bg-teal-500 animate-pulse ml-0.5 align-middle" />
                  </div>
                </div>
                <div v-else class="whitespace-pre-wrap break-words">{{ msg.content }}</div>
              </div>
            </div>
          </div>

          <!-- 输入框 -->
          <div class="p-4 border-t border-gray-200 bg-gray-50">
            <form @submit.prevent="sendMessage" class="flex gap-3">
              <input
                v-model="inputText"
                type="text"
                placeholder="输入问题…"
                :disabled="sending"
                class="flex-1 rounded-xl border border-gray-300 px-4 py-3 text-gray-900 placeholder-gray-500 focus:ring-2 focus:ring-teal-500 focus:border-teal-500 disabled:bg-gray-100 disabled:cursor-not-allowed"
              />
              <button
                type="submit"
                :disabled="sending || !inputText.trim()"
                class="px-6 py-3 rounded-xl font-medium text-white bg-teal-600 hover:bg-teal-700 disabled:opacity-50 disabled:cursor-not-allowed transition"
              >
                {{ sending ? '发送中…' : '发送' }}
              </button>
            </form>
          </div>
        </div>
      </template>
    </div>
  </div>
</template>

<script>
import axios from 'axios'

export default {
  name: 'TeacherSearch',
  data() {
    return {
      loading: true,
      userType: '',
      teacherId: '',
      messages: [],
      inputText: '',
      sending: false,
      enableThinking: false,
      enableWebSearch: false,
      selectedModel: '',
      models: []
    }
  },
  mounted() {
    this.fetchUser()
    this.fetchModels()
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
    },
    async fetchModels() {
      try {
        const { data } = await axios.get('/api/agent/models')
        this.models = data.models || []
      } catch {
        this.models = []
      }
    },
    buildHistory() {
      const hist = []
      const completed = this.messages.slice(0, -2)
      for (const m of completed) {
        if (m.role === 'user' || m.role === 'assistant') {
          hist.push({ content: m.content || '' })
        }
      }
      return hist
    },
    async sendMessage() {
      const text = this.inputText.trim()
      if (!text || this.sending) return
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

      const history = this.buildHistory()
      const body = {
        message: text,
        history,
        teacher_id: this.teacherId,
        enable_thinking: this.enableThinking,
        enable_web_search: this.enableWebSearch,
        model: this.selectedModel || null
      }

      const token = localStorage.getItem('accessToken')
      const headers = { 'Content-Type': 'application/json' }
      if (token) headers['Authorization'] = 'JWT ' + token

      try {
        const res = await fetch('/api/agent/chat/stream', {
          method: 'POST',
          headers,
          body: JSON.stringify(body)
        })
        if (!res.ok) {
          throw new Error(res.statusText || '请求失败')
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
              // 忽略单个坏事件，不中断后续流读取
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
