<template>
  <div class="discussion-detail-page max-w-5xl mx-auto px-6 py-10">
    <div class="mb-8">
      <p class="nav-links mb-2">
        <router-link :to="listPath" class="text-primary-600 hover:text-primary-700 text-sm font-medium">← 返回讨论列表</router-link>
      </p>
      <h1 v-if="!loading && discussion" class="text-2xl font-bold text-gray-900 tracking-tight">
        {{ discussion.subject || '讨论详情' }}
      </h1>
      <h1 v-else-if="loading" class="text-2xl font-bold text-gray-400">加载中…</h1>
    </div>

    <div v-if="loading" class="dd-card dd-card--muted p-10 text-center text-gray-500 text-sm">正在加载讨论数据…</div>
    <p v-else-if="error" class="dd-card border-red-100 bg-red-50/80 p-5 text-red-700 text-sm rounded-xl">{{ error }}</p>

    <template v-else-if="discussion">
      <!-- 顶部信息卡：与列表页卡片风格一致 -->
      <section class="dd-hero card-base p-6 mb-8 shadow-card border border-gray-100" aria-label="讨论概要">
        <p class="text-xs font-medium text-gray-500 mb-3">讨论概要</p>
        <div class="dd-meta-row flex flex-wrap gap-x-5 gap-y-2 text-sm text-gray-600">
          <span v-if="formatTime(discussion.timestamp)"><span class="text-gray-400">时间</span> {{ formatTime(discussion.timestamp) }}</span>
          <span v-if="discussion.school_class_name"><span class="text-gray-400">班级</span> {{ classDisplayName(discussion.school_class_name) }}</span>
          <span v-if="discussion.group_id != null && discussion.group_id !== ''"><span class="text-gray-400">组别</span> 第{{ discussion.group_id }}组</span>
          <span v-if="discussion.teacher_name"><span class="text-gray-400">教师</span> {{ discussion.teacher_name }}{{ discussion.teacher_id ? `（${discussion.teacher_id}）` : '' }}</span>
          <span v-if="participantCount != null"><span class="text-gray-400">参与</span> {{ participantCount }} 人</span>
          <span v-if="utterances.length"><span class="text-gray-400">发言</span> {{ utterances.length }} 条</span>
        </div>
        <div v-if="participantsDisplay" class="mt-3 text-sm text-gray-500 leading-relaxed">
          <span class="text-gray-400">参与学生</span> {{ participantsDisplay }}
        </div>
      </section>

      <div class="space-y-6">
        <!-- 小组表现：指标图表 + 评价卡片 -->
        <section class="dd-section collapsible-section card-base overflow-hidden" :data-collapsed="collapsed.group">
          <button type="button" class="dd-section-head collapsible-header w-full flex items-center justify-between px-5 py-4 text-left" @click="collapsed.group = !collapsed.group">
            <span class="dd-section-head-title"><span class="collapsible-icon mr-2 text-primary-brand font-bold">{{ collapsed.group ? '▶' : '▼' }}</span> 小组表现</span>
            <span class="text-xs text-gray-400 font-normal">指标与评价</span>
          </button>
          <div v-show="!collapsed.group" class="collapsible-body dd-section-body p-6 border-t border-gray-100 space-y-6">
            <!-- 小组指标图表：每个图表独立卡片分区 -->
            <div v-if="hasGroupCharts" class="group-metrics">
              <div class="group-metrics-title dd-subtitle">小组指标</div>
              <div class="metrics-charts grid grid-cols-1 lg:grid-cols-2 gap-5">
                <div v-if="hasGroupBar" class="chart-module rounded-xl border border-gray-200 bg-white p-4 shadow-sm" style="min-height: 260px;">
                  <div class="chart-title text-sm font-medium text-gray-700 mb-3 pb-2 border-b border-gray-100">比例与熵指标（小组汇总）</div>
                  <div class="chart-container" style="position: relative; height: 256px; width: 100%;"><canvas ref="chartGroupBar"></canvas></div>
                </div>
                <div v-if="hasGroupedBar" class="chart-module rounded-xl border border-gray-200 bg-white p-4 shadow-sm" style="min-height: 260px;">
                  <div class="chart-title text-sm font-medium text-gray-700 mb-3 pb-2 border-b border-gray-100">比例与熵指标（按组员）</div>
                  <div class="chart-container" style="position: relative; height: 256px; width: 100%;"><canvas ref="chartGroupedBar"></canvas></div>
                </div>
                <div v-if="hasGroupPie" class="chart-module rounded-xl border border-gray-200 bg-white p-4 shadow-sm" style="min-height: 260px;">
                  <div class="chart-title text-sm font-medium text-gray-700 mb-3 pb-2 border-b border-gray-100">行为类型分布</div>
                  <div class="chart-container" style="position: relative; height: 256px; width: 100%;"><canvas ref="chartGroupPie"></canvas></div>
                </div>
                <div v-if="hasDensitySpeed" class="chart-module rounded-xl border border-gray-200 bg-white p-4 shadow-sm" style="min-height: 260px;">
                  <div class="chart-title text-sm font-medium text-gray-700 mb-3 pb-2 border-b border-gray-100">发言密度与语速（按组员）</div>
                  <div class="chart-container" style="position: relative; height: 256px; width: 100%;"><canvas ref="chartDensitySpeed"></canvas></div>
                </div>
                <div v-if="hasDensityOverTime" class="chart-module rounded-xl border border-gray-200 bg-white p-4 shadow-sm lg:col-span-2" style="min-height: 260px;">
                  <div class="chart-title text-sm font-medium text-gray-700 mb-3 pb-2 border-b border-gray-100">发言密度随时间变化</div>
                  <div class="chart-container" style="position: relative; height: 256px; width: 100%;"><canvas ref="chartDensityOverTime"></canvas></div>
                </div>
              </div>
            </div>
            <!-- 小组评价卡片：独立分区 -->
            <div class="mt-6 pt-6 border-t border-gray-100">
              <div class="dd-subtitle">小组评价</div>
              <div class="eval-cards-wrap grid grid-cols-1 md:grid-cols-2 gap-4">
              <div v-if="discussion.ai_group_evaluation" class="eval-card eval-card--ai border border-gray-100 rounded-xl overflow-hidden shadow-sm">
                <div class="eval-card-header px-4 py-2.5 bg-primary-50 text-primary-800 font-medium flex items-center gap-2 border-b border-primary-100"><span aria-hidden="true">💬</span> AI 小组评价</div>
                <div class="eval-card-body p-4 text-gray-700 whitespace-pre-wrap text-sm">{{ discussion.ai_group_evaluation }}</div>
              </div>
              <div class="eval-card eval-card--teacher border border-gray-100 rounded-xl overflow-hidden shadow-sm">
                <div class="eval-card-header px-4 py-2.5 bg-gray-50 font-medium text-gray-800 flex items-center gap-2 border-b border-gray-100"><span aria-hidden="true">👤</span> 教师小组评价</div>
                <div class="eval-card-body p-4">
                  <template v-if="canEdit">
                    <textarea v-model="teacherGroupEval" class="dd-textarea w-full border border-gray-200 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-primary-200 focus:border-primary-300 outline-none transition" rows="4" placeholder="输入教师小组评价" />
                    <button type="button" class="mt-2 btn-primary text-sm" :disabled="saving" @click="saveGroupEval">{{ saving ? '保存中…' : '保存' }}</button>
                  </template>
                  <template v-else>
                    <div class="text-gray-700 whitespace-pre-wrap text-sm">{{ discussion.teacher_group_evaluation || '暂无教师小组评价' }}</div>
                  </template>
                </div>
              </div>
            </div>
            </div>
          </div>
        </section>

        <!-- 个人表现 -->
        <section class="dd-section collapsible-section card-base overflow-hidden" :data-collapsed="collapsed.participants">
          <button type="button" class="dd-section-head collapsible-header w-full flex items-center justify-between px-5 py-4 text-left" @click="collapsed.participants = !collapsed.participants">
            <span class="dd-section-head-title"><span class="collapsible-icon mr-2 text-primary-brand font-bold">{{ collapsed.participants ? '▶' : '▼' }}</span> 个人表现</span>
            <span class="text-xs text-gray-400 font-normal">{{ (discussion.participants || []).length }} 人</span>
          </button>
          <div v-show="!collapsed.participants" class="collapsible-body dd-section-body p-6 border-t border-gray-100 space-y-8">
            <div v-for="(p, idx) in (discussion.participants || [])" :key="p.id" class="participant-card dd-person-card rounded-xl border border-gray-100 bg-white p-6 shadow-card space-y-4">
              <div class="participant-head flex items-center gap-3 flex-wrap pb-3 border-b border-gray-50">
                <img v-if="p.avatar_url" :src="fullAvatarUrl(p.avatar_url)" alt="" class="w-10 h-10 rounded-full object-cover" />
                <span class="font-medium">{{ p.speaker_name || p.student_name || p.student_id || '—' }}</span>
                <span v-if="p.group_inner_id != null" class="text-sm text-gray-500">{{ p.group_inner_id }}号组员</span>
                <span v-if="p.student_id" class="text-sm text-gray-500">学号 {{ p.student_id }}</span>
                <span v-if="p.gender" class="text-sm text-gray-500">{{ p.gender }}</span>
              </div>
              <!-- 比例与熵 + 行为分布：每个图表独立分区 -->
              <div v-if="hasParticipantCharts(p)" class="participant-metrics-charts grid grid-cols-1 md:grid-cols-2 gap-4">
                <div v-if="hasParticipantBar(p)" class="chart-module rounded-xl border border-gray-200 bg-gray-50/60 p-3" style="min-height: 200px;">
                  <div class="chart-title text-sm font-medium text-gray-700 mb-2 pb-2 border-b border-gray-100">比例与熵指标</div>
                  <div style="position: relative; height: 192px; width: 100%;"><canvas :ref="el => setParticipantBarRef(el, idx)"></canvas></div>
                </div>
                <div v-if="hasParticipantPie(p)" class="chart-module rounded-xl border border-gray-200 bg-gray-50/60 p-3" style="min-height: 200px;">
                  <div class="chart-title text-sm font-medium text-gray-700 mb-2 pb-2 border-b border-gray-100">行为类型分布</div>
                  <div style="position: relative; height: 192px; width: 100%;"><canvas :ref="el => setParticipantPieRef(el, idx)"></canvas></div>
                </div>
              </div>
              <div v-if="p.Ts != null && p.Ts !== ''" class="text-sm">发言次数：<strong>{{ p.Ts }}</strong></div>
              <div v-if="participantSummary(p)" class="participant-metrics-summary text-sm text-gray-600">{{ participantSummary(p) }}</div>
              <div v-if="hasSpeechRates(p)" class="participant-speech-rates chart-module rounded-xl border border-gray-200 bg-gray-50/60 p-3" style="min-height: 180px;">
                <div class="text-sm font-medium text-gray-700 mb-2 pb-2 border-b border-gray-100">语速变化</div>
                <div style="position: relative; height: 160px; width: 100%;"><canvas :ref="el => setSpeechRatesRef(el, idx)"></canvas></div>
              </div>
              <!-- 四张评价卡片 -->
              <div class="eval-cards-wrap grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div v-if="p.ai_evaluation" class="eval-card border border-gray-100 rounded-lg p-3 bg-gray-50/50">
                  <div class="text-xs font-medium text-primary-700 mb-1">💬 AI 评价</div>
                  <div class="text-sm text-gray-700 whitespace-pre-wrap">{{ p.ai_evaluation }}</div>
                </div>
                <div v-if="p.ai_suggestion" class="eval-card border border-gray-100 rounded-lg p-3 bg-gray-50/50">
                  <div class="text-xs font-medium text-primary-700 mb-1">💡 AI 建议</div>
                  <div class="text-sm text-gray-700 whitespace-pre-wrap">{{ p.ai_suggestion }}</div>
                </div>
                <div class="eval-card border border-gray-100 rounded-lg p-3">
                  <div class="text-xs font-medium text-gray-600 mb-1">👤 教师评价</div>
                  <template v-if="canEdit">
                    <textarea v-model="participantEvals[p.id].evaluation" class="dd-textarea w-full border border-gray-200 rounded-lg px-2 py-1.5 text-sm focus:ring-2 focus:ring-primary-200 outline-none" rows="2" placeholder="教师评价" />
                  </template>
                  <div v-else class="text-sm text-gray-700 whitespace-pre-wrap">{{ p.teacher_evaluation || '尚待教师点评' }}</div>
                </div>
                <div class="eval-card border border-gray-100 rounded-lg p-3">
                  <div class="text-xs font-medium text-gray-600 mb-1">📋 教师建议</div>
                  <template v-if="canEdit">
                    <textarea v-model="participantEvals[p.id].suggestion" class="dd-textarea w-full border border-gray-200 rounded-lg px-2 py-1.5 text-sm focus:ring-2 focus:ring-primary-200 outline-none" rows="2" placeholder="教师建议" />
                  </template>
                  <div v-else class="text-sm text-gray-700 whitespace-pre-wrap">{{ p.teacher_suggestion || '尚待教师点评' }}</div>
                </div>
              </div>
            </div>
            <button v-if="canEdit && Object.keys(participantEvals).length" type="button" class="btn-primary text-sm" :disabled="saving" @click="saveParticipants">{{ saving ? '保存中…' : '保存个人评价' }}</button>
          </div>
        </section>

        <!-- 发言记录 -->
        <section class="dd-section collapsible-section card-base overflow-hidden" :data-collapsed="collapsed.utterances">
          <button type="button" class="dd-section-head collapsible-header w-full flex items-center justify-between px-5 py-4 text-left" @click="collapsed.utterances = !collapsed.utterances">
            <span class="dd-section-head-title"><span class="collapsible-icon mr-2 text-primary-brand font-bold">{{ collapsed.utterances ? '▶' : '▼' }}</span> 发言记录</span>
            <span v-if="!utterancesLoading && utterances.length" class="text-sm font-medium text-primary-brand">共 {{ utterances.length }} 条</span>
          </button>
          <div v-show="!collapsed.utterances" class="collapsible-body dd-section-body p-6 border-t border-gray-100">
            <p v-if="utterancesLoading" class="text-gray-500">加载中…</p>
            <div v-else-if="!utterances.length" class="text-gray-500">暂无发言记录</div>
            <ul v-else class="utterance-list max-h-[55vh] overflow-y-auto space-y-3">
              <li v-for="(u, i) in utterances" :key="i" class="utterance-item flex gap-4 p-4 rounded-xl bg-white border border-gray-100 shadow-sm border-l-4 border-l-primary-brand hover:shadow-md transition-shadow">
                <div class="utterance-avatar-wrap shrink-0">
                  <img v-if="speakerAvatarUrl(u.speaker_name)" :src="speakerAvatarUrl(u.speaker_name)" alt="" class="utterance-avatar w-11 h-11 rounded-full object-cover" />
                  <span v-else class="utterance-avatar-placeholder block w-11 h-11 rounded-full bg-slate-200" />
                </div>
                <div class="utterance-body flex-1 min-w-0">
                  <div class="utterance-meta flex flex-wrap items-center gap-2 text-sm mb-1">
                    <span class="text-slate-500">{{ u.sequence }}.</span>
                    <span class="font-semibold text-slate-700">{{ u.speaker_name || '—' }}</span>
                    <span v-if="u.tag_code" class="tag-behavior px-2 py-0.5 rounded text-xs font-medium" :style="{ color: colorForBehaviorLabel('f' + u.tag_code), background: colorForBehaviorLabel('f' + u.tag_code) + '22' }">{{ u.tag_code }}</span>
                    <span v-if="u.time_start || u.time_end" class="text-slate-400 text-xs">{{ u.time_start || '' }}{{ u.time_start && u.time_end ? ' ~ ' : '' }}{{ u.time_end || '' }}</span>
                  </div>
                  <p class="utterance-text text-slate-800 leading-relaxed">{{ u.text }}</p>
                  <p v-if="u.annotation_reason" class="utterance-reason mt-2 text-xs text-slate-600 pl-3 border-l-2 border-slate-200">{{ u.annotation_reason }}</p>
                </div>
              </li>
            </ul>
          </div>
        </section>
      </div>
    </template>
  </div>
</template>

<script>
import axios from 'axios'
import { Chart } from 'chart.js/auto'
import { resolveMediaUrl } from '@/utils/mediaUrl'

const CHART_COLORS = ['#5470c6', '#91cc75', '#fac858', '#ee6666', '#73c0de', '#3ba272', '#fc8452', '#9a60b4', '#ea7ccc', '#5ad8a6']
const BEHAVIOR_LABEL_COLORS = { fR: '#5470c6', fCH: '#91cc75', fB: '#fac858', fCA: '#ee6666', fIRE: '#73c0de', fIB: '#3ba272', fRD: '#fc8452', fC: '#9a60b4', fE: '#ea7ccc', fG: '#5ad8a6' }

function numVal(x) {
  return x != null && x !== '' ? Number(x) : null
}
function colorForBehaviorLabel(label) {
  return BEHAVIOR_LABEL_COLORS[label] || '#999'
}

function parseTimeToSec(str) {
  if (str == null || str === '') return 0
  const parts = String(str).trim().split(':')
  if (parts.length < 4) return 0
  const h = parseInt(parts[0], 10) || 0
  const m = parseInt(parts[1], 10) || 0
  const s = parseInt(parts[2], 10) || 0
  const ms = parseInt(parts[3], 10) || 0
  return h * 3600 + m * 60 + s + ms / 1000
}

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
      saving: false,
      collapsed: { group: false, participants: false, utterances: false },
      chartInstances: []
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
    },
    participantCount() {
      const n = this.discussion?.participant_count
      if (n != null && n !== '') return Number(n)
      const arr = this.discussion?.participants
      return Array.isArray(arr) ? arr.length : null
    },
    participantsDisplay() {
      const arr = (this.discussion?.participants || []).map(p => {
        const name = p.student_name || p.speaker_name || ''
        const sid = p.student_id || ''
        if (name && sid) return `${name}（${sid}）`
        return name || sid || ''
      }).filter(Boolean)
      return arr.join('、')
    },
    hasGroupBar() {
      if (!this.discussion) return false
      const v = [this.discussion.group_CDI, this.discussion.group_IDI, this.discussion.group_MDI, this.discussion.group_KCI, this.discussion.group_CCI, this.discussion.group_BE, this.discussion.group_entropy_H]
      return v.some(x => numVal(x) != null)
    },
    hasGroupedBar() {
      return (this.discussion && this.discussion.participants && this.discussion.participants.length > 0) || false
    },
    hasGroupPie() {
      if (!this.discussion) return false
      const v = [this.discussion.group_fR, this.discussion.group_fCH, this.discussion.group_fB, this.discussion.group_fCA, this.discussion.group_fIRE, this.discussion.group_fIB, this.discussion.group_fRD, this.discussion.group_fC, this.discussion.group_fE, this.discussion.group_fG]
      return v.reduce((a, b) => a + (numVal(b) || 0), 0) > 0
    },
    hasDensitySpeed() {
      return this.hasGroupedBar
    },
    hasDensityOverTime() {
      return this.hasGroupedBar && this.utterances && this.utterances.length > 0
    },
    hasGroupCharts() {
      return this.hasGroupBar || this.hasGroupedBar || this.hasGroupPie || this.hasDensitySpeed || this.hasDensityOverTime
    },
    speakerToAvatar() {
      const map = {}
      const participants = this.discussion?.participants || []
      participants.forEach(p => {
        const name = (p.speaker_name || p.student_name || '').trim()
        if (name && p.avatar_url) map[name] = this.fullAvatarUrl(p.avatar_url)
      })
      return map
    }
  },
  watch: {
    'collapsed.group'(val) {
      if (!val && this.discussion) {
        this.destroyCharts()
        this.$nextTick(() => setTimeout(() => this.doRenderCharts(), 80))
      }
    },
    'collapsed.participants'(val) {
      if (!val && this.discussion) {
        this.destroyCharts()
        this.$nextTick(() => setTimeout(() => this.doRenderCharts(), 80))
      }
    }
  },
  mounted() {
    this.fetchDetail()
  },
  beforeUnmount() {
    this.destroyCharts()
  },
  methods: {
    colorForBehaviorLabel,
    classDisplayName(name) {
      if (!name) return ''
      return /班$/.test(name) ? name : name + '班'
    },
    fullAvatarUrl(url) {
      return resolveMediaUrl(url, process.env.VUE_APP_DJANGO_URL)
    },
    formatTime(ts) {
      if (ts == null || ts === '') return ''
      const n = Number(ts)
      if (isNaN(n)) return String(ts)
      const d = new Date(n * 1000)
      return isNaN(d.getTime()) ? String(ts) : d.toLocaleString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false })
    },
    hasParticipantCharts(p) {
      return this.hasParticipantBar(p) || this.hasParticipantPie(p)
    },
    hasParticipantBar(p) {
      const v = [p.CDI, p.IDI, p.MDI, p.KCI, p.CCI, p.BE, p.entropy_H]
      return v.some(x => numVal(x) != null)
    },
    hasParticipantPie(p) {
      const v = [p.fR, p.fCH, p.fB, p.fCA, p.fIRE, p.fIB, p.fRD, p.fC, p.fE, p.fG]
      return v.reduce((a, b) => a + (numVal(b) || 0), 0) > 0
    },
    hasSpeechRates(p) {
      return Array.isArray(p.speech_rates) && p.speech_rates.length > 0
    },
    speakerAvatarUrl(speakerName) {
      if (!speakerName) return ''
      return this.speakerToAvatar[speakerName] || ''
    },
    participantSummary(p) {
      const parts = []
      if (p.total_duration_sec != null && p.total_duration_sec !== '') parts.push('总时长: ' + Number(p.total_duration_sec).toFixed(1) + '秒')
      if (p.total_chars != null && p.total_chars !== '') parts.push('总字数: ' + p.total_chars)
      if (p.avg_speech_rate != null && p.avg_speech_rate !== '') parts.push('语速: ' + Number(p.avg_speech_rate).toFixed(2) + '字/秒')
      return parts.length ? parts.join(' · ') : ''
    },
    setParticipantBarRef(el, idx) {
      if (el) this._participantBarRefs = this._participantBarRefs || {}
      if (el) this._participantBarRefs[idx] = el
    },
    setParticipantPieRef(el, idx) {
      if (el) this._participantPieRefs = this._participantPieRefs || {}
      if (el) this._participantPieRefs[idx] = el
    },
    setSpeechRatesRef(el, idx) {
      if (el) this._speechRatesRefs = this._speechRatesRefs || {}
      if (el) this._speechRatesRefs[idx] = el
    },
    destroyCharts() {
      this.chartInstances.forEach(c => { if (c && c.destroy) c.destroy() })
      this.chartInstances = []
    },
    renderAllCharts() {
      if (!this.discussion || typeof Chart === 'undefined') return
      this.destroyCharts()
      // 延迟到 DOM 完成布局后再创建图表，否则 Canvas 尺寸为 0 导致空白
      this.$nextTick(() => {
        setTimeout(() => this.doRenderCharts(), 50)
      })
    },
    doRenderCharts() {
        const d = this.discussion
        const participants = d.participants || []

        // 小组柱状图
        const barEl = this.$refs.chartGroupBar
        if (this.hasGroupBar && barEl) {
          const barValues = [numVal(d.group_CDI), numVal(d.group_IDI), numVal(d.group_MDI), numVal(d.group_KCI), numVal(d.group_CCI), numVal(d.group_BE), numVal(d.group_entropy_H)]
          const ch = new Chart(barEl, {
            type: 'bar',
            data: { labels: ['CDI', 'IDI', 'MDI', 'KCI', 'CCI', 'BE', '熵H'], datasets: [{ label: '数值', data: barValues, backgroundColor: CHART_COLORS.slice(0, 7), borderWidth: 1 }] },
            options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true }, x: {} } }
          })
          this.chartInstances.push(ch)
        }

        // 小组按组员柱状图
        const groupedEl = this.$refs.chartGroupedBar
        if (this.hasGroupedBar && groupedEl) {
          const labels = ['CDI', 'IDI', 'MDI', 'KCI', 'CCI', 'BE', '熵H']
          const datasets = participants.map((p, idx) => {
            const name = p.student_name || p.speaker_name || '组员' + (idx + 1)
            const data = [numVal(p.CDI), numVal(p.IDI), numVal(p.MDI), numVal(p.KCI), numVal(p.CCI), numVal(p.BE), numVal(p.entropy_H)].map(v => v != null ? v : 0)
            return { label: name, data, backgroundColor: CHART_COLORS[idx % CHART_COLORS.length], borderWidth: 1 }
          })
          const ch = new Chart(groupedEl, {
            type: 'bar',
            data: { labels, datasets },
            options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'top' } }, scales: { y: { beginAtZero: true }, x: {} } }
          })
          this.chartInstances.push(ch)
        }

        // 小组饼图
        const pieEl = this.$refs.chartGroupPie
        if (this.hasGroupPie && pieEl) {
          const pieLabels = ['fR', 'fCH', 'fB', 'fCA', 'fIRE', 'fIB', 'fRD', 'fC', 'fE', 'fG']
          const pieV = [numVal(d.group_fR), numVal(d.group_fCH), numVal(d.group_fB), numVal(d.group_fCA), numVal(d.group_fIRE), numVal(d.group_fIB), numVal(d.group_fRD), numVal(d.group_fC), numVal(d.group_fE), numVal(d.group_fG)]
          const filtered = pieLabels.map((l, i) => ({ label: l, value: pieV[i] })).filter(x => x.value != null && x.value > 0)
          if (filtered.length) {
            const ch = new Chart(pieEl, {
              type: 'doughnut',
              data: { labels: filtered.map(x => x.label), datasets: [{ data: filtered.map(x => x.value), backgroundColor: filtered.map(x => colorForBehaviorLabel(x.label)), borderWidth: 1, borderColor: '#fff' }] },
              options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'right' } }, cutout: '55%' }
            })
            this.chartInstances.push(ch)
          }
        }

        // 发言密度与语速
        const densityEl = this.$refs.chartDensitySpeed
        if (this.hasDensitySpeed && densityEl) {
          const memberLabels = participants.map((p, idx) => p.student_name || p.speaker_name || '组员' + (idx + 1))
          const densityData = participants.map(p => numVal(p.speech_frequency_ratio) != null ? numVal(p.speech_frequency_ratio) : 0)
          const speedData = participants.map(p => numVal(p.avg_speech_rate) != null ? numVal(p.avg_speech_rate) : 0)
          const ch = new Chart(densityEl, {
            type: 'bar',
            data: {
              labels: memberLabels,
              datasets: [
                { label: '发言密度', data: densityData, backgroundColor: '#5470c6', borderWidth: 1, yAxisID: 'y' },
                { label: '语速(字/秒)', data: speedData, backgroundColor: '#91cc75', borderWidth: 1, yAxisID: 'y1' }
              ]
            },
            options: {
              responsive: true,
              maintainAspectRatio: false,
              plugins: { legend: { position: 'top' } },
              scales: {
                y: { type: 'linear', position: 'left', min: 0, max: 1, ticks: { callback: v => (v * 100).toFixed(0) + '%' } },
                y1: { type: 'linear', position: 'right', min: 0, grid: { drawOnChartArea: false } },
                x: {}
              }
            }
          })
          this.chartInstances.push(ch)
        }

        // 发言密度随时间
        const densityOverTimeEl = this.$refs.chartDensityOverTime
        if (this.hasDensityOverTime && densityOverTimeEl && this.utterances.length > 0) {
          const sortedU = [...this.utterances].sort((a, b) => (parseTimeToSec(a.time_start) || 0) - (parseTimeToSec(b.time_start) || 0))
          let totalDuration = 0
          sortedU.forEach(u => { const end = parseTimeToSec(u.time_end) || 0; if (end > totalDuration) totalDuration = end })
          const binSizeSec = 120
          const numBins = Math.max(1, Math.ceil(totalDuration / binSizeSec))
          const binLabels = []
          for (let bi = 0; bi < numBins; bi++) {
            const b0 = bi * binSizeSec
            const b1 = Math.min(b0 + binSizeSec, totalDuration)
            binLabels.push(Math.floor(b0 / 60) + '-' + Math.floor(b1 / 60) + '分')
          }
          const participantNames = participants.map((p, idx) => p.student_name || p.speaker_name || '组员' + (idx + 1))
          const datasets = participants.map((p, idx) => {
            const name = participantNames[idx]
            const data = []
            for (let bi = 0; bi < numBins; bi++) {
              const binStart = bi * binSizeSec
              const binEnd = Math.min(binStart + binSizeSec, totalDuration)
              let sec = 0
              sortedU.forEach(u => {
                if ((u.speaker_name || '') !== name) return
                const startSec = parseTimeToSec(u.time_start) || 0
                const endSec = parseTimeToSec(u.time_end) || 0
                sec += Math.max(0, Math.min(endSec, binEnd) - Math.max(startSec, binStart))
              })
              data.push(binEnd - binStart > 0 ? sec / (binEnd - binStart) : 0)
            }
            return { label: name, data, borderColor: CHART_COLORS[idx % CHART_COLORS.length], backgroundColor: CHART_COLORS[idx % CHART_COLORS.length], fill: false, tension: 0.2, pointRadius: 3 }
          })
          const ch = new Chart(densityOverTimeEl, {
            type: 'line',
            data: { labels: binLabels, datasets },
            options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'top' } }, scales: { y: { min: 0, max: 1, ticks: { callback: v => (v * 100).toFixed(0) + '%' } }, x: {} } }
          })
          this.chartInstances.push(ch)
        }

        // 每个参与者的柱状图、饼图、语速图
        participants.forEach((p, idx) => {
          const barValues = [numVal(p.CDI), numVal(p.IDI), numVal(p.MDI), numVal(p.KCI), numVal(p.CCI), numVal(p.BE), numVal(p.entropy_H)]
          if (this.hasParticipantBar(p) && this._participantBarRefs && this._participantBarRefs[idx]) {
            const ch = new Chart(this._participantBarRefs[idx], {
              type: 'bar',
              data: { labels: ['CDI', 'IDI', 'MDI', 'KCI', 'CCI', 'BE', '熵H'], datasets: [{ label: '数值', data: barValues, backgroundColor: CHART_COLORS.slice(0, 7), borderWidth: 1 }] },
              options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true }, x: {} } }
            })
            this.chartInstances.push(ch)
          }
          const pieV = [numVal(p.fR), numVal(p.fCH), numVal(p.fB), numVal(p.fCA), numVal(p.fIRE), numVal(p.fIB), numVal(p.fRD), numVal(p.fC), numVal(p.fE), numVal(p.fG)]
          const pieFiltered = ['fR', 'fCH', 'fB', 'fCA', 'fIRE', 'fIB', 'fRD', 'fC', 'fE', 'fG'].map((l, i) => ({ label: l, value: pieV[i] })).filter(x => x.value != null && x.value > 0)
          if (pieFiltered.length && this._participantPieRefs && this._participantPieRefs[idx]) {
            const ch = new Chart(this._participantPieRefs[idx], {
              type: 'doughnut',
              data: { labels: pieFiltered.map(x => x.label), datasets: [{ data: pieFiltered.map(x => x.value), backgroundColor: pieFiltered.map(x => colorForBehaviorLabel(x.label)), borderWidth: 1, borderColor: '#fff' }] },
              options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'right' } }, cutout: '55%' }
            })
            this.chartInstances.push(ch)
          }
          if (this.hasSpeechRates(p) && this._speechRatesRefs && this._speechRatesRefs[idx]) {
            const sr = p.speech_rates
            const times = sr.map(pair => Number(pair[0]) || 0)
            const rates = sr.map(pair => Number(pair[1]) || 0)
            const formatHMS = sec => {
              const h = Math.floor(sec / 3600)
              const m = Math.floor((sec % 3600) / 60)
              const s = Math.floor(sec % 60)
              const pad = n => (n < 10 ? '0' : '') + n
              return (h > 0 ? pad(h) + ':' : '') + pad(m) + ':' + pad(s)
            }
            const ch = new Chart(this._speechRatesRefs[idx], {
              type: 'line',
              data: { labels: times.map(formatHMS), datasets: [{ label: '语速(字/秒)', data: rates, borderColor: CHART_COLORS[idx % CHART_COLORS.length], backgroundColor: 'transparent', fill: true, tension: 0.2 }] },
              options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true }, x: {} } }
            })
            this.chartInstances.push(ch)
          }
        })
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
        participants.forEach(p => { evals[p.id] = { evaluation: p.teacher_evaluation || '', suggestion: p.teacher_suggestion || '' } })
        this.participantEvals = evals
        await this.fetchUtterances()
        this.renderAllCharts()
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
        const participants = Object.entries(this.participantEvals).map(([id, v]) => ({ id: parseInt(id, 10), teacher_evaluation: v.evaluation, teacher_suggestion: v.suggestion }))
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

<style scoped>
.discussion-detail-page {
  font-feature-settings: 'kern' 1;
}
.dd-card {
  @apply bg-white rounded-xl border border-gray-100 shadow-card;
}
.dd-card--muted {
  @apply border-dashed border-gray-200 text-gray-500;
}
.dd-hero {
  @apply relative;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
}
.dd-meta-row span .text-gray-400 {
  margin-right: 0.35rem;
}
.dd-section {
  @apply border-l-4 border-primary-brand rounded-r-xl bg-white;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
}
.dd-section-head {
  @apply bg-white font-semibold text-gray-900 transition-colors;
}
.dd-section-head:hover {
  @apply bg-gray-50/90;
}
.dd-section-head-title {
  @apply text-base text-gray-900;
}
.dd-section-body {
  @apply bg-[#fafbfc];
}
.dd-subtitle {
  @apply text-base font-semibold text-gray-900 mb-4 pb-2 border-b border-gray-100;
}
.dd-person-card {
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.05);
}
.chart-module {
  @apply bg-white;
}
</style>
