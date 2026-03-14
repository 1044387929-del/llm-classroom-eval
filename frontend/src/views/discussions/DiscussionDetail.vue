<template>
  <div class="max-w-5xl mx-auto px-4 py-8">
    <router-link :to="listPath" class="text-blue-600 hover:underline text-sm">← 返回讨论列表</router-link>

    <p v-if="loading" class="mt-4 text-gray-500">加载中…</p>
    <p v-else-if="error" class="mt-4 text-red-600">{{ error }}</p>

    <template v-else-if="discussion">
      <div class="mt-6 space-y-6">
        <section class="bg-white rounded-lg shadow p-6">
          <h2 class="text-lg font-semibold mb-4">讨论基本信息</h2>
          <div class="text-gray-700 space-y-1">
            <p><strong>主题：</strong>{{ discussion.subject || '（无）' }}</p>
            <p><strong>时间：</strong>{{ formatTime(discussion.timestamp) }}</p>
            <p><strong>班级：</strong>{{ discussion.school_class_name || '—' }}</p>
            <p><strong>组别：</strong>第{{ discussion.group_id || '—' }}组</p>
            <p><strong>教师：</strong>{{ discussion.teacher_name || '—' }}{{ discussion.teacher_id ? `（${discussion.teacher_id}）` : '' }}</p>
          </div>
        </section>

        <section class="bg-white rounded-lg shadow p-6">
          <h2 class="text-lg font-semibold mb-4">小组评价</h2>
          <div v-if="discussion.ai_group_evaluation" class="mb-4">
            <h3 class="text-sm font-medium text-gray-600 mb-2">AI 小组评价</h3>
            <div class="text-gray-700 whitespace-pre-wrap">{{ discussion.ai_group_evaluation }}</div>
          </div>
          <div v-if="canEdit">
            <h3 class="text-sm font-medium text-gray-600 mb-2">教师小组评价</h3>
            <textarea
              v-model="teacherGroupEval"
              class="w-full border rounded px-3 py-2 text-sm"
              rows="4"
              placeholder="输入教师小组评价"
            />
            <button
              class="mt-2 px-4 py-2 rounded bg-blue-600 text-white text-sm hover:bg-blue-700"
              :disabled="saving"
              @click="saveGroupEval"
            >
              {{ saving ? '保存中…' : '保存' }}
            </button>
          </div>
          <div v-else-if="discussion.teacher_group_evaluation" class="text-gray-700 whitespace-pre-wrap">
            {{ discussion.teacher_group_evaluation }}
          </div>
          <p v-else-if="!canEdit" class="text-gray-500">暂无教师小组评价</p>
        </section>

        <section class="bg-white rounded-lg shadow p-6">
          <h2 class="text-lg font-semibold mb-4">个人表现</h2>
          <div class="space-y-4">
            <div
              v-for="p in (discussion.participants || [])"
              :key="p.id"
              class="border rounded p-4"
            >
              <div class="flex items-center gap-3 mb-2">
                <img
                  v-if="p.avatar_url"
                  :src="fullAvatarUrl(p.avatar_url)"
                  alt=""
                  class="w-10 h-10 rounded-full object-cover"
                />
                <span class="font-medium">{{ p.speaker_name || p.student_name || p.student_id || '—' }}</span>
                <span v-if="p.student_id" class="text-sm text-gray-500">学号 {{ p.student_id }}</span>
              </div>
              <template v-if="canEdit">
                <div class="mt-2">
                  <label class="block text-sm text-gray-600 mb-1">教师评价</label>
                  <textarea
                    v-model="participantEvals[p.id].evaluation"
                    class="w-full border rounded px-2 py-1 text-sm"
                    rows="2"
                  />
                </div>
                <div class="mt-2">
                  <label class="block text-sm text-gray-600 mb-1">教师建议</label>
                  <textarea
                    v-model="participantEvals[p.id].suggestion"
                    class="w-full border rounded px-2 py-1 text-sm"
                    rows="2"
                  />
                </div>
              </template>
              <template v-else>
                <p v-if="p.teacher_evaluation" class="text-sm text-gray-600 mt-1">{{ p.teacher_evaluation }}</p>
                <p v-if="p.teacher_suggestion" class="text-sm text-gray-500 mt-1">{{ p.teacher_suggestion }}</p>
              </template>
            </div>
          </div>
          <button
            v-if="canEdit && Object.keys(participantEvals).length"
            class="mt-4 px-4 py-2 rounded bg-blue-600 text-white text-sm hover:bg-blue-700"
            :disabled="saving"
            @click="saveParticipants"
          >
            {{ saving ? '保存中…' : '保存个人评价' }}
          </button>
        </section>

        <section class="bg-white rounded-lg shadow p-6">
          <h2 class="text-lg font-semibold mb-4">发言记录</h2>
          <p v-if="utterancesLoading" class="text-gray-500">加载中…</p>
          <div v-else-if="!utterances.length" class="text-gray-500">暂无发言记录</div>
          <ul v-else class="divide-y max-h-96 overflow-y-auto">
            <li v-for="(u, i) in utterances" :key="i" class="py-2 flex gap-3">
              <span class="shrink-0 text-sm text-gray-500">{{ u.sequence }}. {{ u.speaker_name }}</span>
              <span class="text-sm text-gray-600">{{ u.text }}</span>
              <span class="shrink-0 text-xs text-gray-400">{{ u.time_start }}-{{ u.time_end }}</span>
            </li>
          </ul>
        </section>
      </div>
    </template>
  </div>
</template>

<script>
import axios from 'axios'

export default {
  name: 'DiscussionDetail',
  data() {
    return {
      loading: true,
      error: '',
      discussion: null,
      utterances: [],
      utterancesLoading: false,
      teacherGroupEval: '',
      participantEvals: {},
      saving: false
    }
  },
  computed: {
    id() {
      return this.$route.params.id
    },
    canEdit() {
      return this.$route.meta.canEdit === true
    },
    apiSegment() {
      if (this.$route.name === 'TeacherDiscussionDetail') return 'teacher'
      if (this.$route.name === 'TeacherAllDiscussionDetail') return 'teacher_all'
      return 'student'
    },
    apiBase() {
      if (this.apiSegment === 'teacher') return '/api/discussions/teacher/mine/'
      if (this.apiSegment === 'teacher_all') return '/api/discussions/teacher/all/'
      return '/api/discussions/student/mine/'
    },
    listPath() {
      if (this.apiSegment === 'teacher') return '/discussions/teacher/mine'
      if (this.apiSegment === 'teacher_all') return '/discussions/teacher/all'
      return '/discussions/student/mine'
    }
  },
  mounted() {
    this.fetchDetail()
  },
  methods: {
    fullAvatarUrl(url) {
      if (!url) return ''
      if (url.startsWith('http')) return url
      return (process.env.VUE_APP_DJANGO_URL || '') + (url.startsWith('/') ? '' : '/media/') + url
    },
    formatTime(ts) {
      if (ts == null || ts === '') return ''
      const n = Number(ts)
      if (isNaN(n)) return String(ts)
      const d = new Date(n * 1000)
      return isNaN(d.getTime()) ? String(ts) : d.toLocaleString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false })
    },
    async fetchDetail() {
      this.loading = true
      this.error = ''
      try {
        const { data } = await axios.get(this.apiBase + this.id + '/')
        this.discussion = data.discussion || data
        this.teacherGroupEval = this.discussion.teacher_group_evaluation || ''
        const participants = this.discussion.participants || []
        const evals = {}
        participants.forEach(p => {
          evals[p.id] = { evaluation: p.teacher_evaluation || '', suggestion: p.teacher_suggestion || '' }
        })
        this.participantEvals = evals
        this.fetchUtterances()
      } catch (err) {
        if (err.response?.status === 401) {
          localStorage.removeItem('accessToken')
          localStorage.removeItem('refreshToken')
          this.$router.push('/login')
          return
        }
        this.error = err.response?.data?.detail || '加载失败'
      } finally {
        this.loading = false
      }
    },
    async fetchUtterances() {
      this.utterancesLoading = true
      try {
        const { data } = await axios.get(this.apiBase + this.id + '/utterances/')
        this.utterances = data.utterances || []
      } catch {
        this.utterances = []
      } finally {
        this.utterancesLoading = false
      }
    },
    async saveGroupEval() {
      if (!this.canEdit) return
      this.saving = true
      try {
        await axios.patch(this.apiBase + this.id + '/', { teacher_group_evaluation: this.teacherGroupEval })
        this.discussion.teacher_group_evaluation = this.teacherGroupEval
      } catch (err) {
        alert(err.response?.data?.detail || '保存失败')
      } finally {
        this.saving = false
      }
    },
    async saveParticipants() {
      if (!this.canEdit) return
      this.saving = true
      try {
        const participants = Object.entries(this.participantEvals).map(([id, v]) => ({
          id: parseInt(id, 10),
          teacher_evaluation: v.evaluation,
          teacher_suggestion: v.suggestion
        }))
        await axios.patch(this.apiBase + this.id + '/', { participants })
      } catch (err) {
        alert(err.response?.data?.detail || '保存失败')
      } finally {
        this.saving = false
      }
    }
  }
}
</script>
