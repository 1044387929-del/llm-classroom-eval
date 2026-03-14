<template>
  <div class="max-w-4xl mx-auto px-4 py-8">
    <router-link to="/" class="text-blue-600 hover:underline text-sm">← 返回首页</router-link>
    <h1 class="text-xl font-semibold mt-4 mb-2">流水线任务</h1>
    <p class="text-gray-500 text-sm mb-6">创建草稿后进入编辑页填写音频与参与人，再开始执行。执行在后台进行，关浏览器也不影响。</p>

    <div class="mb-6">
      <button
        type="button"
        class="px-4 py-2 rounded bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50"
        :disabled="creating"
        @click="createTask"
      >
        {{ creating ? '创建中…' : '新建流水线' }}
      </button>
    </div>

    <p v-if="loading" class="text-gray-500">加载中…</p>
    <p v-else-if="error" class="text-red-600">{{ error }}</p>
    <p v-else-if="!list.length" class="text-gray-500">暂无任务，点击「新建流水线」创建。</p>

    <div v-else class="bg-white rounded-lg shadow overflow-hidden">
      <table class="min-w-full divide-y divide-gray-200">
        <thead class="bg-gray-50">
          <tr>
            <th class="px-4 py-3 text-left text-sm font-medium text-gray-700">创建时间</th>
            <th class="px-4 py-3 text-left text-sm font-medium text-gray-700">状态</th>
            <th class="px-4 py-3 text-left text-sm font-medium text-gray-700">当前步骤</th>
            <th class="px-4 py-3 text-left text-sm font-medium text-gray-700">音频</th>
            <th class="px-4 py-3 text-left text-sm font-medium text-gray-700">操作</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-200">
          <tr v-for="t in list" :key="t.id" class="hover:bg-gray-50">
            <td class="px-4 py-3 text-sm text-gray-600">{{ formatTime(t.created_at) }}</td>
            <td class="px-4 py-3 text-sm">{{ statusText(t.status) }}</td>
            <td class="px-4 py-3 text-sm">{{ t.current_step ? t.current_step + '/5' : '—' }}</td>
            <td class="px-4 py-3 text-sm">{{ t.audio_filename || '—' }}</td>
            <td class="px-4 py-3">
              <router-link :to="'/pipeline/' + t.id" class="text-blue-600 hover:underline mr-3">查看</router-link>
              <button
                type="button"
                class="text-red-600 hover:underline"
                @click="deleteTask(t.id)"
              >
                删除
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script>
import axios from 'axios'
import showMessage from '@/utils/message'

export default {
  name: 'PipelineList',
  data() {
    return { loading: true, error: '', list: [], creating: false }
  },
  mounted() {
    this.loadList()
  },
  methods: {
    statusText(s) {
      const map = { draft: '草稿', pending: '待执行', running: '执行中', paused: '已暂停', completed: '已完成', failed: '失败' }
      return map[s] || s
    },
    formatTime(iso) {
      if (!iso) return '—'
      return iso.replace('T', ' ').substring(0, 19)
    },
    loadList() {
      this.loading = true
      this.error = ''
      axios
        .get('/api/pipeline/tasks/?page_size=50')
        .then(res => {
          this.list = res.data.results || []
        })
        .catch(err => {
          if (err.response && err.response.status === 401) {
            localStorage.removeItem('accessToken')
            localStorage.removeItem('refreshToken')
            this.$router.push('/login')
          } else {
            this.error = '加载失败，请刷新重试。'
          }
        })
        .finally(() => { this.loading = false })
    },
    createTask() {
      if (this.creating) return
      this.creating = true
      axios
        .post('/api/pipeline/tasks/', {})
        .then(res => {
          if (res.data && res.data.id) {
            this.$router.push('/pipeline/' + res.data.id)
          } else {
            showMessage((res.data && res.data.error) || '创建失败')
          }
        })
        .catch(err => {
          showMessage(err.response && err.response.data && err.response.data.error ? err.response.data.error : '创建失败')
        })
        .finally(() => { this.creating = false })
    },
    deleteTask(id) {
      if (!confirm('确定要删除这条流水线任务吗？删除后无法恢复。')) return
      axios
        .delete('/api/pipeline/tasks/' + id + '/')
        .then(res => {
          if (res.status === 204) {
            showMessage('已删除', 'info')
            this.list = this.list.filter(t => t.id !== id)
          } else {
            showMessage('删除失败')
          }
        })
        .catch(() => showMessage('删除失败'))
    }
  }
}
</script>
