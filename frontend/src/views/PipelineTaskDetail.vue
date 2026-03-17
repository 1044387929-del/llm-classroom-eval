<template>
  <div class="max-w-5xl mx-auto px-6 py-10 pipeline-task-detail">
    <div class="flex justify-between items-center mb-6">
      <router-link to="/pipeline" class="text-primary-600 hover:text-primary-700 text-sm font-medium">← 返回列表</router-link>
      <button type="button" class="text-red-600 hover:underline text-sm" @click="deleteTask">删除此任务</button>
    </div>
    <h1 class="text-2xl font-bold text-gray-900 mb-1">
      <span v-if="task">{{ task.is_deep_pipeline ? '深层' : '浅层' }}流水线任务</span>
      <span v-else>流水线任务</span>
      <span v-if="task" class="text-gray-500 font-normal text-lg">{{ task.id.substring(0, 8) }}</span>
    </h1>
    <p v-if="task" class="text-gray-500 text-sm mb-6">{{ statusHint }}</p>

    <p v-if="loading && !task" class="text-gray-500 py-8">加载中…</p>
    <p v-else-if="error" class="text-red-600">{{ error }}</p>

    <template v-else-if="task">
      <!-- 草稿表单 -->
      <div v-show="task.status === 'draft'" class="space-y-6 card-base p-6">
        <!-- 浅层：上传音频；深层：在录音页录制 -->
        <div v-if="!task.is_deep_pipeline">
          <label class="block text-sm font-medium text-gray-700 mb-2">讨论音频</label>
          <div class="flex items-center gap-2">
            <input
              ref="audioInput"
              type="file"
              accept=".wav,.mp3,.ogg,.flac,.m4a,.webm"
              class="text-sm"
              @change="onAudioChange"
            />
            <span class="text-sm text-gray-500">{{ audioFileName || '未选择文件' }}</span>
          </div>
          <audio v-if="task.audio_url" :src="task.audio_url" controls class="mt-2 w-full max-w-md" />
        </div>
        <div v-else class="rounded-lg bg-teal-50 border border-teal-100 px-4 py-3 text-sm text-teal-800">
          深层任务在「进入录音」后于录音页现场录制，无需在此上传音频。请先填写下方参数并保存，再点击「进入录音」。
        </div>

        <div>
          <label class="block text-sm font-medium text-gray-700 mb-2">参与人（需已上传声纹）</label>
          <p v-if="membersLoading" class="text-sm text-gray-500">加载中…</p>
          <ul v-else class="space-y-2">
            <li v-for="m in members" :key="m.student_id" :class="{ 'opacity-60': !m.has_voice }">
              <label class="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  :value="m.student_id"
                  :disabled="!m.has_voice"
                  v-model="selectedStudentIds"
                />
                <span>{{ m.student_name || m.student_id }}{{ m.has_voice ? '' : ' [未上传声纹]' }}</span>
              </label>
            </li>
            <li v-if="!members.length && !membersLoading" class="text-gray-500 text-sm">暂无同组成员</li>
          </ul>
        </div>

        <div>
          <label class="block text-sm font-medium text-gray-700 mb-2">科目</label>
          <select v-model="form.subject" class="border rounded px-3 py-2 text-sm w-full max-w-xs">
            <option value="">选填</option>
            <option v-for="s in options.subjects" :key="s" :value="s">{{ s }}</option>
          </select>
        </div>

        <div>
          <label class="block text-sm font-medium text-gray-700 mb-2">讨论 ID</label>
          <div class="flex items-center gap-2">
            <span class="text-sm text-gray-600">{{ form.discussion_id || '—' }}</span>
            <button type="button" class="px-3 py-1 rounded border text-sm hover:bg-gray-50" @click="genDiscussionId">生成</button>
          </div>
        </div>

        <div>
          <label class="block text-sm font-medium text-gray-700 mb-2">讨论时间</label>
          <span class="text-sm text-gray-600">{{ formatUnixTime(form.discussion_timestamp) }}</span>
        </div>

        <div>
          <label class="block text-sm font-medium text-gray-700 mb-2">教师工号</label>
          <select v-model="form.teacher_id" class="border rounded px-3 py-2 text-sm w-full max-w-xs">
            <option value="">选填</option>
            <option v-for="t in options.teachers" :key="t.teacher_id" :value="t.teacher_id">
              {{ t.teacher_name || t.teacher_id }} ({{ t.teacher_id }})
            </option>
          </select>
        </div>

        <div v-if="!task.is_deep_pipeline">
          <label class="flex items-center gap-2 cursor-pointer">
            <input v-model="form.is_streaming" type="checkbox" />
            <span class="text-sm">流式执行（可实时查看每步结果，选定后不可更改）</span>
          </label>
        </div>

        <div class="flex flex-wrap gap-3 items-center">
          <button
            type="button"
            class="px-4 py-2 rounded border hover:bg-gray-50"
            :disabled="saving"
            @click="saveDraft"
          >
            {{ saving ? '保存中…' : '保存' }}
          </button>
          <template v-if="task.is_deep_pipeline">
            <button
              type="button"
              class="px-4 py-2 rounded font-medium text-white bg-accent-teal hover:bg-teal-600 transition disabled:opacity-50"
              :disabled="saving"
              @click="saveDraftAndGoLive"
            >
              {{ saving ? '保存中…' : '保存并进入录音' }}
            </button>
            <span class="text-sm text-gray-500">会先保存科目、讨论 ID 等参数，再跳转录音页。</span>
          </template>
          <template v-else>
            <button
              type="button"
              class="btn-primary"
              :disabled="saving"
              @click="startPipeline"
            >
              开始执行
            </button>
          </template>
        </div>
      </div>

      <!-- 执行中/已完成面板：流水线步骤节点 + 内容区 -->
      <div v-show="task.status !== 'draft'" class="space-y-6">
        <div v-if="task.status === 'running' || task.status === 'paused'" class="px-4 py-3 rounded-xl bg-blue-50 border border-blue-100 text-sm text-blue-800 flex items-center gap-2">
          <span class="w-2 h-2 rounded-full bg-blue-500 animate-pulse" />
          流水线执行中，页面自动更新…
        </div>
        <p class="text-sm text-gray-600">
          状态：<strong>{{ statusLabel(task.status) }}</strong> · 当前步骤 {{ task.current_step || 0 }}/5
          <span v-if="task.is_streaming" class="ml-2 px-2 py-0.5 rounded-lg bg-primary-100 text-primary-700 text-xs">流式</span>
          <span v-if="task.status === 'completed' && task.discussion_id" class="ml-2 px-2 py-0.5 rounded-lg bg-green-100 text-green-700 text-xs">已写入讨论</span>
          <span v-else-if="task.status === 'completed' && !task.discussion_id" class="ml-2 px-2 py-0.5 rounded-lg bg-amber-100 text-amber-700 text-xs">未写入讨论</span>
        </p>
        <audio v-if="task.audio_url" :src="task.audio_url" controls class="w-full max-w-md rounded-lg" />
        <!-- 已完成未写入讨论时：可补填讨论信息再确认 -->
        <div v-if="showConfirmRow" class="rounded-xl border border-amber-200 bg-amber-50/80 p-4 space-y-3">
          <p class="text-sm font-medium text-amber-800">写入讨论前请确认以下信息（缺失时可在此补填）</p>
          <div class="flex flex-wrap gap-4 items-center">
            <div>
              <label class="text-xs text-gray-600 mr-2">科目</label>
              <select v-model="form.subject" class="border rounded px-2 py-1.5 text-sm w-40">
                <option value="">请选择</option>
                <option v-for="s in options.subjects" :key="s" :value="s">{{ s }}</option>
              </select>
            </div>
            <div>
              <label class="text-xs text-gray-600 mr-2">讨论 ID</label>
              <span class="text-sm text-gray-700 mr-2">{{ form.discussion_id || '—' }}</span>
              <button type="button" class="px-2 py-1 rounded border text-xs hover:bg-white" @click="genDiscussionId">生成</button>
            </div>
            <div>
              <label class="text-xs text-gray-600 mr-2">讨论时间</label>
              <span class="text-sm text-gray-700">{{ formatUnixTime(form.discussion_timestamp) }}</span>
            </div>
          </div>
        </div>
        <div class="flex flex-wrap gap-3">
          <button
            v-if="task.status === 'running'"
            type="button"
            class="px-4 py-2 rounded-lg border border-gray-300 hover:bg-gray-50 text-sm"
            @click="resumePipeline"
          >
            断点续跑
          </button>
          <button
            v-if="showConfirmRow"
            type="button"
            class="btn-primary"
            :disabled="saving"
            @click="confirmDiscussion"
          >
            确认并写入讨论
          </button>
          <span v-if="confirmError" class="text-red-600 text-sm self-center">{{ confirmError }}</span>
        </div>

        <!-- 流水线步骤节点（Django 风格） -->
        <div class="pipeline-steps flex flex-wrap items-center gap-0">
          <template v-for="(s, idx) in sortedSteps" :key="s.step_order">
            <span v-if="idx > 0" :class="['pipeline-connector w-6 h-0.5 shrink-0', sortedSteps[idx - 1].status === 'success' ? 'bg-green-400' : 'bg-gray-200']" />
            <div
              :class="['pipeline-step-node flex flex-col items-center min-w-[90px] px-4 py-3 rounded-xl cursor-pointer transition border-2', selectedStepOrder === s.step_order ? 'border-primary-500 bg-primary-50 shadow-md' : 'border-gray-200 hover:border-gray-300 hover:bg-gray-50', stepNodeStatusClass(s.status)]"
              @click="selectedStepOrder = s.step_order"
            >
              <span class="font-semibold text-gray-900 text-sm">{{ stepName(s.step_order) }}</span>
              <span :class="['text-xs px-2 py-0.5 rounded mt-1', stepBadgeClass(s.status)]">{{ stepStatusLabel(s.status) }}</span>
              <span v-if="stepSummary(s)" class="text-xs text-gray-500 mt-1 truncate max-w-[100px]" :title="stepSummary(s)">{{ stepSummary(s) }}</span>
            </div>
          </template>
        </div>

        <!-- 选中步骤内容卡片 -->
        <div class="card-base p-6">
          <h2 class="text-lg font-semibold text-gray-900 mb-2 pb-3 border-b border-gray-100">{{ selectedStep ? stepName(selectedStep.step_order) : '—' }}</h2>
          <p v-if="selectedStep" class="text-gray-600 text-sm mb-4">{{ stepContentSummary }}</p>
          <div v-if="selectedStep && selectedStep.error_message" class="text-red-600 text-sm p-3 bg-red-50 rounded-lg">{{ selectedStep.error_message }}</div>
          <div v-else-if="selectedStepOutput && selectedStepOutput.utterances && selectedStepOutput.utterances.length" class="space-y-3 max-h-[50vh] overflow-y-auto">
            <div
              v-for="(u, i) in selectedStepOutput.utterances"
              :key="i"
              class="utterance-card flex gap-3 p-4 rounded-xl bg-slate-50 border-l-4 border-primary-brand"
            >
              <div class="shrink-0">
                <span class="w-9 h-9 rounded-full bg-white/80 flex items-center justify-center text-sm font-semibold text-gray-700">{{ (u.speaker || '?').charAt(0) }}</span>
              </div>
              <div class="flex-1 min-w-0">
                <div class="flex flex-wrap items-center gap-2 text-sm mb-1">
                  <span class="font-semibold text-gray-800">{{ u.speaker || '—' }}</span>
                  <span v-if="u.label" class="px-2 py-0.5 rounded text-xs bg-gray-200 text-gray-600">{{ u.label }}</span>
                  <span v-if="u.reason" class="text-xs text-gray-500">{{ u.reason }}</span>
                </div>
                <p class="text-gray-700 leading-relaxed">{{ u.text }}</p>
              </div>
            </div>
          </div>
          <pre v-else-if="selectedStepOutput && selectedStepOutput.metrics" class="text-sm bg-gray-900 text-gray-100 p-4 rounded-xl overflow-auto max-h-80">{{ JSON.stringify(selectedStepOutput.metrics, null, 2) }}</pre>
          <div v-else-if="selectedStepOutput && selectedStepOutput.evaluation" class="text-gray-700 leading-relaxed whitespace-pre-wrap">{{ typeof selectedStepOutput.evaluation === 'string' ? selectedStepOutput.evaluation : JSON.stringify(selectedStepOutput.evaluation, null, 2) }}</div>
          <pre v-else-if="selectedStepOutput" class="text-xs bg-gray-50 p-4 rounded-xl overflow-x-auto text-gray-700">{{ JSON.stringify(selectedStepOutput, null, 2) }}</pre>
          <p v-else class="text-gray-500 text-sm py-4">{{ selectedStep && (selectedStep.status === 'running' || selectedStep.status === 'pending') ? '执行中，请稍候…' : selectedStep ? '暂无输出' : '点击上方步骤查看' }}</p>
        </div>
      </div>
    </template>
  </div>
</template>

<script>
import axios from 'axios'
import showMessage from '@/utils/message'

export default {
  name: 'PipelineTaskDetail',
  data() {
    return {
      loading: true,
      error: '',
      task: null,
      members: [],
      membersLoading: false,
      options: { subjects: [], teachers: [] },
      form: {
        subject: '',
        discussion_id: '',
        discussion_timestamp: '',
        teacher_id: '',
        is_streaming: false
      },
      selectedStudentIds: [],
      audioFile: null,
      saving: false,
      confirmError: '',
      selectedStepOrder: 1,
      pollTimer: null
    }
  },
  computed: {
    sortedSteps() {
      const steps = this.task?.step_runs || []
      return [...steps].sort((a, b) => (a.step_order || 0) - (b.step_order || 0))
    },
    selectedStep() {
      return this.sortedSteps.find(s => s.step_order === this.selectedStepOrder) || this.sortedSteps[0]
    },
    selectedStepOutput() {
      const s = this.selectedStep
      if (!s || !s.output) return null
      const o = s.output
      return typeof o === 'string' ? (() => { try { return JSON.parse(o) } catch { return null } })() : o
    },
    stepContentSummary() {
      const o = this.selectedStepOutput
      if (!o) return ''
      if (o.utterances && o.utterances.length) return `共 ${o.utterances.length} 条发言`
      if (o.metrics) return `参与人数：${o.metrics.participant_count ?? '-'}；发言条数：${o.metrics.utterance_count ?? '-'}`
      if (o.evaluation) return '评价已生成'
      return ''
    },
    taskId() {
      return this.$route.params.id
    },
    audioFileName() {
      return this.audioFile ? this.audioFile.name : (this.task && this.task.audio_filename) || ''
    },
    statusHint() {
      if (!this.task) return ''
      const s = this.statusLabel(this.task.status)
      const step = this.task.current_step ? `，当前步骤 ${this.task.current_step}/5` : ''
      const discussion = this.task.status === 'completed' && this.task.discussion_id ? '，已写入讨论' : (this.task.status === 'completed' && !this.task.discussion_id ? '，未写入讨论' : '')
      return `状态：${s}${step}${discussion}`
    },
    showConfirmRow() {
      return this.task && this.task.status === 'completed' && !this.task.discussion_id
    }
  },
  mounted() {
    this.loadTask()
  },
  beforeUnmount() {
    if (this.pollTimer) clearInterval(this.pollTimer)
  },
  methods: {
    statusLabel(s) {
      const map = { draft: '草稿', pending: '待执行', running: '执行中', paused: '已暂停', completed: '已完成', failed: '失败' }
      return map[s] || s
    },
    stepName(order) {
      const map = { 1: '转录', 2: '精修', 3: '标注', 4: '指标', 5: '评价' }
      return map[order] || ('步骤' + order)
    },
    stepStatusLabel(s) {
      const map = { pending: '待执行', running: '执行中', success: '成功', failed: '失败', skipped: '已跳过' }
      return map[s] || s
    },
    stepStatusClass(s) {
      if (s === 'success') return 'text-green-600'
      if (s === 'failed') return 'text-red-600'
      if (s === 'running') return 'text-blue-600'
      return 'text-gray-500'
    },
    formatUnixTime(ts) {
      if (!ts) return '—'
      const n = parseInt(String(ts).trim(), 10)
      if (isNaN(n)) return '—'
      return new Date(n * 1000).toLocaleString('zh-CN')
    },
    stepSummary(step) {
      if (!step || step.status !== 'success' || !step.output) return ''
      const o = typeof step.output === 'string' ? (() => { try { return JSON.parse(step.output) } catch { return {} } })() : step.output
      if (step.step_order <= 3 && o.utterances?.length) return o.utterances.length + ' 条'
      if (step.step_order === 4 && o.metrics) return '参与 ' + (o.metrics.participant_count ?? '-') + ' 人'
      if (step.step_order === 5 && o.evaluation) return '已生成'
      return ''
    },
    stepNodeStatusClass(s) {
      if (s === 'success') return ''
      if (s === 'running') return ''
      if (s === 'failed') return 'border-red-200'
      return ''
    },
    stepBadgeClass(s) {
      if (s === 'success') return 'bg-green-100 text-green-700'
      if (s === 'failed') return 'bg-red-100 text-red-700'
      if (s === 'running') return 'bg-blue-100 text-blue-700'
      return 'bg-gray-100 text-gray-600'
    },
    genDiscussionId() {
      const uuid = typeof crypto !== 'undefined' && crypto.randomUUID ? crypto.randomUUID() : 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, c => {
        const r = Math.random() * 16 | 0
        return (c === 'x' ? r : (r & 0x3 | 0x8)).toString(16)
      })
      const unix = Math.floor(Date.now() / 1000)
      this.form.discussion_id = uuid
      this.form.discussion_timestamp = String(unix)
      showMessage('已生成讨论 ID 与时间', 'info')
    },
    onAudioChange(e) {
      this.audioFile = e.target && e.target.files && e.target.files[0]
    },
    loadTask(isPolling = false) {
      if (!isPolling) {
        this.loading = true
        this.error = ''
      }
      axios
        .get('/api/pipeline/tasks/' + this.taskId + '/')
        .then(res => {
          this.task = res.data
          this.form.subject = this.task.subject || ''
          this.form.discussion_id = this.task.discussion_id || this.task.reserved_discussion_id || ''
          this.form.discussion_timestamp = this.task.discussion_timestamp || ''
          this.form.teacher_id = this.task.teacher_id || ''
          this.form.is_streaming = !!this.task.is_streaming
          this.selectedStudentIds = this.task.student_ids || []

          if (this.task.status === 'draft') {
            this.loadOptions()
            this.loadGroupMembers()
          } else if (this.task.status === 'completed' && !this.task.discussion_id) {
            // 补填讨论信息时也需要科目、教师下拉选项
            this.loadOptions()
          } else {
            if (this.task.status === 'running' || this.task.status === 'pending') {
              if (this.pollTimer) clearInterval(this.pollTimer)
              const ms = this.task.is_streaming ? 3000 : 6000
              this.pollTimer = setInterval(() => this.loadTask(true), ms)
            } else if (this.pollTimer) {
              clearInterval(this.pollTimer)
              this.pollTimer = null
            }
          }
        })
        .catch(err => {
          if (!isPolling) {
            if (err.response?.status === 401) {
              localStorage.removeItem('accessToken')
              localStorage.removeItem('refreshToken')
              this.$router.push('/login')
            } else if (err.response?.status === 404) {
              this.error = '任务不存在或无权查看'
            } else {
              this.error = '加载失败'
            }
          }
        })
        .finally(() => { if (!isPolling) this.loading = false })
    },
    loadOptions() {
      axios.get('/api/pipeline/options/').then(res => {
        if (res.data) {
          this.options.subjects = res.data.subjects || []
          this.options.teachers = res.data.teachers || []
        }
      })
    },
    loadGroupMembers() {
      this.membersLoading = true
      axios.get('/api/pipeline/group-members/').then(res => {
        this.members = (res.data && res.data.members) || []
      }).finally(() => { this.membersLoading = false })
    },
    buildFormData() {
      const fd = new FormData()
      if (this.audioFile) fd.append('audio', this.audioFile)
      fd.append('student_ids', JSON.stringify(this.selectedStudentIds))
      fd.append('subject', this.form.subject || '')
      fd.append('discussion_id', this.form.discussion_id || '')
      fd.append('discussion_timestamp', this.form.discussion_timestamp || '')
      fd.append('teacher_id', this.form.teacher_id || '')
      fd.append('is_streaming', this.form.is_streaming ? 'true' : 'false')
      return fd
    },
    saveDraft() {
      if (this.saving) return
      this.saving = true
      axios
        .patch('/api/pipeline/tasks/' + this.taskId + '/', this.buildFormData())
        .then(() => {
          showMessage('保存成功', 'info')
          this.loadTask()
        })
        .catch(err => showMessage((err.response && err.response.data && err.response.data.error) || '保存失败'))
        .finally(() => { this.saving = false })
    },
    saveDraftAndGoLive() {
      if (this.saving) return
      if (!this.form.discussion_id || !(this.form.discussion_timestamp || '').trim() || !(this.form.subject || '').trim()) {
        showMessage('请先填写科目、并点击「生成」生成讨论 ID 与时间后再进入录音', 'warning')
        return
      }
      this.saving = true
      axios
        .patch('/api/pipeline/tasks/' + this.taskId + '/', this.buildFormData())
        .then(() => {
          showMessage('已保存参数，正在进入录音页…', 'info')
          this.$router.push('/pipeline/' + this.taskId + '/live')
        })
        .catch(err => showMessage((err.response && err.response.data && err.response.data.error) || '保存失败'))
        .finally(() => { this.saving = false })
    },
    startPipeline() {
      if (!this.selectedStudentIds.length) {
        showMessage('请至少勾选一名已上传声纹的参与人')
        return
      }
      if (!this.audioFile && !(this.task && this.task.audio_filename)) {
        showMessage('请先选择音频文件并保存')
        return
      }
      this.saving = true
      const fd = this.buildFormData()
      axios
        .patch('/api/pipeline/tasks/' + this.taskId + '/', fd)
        .then(() => axios.post('/api/pipeline/tasks/' + this.taskId + '/start/'))
        .then(res => {
          if (res.status === 202) {
            showMessage('已提交，流水线在后台执行', 'info')
            this.loadTask()
          } else {
            showMessage((res.data && res.data.error) || '提交失败')
          }
        })
        .catch(err => showMessage((err.response && err.response.data && err.response.data.error) || '提交失败'))
        .finally(() => { this.saving = false })
    },
    resumePipeline() {
      axios.post('/api/pipeline/tasks/' + this.taskId + '/start/').then(() => {
        showMessage('已提交续跑', 'info')
        this.loadTask()
      })
    },
    confirmDiscussion() {
      this.confirmError = ''
      if (!(this.form.subject || '').trim() || !(this.form.discussion_id || '').trim() || !(this.form.discussion_timestamp || '').trim()) {
        this.confirmError = '请补全科目、讨论 ID 与讨论时间（可点击「生成」生成 ID 与时间）'
        return
      }
      this.saving = true
      const body = {
        subject: (this.form.subject || '').trim(),
        discussion_id: (this.form.discussion_id || '').trim(),
        discussion_timestamp: (this.form.discussion_timestamp || '').trim()
      }
      axios
        .post('/api/pipeline/tasks/' + this.taskId + '/confirm-discussion/', body)
        .then(res => {
          if (res.status === 200) {
            showMessage('已写入讨论', 'info')
            this.loadTask()
          } else {
            const msg = (res.data && res.data.error) || '确认失败'
            const list = res.data && res.data.errors && Array.isArray(res.data.errors)
            const detail = (res.data && res.data.detail) ? String(res.data.detail) : ''
            this.confirmError = list ? `${msg}：${res.data.errors.join('；')}` : (detail ? `${msg}：${detail}` : msg)
          }
        })
        .catch(err => {
          const d = err.response && err.response.data
          const msg = (d && d.error) || (d && d.detail) || '确认失败'
          const list = d && d.errors && Array.isArray(d.errors)
          const detail = (d && d.detail) ? String(d.detail) : ''
          if (list) {
            this.confirmError = `${msg}：${d.errors.join('；')}`
          } else {
            this.confirmError = detail ? `${msg}：${detail}` : msg
          }
        })
        .finally(() => { this.saving = false })
    },
    deleteTask() {
      if (!confirm('确定要删除此流水线任务吗？删除后无法恢复。')) return
      axios
        .delete('/api/pipeline/tasks/' + this.taskId + '/')
        .then(res => {
          if (res.status === 204) {
            showMessage('已删除', 'info')
            this.$router.push('/pipeline')
          } else {
            showMessage('删除失败')
          }
        })
        .catch(() => showMessage('删除失败'))
    }
  }
}
</script>