<template>
  <div class="max-w-5xl mx-auto px-6 py-10">
    <router-link to="/" class="text-primary-600 hover:text-primary-700 text-sm font-medium">← 返回首页</router-link>

    <!-- 教师：流水线介绍页 -->
    <template v-if="userType === 'teacher'">
      <h1 class="text-2xl font-bold text-gray-900 mt-4 mb-2">流水线介绍</h1>
      <p class="text-gray-600 mb-8">流水线功能面向学生使用。您可在此了解学生端的流水线流程，便于指导学生操作。</p>
      <div class="card-base p-6 space-y-6">
        <section>
          <h2 class="section-header mb-3">什么是流水线？</h2>
          <p class="text-gray-600 leading-relaxed">流水线分为<strong>浅层</strong>与<strong>深层</strong>两种：<strong>浅层</strong>为上传已有录音后系统一次性执行「转录→精修→标注→指标→评价」；<strong>深层</strong>为边说边录、实时出转写与精修/标注，结束后可再跑指标与评价。学生需先上传声纹以区分说话人。</p>
        </section>
        <section>
          <h2 class="section-header mb-3">流程说明</h2>
          <ol class="list-decimal list-inside space-y-2 text-gray-600">
            <li><strong>转录</strong>：根据学生上传的声纹，识别录音中每位学生的发言并转为文字</li>
            <li><strong>精修</strong>：对转录文本进行校对与优化</li>
            <li><strong>标注</strong>：对每条发言进行行为类型标注（如 fR、fCH、fB 等）</li>
            <li><strong>指标</strong>：计算小组及个人的比例与熵等量化指标</li>
            <li><strong>评价</strong>：生成 AI 小组评价及个人评价与建议</li>
          </ol>
        </section>
        <section>
          <h2 class="section-header mb-3">教师角色</h2>
          <p class="text-gray-600 leading-relaxed">流水线执行完成后，学生可将结果写入正式讨论。您可在「我相关的讨论」中查看并补充教师评价与建议。</p>
        </section>
      </div>
    </template>

    <!-- 学生：流水线选择 + 任务列表 -->
    <template v-else>
      <h1 class="text-2xl font-bold text-gray-900 mt-4 mb-2">流水线</h1>
      <p class="text-gray-600 text-sm mb-6">请先选择使用方式：浅层（上传已有录音一次性处理）或 深层（边说边录、实时转写与标注）。</p>

      <!-- 浅层 / 深层 选择 -->
      <div class="grid md:grid-cols-2 gap-6 mb-10">
        <div class="card-base p-6 border-2 border-gray-200 hover:border-primary-300 transition">
          <div class="flex items-center gap-2 mb-3">
            <span class="flex items-center justify-center w-10 h-10 rounded-xl bg-primary-100 text-primary-600 font-bold text-lg">浅</span>
            <h2 class="text-xl font-semibold text-gray-900">浅层流水线</h2>
          </div>
          <p class="text-gray-600 text-sm mb-4">上传已有录音，系统一次性执行「转录→精修→标注→指标→评价」。适合已有完整录音文件。</p>
          <button
            type="button"
            class="w-full px-4 py-3 rounded-xl font-medium text-white bg-primary-500 hover:bg-primary-600 disabled:opacity-50 transition"
            :disabled="creating"
            @click="createTask"
          >
            {{ creating ? '创建中…' : '新建浅层任务' }}
          </button>
        </div>
        <div class="card-base p-6 border-2 border-teal-200 hover:border-accent-teal transition">
          <div class="flex items-center gap-2 mb-3">
            <span class="flex items-center justify-center w-10 h-10 rounded-xl bg-teal-100 text-accent-teal font-bold text-lg">深</span>
            <h2 class="text-xl font-semibold text-gray-900">深层流水线</h2>
          </div>
          <p class="text-gray-600 text-sm mb-4">边说边录，实时出转写、精修、标注，结束后可提交并跑指标与评价。适合现场讨论。与浅层一样先创建任务再进入录音页。</p>
          <button
            type="button"
            class="w-full px-4 py-3 rounded-xl font-medium text-white bg-accent-teal hover:bg-teal-600 disabled:opacity-50 transition"
            :disabled="creatingDeep"
            @click="createDeepTask"
          >
            {{ creatingDeep ? '创建中…' : '新建深层任务' }}
          </button>
        </div>
      </div>

      <!-- 我的任务列表 -->
      <h2 class="text-lg font-semibold text-gray-900 mb-3">我的任务</h2>
      <p v-if="loading" class="text-gray-500">加载中…</p>
      <p v-else-if="error" class="text-red-600">{{ error }}</p>
      <p v-else-if="!list.length" class="text-gray-500">暂无任务。请在上方选择「浅层」或「深层」开始。</p>

      <div v-else class="card-base overflow-hidden">
      <table class="min-w-full divide-y divide-gray-200">
        <thead class="bg-gray-50">
          <tr>
            <th class="px-4 py-3 text-left text-sm font-medium text-gray-700">类型</th>
            <th class="px-4 py-3 text-left text-sm font-medium text-gray-700">创建时间</th>
            <th class="px-4 py-3 text-left text-sm font-medium text-gray-700">状态</th>
            <th class="px-4 py-3 text-left text-sm font-medium text-gray-700">讨论</th>
            <th class="px-4 py-3 text-left text-sm font-medium text-gray-700">当前步骤</th>
            <th class="px-4 py-3 text-left text-sm font-medium text-gray-700">音频</th>
            <th class="px-4 py-3 text-left text-sm font-medium text-gray-700">操作</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-200">
          <tr v-for="t in list" :key="t.id" class="hover:bg-gray-50">
            <td class="px-4 py-3 text-sm">
              <span
                :class="t.is_deep_pipeline ? 'bg-teal-100 text-teal-700' : 'bg-primary-100 text-primary-700'"
                class="px-2 py-0.5 rounded text-xs font-medium"
              >
                {{ t.is_deep_pipeline ? '深层' : '浅层' }}
              </span>
            </td>
            <td class="px-4 py-3 text-sm text-gray-600">{{ formatTime(t.created_at) }}</td>
            <td class="px-4 py-3 text-sm">{{ statusText(t.status) }}</td>
            <td class="px-4 py-3 text-sm">
              <span v-if="t.discussion_id" class="px-2 py-0.5 rounded text-xs font-medium bg-green-100 text-green-700">已写入</span>
              <span v-else-if="t.status === 'completed'" class="px-2 py-0.5 rounded text-xs font-medium bg-amber-100 text-amber-700">未写入</span>
              <span v-else class="text-gray-400">—</span>
            </td>
            <td class="px-4 py-3 text-sm">{{ t.current_step ? t.current_step + '/5' : '—' }}</td>
            <td class="px-4 py-3 text-sm">{{ t.audio_filename || '—' }}</td>
            <td class="px-4 py-3">
              <router-link :to="'/pipeline/' + t.id" class="text-primary-600 hover:text-primary-700 mr-3">查看</router-link>
              <router-link
                v-if="t.is_deep_pipeline"
                :to="'/pipeline/' + t.id + '/live'"
                class="text-accent-teal hover:text-teal-700 mr-3"
              >
                {{ t.status === 'draft' ? '进入录音' : '查看录音页' }}
              </router-link>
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
    </template>
  </div>
</template>

<script>
import axios from 'axios'
import showMessage from '@/utils/message'

export default {
  name: 'PipelineList',
  data() {
    return { userType: '', loading: true, error: '', list: [], creating: false, creatingDeep: false }
  },
  mounted() {
    this.fetchUserType()
  },
  methods: {
    async fetchUserType() {
      try {
        const { data } = await axios.get('/api/users/me/')
        this.userType = data.user_type || ''
        if (this.userType === 'student') this.loadList()
        else this.loading = false
      } catch (err) {
        if (err.response?.status === 401) {
          localStorage.removeItem('accessToken')
          localStorage.removeItem('refreshToken')
          this.$router.push('/login')
        } else {
          this.loading = false
          this.error = '获取用户信息失败'
        }
      }
    },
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
    createDeepTask() {
      if (this.creatingDeep) return
      this.creatingDeep = true
      axios
        .post('/api/pipeline/tasks/', {})
        .then(res => {
          if (!res.data?.id) {
            showMessage((res.data && res.data.error) || '创建失败')
            return
          }
          return axios.patch('/api/pipeline/tasks/' + res.data.id + '/', { is_deep_pipeline: true })
            .then(() => {
              this.$router.push('/pipeline/' + res.data.id)
            })
        })
        .catch(err => {
          showMessage(err.response?.data?.error ? err.response.data.error : '创建失败')
        })
        .finally(() => { this.creatingDeep = false })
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
