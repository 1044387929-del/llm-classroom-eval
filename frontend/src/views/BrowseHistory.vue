<template>
  <div class="max-w-5xl mx-auto px-4 py-8">
    <p class="nav-links">
      <router-link to="/" class="text-primary-600 hover:text-primary-700 text-sm font-medium">← 返回首页</router-link>
    </p>
    <h1 class="text-xl font-semibold mt-4 mb-6">浏览历史</h1>

    <div class="mb-4 flex flex-wrap items-center gap-2 discussions-filter-bar">
      <span class="text-sm text-gray-600">筛选</span>
      <select
        v-model="filterPreset"
        class="rounded border border-gray-300 px-3 py-1.5 text-sm"
        @change="onFilterPresetChange"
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
        <option value="__custom__">自定义…</option>
      </select>
      <div v-if="filterPreset === '__custom__'" class="filter-custom-wrap flex flex-wrap items-center gap-2 mt-2 w-full">
        <label class="flex items-center gap-1">
          <span class="text-sm text-gray-600">开始时间</span>
          <input v-model="customTimeStart" type="datetime-local" class="rounded border px-2 py-1 text-sm" step="1" />
        </label>
        <label class="flex items-center gap-1">
          <span class="text-sm text-gray-600">结束时间</span>
          <input v-model="customTimeEnd" type="datetime-local" class="rounded border px-2 py-1 text-sm" step="1" />
        </label>
        <label class="flex items-center gap-1">
          <span class="text-sm text-gray-600">最多条数</span>
          <input v-model.number="customLimit" type="number" class="rounded border px-2 py-1 text-sm w-20" min="1" placeholder="不限" />
        </label>
        <label class="flex items-center gap-1">
          <span class="text-sm text-gray-600">姓名/学号/工号</span>
          <input v-model="customName" type="text" class="rounded border px-2 py-1 text-sm" placeholder="参与人/教师" />
        </label>
        <button type="button" class="btn-primary text-sm" @click="applyCustomFilter">
          应用
        </button>
      </div>
    </div>

    <p v-if="loading" class="text-gray-500">加载中…</p>
    <p v-else-if="!list.length" class="text-gray-500">暂无浏览记录。</p>

    <ul v-else class="space-y-4 browse-history-list">
      <li
        v-for="item in list"
        :key="item.browsed_at + (item.discussion?.id || '')"
        class="bg-white rounded-lg shadow p-4 browse-history-item"
      >
        <div v-if="item.discussion" class="flex justify-between items-start gap-4">
          <div class="min-w-0 flex-1">
            <router-link
              :to="discussionLink(item.discussion.id)"
              class="font-medium text-primary-600 hover:text-primary-700"
            >
              {{ item.discussion.subject || '（无主题）' }}
            </router-link>
            <p class="text-sm text-gray-500 mt-1">
              {{ formatBrowsedAt(item.browsed_at) }} · {{ item.discussion.teacher_name || '—' }} · {{ item.discussion.school_class_name || '—' }}
            </p>
          </div>
          <router-link
            :to="discussionLink(item.discussion.id)"
            class="shrink-0 btn-primary text-sm"
          >
            查看详情
          </router-link>
        </div>
      </li>
    </ul>

    <div v-if="totalPages > 1" class="mt-6 flex flex-wrap items-center justify-center gap-2 pagination-wrap">
      <button
        class="px-3 py-1 rounded border disabled:opacity-50 pagination-btn"
        :disabled="currentPage <= 1"
        @click="goPage(1)"
      >
        首页
      </button>
      <button
        class="px-3 py-1 rounded border disabled:opacity-50 pagination-btn"
        :disabled="currentPage <= 1"
        @click="goPage(currentPage - 1)"
      >
        上一页
      </button>
      <span
        v-for="p in pageNumbers"
        :key="p"
        :class="['px-3 py-1 rounded-lg cursor-pointer transition', p === currentPage ? 'bg-primary-brand text-white' : 'border border-gray-300 hover:bg-gray-100']"
        @click="goPage(p)"
      >
        {{ p }}
      </span>
      <button
        class="px-3 py-1 rounded border disabled:opacity-50 pagination-btn"
        :disabled="currentPage >= totalPages"
        @click="goPage(currentPage + 1)"
      >
        下一页
      </button>
      <button
        class="px-3 py-1 rounded border disabled:opacity-50 pagination-btn"
        :disabled="currentPage >= totalPages"
        @click="goPage(totalPages)"
      >
        尾页
      </button>
      <span class="text-sm text-gray-500 ml-2">
        第 {{ currentPage }} / {{ totalPages }} 页，共 {{ totalCount }} 条记录
      </span>
    </div>
  </div>
</template>

<script>
import axios from 'axios'

export default {
  name: 'BrowseHistory',
  data() {
    return {
      loading: true,
      list: [],
      totalCount: 0,
      currentPage: 1,
      totalPages: 1,
      filterPreset: '',
      customTimeStart: '',
      customTimeEnd: '',
      customLimit: '',
      customName: '',
      currentFilter: '',
      userType: 'student'
    }
  },
  computed: {
    pageNumbers() {
      const start = Math.max(1, this.currentPage - 2)
      const end = Math.min(this.totalPages, this.currentPage + 2)
      const arr = []
      for (let i = start; i <= end; i++) arr.push(i)
      return arr
    }
  },
  mounted() {
    this.fetchUserType()
    this.loadFromQuery()
  },
  watch: {
    '$route.query'() {
      this.loadFromQuery()
    }
  },
  methods: {
    async fetchUserType() {
      try {
        const { data } = await axios.get('/api/users/me/')
        this.userType = data.user_type || 'student'
      } catch (_) {}
    },
    discussionLink(id) {
      return this.userType === 'teacher'
        ? '/discussions/teacher/mine/' + id
        : '/discussions/student/mine/' + id
    },
    formatBrowsedAt(iso) {
      if (!iso) return ''
      try {
        return new Date(iso).toLocaleString('zh-CN')
      } catch {
        return iso
      }
    },
    buildApiUrl(page) {
      const qs = []
      const f = this.filterPreset === '__custom__' ? this.currentFilter : this.filterPreset
      if (f) qs.push(f)
      if (page > 1) qs.push('page=' + page)
      return '/api/discussions/browse-history/' + (qs.length ? '?' + qs.join('&') : '')
    },
    buildCustomFilter() {
      const start = this.customTimeStart?.trim()
      const end = this.customTimeEnd?.trim()
      if (!start || !end) return ''
      const startTs = Math.floor(new Date(start).getTime() / 1000)
      const endTs = Math.floor(new Date(end).getTime() / 1000)
      if (isNaN(startTs) || isNaN(endTs) || startTs > endTs) return ''
      const parts = [`timestamp_after=${startTs}`, `timestamp_before=${endTs}`]
      if (this.customLimit && this.customLimit > 0) parts.push(`limit=${this.customLimit}`)
      if (this.customName?.trim()) parts.push('name=' + encodeURIComponent(this.customName.trim()))
      return parts.join('&')
    },
    formatDatetimeLocal(ms) {
      const d = new Date(ms)
      const pad = n => (n < 10 ? '0' : '') + n
      return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
    },
    onFilterPresetChange() {
      if (this.filterPreset === '__custom__') {
        if (!this.customTimeStart || !this.customTimeEnd) {
          const end = new Date()
          end.setMilliseconds(0)
          const start = new Date(end)
          start.setDate(start.getDate() - 30)
          start.setHours(0, 0, 0, 0)
          this.customTimeStart = this.formatDatetimeLocal(start.getTime())
          this.customTimeEnd = this.formatDatetimeLocal(end.getTime())
        }
        return
      }
      this.currentFilter = this.filterPreset
      this.$router.replace({ query: { page: 1 } })
      this.load(1)
    },
    applyCustomFilter() {
      const f = this.buildCustomFilter()
      if (!f) return
      this.currentFilter = f
      this.$router.replace({ query: { page: 1 } })
      this.load(1)
    },
    loadFromQuery() {
      const q = this.$route.query
      const page = Math.max(1, parseInt(q.page, 10) || 1)
      let f = ''
      if (q.days) f = `days=${q.days}`
      else if (q.weeks) f = `weeks=${q.weeks}`
      else if (q.months) f = `months=${q.months}`
      else if (q.limit) f = `limit=${q.limit}`
      else if (q.timestamp_after && q.timestamp_before) {
        f = `timestamp_after=${q.timestamp_after}&timestamp_before=${q.timestamp_before}`
        if (q.limit) f += `&limit=${q.limit}`
        if (q.name) f += `&name=${encodeURIComponent(q.name)}`
        this.filterPreset = '__custom__'
        this.customTimeStart = this.formatDatetimeLocal(Number(q.timestamp_after) * 1000)
        this.customTimeEnd = this.formatDatetimeLocal(Number(q.timestamp_before) * 1000)
        this.customLimit = q.limit || ''
        this.customName = q.name ? decodeURIComponent(q.name) : ''
      }
      if (this.filterPreset !== '__custom__') this.filterPreset = f || ''
      this.currentFilter = f
      this.load(page)
    },
    goPage(p) {
      if (p < 1 || p > this.totalPages) return
      this.$router.replace({ query: { ...this.$route.query, page: p } })
      this.load(p)
    },
    async load(page = 1) {
      this.loading = true
      try {
        const { data } = await axios.get(this.buildApiUrl(page))
        this.list = data.results || []
        this.totalCount = data.count != null ? data.count : 0
        this.currentPage = data.current_page ?? page
        this.totalPages = data.total_pages ?? 1
      } catch (err) {
        if (err.response?.status === 401) {
          localStorage.removeItem('accessToken')
          localStorage.removeItem('refreshToken')
          this.$router.push('/login')
        }
      } finally {
        this.loading = false
      }
    }
  }
}
</script>
