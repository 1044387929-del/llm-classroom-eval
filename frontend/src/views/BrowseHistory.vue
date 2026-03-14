<template>
  <div class="max-w-5xl mx-auto px-4 py-8">
    <router-link to="/" class="text-blue-600 hover:underline text-sm">← 返回首页</router-link>
    <h1 class="text-xl font-semibold mt-4 mb-6">浏览历史</h1>

    <div class="mb-4 flex flex-wrap items-center gap-2">
      <span class="text-sm text-gray-600">筛选</span>
      <select
        v-model="filterPreset"
        class="rounded border border-gray-300 px-3 py-1.5 text-sm"
        @change="applyFilter"
      >
        <option value="">全部</option>
        <option value="days=7">最近7天</option>
        <option value="weeks=2">最近2周</option>
        <option value="months=1">最近1个月</option>
      </select>
    </div>

    <p v-if="loading" class="text-gray-500">加载中…</p>
    <p v-else-if="!list.length" class="text-gray-500">暂无浏览记录。</p>

    <ul v-else class="space-y-4">
      <li
        v-for="item in list"
        :key="item.browsed_at + (item.discussion?.id || '')"
        class="bg-white rounded-lg shadow p-4"
      >
        <div v-if="item.discussion" class="flex justify-between items-start gap-4">
          <div class="min-w-0 flex-1">
            <router-link
              :to="discussionLink(item.discussion.id)"
              class="font-medium text-blue-600 hover:underline"
            >
              {{ item.discussion.subject || '（无主题）' }}
            </router-link>
            <p class="text-sm text-gray-500 mt-1">
              {{ formatBrowsedAt(item.browsed_at) }} · {{ item.discussion.teacher_name || '—' }} · {{ item.discussion.school_class_name || '—' }}
            </p>
          </div>
          <router-link
            :to="discussionLink(item.discussion.id)"
            class="shrink-0 px-3 py-1.5 rounded bg-blue-600 text-white text-sm hover:bg-blue-700"
          >
            查看
          </router-link>
        </div>
      </li>
    </ul>

    <div v-if="totalPages > 1" class="mt-6 flex items-center gap-2">
      <button
        class="px-3 py-1 rounded border disabled:opacity-50"
        :disabled="currentPage <= 1"
        @click="goPage(currentPage - 1)"
      >
        上一页
      </button>
      <span class="text-sm">第 {{ currentPage }} / {{ totalPages }} 页</span>
      <button
        class="px-3 py-1 rounded border disabled:opacity-50"
        :disabled="currentPage >= totalPages"
        @click="goPage(currentPage + 1)"
      >
        下一页
      </button>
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
      currentPage: 1,
      totalPages: 1,
      filterPreset: ''
    }
  },
  mounted() {
    this.load()
  },
  methods: {
    discussionLink(id) {
      return '/discussions/student/mine/' + id
    },
    formatBrowsedAt(iso) {
      if (!iso) return ''
      try {
        const d = new Date(iso)
        return d.toLocaleString('zh-CN')
      } catch {
        return iso
      }
    },
    buildUrl(page) {
      const qs = []
      if (this.filterPreset) qs.push(this.filterPreset)
      if (page > 1) qs.push('page=' + page)
      return '/api/discussions/browse-history/' + (qs.length ? '?' + qs.join('&') : '')
    },
    applyFilter() {
      this.load(1)
    },
    goPage(p) {
      if (p < 1 || p > this.totalPages) return
      this.load(p)
    },
    async load(page = 1) {
      this.loading = true
      try {
        const { data } = await axios.get(this.buildUrl(page))
        this.list = data.results || []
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
