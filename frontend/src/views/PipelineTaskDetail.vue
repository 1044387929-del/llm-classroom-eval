<template>
  <div class="max-w-4xl mx-auto px-4 py-8">
    <div class="flex justify-between items-center mb-6">
      <router-link to="/pipeline" class="text-blue-600 hover:underline text-sm">← 返回列表</router-link>
      <button type="button" class="text-red-600 hover:underline text-sm" @click="deleteTask">删除此任务</button>
    </div>
    <h1 class="text-xl font-semibold mb-2">流水线任务 <span v-if="task">{{ task.id.substring(0, 8) }}</span></h1>
    <p v-if="task" class="text-gray-500 text-sm mb-6">{{ statusHint }}</p>

    <p v-if="loading" class="text-gray-500">加载中…</p>
    <p v-else-if="error" class="text-red-600">{{ error }}</p>

    <template v-else-if="task">
      <!-- 草稿表单 -->
      <div v-show="task.status === 'draft'" class="space-y-6 bg-white rounded-lg shadow p-6">
        <div>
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

        <div>
          <label class="flex items-center gap-2 cursor-pointer">
            <input v-model="form.is_streaming" type="checkbox" />
            <span class="text-sm">流式执行（可实时查看每步结果，选定后不可更改）</span>
          </label>
        </div>

        <div class="flex gap-3">
          <button
            type="button"
            class="px-4 py-2 rounded border hover:bg-gray-50"
            :disabled="saving"
            @click="saveDraft"
          >
            {{ saving ? '保存中…' : '保存' }}
          </button>
          <button
            type="button"
            class="px-4 py-2 rounded bg-blue-600 text-white hover:bg-blue-700"
            :disabled="saving"
            @click="startPipeline"
          >
            开始执行
          </button>
        </div>
      </div>

      <!-- 执行中/已完成面板 -->
      <div v-show="task.status !== 'draft'" class="space-y-6 bg-white rounded-lg shadow p-6">
        <p class="text-sm">
          状态：<strong>{{ statusLabel(task.status) }}</strong>，当前步骤 {{ task.current_step || 0 }}/5
          <span v-if="task.is_streaming" class="ml-2 px-2 py-0.5 rounded bg-blue-100 text-blue-700 text-xs">流式</span>
        </p>
        <audio v-if="task.audio_url" :src="task.audio_url" controls class="w-full max-w-md" />
        <button
          v-if="task.status === 'running'"
          type="button"
          class="px-4 py-2 rounded border hover:bg-gray-50"
          @click="resumePipeline"
        >
          断点续跑
        </button>
        <div v-if="showConfirmRow" class="flex items-center gap-2">
          <button
            type="button"
            class="px-4 py-2 rounded bg-blue-600 text-white hover:bg-blue-700"
            :disabled="saving"
            @click="confirmDiscussion"
          >
            确认并写入讨论
          </button>
          <span v-if="confirmError" class="text-red-600 text-sm">{{ confirmError }}</span>
        </div>

        <div class="space-y-4">
          <div
            v-for="s in (task.step_runs || [])"
            :key="s.step_order"
            class="border rounded overflow-hidden"
            :class="{ 'border-red-300': s.status === 'failed', 'border-blue-300': s.status === 'running' }"
          >
            <div
              class="flex items-center justify-between px-4 py-2 bg-gray-50 cursor-pointer"
              @click="toggleStep(s.step_order)"
            >
              <span class="font-medium">{{ stepName(s.step_order) }}</span>
              <span :class="['text-sm', stepStatusClass(s.status)]">{{ stepStatusLabel(s.status) }}</span>
            </div>
            <div v-show="expandedSteps.includes(s.step_order)" class="p-4 border-t max-h-64 overflow-y-auto">
              <div v-if="s.error_message" class="text-red-600 text-sm mb-2">{{ s.error_message }}</div>
              <div v-if="s.output && s.output.utterances && s.output.utterances.length" class="space-y-2">
                <div
                  v-for="(u, i) in s.output.utterances"
                  :key="i"
                  class="text-sm py-2 border-b border-gray-100 last:border-0"
                >
                  <span class="font-medium text-gray-700">{{ u.speaker || '—' }}：</span>
                  <span class="text-gray-600">{{ u.text }}</span>
                  <span v-if="u.label" class="ml-2 text-xs text-gray-400">{{ u.label }}</span>
                </div>
              </div>
              <pre v-else-if="s.output" class="text-xs bg-gray-50 p-2 rounded overflow-x-auto">{{ JSON.stringify(s.output, null, 2) }}</pre>
              <p v-else class="text-gray-500 text-sm">{{ s.status === 'running' ? '执行中…' : s.status === 'pending' ? '待执行' : '暂无输出' }}</p>
            </div>
          </div>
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
      expandedSteps: [1, 2, 3, 4, 5],
      pollTimer: null
    }
  },
  computed: {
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
      return `状态：${s}${step}`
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
    toggleStep(order) {
      const i = this.expandedSteps.indexOf(order)
      if (i >= 0) this.expandedSteps.splice(i, 1)
      else this.expandedSteps.push(order)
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
    loadTask() {
      this.loading = true
      this.error = ''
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
          } else {
            if (this.task.status === 'running' || this.task.status === 'pending') {
              if (this.pollTimer) clearInterval(this.pollTimer)
              const ms = this.task.is_streaming ? 2000 : 5000
              this.pollTimer = setInterval(() => this.loadTask(), ms)
            }
          }
        })
        .catch(err => {
          if (err.response && err.response.status === 401) {
            localStorage.removeItem('accessToken')
            localStorage.removeItem('refreshToken')
            this.$router.push('/login')
          } else if (err.response && err.response.status === 404) {
            this.error = '任务不存在或无权查看'
          } else {
            this.error = '加载失败'
          }
        })
        .finally(() => { this.loading = false })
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
      this.saving = true
      axios
        .post('/api/pipeline/tasks/' + this.taskId + '/confirm-discussion/')
        .then(res => {
          if (res.status === 200) {
            showMessage('已写入讨论', 'info')
            this.loadTask()
          } else {
            this.confirmError = (res.data && res.data.error) || '确认失败'
          }
        })
        .catch(err => {
          const d = err.response && err.response.data
          this.confirmError = (d && d.error) || (d && d.detail) || '确认失败'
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
