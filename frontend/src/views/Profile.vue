<template>
  <div class="max-w-2xl mx-auto px-4 py-8">
    <router-link to="/" class="text-blue-600 hover:underline text-sm">← 返回首页</router-link>
    <h1 class="text-xl font-semibold mt-4 mb-6">基本信息</h1>

    <p v-if="loading" class="text-gray-500">加载中…</p>
    <template v-else-if="user">
      <div class="bg-white rounded-lg shadow p-6 space-y-4">
        <div v-if="user.avatar_url" class="flex items-center gap-4">
          <img
            :src="fullAvatarUrl(user.avatar_url)"
            alt="头像"
            class="w-20 h-20 rounded-full object-cover"
          />
          <div>
            <label class="block text-sm text-gray-600 mb-1">更换头像</label>
            <input
              type="file"
              accept="image/jpeg,image/png,image/gif,image/webp"
              class="text-sm"
              @change="onAvatarChange"
            />
          </div>
        </div>
        <dl class="grid grid-cols-1 gap-3 text-sm">
          <div class="flex"><dt class="w-28 shrink-0 text-gray-500">姓名</dt><dd>{{ user.display_name || '—' }}</dd></div>
          <div class="flex"><dt class="w-28 shrink-0 text-gray-500">学号/工号</dt><dd>{{ user.username || '—' }}</dd></div>
          <div class="flex"><dt class="w-28 shrink-0 text-gray-500">身份</dt><dd>{{ user.user_type === 'teacher' ? '教师' : user.user_type === 'student' ? '学生' : '—' }}</dd></div>
          <div v-if="user.user_type === 'student'" class="flex">
            <dt class="w-28 shrink-0 text-gray-500">所在班级</dt>
            <dd>{{ user.student_class_name || '—' }}</dd>
          </div>
          <div v-if="user.user_type === 'student' && user.group_id" class="flex">
            <dt class="w-28 shrink-0 text-gray-500">组号</dt><dd>{{ user.group_id }}</dd>
          </div>
          <div v-if="user.user_type === 'student' && user.group_inner_id" class="flex">
            <dt class="w-28 shrink-0 text-gray-500">组内号</dt><dd>{{ user.group_inner_id }}</dd>
          </div>
          <div v-if="user.user_type === 'student' && (user.teachers || []).length" class="flex">
            <dt class="w-28 shrink-0 text-gray-500">任课教师</dt>
            <dd><ul class="list-disc list-inside">{{ (user.teachers || []).map(t => t.teacher_name).join('、') }}</ul></dd>
          </div>
          <div v-if="user.user_type === 'teacher' && (user.teaching_classes_subjects || []).length" class="flex">
            <dt class="w-28 shrink-0 text-gray-500">任教班级及科目</dt>
            <dd><ul class="list-disc list-inside">{{ (user.teaching_classes_subjects || []).map(c => c.class_name + ' ' + (c.subject || '')).join('、') }}</ul></dd>
          </div>
          <div class="flex"><dt class="w-28 shrink-0 text-gray-500">邮箱</dt><dd>{{ user.email || '—' }}</dd></div>
          <div class="flex"><dt class="w-28 shrink-0 text-gray-500">加入时间</dt><dd>{{ formatDate(user.date_joined) }}</dd></div>
        </dl>
      </div>
    </template>
  </div>
</template>

<script>
import axios from 'axios'

export default {
  name: 'Profile',
  data() {
    return { loading: true, user: null }
  },
  mounted() {
    this.fetchUser()
  },
  methods: {
    fullAvatarUrl(url) {
      if (!url || url.startsWith('http')) return url || ''
      return (process.env.VUE_APP_DJANGO_URL || '') + (url.startsWith('/') ? '' : '/media/') + url
    },
    formatDate(iso) {
      if (!iso) return '—'
      try {
        return new Date(iso).toLocaleString('zh-CN')
      } catch {
        return iso
      }
    },
    async fetchUser() {
      try {
        const { data } = await axios.get('/api/users/me/')
        this.user = data
      } catch (err) {
        if (err.response?.status === 401) {
          localStorage.removeItem('accessToken')
          localStorage.removeItem('refreshToken')
          this.$router.push('/login')
        }
      } finally {
        this.loading = false
      }
    },
    async onAvatarChange(e) {
      const file = e.target?.files?.[0]
      if (!file) return
      const fd = new FormData()
      fd.append('avatar', file)
      try {
        const { data } = await axios.post('/api/users/me/avatar/', fd)
        if (data.avatar_url) this.user.avatar_url = data.avatar_url
      } catch (err) {
        alert(err.response?.data?.error || '上传失败')
      }
    }
  }
}
</script>
