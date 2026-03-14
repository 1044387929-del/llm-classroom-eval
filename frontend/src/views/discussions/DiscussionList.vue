<template>
  <div class="max-w-5xl mx-auto px-4 py-8">
    <div class="mb-6 flex flex-wrap items-center justify-between gap-4">
      <div>
        <router-link to="/" class="text-blue-600 hover:underline text-sm">← 返回首页</router-link>
        <h1 class="text-xl font-semibold mt-2">{{ pageTitle }}</h1>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <span class="text-sm text-gray-600">筛选</span>
        <select
          v-model="filterPreset"
          class="rounded border border-gray-300 px-3 py-1.5 text-sm"
          @change="onFilterChange"
        >
          <option value="">全部</option>
          <option value="days=7">最近7天</option>
          <option value="weeks=2">最近2周</option>
          <option value="months=1">最近1个月</option>
          <option value="months=3">最近3个月</option>
          <option value="months=6">最近半年</option>
          <option value="limit=5">最近5次</option>
          <option value="limit=10">最近10次</option>
          <option value="limit=20">最近20次</option>
        </select>
      </div>
    </div>

    <p v-if="loading" class="text-gray-500">加载中…</p>
    <p v-else-if="error" class="text-red-600">{{ error }}</p>
    <p v-else-if="!list.length" class="text-gray-500">{{ emptyMsg }}</p>

    <ul v-else class="space-y-4">
      <li
        v-for="d in list"
        :key="d.id"
        class="bg-white rounded-lg shadow p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4"
      >
        <div class="flex-1 min-w-0">
          <div class="font-medium text-gray-900 mb-2">{{ d.subject || '（无主题）' }}</div>
          <div class="flex flex-wrap gap-x-4 gap-y-1 text-sm text-gray-600">
            <span v-if="formatTime(d.timestamp)">时间 {{ formatTime(d.timestamp) }}</span>
            <span v-if="d.school_class_name">班级 {{ classDisplay(d.school_class_name) }}</span>
            <span v-if="d.group_id">组别 第{{ d.group_id }}组</span>
            <span v-if="d.teacher_name">教师 {{ d.teacher_name }}{{ d.teacher_id ? `（${d.teacher_id}）` : '' }}</span>
            <span v-if="d.participant_count != null">{{ d.participant_count }} 人</span>
            <span v-if="d.total_utterances != null">{{ d.total_utterances }} 条发言</span>
          </div>
          <div v-if="participantsText(d)" class="mt-1 text-sm text-gray-500 truncate">
            参与学生：{{ participantsText(d) }}
          </div>
        </div>
        <router-link
          :to="detailPath(d.id)"
          class="shrink-0 px-4 py-2 rounded bg-blue-600 text-white text-sm hover:bg-blue-700 text-center"
        >
          查看详情
        </router-link>
      </li>
    </ul>

    <div v-if="totalPages > 1" class="mt-6 flex flex-wrap items-center justify-center gap-2">
      <button
        class="px-3 py-1 rounded border disabled:opacity-50"
        :disabled="currentPage <= 1"
        @click="goPage(1)"
      >
        首页
      </button>
      <button
        class="px-3 py-1 rounded border disabled:opacity-50"
        :disabled="currentPage <= 1"
        @click="goPage(currentPage - 1)"
      >
        上一页
      </button>
      <span
        v-for="p in pageNumbers"
        :key="p"
        :class="['px-3 py-1 rounded cursor-pointer', p === currentPage ? 'bg-blue-600 text-white' : 'border hover:bg-gray-100']"
        @click="goPage(p)"
      >
        {{ p }}
      </span>
      <button
        class="px-3 py-1 rounded border disabled:opacity-50"
        :disabled="currentPage >= totalPages"
        @click="goPage(currentPage + 1)"
      >
        下一页
      </button>
      <button
        class="px-3 py-1 rounded border disabled:opacity-50"
        :disabled="currentPage >= totalPages"
        @click="goPage(totalPages)"
      >
        尾页
      </button>
      <span class="text-sm text-gray-500 ml-2">
        第 {{ currentPage }} / {{ totalPages }} 页，共 {{ totalCount }} 场讨论
      </span>
    </div>
  </div>
</template>

<script>
import axios from 'axios'

export default {
  name: 'DiscussionList',
  data() {
    return {
      loading: true,
      error: '',
      list: [],
      totalCount: 0,
      currentPage: 1,
      totalPages: 1,
      pageSize: 12,
      filterPreset: ''
    }
  },
  computed: {
    apiBase() {
      return this.$route.meta.apiBase || '/api/discussions/student/mine/'
    },
    emptyMsg() {
      return this.$route.meta.emptyMsg || '暂无数据。'
    },
    pageTitle() {
      const names = {
        StudentMine: '我参与的讨论',
        TeacherMine: '我相关的讨论',
        TeacherAll: '全部讨论'
      }
      return names[this.$route.name] || '讨论列表'
    },
    pageNumbers() {
      const start = Math.max(1, this.currentPage - 2)
      const end = Math.min(this.totalPages, this.currentPage + 2)
      const arr = []
      for (let i = start; i <= end; i++) arr.push(i)
      return arr
    },
    detailRouteName() {
      if (this.$route.name === 'StudentMine') return 'StudentDiscussionDetail'
      if (this.$route.name === 'TeacherMine') return 'TeacherDiscussionDetail'
      if (this.$route.name === 'TeacherAll') return 'TeacherAllDiscussionDetail'
      return 'StudentDiscussionDetail'
    }
  },
  watch: {
    '$route.query': {
      handler() {
        this.loadFromQuery()
      },
      immediate: true
    }
  },
  methods: {
    detailPath(id) {
      const base = this.$route.path.replace(/\/$/, '')
      return base + '/' + id
    },
    formatTime(ts) {
      if (ts == null || ts === '') return ''
      const n = Number(ts)
      if (isNaN(n)) return String(ts)
      const d = new Date(n * 1000)
      if (isNaN(d.getTime())) return String(ts)
      return d.toLocaleString('zh-CN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hour12: false
      })
    },
    classDisplay(name) {
      if (!name) return ''
      return /班$/.test(name) ? name : name + '班'
    },
    participantsText(d) {
      const arr = (d.participants || []).map(p => {
        const name = p.student_name || p.speaker_name || ''
        const sid = p.student_id || ''
        if (name && sid) return `${name}（${sid}）`
        return name || sid || ''
      }).filter(Boolean)
      const s = arr.join('、')
      return s.length > 80 ? s.slice(0, 78) + '…' : s
    },
    buildApiUrl(page) {
      const qs = []
      if (this.filterPreset) qs.push(this.filterPreset)
      if (page > 1) qs.push('page=' + page)
      return this.apiBase.replace(/\/$/, '') + (qs.length ? '?' + qs.join('&') : '')
    },
    loadFromQuery() {
      const q = this.$route.query
      const page = Math.max(1, parseInt(q.page, 10) || 1)
      this.filterPreset = q.days ? `days=${q.days}` : q.weeks ? `weeks=${q.weeks}` : q.months ? `months=${q.months}` : q.limit ? `limit=${q.limit}` : ''
      this.loadPage(page)
    },
    onFilterChange() {
      this.$router.replace({ query: { ...this.$route.query, page: 1 } })
      this.loadPage(1)
    },
    goPage(p) {
      if (p < 1 || p > this.totalPages) return
      this.$router.replace({ query: { ...this.$route.query, page: p } })
      this.loadPage(p)
    },
    async loadPage(page) {
      this.loading = true
      this.error = ''
      try {
        const { data } = await axios.get(this.buildApiUrl(page))
        if (data.results) {
          this.list = data.results
          this.totalCount = data.count != null ? data.count : 0
          this.currentPage = data.current_page != null ? data.current_page : page
          this.totalPages = data.total_pages != null ? data.total_pages : (Math.ceil(this.totalCount / (data.page_size || 12)) || 1)
          this.pageSize = data.page_size != null ? data.page_size : 12
        } else {
          this.list = []
        }
      } catch (err) {
        if (err.response?.status === 401) {
          localStorage.removeItem('accessToken')
          localStorage.removeItem('refreshToken')
          this.$router.push('/login')
          return
        }
        this.error = err.response?.data?.detail || '加载失败，请重试。'
        if (err.response?.status === 403) {
          this.error = this.$route.meta.forbiddenMsg || this.error
        }
      } finally {
        this.loading = false
      }
    }
  }
}
</script>
