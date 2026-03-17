<template>
  <div class="min-h-screen bg-gradient-to-br from-slate-50 via-white to-primary-50/30">
    <div class="max-w-6xl mx-auto px-6 py-10">
      <router-link :to="taskId ? '/pipeline/' + taskId : '/pipeline'" class="inline-flex items-center gap-1 text-primary-600 hover:text-primary-700 text-sm font-medium mb-6">
        <span>←</span> {{ taskId ? '返回任务' : '返回流水线列表' }}
      </router-link>

      <header class="mb-10">
        <h1 class="text-3xl font-bold text-gray-900 tracking-tight">深层流水线 · 实时转写与标注</h1>
        <p class="mt-2 text-gray-600">选择参与人后开始录音，可暂停、继续或终止。终止后自动上传并执行「精修→标注→指标→评价」。</p>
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
            <span v-if="isRecordingOrPaused" class="px-3 py-1 rounded-full bg-amber-100 text-amber-800 text-xs font-medium">已锁定</span>
          </div>
          <p v-if="membersLoading" class="text-gray-500 text-sm">加载中…</p>
          <ul v-else class="grid grid-cols-1 sm:grid-cols-2 gap-2">
            <li v-for="m in members" :key="m.student_id" :class="{ 'opacity-50': !m.has_voice }">
              <label class="flex items-center gap-2 cursor-pointer p-2 rounded-lg hover:bg-gray-50">
                <input
                  type="checkbox"
                  :value="m.student_id"
                  :disabled="!m.has_voice || isRecordingOrPaused"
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
          <div class="flex flex-wrap items-center gap-3 mb-4">
            <template v-if="recordState === 'idle'">
              <button
                type="button"
                class="px-6 py-3 rounded-xl font-medium text-white bg-accent-teal hover:bg-teal-600 disabled:opacity-50 transition"
                :disabled="!selectedStudentIds.length || wsConnecting || !canStartRecording"
                @click="startLiveRecording"
              >
                {{ wsConnecting ? '连接中…' : canStartRecording ? '开始录音' : '该任务已提交，请查看下方进度' }}
              </button>
            </template>
            <template v-else-if="recordState === 'recording'">
              <span class="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-red-50 text-red-700">
                <span class="w-3 h-3 rounded-full bg-red-500 animate-pulse" /> 录音中
              </span>
              <button type="button" class="px-5 py-2.5 rounded-xl font-medium text-gray-700 bg-gray-100 hover:bg-gray-200" @click="pauseLiveRecording">暂停</button>
              <button type="button" class="px-5 py-2.5 rounded-xl font-medium text-white bg-red-500 hover:bg-red-600" @click="terminateRecording">终止</button>
            </template>
            <template v-else-if="recordState === 'paused'">
              <span class="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-amber-50 text-amber-800">已暂停</span>
              <button type="button" class="px-5 py-2.5 rounded-xl font-medium text-white bg-accent-teal hover:bg-teal-600" @click="resumeLiveRecording">继续录音</button>
              <button type="button" class="px-5 py-2.5 rounded-xl font-medium text-white bg-red-500 hover:bg-red-600" @click="terminateRecording">终止</button>
            </template>
            <template v-else-if="recordState === 'draining'">
              <span class="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-50 text-blue-700">
                <span class="w-3 h-3 rounded-full bg-blue-500 animate-pulse" /> 正在转写剩余音频…
              </span>
            </template>
            <template v-else-if="recordState === 'terminated' && !taskId">
              <span class="text-gray-600">{{ uploading ? '录音已终止，正在上传并执行流水线…' : (recordedBlob ? '录音已终止' : '录音已终止（无有效录音）') }}</span>
            </template>
            <span v-if="recordState === 'idle' && !selectedStudentIds.length" class="text-amber-600 text-sm">请先勾选至少一名已上传声纹的参与人。</span>
          </div>

          <!-- 录音时：音波轨道 + 时长 -->
          <div v-if="isRecordingOrPaused || recordState === 'draining'" class="mb-4 rounded-xl bg-slate-800 p-4">
            <div class="flex items-center justify-between text-slate-300 text-sm mb-2">
              <span>时长 {{ recordingDurationText }}</span>
              <span>{{ recordState === 'paused' ? '已暂停' : recordState === 'draining' ? '正在转写剩余…' : '录音中' }}</span>
            </div>
            <div class="relative h-20 w-full rounded-lg bg-slate-900 overflow-hidden">
              <canvas
                ref="waveformCanvas"
                class="absolute inset-0 w-full h-full block"
                :width="waveformWidth"
                :height="80"
              />
              <div class="absolute bottom-0 left-0 right-0 h-5 flex items-end justify-between px-1 text-[10px] text-slate-500">
                <span>0:00</span>
                <span v-for="t in timeTicks" :key="t">{{ formatTime(t) }}</span>
              </div>
            </div>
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
          <!-- 实时转写（带头像，从左到右弹出） -->
          <div class="rounded-xl bg-slate-900 text-slate-100 p-4 min-h-[180px] max-h-[38vh] overflow-y-auto mb-4">
            <div class="text-slate-400 text-sm mb-2">实时转写结果</div>
            <div v-if="!liveTranscripts.length" class="text-slate-500 italic py-4">转写结果将在此处实时出现…</div>
            <transition-group v-else name="live-pop" tag="div" class="space-y-3">
              <div
                v-for="(u, i) in liveTranscripts"
                :key="'t-' + i"
                class="live-result-card flex items-start gap-3 p-3 rounded-xl bg-slate-800/90 border-l-4 border-blue-400 shadow-md"
              >
                <div class="shrink-0">
                  <img v-if="memberAvatarUrl(u.speaker)" :src="memberAvatarUrl(u.speaker)" :alt="displayName(u.speaker)" class="w-10 h-10 rounded-full object-cover ring-2 ring-blue-400/50" />
                  <div v-else class="w-10 h-10 rounded-full bg-slate-600 flex items-center justify-center text-slate-300 font-bold ring-2 ring-blue-400/30">{{ (u.speaker || '?').charAt(0) }}</div>
                </div>
                <div class="flex-1 min-w-0">
                  <div class="flex flex-wrap items-center gap-2 text-xs text-slate-400 mb-0.5">
                    <span class="font-semibold text-blue-300">{{ displayName(u.speaker) }}</span>
                    <span>{{ formatTime(u.start) }} – {{ formatTime(u.end) }}</span>
                  </div>
                  <p class="text-slate-100 text-sm leading-relaxed">{{ u.text ?? '' }}</p>
                </div>
              </div>
            </transition-group>
          </div>
          <!-- 实时精修（带头像，从左到右弹出） -->
          <div class="rounded-xl bg-slate-900 text-slate-100 p-4 min-h-[140px] max-h-[38vh] overflow-y-auto mb-4">
            <div class="text-slate-400 text-sm mb-2">实时精修结果</div>
            <div v-if="!liveRefined.length" class="text-slate-500 italic py-4">精修结果将随转写块实时出现…</div>
            <transition-group v-else name="live-pop" tag="div" class="space-y-3">
              <div v-for="(u, i) in liveRefined" :key="'r-' + i" class="live-result-card flex items-start gap-3 p-3 rounded-xl bg-slate-800/90 border-l-4 border-amber-400 shadow-md">
                <div class="shrink-0">
                  <img v-if="memberAvatarUrl(u.speaker)" :src="memberAvatarUrl(u.speaker)" :alt="displayName(u.speaker)" class="w-10 h-10 rounded-full object-cover ring-2 ring-amber-400/50" />
                  <div v-else class="w-10 h-10 rounded-full bg-slate-600 flex items-center justify-center text-slate-300 font-bold ring-2 ring-amber-400/30">{{ (u.speaker || '?').charAt(0) }}</div>
                </div>
                <div class="flex-1 min-w-0">
                  <div class="flex flex-wrap items-center gap-2 text-xs mb-0.5">
                    <span class="font-semibold text-amber-300">{{ displayName(u.speaker) }}</span>
                    <span v-if="u.start != null && u.end != null" class="text-slate-400">{{ formatTime(u.start) }} – {{ formatTime(u.end) }}</span>
                  </div>
                  <p class="text-slate-100 text-sm leading-relaxed">{{ u.text ?? '' }}</p>
                </div>
              </div>
            </transition-group>
          </div>
          <!-- 实时标注（带头像，从左到右弹出） -->
          <div class="rounded-xl bg-slate-900 text-slate-100 p-4 min-h-[140px] max-h-[38vh] overflow-y-auto">
            <div class="text-slate-400 text-sm mb-2">实时标注结果</div>
            <div v-if="!liveLabels.length" class="text-slate-500 italic py-4">标注结果将随精修块实时出现…</div>
            <transition-group v-else name="live-pop" tag="div" class="space-y-3">
              <div v-for="(u, i) in liveLabels" :key="'l-' + i" class="live-result-card flex items-start gap-3 p-3 rounded-xl bg-slate-800/90 border-l-4 border-emerald-400 shadow-md">
                <div class="shrink-0">
                  <img v-if="memberAvatarUrl(u.speaker)" :src="memberAvatarUrl(u.speaker)" :alt="displayName(u.speaker)" class="w-10 h-10 rounded-full object-cover ring-2 ring-emerald-400/50" />
                  <div v-else class="w-10 h-10 rounded-full bg-slate-600 flex items-center justify-center text-slate-300 font-bold ring-2 ring-emerald-400/30">{{ (u.speaker || '?').charAt(0) }}</div>
                </div>
                <div class="flex-1 min-w-0">
                  <div class="flex flex-wrap items-center gap-2 text-xs mb-0.5">
                    <span class="font-semibold text-emerald-300">{{ displayName(u.speaker) }}</span>
                    <span v-if="u.start != null && u.end != null" class="text-slate-400">{{ formatTime(u.start) }} – {{ formatTime(u.end) }}</span>
                    <span v-if="u.label" class="px-1.5 py-0.5 rounded bg-emerald-900/50 text-emerald-200">{{ u.label }}</span>
                  </div>
                  <p class="text-slate-100 text-sm leading-relaxed">{{ u.text ?? '' }}</p>
                  <p v-if="u.reason" class="text-slate-400 text-xs mt-1">{{ u.reason }}</p>
                </div>
              </div>
            </transition-group>
          </div>
        </section>

        <!-- 3. 流水线进度（终止后自动提交，并自动执行指标与评价） -->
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
            <p class="text-gray-500 text-sm mb-2">终止录音后已自动触发指标与评价；可在此重新计算。</p>
            <button
              type="button"
              class="px-5 py-2.5 rounded-xl font-medium text-white bg-primary-500 hover:bg-primary-600 disabled:opacity-50"
              :disabled="metricsEvalRunning"
              @click="runMetricsEval"
            >
              {{ metricsEvalRunning ? '计算中…' : '重新计算指标与评价' }}
            </button>
          </div>
          <div v-if="task && task.status === 'completed' && task.discussion_id" class="mt-4 pt-4 border-t border-gray-100">
            <p class="text-gray-600 text-sm flex items-center gap-2">
              <span class="px-2 py-1 rounded-lg bg-green-100 text-green-700 text-xs font-medium">已写入讨论</span>
            </p>
          </div>
          <div v-else-if="showSubmitToDiscussion" class="mt-4 pt-4 border-t border-gray-100">
            <p class="text-gray-500 text-sm mb-2">流水线已完成，可将结果写入讨论表（与浅层流水线一致）。</p>
            <router-link
              :to="'/pipeline/' + taskId"
              class="inline-flex items-center gap-1 px-5 py-2.5 rounded-xl font-medium text-white bg-primary-500 hover:bg-primary-600 transition"
            >
              去任务详情提交到讨论
            </router-link>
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
      recordState: 'idle', // 'idle' | 'recording' | 'paused' | 'draining' | 'terminated'
      wsConnecting: false,
      ws: null,
      stream: null,
      audioCtx: null,
      source: null,
      processor: null,
      samples: [],
      samplesForBlob: [], // 全程累积，用于最终 WAV 与波形绘制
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
      chunkSecondsLocked: false,
      autoRunMetricsEvalDone: false,
      recordingStartTime: null, // 本次开始录音的时间戳（毫秒）
      recordingPausedAt: null,   // 暂停时的已录时长（秒），用于显示
      waveformWidth: 800,
      waveformAnimationId: null,
      waveformLastDrawTime: 0,
      waveformThrottleMs: 80
    }
  },
  computed: {
    isRecordingOrPaused() {
      return this.recordState === 'recording' || this.recordState === 'paused'
    },
    /** 当前已录时长（秒），录音中实时增加，暂停时固定为 recordingPausedAt，draining 时用 samplesForBlob 推算 */
    recordingDurationSec() {
      if (this.recordState === 'paused' && this.recordingPausedAt != null) return this.recordingPausedAt
      if (this.recordState === 'draining' || this.recordState === 'terminated') {
        return this.samplesForBlob.length / SAMPLE_RATE
      }
      if (this.recordingStartTime == null) return 0
      return (Date.now() - this.recordingStartTime) / 1000
    },
    recordingDurationText() {
      const s = Math.floor(this.recordingDurationSec)
      const m = Math.floor(s / 60)
      const sec = s % 60
      return `${m}:${String(sec).padStart(2, '0')}`
    },
    timeTicks() {
      const total = Math.ceil(this.recordingDurationSec) || 1
      const step = total <= 10 ? 1 : total <= 60 ? 5 : 15
      const ticks = []
      for (let t = 0; t <= total; t += step) ticks.push(t)
      if (ticks[ticks.length - 1] !== total) ticks.push(total)
      return ticks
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
    },
    /** 允许开始录音：无任务或任务为草稿/失败，且已选参与人 */
    canStartRecording() {
      if (!this.task) return true
      return this.task.status === 'draft' || this.task.status === 'failed'
    },
    /** 深层流水线已完成且未写入讨论时，显示「去任务详情提交到讨论」 */
    showSubmitToDiscussion() {
      return this.taskId && this.task && this.task.status === 'completed' && !this.task.discussion_id
    }
  },
  watch: {
    '$route.params.id'(id) {
      this.taskId = id || null
      if (this.taskId) this.loadTask()
      else this.task = null
    }
  },
  beforeRouteLeave(to, from, next) {
    if (this.recordState === 'recording' || this.recordState === 'paused') {
      if (!window.confirm('正在录音或已暂停，离开后未提交的录音将丢失，任务会保留，可稍后回到该任务继续。是否离开？')) {
        next(false)
        return
      }
      this._teardownRecording()
    }
    next()
  },
  mounted() {
    this.taskId = this.$route.params.id || null
    this.fetchUserType()
    if (this.taskId) this.loadTask()
    window.addEventListener('beforeunload', this._onBeforeUnload)
  },
  beforeUnmount() {
    window.removeEventListener('beforeunload', this._onBeforeUnload)
    this._stopWaveformDraw()
    this._teardownRecording()
    if (this.pollTimer) clearInterval(this.pollTimer)
  },
  methods: {
    memberBySpeaker(speaker) {
      if (!speaker) return null
      const s = String(speaker).trim()
      return this.members.find(
        m => (m.student_id != null && String(m.student_id) === s) || (m.student_name && m.student_name.trim() === s)
      ) || null
    },
    memberAvatarUrl(speaker) {
      const m = this.memberBySpeaker(speaker)
      const url = m?.avatar_url
      if (!url) return ''
      if (url.startsWith('http')) return url
      const base = process.env.VUE_APP_DJANGO_URL || ''
      return base ? `${base.replace(/\/$/, '')}${url.startsWith('/') ? url : '/' + url}` : url
    },
    displayName(speaker) {
      const m = this.memberBySpeaker(speaker)
      return (m && m.student_name) || speaker || '?'
    },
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
    loadTask() {
      if (!this.taskId) return
      axios.get('/api/pipeline/tasks/' + this.taskId + '/').then(res => {
        this.task = res.data
      }).catch(() => {})
    },
    _onBeforeUnload(e) {
      if (this.recordState === 'recording' || this.recordState === 'paused') {
        e.preventDefault()
        e.returnValue = '正在录音或已暂停，离开后未提交的录音将丢失，任务会保留。是否离开？'
      }
    },
    _stopWaveformDraw() {
      if (this.waveformAnimationId != null) {
        cancelAnimationFrame(this.waveformAnimationId)
        this.waveformAnimationId = null
      }
    },
    _drawWaveform() {
      const canvas = this.$refs.waveformCanvas
      if (!canvas || (!this.isRecordingOrPaused && this.recordState !== 'draining')) return
      const now = Date.now()
      if (now - this.waveformLastDrawTime < this.waveformThrottleMs) {
        this.waveformAnimationId = requestAnimationFrame(() => this._drawWaveform())
        return
      }
      this.waveformLastDrawTime = now
      const ctx = canvas.getContext('2d')
      const w = this.waveformWidth
      const h = 80
      const arr = this.samplesForBlob.length ? this.samplesForBlob : this.samples
      const len = arr.length
      ctx.fillStyle = '#0f172a'
      ctx.fillRect(0, 0, w, h)
      const mid = h / 2
      const amp = mid - 6
      if (len >= 2) {
        let max = 0.001
        const step = Math.max(1, Math.floor(len / (w * 2)))
        for (let i = 0; i < len; i += step) {
          const v = Math.abs(arr[i])
          if (v > max) max = v
        }
        const scale = Math.max(max, 0.05)
        ctx.fillStyle = 'rgba(56, 189, 248, 0.7)'
        ctx.beginPath()
        ctx.moveTo(0, mid)
        for (let x = 0; x < w; x++) {
          const i = Math.min(Math.floor((x / w) * len), len - 1)
          const v = (arr[i] || 0) / scale
          const y = mid - v * amp
          ctx.lineTo(x, y)
        }
        ctx.lineTo(w, mid)
        for (let x = w - 1; x >= 0; x--) {
          const i = Math.min(Math.floor((x / w) * len), len - 1)
          const v = (arr[i] || 0) / scale
          const y = mid + v * amp
          ctx.lineTo(x, y)
        }
        ctx.closePath()
        ctx.fill()
        ctx.strokeStyle = 'rgba(56, 189, 248, 0.9)'
        ctx.lineWidth = 1
        ctx.beginPath()
        ctx.moveTo(0, mid)
        for (let x = 0; x < w; x++) {
          const i = Math.min(Math.floor((x / w) * len), len - 1)
          const v = (arr[i] || 0) / scale
          ctx.lineTo(x, mid - v * amp)
        }
        ctx.stroke()
      } else {
        ctx.fillStyle = 'rgba(56, 189, 248, 0.2)'
        ctx.fillRect(0, mid - 2, w, 4)
      }
      this.waveformAnimationId = requestAnimationFrame(() => this._drawWaveform())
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
      this.recordingStartTime = Date.now()
      this.recordingPausedAt = null
      this.samples = []
      this.samplesForBlob = []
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
        for (let i = 0; i < input.length; i++) {
          this.samples.push(input[i])
          this.samplesForBlob.push(input[i])
        }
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
            this.recordState = 'recording'
            showMessage('已连接，开始录音', 'info')
            this.$nextTick(() => {
              this._stopWaveformDraw()
              this._drawWaveform()
            })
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
              // 精修+标注：用「当前已累积的整段转写」请求一次，返回的是整段的精修/标注结果。
              // 必须用整体替换（liveRefined = ref），不能 push 追加，否则同一段话会被多次精修并重复展示，造成语义重叠。
              const payload = this.liveTranscripts.map(u => ({
                speaker: u.speaker ?? '',
                text: u.text ?? '',
                start: u.start,
                end: u.end
              }))
              if (!payload.length) return
              axios.post('/api/pipeline/live-refine-label/', {
                student_ids: this.selectedStudentIds,
                utterances: payload
              }).then(res => {
                const ref = res.data?.refined || []
                const lab = res.data?.labeled || []
                this.liveRefined = ref
                this.liveLabels = lab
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
    pauseLiveRecording() {
      if (this.liveInterval) {
        clearInterval(this.liveInterval)
        this.liveInterval = null
      }
      this.recordingPausedAt = this.recordingDurationSec
      this.recordState = 'paused'
      showMessage('已暂停', 'info')
    },
    resumeLiveRecording() {
      if (this.recordingPausedAt != null) {
        this.recordingStartTime = Date.now() - this.recordingPausedAt * 1000
        this.recordingPausedAt = null
      }
      this.recordState = 'recording'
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
      showMessage('已继续录音', 'info')
    },
    async terminateRecording() {
      if (this.recordState === 'draining') return
      if (this.liveInterval) {
        clearInterval(this.liveInterval)
        this.liveInterval = null
      }
      if (this.ws && this.ws.readyState === WebSocket.OPEN && this.samples.length > 0) {
        this.recordState = 'draining'
        const chunkSecs = this.chunkSeconds
        const need = SAMPLE_RATE * chunkSecs
        while (this.samples.length >= need) {
          const chunk = this.samples.splice(0, need)
          const b64 = await blobToBase64(encodeWav(chunk, SAMPLE_RATE))
          if (b64 && b64.length > 100 && this.ws && this.ws.readyState === WebSocket.OPEN) {
            this.chunkIndex += 1
            this.ws.send(JSON.stringify({ type: 'audio', data: b64, chunk_index: this.chunkIndex }))
          }
        }
      }
      this._teardownRecording()
      if (this.recordedBlob && this.selectedStudentIds.length) {
        this.submitRecordedAndRunPipeline()
      }
    },
    _teardownRecording() {
      this._stopWaveformDraw()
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
      this.recordState = 'terminated'
      this.wsConnecting = false
      if (this.samplesForBlob.length > 0) {
        this.recordedBlob = encodeWav(this.samplesForBlob, SAMPLE_RATE)
      }
    },
    async submitRecordedAndRunPipeline() {
      if (!this.recordedBlob || !this.selectedStudentIds.length) return
      this.uploading = true
      this.error = ''
      try {
        let targetId = this.taskId
        if (!targetId) {
          const createRes = await axios.post('/api/pipeline/tasks/', {})
          const task = createRes.data
          if (!task?.id) {
            showMessage('创建任务失败')
            return
          }
          targetId = task.id
        }
        const fd = new FormData()
        fd.append('audio', this.recordedBlob, 'recording.wav')
        fd.append('audio_filename', 'recording.wav')
        fd.append('student_ids', JSON.stringify(this.selectedStudentIds))
        fd.append('is_deep_pipeline', 'true')
        fd.append('language', 'zh')
        await axios.patch('/api/pipeline/tasks/' + targetId + '/', fd)
        const startPayload = { is_deep_pipeline: true }
        if (this.liveLabels && this.liveLabels.length > 0) {
          startPayload.labeled_utterances = this.liveLabels.map(u => ({
            start: u.start,
            end: u.end,
            speaker: u.speaker,
            text: u.text,
            label: u.label,
            reason: u.reason
          }))
        }
        await axios.post('/api/pipeline/tasks/' + targetId + '/start/', startPayload)
        this.taskId = targetId
        showMessage(this.liveLabels?.length ? '已提交标注结果，正在计算指标与评价…' : '已提交，流水线执行中', 'info')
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
          const runs = this.task?.step_runs || []
          const step3 = runs.find(s => s.step_order === 3)
          const step4 = runs.find(s => s.step_order === 4)
          if (this.task.status === 'completed' && step3?.status === 'success' && step4?.status === 'skipped' && !this.autoRunMetricsEvalDone) {
            this.autoRunMetricsEvalDone = true
            this.runMetricsEval()
          }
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

/* 实时结果从左到右弹出 */
.live-pop-enter-from {
  transform: translateX(-24px);
  opacity: 0;
}
.live-pop-enter-to {
  transform: translateX(0);
  opacity: 1;
}
.live-pop-enter-active {
  transition: transform 0.3s ease-out, opacity 0.25s ease-out;
}
.live-pop-move {
  transition: transform 0.3s ease;
}
</style>
