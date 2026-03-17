<template>
  <div class="min-h-screen bg-gradient-to-br from-slate-50 via-white to-primary-50/30">
    <div class="max-w-6xl mx-auto px-6 py-10">
      <router-link to="/pipeline" class="inline-flex items-center gap-1 text-primary-600 hover:text-primary-700 text-sm font-medium mb-6">
        <span>←</span> 返回流水线列表
      </router-link>

      <header class="mb-10">
        <h1 class="text-3xl font-bold text-gray-900 tracking-tight">深层流水线 · 实时转写与标注</h1>
        <p class="mt-2 text-gray-600">选择参与人声纹后开始录音，边说边出字、边出精修、边出标注；结束录音后可提交整段并计算指标与评价。</p>
      </header>

      <div v-if="userType === 'teacher'" class="card-base p-8 text-center text-gray-600">
        <p>深层流水线面向学生使用，请使用学生账号进入。</p>
      </div>

      <template v-if="userType === 'student'">
        <!-- 1. 选择参与人 -->
        <section class="card-base p-6 mb-6 shadow-card">
          <div class="flex items-center gap-3 mb-4">
            <span class="flex items-center justify-center w-10 h-10 rounded-xl bg-primary-100 text-primary-600 font-bold text-lg">1</span>
            <h2 class="text-xl font-semibold text-gray-900">选择参与人（需已上传声纹）</h2>
            <span v-if="recording" class="px-3 py-1 rounded-full bg-amber-100 text-amber-800 text-xs font-medium">已锁定</span>
          </div>
          <p v-if="membersLoading" class="text-gray-500 text-sm">加载中…</p>
          <ul v-else class="grid grid-cols-1 sm:grid-cols-2 gap-2">
            <li v-for="m in members" :key="m.student_id" :class="{ 'opacity-50': !m.has_voice }">
              <label class="flex items-center gap-2 cursor-pointer p-2 rounded-lg hover:bg-gray-50">
                <input
                  type="checkbox"
                  :value="m.student_id"
                  :disabled="!m.has_voice || recording"
                  v-model="selectedStudentIds"
                  class="rounded border-gray-300 text-primary-600 focus:ring-primary-500"
                />
                <span class="text-gray-800">{{ m.student_name || m.student_id }}</span>
                <span v-if="!m.has_voice" class="text-amber-600 text-xs">未上传声纹</span>
              </label>
            </li>
          </ul>
        </section>

        <!-- 2. 录音 + 实时转写 -->
        <section class="card-base p-6 mb-6 shadow-card">
          <div class="flex items-center gap-3 mb-4">
            <span class="flex items-center justify-center w-10 h-10 rounded-xl bg-accent-teal/10 text-accent-teal font-bold text-lg">2</span>
            <h2 class="text-xl font-semibold text-gray-900">录音与实时转写</h2>
          </div>
          <div class="flex flex-wrap items-center gap-4 mb-4">
            <button
              v-if="!recording"
              type="button"
              class="px-6 py-3 rounded-xl font-medium text-white bg-accent-teal hover:bg-teal-600 disabled:opacity-50 transition"
              :disabled="!selectedStudentIds.length || wsConnecting"
              @click="startLiveRecording"
            >
              {{ wsConnecting ? '连接中…' : '开始录音' }}
            </button>
            <template v-else>
              <span class="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-red-50 text-red-700">
                <span class="w-3 h-3 rounded-full bg-red-500 animate-pulse" /> 录音中 · 边说边出字
              </span>
              <button
                type="button"
                class="px-6 py-3 rounded-xl font-medium text-white bg-red-500 hover:bg-red-600"
                @click="stopLiveRecording"
              >
                结束录音
              </button>
            </template>
            <span v-if="!selectedStudentIds.length && !recording" class="text-amber-600 text-sm">请先勾选至少一名已上传声纹的参与人。</span>
          </div>

          <div class="flex flex-wrap items-center gap-3 mb-2">
            <label class="text-gray-700 text-sm font-medium">每段时长（秒）</label>
            <input
              v-model.number="chunkSeconds"
              type="number"
              min="1"
              max="30"
              step="1"
              class="w-20 px-3 py-2 rounded-lg border border-gray-300 text-gray-900 focus:ring-2 focus:ring-primary-500 focus:border-primary-500 disabled:bg-gray-100 disabled:text-gray-500"
              :disabled="chunkSecondsLocked"
            />
            <span v-if="chunkSecondsLocked" class="text-amber-600 text-xs">已锁定，不可修改</span>
          </div>
          <p class="text-slate-500 text-xs mb-2">每约 {{ chunkSeconds }} 秒发送一段音频并更新转写（按块发送，非随机）</p>
          <!-- 实时转写结果（边说话边出现） -->
          <div class="rounded-xl bg-slate-900 text-slate-100 p-4 min-h-[200px] max-h-[40vh] overflow-y-auto mb-4">
            <div class="text-slate-400 text-sm mb-2">实时转写结果</div>
            <div v-if="!liveTranscripts.length" class="text-slate-500 italic">转写结果将在此处实时出现…</div>
            <div v-else class="space-y-3">
              <div
                v-for="(u, i) in liveTranscripts"
                :key="'t-' + i"
                class="p-3 rounded-lg bg-slate-800 border-l-4 border-blue-400"
              >
                <div class="flex items-center gap-2 text-xs text-slate-400 mb-1">
                  <span class="font-semibold text-blue-300">{{ u.speaker ?? '?' }}</span>
                  <span>{{ formatTime(u.start) }} – {{ formatTime(u.end) }}</span>
                </div>
                <div class="text-slate-100">{{ u.text ?? '' }}</div>
              </div>
            </div>
          </div>
          <!-- 实时精修结果 -->
          <div class="rounded-xl bg-slate-900 text-slate-100 p-4 min-h-[160px] max-h-[40vh] overflow-y-auto mb-4">
            <div class="text-slate-400 text-sm mb-2">实时精修结果</div>
            <div v-if="!liveRefined.length" class="text-slate-500 italic">精修结果将随转写块实时出现…</div>
            <div v-else class="space-y-3">
              <div
                v-for="(u, i) in liveRefined"
                :key="'r-' + i"
                class="p-3 rounded-lg bg-slate-800 border-l-4 border-amber-400"
              >
                <div class="flex items-center gap-2 text-xs text-slate-400 mb-1">
                  <span class="font-semibold text-amber-300">{{ u.speaker ?? '?' }}</span>
                </div>
                <div class="text-slate-100">{{ u.text ?? '' }}</div>
              </div>
            </div>
          </div>
          <!-- 实时标注结果 -->
          <div class="rounded-xl bg-slate-900 text-slate-100 p-4 min-h-[160px] max-h-[40vh] overflow-y-auto">
            <div class="text-slate-400 text-sm mb-2">实时标注结果</div>
            <div v-if="!liveLabels.length" class="text-slate-500 italic">标注结果将随精修块实时出现…</div>
            <div v-else class="space-y-3">
              <div
                v-for="(u, i) in liveLabels"
                :key="'l-' + i"
                class="p-3 rounded-lg bg-slate-800 border-l-4 border-emerald-400"
              >
                <div class="flex items-center gap-2 text-xs text-slate-400 mb-1">
                  <span class="font-semibold text-emerald-300">{{ u.speaker ?? '?' }}</span>
                  <span v-if="u.label" class="px-1.5 py-0.5 rounded bg-emerald-900/50 text-emerald-200">{{ u.label }}</span>
                </div>
                <div class="text-slate-100">{{ u.text ?? '' }}</div>
                <div v-if="u.reason" class="text-slate-400 text-xs mt-1">{{ u.reason }}</div>
              </div>
            </div>
          </div>
        </section>

        <!-- 3. 结束录音后：提交整段并跑指标与评价 -->
        <section v-if="recordingEndedWithTranscripts" class="card-base p-6 mb-6 shadow-card">
          <div class="flex items-center gap-3 mb-4">
            <span class="flex items-center justify-center w-10 h-10 rounded-xl bg-accent-blue/10 text-accent-blue font-bold text-lg">3</span>
            <h2 class="text-xl font-semibold text-gray-900">提交并跑流水线</h2>
          </div>
          <p class="text-gray-600 text-sm mb-4">上方已实时展示转写、精修与标注。将本段录音上传后可在此计算指标与评价。</p>
          <button
            type="button"
            class="px-5 py-2.5 rounded-xl font-medium text-white bg-primary-500 hover:bg-primary-600 disabled:opacity-50"
            :disabled="uploading"
            @click="submitRecordedAndRunPipeline"
          >
            {{ uploading ? '提交中…' : '提交并跑精修/标注' }}
          </button>
        </section>

        <!-- 4. 已提交任务的流水线进度（与之前一致） -->
        <section v-if="taskId" class="card-base p-6 mb-8 shadow-card overflow-x-auto">
          <h2 class="text-xl font-semibold text-gray-900 mb-4">流水线进度</h2>
          <div class="flex items-center justify-between gap-0 min-w-max pb-4">
            <template v-for="(step, idx) in pipelineSteps" :key="step.order">
              <div
                :class="[
                  'flex flex-col items-center px-5 py-4 rounded-2xl border-2 min-w-[110px] transition-all',
                  step.status === 'success' && 'border-emerald-400 bg-emerald-50/80',
                  step.status === 'running' && 'border-blue-400 bg-blue-50/80 shadow-md',
                  step.status === 'failed' && 'border-red-300 bg-red-50/80',
                  (step.status === 'pending' || step.status === 'skipped') && 'border-gray-200 bg-gray-50/50'
                ]"
              >
                <span class="font-semibold text-gray-900 text-sm">{{ step.name }}</span>
                <span :class="['mt-1 px-2 py-0.5 rounded-lg text-xs font-medium', stepBadgeClass(step.status)]">{{ stepStatusLabel(step.status) }}</span>
              </div>
              <div v-if="idx < pipelineSteps.length - 1" class="w-8 h-0.5 shrink-0 rounded" :class="step.status === 'success' ? 'bg-emerald-300' : 'bg-gray-200'" />
            </template>
          </div>
          <div v-if="showRunMetricsEval" class="mt-4 pt-4 border-t border-gray-100">
            <button
              type="button"
              class="px-5 py-2.5 rounded-xl font-medium text-white bg-primary-500 hover:bg-primary-600 disabled:opacity-50"
              :disabled="metricsEvalRunning"
              @click="runMetricsEval"
            >
              {{ metricsEvalRunning ? '计算中…' : '计算指标与评价' }}
            </button>
          </div>
          <div class="mt-6 pt-6 border-t border-gray-100">
            <div class="flex flex-wrap gap-2 mb-3">
              <button
                v-for="s in pipelineSteps"
                :key="s.order"
                type="button"
                :class="['px-3 py-1.5 rounded-lg text-sm font-medium transition', selectedStepOrder === s.order ? 'bg-primary-100 text-primary-700 ring-1 ring-primary-300' : 'bg-gray-100 text-gray-600 hover:bg-gray-200']"
                @click="selectedStepOrder = s.order"
              >
                {{ s.name }}
              </button>
            </div>
            <div class="rounded-xl bg-slate-50/80 border border-slate-100 p-5 max-h-[360px] overflow-y-auto">
              <template v-if="selectedStepOutput && selectedStepOutput.utterances && selectedStepOutput.utterances.length">
                <div
                  v-for="(u, i) in selectedStepOutput.utterances"
                  :key="i"
                  class="flex gap-3 p-4 rounded-xl bg-white border-l-4 border-primary-brand mb-3 last:mb-0 shadow-sm"
                >
                  <div class="shrink-0 w-9 h-9 rounded-full bg-primary-100 flex items-center justify-center text-sm font-semibold text-gray-700">{{ (u.speaker || '?').charAt(0) }}</div>
                  <div class="flex-1 min-w-0">
                    <div class="flex flex-wrap items-center gap-2 text-sm mb-1">
                      <span class="font-semibold text-gray-800">{{ u.speaker || '—' }}</span>
                      <span v-if="u.label" class="px-2 py-0.5 rounded-md text-xs bg-gray-200 text-gray-600">{{ u.label }}</span>
                    </div>
                    <p class="text-gray-700 leading-relaxed">{{ u.text }}</p>
                  </div>
                </div>
              </template>
              <template v-else-if="selectedStepOrder === 5 && selectedStepOutput && selectedStepOutput.group_evaluation">
                <p class="whitespace-pre-wrap text-gray-700">{{ selectedStepOutput.group_evaluation }}</p>
              </template>
              <p v-else class="text-gray-500 text-sm py-6 text-center">暂无输出或执行中…</p>
            </div>
          </div>
        </section>
      </template>

      <p v-if="error" class="text-red-600 text-sm mt-4">{{ error }}</p>
    </div>
  </div>
</template>

<script>
import axios from 'axios'
import showMessage from '@/utils/message'

const SAMPLE_RATE = 16000
const CHUNK_SECS_MIN = 1
const CHUNK_SECS_MAX = 30

function floatTo16BitPCM(float32Array) {
  const buffer = new ArrayBuffer(float32Array.length * 2)
  const view = new DataView(buffer)
  let offset = 0
  for (let i = 0; i < float32Array.length; i++) {
    const s = Math.max(-1, Math.min(1, float32Array[i]))
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7FFF, true)
    offset += 2
  }
  return buffer
}

function encodeWav(samples, sampleRate) {
  const numChannels = 1
  const bitsPerSample = 16
  const byteRate = sampleRate * numChannels * bitsPerSample / 8
  const blockAlign = numChannels * bitsPerSample / 8
  const dataSize = samples.length * 2
  const buffer = new ArrayBuffer(44 + dataSize)
  const view = new DataView(buffer)
  const writeStr = (pos, str) => {
    for (let i = 0; i < str.length; i++) view.setUint8(pos + i, str.charCodeAt(i))
  }
  writeStr(0, 'RIFF')
  view.setUint32(4, 36 + dataSize, true)
  writeStr(8, 'WAVE')
  writeStr(12, 'fmt ')
  view.setUint32(16, 16, true)
  view.setUint16(20, 1, true)
  view.setUint16(22, numChannels, true)
  view.setUint32(24, sampleRate, true)
  view.setUint32(28, byteRate, true)
  view.setUint16(32, blockAlign, true)
  view.setUint16(34, bitsPerSample, true)
  writeStr(36, 'data')
  view.setUint32(40, dataSize, true)
  const pcm = floatTo16BitPCM(samples)
  new Uint8Array(buffer).set(new Uint8Array(pcm), 44)
  return new Blob([buffer], { type: 'audio/wav' })
}

function blobToBase64(blob) {
  return new Promise((resolve, reject) => {
    const r = new FileReader()
    r.onload = () => {
      const b64 = r.result.split(',')[1]
      resolve(b64 || '')
    }
    r.onerror = reject
    r.readAsDataURL(blob)
  })
}

export default {
  name: 'DeepPipelineLive',
  data() {
    return {
      userType: '',
      members: [],
      membersLoading: false,
      selectedStudentIds: [],
      recording: false,
      wsConnecting: false,
      ws: null,
      stream: null,
      audioCtx: null,
      source: null,
      processor: null,
      samples: [],
      chunkIndex: 0,
      totalOffset: 0,
      liveInterval: null,
      liveTranscripts: [],
      liveRefined: [],
      liveLabels: [],
      recordedBlob: null,
      uploading: false,
      taskId: null,
      task: null,
      pollTimer: null,
      selectedStepOrder: 1,
      metricsEvalRunning: false,
      error: '',
      chunkSeconds: 5,
      chunkSecondsLocked: false
    }
  },
  computed: {
    recordingEndedWithTranscripts() {
      return !this.recording && !!this.recordedBlob
    },
    pipelineSteps() {
      const runs = this.task?.step_runs || []
      const orders = [1, 2, 3, 4, 5]
      const names = { 1: '转录', 2: '精修', 3: '标注', 4: '指标', 5: '评价' }
      return orders.map(order => {
        const sr = runs.find(s => s.step_order === order)
        return { order, name: names[order], status: sr?.status || 'pending' }
      })
    },
    selectedStepOutput() {
      const sr = this.task?.step_runs?.find(s => s.step_order === this.selectedStepOrder)
      if (!sr?.output) return null
      return typeof sr.output === 'string' ? (() => { try { return JSON.parse(sr.output) } catch { return null } })() : sr.output
    },
    showRunMetricsEval() {
      if (!this.task || this.task.status !== 'completed') return false
      const step4 = this.task.step_runs?.find(s => s.step_order === 4)
      const step3 = this.task.step_runs?.find(s => s.step_order === 3)
      return step3?.status === 'success' && step4?.status === 'skipped'
    }
  },
  mounted() {
    this.fetchUserType()
  },
  beforeUnmount() {
    this.stopLiveRecording()
    if (this.pollTimer) clearInterval(this.pollTimer)
  },
  methods: {
    formatTime(secs) {
      if (secs == null) return '0:00'
      const m = Math.floor(secs / 60)
      const s = Math.floor(secs % 60)
      return `${m}:${String(s).padStart(2, '0')}`
    },
    stepStatusLabel(s) {
      const map = { pending: '待执行', running: '执行中', success: '成功', failed: '失败', skipped: '已跳过' }
      return map[s] || s
    },
    stepBadgeClass(s) {
      if (s === 'success') return 'bg-emerald-100 text-emerald-700'
      if (s === 'failed') return 'bg-red-100 text-red-700'
      if (s === 'running') return 'bg-blue-100 text-blue-700'
      return 'bg-gray-100 text-gray-600'
    },
    async fetchUserType() {
      try {
        const { data } = await axios.get('/api/users/me/')
        this.userType = data.user_type || ''
        if (this.userType === 'student') this.loadGroupMembers()
      } catch (err) {
        if (err.response?.status === 401) {
          localStorage.removeItem('accessToken')
          localStorage.removeItem('refreshToken')
          this.$router.push('/login')
        }
      }
    },
    loadGroupMembers() {
      this.membersLoading = true
      axios.get('/api/pipeline/group-members/').then(res => {
        this.members = (res.data?.members) || []
      }).catch(() => {}).finally(() => { this.membersLoading = false })
    },
    addLiveUtterance(u, chunkSecs) {
      const t0 = u.start ?? 0
      const t1 = u.end ?? chunkSecs
      this.liveTranscripts.push({
        speaker: u.speaker ?? '?',
        start: this.totalOffset + t0,
        end: this.totalOffset + t1,
        text: u.text ?? ''
      })
      this.$nextTick(() => {
        const el = this.$el.querySelector('.overflow-y-auto.bg-slate-900')
        if (el) el.scrollTop = el.scrollHeight
      })
    },
    async startLiveRecording() {
      if (!this.selectedStudentIds.length) {
        showMessage('请至少勾选一名已上传声纹的参与人')
        return
      }
      let secs = Number(this.chunkSeconds)
      if (Number.isNaN(secs) || secs < CHUNK_SECS_MIN) secs = CHUNK_SECS_MIN
      if (secs > CHUNK_SECS_MAX) secs = CHUNK_SECS_MAX
      this.chunkSeconds = secs
      this.error = ''
      this.wsConnecting = true
      let wsUrl, speakers
      try {
        const params = new URLSearchParams({ student_ids: this.selectedStudentIds.join(',') })
        const { data } = await axios.get('/api/pipeline/live-ws-config/?' + params.toString())
        wsUrl = data.ws_url
        speakers = data.speakers || []
        if (!wsUrl) {
          this.wsConnecting = false
          showMessage('未配置转写服务地址')
          return
        }
      } catch (e) {
        this.wsConnecting = false
        const msg = e.response?.status === 404
          ? '获取实时转写配置失败(404)，请确认后端已注册 live-ws-config 并重启 Django 服务'
          : (e.response?.data?.detail || e.message || '获取配置失败')
        showMessage('获取实时转写配置失败：' + msg)
        return
      }
      try {
        this.stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      } catch (e) {
        this.wsConnecting = false
        showMessage('无法访问麦克风：' + (e.message || '请允许使用麦克风'))
        return
      }
      this.chunkSecondsLocked = true

      this.samples = []
      this.chunkIndex = 0
      this.totalOffset = 0
      this.liveTranscripts = []
      this.liveRefined = []
      this.liveLabels = []
      this.recordedBlob = null
      this.audioCtx = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: SAMPLE_RATE })
      this.source = this.audioCtx.createMediaStreamSource(this.stream)
      this.processor = this.audioCtx.createScriptProcessor(4096, 1, 1)
      this.processor.onaudioprocess = (e) => {
        const input = e.inputBuffer.getChannelData(0)
        for (let i = 0; i < input.length; i++) this.samples.push(input[i])
      }
      this.source.connect(this.processor)
      this.processor.connect(this.audioCtx.destination)

      this.ws = new WebSocket(wsUrl)
      this.ws.onopen = () => {
        this.ws.send(JSON.stringify({
          type: 'init',
          language: 'zh',
          refine: false,
          speakers: speakers
        }))
      }
      this.ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data)
          if (msg.type === 'ready') {
            this.wsConnecting = false
            this.recording = true
            showMessage('已连接，开始录音，边说边出字', 'info')
            const chunkSecs = this.chunkSeconds
            this.liveInterval = setInterval(() => {
              if (!this.ws || this.ws.readyState !== WebSocket.OPEN) return
              const need = SAMPLE_RATE * chunkSecs
              if (this.samples.length >= need) {
                const chunk = this.samples.splice(0, need)
                blobToBase64(encodeWav(chunk, SAMPLE_RATE)).then(b64 => {
                  if (b64 && b64.length > 100 && this.ws && this.ws.readyState === WebSocket.OPEN) {
                    this.chunkIndex += 1
                    this.ws.send(JSON.stringify({ type: 'audio', data: b64, chunk_index: this.chunkIndex }))
                  }
                })
              }
            }, 500)
            return
          }
          if (msg.type === 'transcript_raw') return
          if (msg.type === 'transcript') {
            const chunkSecs = this.chunkSeconds
            const utterances = msg.utterances && msg.utterances.length
              ? msg.utterances
              : (msg.text ? [{ speaker: 'unknown', start: 0, end: chunkSecs, text: msg.text }] : [])
            if (utterances.length) {
              utterances.forEach(u => this.addLiveUtterance(u, chunkSecs))
              // 边说边出精修、标注：对本段 utterances 调后端精修+标注并追加展示
              const payload = utterances.map(u => ({ speaker: u.speaker ?? '', text: u.text ?? '' }))
              axios.post('/api/pipeline/live-refine-label/', {
                student_ids: this.selectedStudentIds,
                utterances: payload
              }).then(res => {
                const ref = res.data?.refined || []
                const lab = res.data?.labeled || []
                ref.forEach(u => this.liveRefined.push(u))
                lab.forEach(u => this.liveLabels.push(u))
              }).catch(() => {})
            }
            this.totalOffset += this.chunkSeconds
            return
          }
          if (msg.type === 'error') {
            showMessage('转写错误: ' + (msg.message || ''))
          }
        } catch (_) {}
      }
      this.ws.onerror = () => {
        this.wsConnecting = false
        showMessage('WebSocket 连接错误')
      }
      this.ws.onclose = () => {
        this.wsConnecting = false
      }
    },
    stopLiveRecording() {
      if (this.liveInterval) {
        clearInterval(this.liveInterval)
        this.liveInterval = null
      }
      if (this.processor) {
        this.processor.disconnect()
        this.processor = null
      }
      if (this.source) {
        this.source.disconnect()
        this.source = null
      }
      if (this.audioCtx) {
        this.audioCtx.close().catch(() => {})
        this.audioCtx = null
      }
      if (this.stream) {
        this.stream.getTracks().forEach(t => t.stop())
        this.stream = null
      }
      if (this.ws && this.ws.readyState === WebSocket.OPEN) {
        this.ws.send(JSON.stringify({ type: 'end' }))
        this.ws.close()
      }
      this.ws = null
      this.recording = false
      this.wsConnecting = false
      if (this.samples.length > 0) {
        this.recordedBlob = encodeWav(this.samples, SAMPLE_RATE)
      }
    },
    async submitRecordedAndRunPipeline() {
      if (!this.recordedBlob || !this.selectedStudentIds.length) return
      this.uploading = true
      this.error = ''
      try {
        const createRes = await axios.post('/api/pipeline/tasks/', {})
        const task = createRes.data
        if (!task?.id) {
          showMessage('创建任务失败')
          return
        }
        const fd = new FormData()
        fd.append('audio', this.recordedBlob, 'recording.wav')
        fd.append('audio_filename', 'recording.wav')
        fd.append('student_ids', JSON.stringify(this.selectedStudentIds))
        fd.append('is_deep_pipeline', 'true')
        fd.append('language', 'zh')
        await axios.patch('/api/pipeline/tasks/' + task.id + '/', fd)
        await axios.post('/api/pipeline/tasks/' + task.id + '/start/', { is_deep_pipeline: true })
        this.taskId = task.id
        showMessage('已提交，流水线执行中', 'info')
        this.pollTask()
      } catch (err) {
        const msg = err.response?.data?.error || err.message || '提交失败'
        showMessage(msg)
        this.error = msg
      } finally {
        this.uploading = false
      }
    },
    pollTask() {
      if (!this.taskId) return
      const poll = () => {
        axios.get('/api/pipeline/tasks/' + this.taskId + '/').then(res => {
          this.task = res.data
          if (this.task.status === 'running' || this.task.status === 'pending') {
            if (!this.pollTimer) this.pollTimer = setInterval(poll, 3000)
          } else if (this.pollTimer) {
            clearInterval(this.pollTimer)
            this.pollTimer = null
          }
        }).catch(() => {})
      }
      poll()
      if (!this.pollTimer) this.pollTimer = setInterval(poll, 3000)
    },
    async runMetricsEval() {
      if (!this.taskId) return
      this.metricsEvalRunning = true
      try {
        const res = await axios.post('/api/pipeline/tasks/' + this.taskId + '/run-metrics-eval/')
        if (res.status === 202) {
          showMessage('已提交指标与评价计算', 'info')
          this.pollTask()
        } else {
          showMessage(res.data?.error || '提交失败')
        }
      } catch (err) {
        showMessage(err.response?.data?.error || '提交失败')
      } finally {
        this.metricsEvalRunning = false
      }
    }
  }
}
</script>

<style scoped>
.card-base {
  @apply rounded-2xl border border-gray-100 bg-white;
}
.shadow-card {
  box-shadow: 0 2px 12px rgba(0,0,0,0.06);
}
</style>
