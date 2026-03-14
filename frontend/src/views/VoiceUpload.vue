<template>
  <div class="max-w-xl mx-auto px-4 py-8">
    <router-link to="/" class="text-blue-600 hover:underline text-sm">← 返回首页</router-link>
    <h1 class="text-xl font-semibold mt-4 mb-2">上传声纹</h1>
    <p class="text-gray-500 text-sm mb-6">请上传一段您本人的语音（WAV、MP3 等），用于讨论录音的说话人识别。仅学生可上传。</p>

    <form @submit.prevent="submit" class="bg-white rounded-lg shadow p-6">
      <div
        :class="['border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition', dragOver ? 'border-blue-500 bg-blue-50' : 'border-gray-300 hover:border-gray-400']"
        @click="$refs.fileInput?.click()"
        @dragover.prevent="dragOver = true"
        @dragleave="dragOver = false"
        @drop.prevent="onDrop"
      >
        <input
          ref="fileInput"
          type="file"
          accept=".wav,.mp3,.ogg,.flac,.m4a,.webm"
          class="hidden"
          @change="onFileChange"
        />
        <p class="text-gray-600 mb-2">点击或拖拽音频到此处</p>
        <p class="text-sm text-gray-400">支持 .wav、.mp3、.ogg、.flac、.m4a、.webm</p>
        <p v-if="file" class="mt-2 text-blue-600 font-medium">{{ file.name }}</p>
      </div>
      <div class="mt-6">
        <button
          type="submit"
          class="w-full py-2 rounded bg-blue-600 text-white font-medium hover:bg-blue-700 disabled:opacity-50"
          :disabled="!file || uploading"
        >
          {{ uploading ? '上传中…' : '上传' }}
        </button>
      </div>
    </form>
  </div>
</template>

<script>
import axios from 'axios'
import showMessage from '@/utils/message'

export default {
  name: 'VoiceUpload',
  data() {
    return { file: null, uploading: false, dragOver: false }
  },
  methods: {
    onFileChange(e) {
      this.file = e.target?.files?.[0] || null
    },
    onDrop(e) {
      this.dragOver = false
      const f = e.dataTransfer?.files?.[0]
      if (f && /\.(wav|mp3|ogg|flac|m4a|webm)$/i.test(f.name)) {
        this.file = f
      }
    },
    async submit() {
      if (!this.file || this.uploading) return
      this.uploading = true
      try {
        const fd = new FormData()
        fd.append('audio', this.file)
        await axios.post('/api/voice/upload/', fd)
        showMessage('上传成功', 'info')
        this.file = null
        this.$refs.fileInput.value = ''
      } catch (err) {
        const msg = err.response?.data?.error || err.response?.data?.detail || '上传失败'
        showMessage(typeof msg === 'string' ? msg : JSON.stringify(msg))
      } finally {
        this.uploading = false
      }
    }
  }
}
</script>
