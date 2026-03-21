<template>
  <div class="discussion-detail-page dd-page w-full max-w-[min(100%,1720px)] mx-auto px-4 sm:px-6 lg:px-10 xl:px-12 py-10">
    <div class="mb-8">
      <p class="nav-links mb-2">
        <router-link :to="listPath" class="text-primary-600 hover:text-primary-700 text-sm font-medium">← 返回讨论列表</router-link>
      </p>
      <h1 v-if="!loading && discussion" class="dd-page-title">
        {{ discussion.subject || '讨论详情' }}
      </h1>
      <h1 v-else-if="loading" class="dd-page-title dd-page-title--muted">加载中…</h1>
    </div>

    <div v-if="loading" class="dd-card dd-card--muted p-10 text-center text-gray-500 text-sm">正在加载讨论数据…</div>
    <p v-else-if="error" class="dd-card border-red-100 bg-red-50/80 p-5 text-red-700 text-sm rounded-xl">{{ error }}</p>

    <template v-else-if="discussion">
      <!-- 顶部信息卡：与列表页卡片风格一致 -->
      <section id="dd-section-overview" class="dd-hero dd-surface-card dd-anchor p-6 mb-8" aria-label="讨论概要">
        <p class="dd-kicker">讨论概要</p>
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

      <div class="dd-stack space-y-7">
        <!-- 小组表现：指标图表 + 评价卡片 -->
        <section id="dd-section-group" class="dd-section collapsible-section dd-anchor overflow-hidden" :data-collapsed="collapsed.group">
          <button type="button" class="dd-section-head collapsible-header w-full flex items-center justify-between px-5 py-4 text-left" @click="collapsed.group = !collapsed.group">
            <span class="dd-section-head-title"><span class="collapsible-icon mr-2 text-primary-brand font-bold">{{ collapsed.group ? '▶' : '▼' }}</span> 小组表现</span>
            <span class="text-xs text-gray-400 font-normal">指标与评价</span>
          </button>
          <div v-show="!collapsed.group" class="collapsible-body dd-section-body p-6 space-y-6">
            <!-- 小组指标图表：每个图表独立卡片分区 -->
            <div v-if="hasGroupCharts" class="group-metrics">
              <div class="group-metrics-title dd-subtitle">小组指标</div>
              <div class="metrics-charts dd-metrics-grid grid grid-cols-1 lg:grid-cols-2 gap-5">
                <div v-if="hasGroupBar" class="dd-chart-card chart-module p-4" style="min-height: 260px;">
                  <div class="dd-chart-title">比例与熵指标（小组汇总）</div>
                  <div class="chart-container" style="position: relative; height: 256px; width: 100%;"><canvas ref="chartGroupBar"></canvas></div>
                </div>
                <div v-if="hasGroupedBar" class="dd-chart-card chart-module p-4" style="min-height: 260px;">
                  <div class="dd-chart-title">比例与熵指标（按组员）</div>
                  <div class="chart-container" style="position: relative; height: 256px; width: 100%;"><canvas ref="chartGroupedBar"></canvas></div>
                </div>
                <div v-if="hasGroupPie" class="dd-chart-card chart-module p-4" style="min-height: 260px;">
                  <div class="dd-chart-title">行为类型分布</div>
                  <div class="chart-container" style="position: relative; height: 256px; width: 100%;"><canvas ref="chartGroupPie"></canvas></div>
                </div>
                <div v-if="hasDensitySpeed" class="dd-chart-card chart-module p-4" style="min-height: 260px;">
                  <div class="dd-chart-title">发言密度与语速（按组员）</div>
                  <div class="chart-container" style="position: relative; height: 256px; width: 100%;"><canvas ref="chartDensitySpeed"></canvas></div>
                </div>
                <div v-if="hasDensityOverTime" class="dd-chart-card chart-module p-4 lg:col-span-2" style="min-height: 260px;">
                  <div class="dd-chart-title">发言密度随时间变化</div>
                  <div class="chart-container" style="position: relative; height: 256px; width: 100%;"><canvas ref="chartDensityOverTime"></canvas></div>
                </div>
              </div>
            </div>
            <!-- 小组评价卡片：独立分区 -->
            <div class="dd-subsection-divider mt-6 pt-6">
              <div class="dd-subtitle">小组评价</div>
              <div class="eval-cards-wrap grid grid-cols-1 md:grid-cols-2 gap-5">
              <div v-if="discussion.ai_group_evaluation" class="eval-card eval-card--ai dd-eval-card dd-eval-card--ai">
                <div class="eval-card-header dd-eval-card-head dd-eval-card-head--ai px-4 py-2.5 font-medium flex items-center gap-2"><span aria-hidden="true">💬</span> AI 小组评价</div>
                <div class="eval-card-body p-4 text-gray-700 whitespace-pre-wrap text-sm">{{ discussion.ai_group_evaluation }}</div>
              </div>
              <div class="eval-card eval-card--teacher dd-eval-card">
                <div class="eval-card-header dd-eval-card-head px-4 py-2.5 font-medium text-gray-800 flex items-center gap-2"><span aria-hidden="true">👤</span> 教师小组评价</div>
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
        <section id="dd-section-participants" class="dd-section collapsible-section dd-anchor overflow-hidden" :data-collapsed="collapsed.participants">
          <button type="button" class="dd-section-head collapsible-header w-full flex items-center justify-between px-5 py-4 text-left" @click="collapsed.participants = !collapsed.participants">
            <span class="dd-section-head-title"><span class="collapsible-icon mr-2 text-primary-brand font-bold">{{ collapsed.participants ? '▶' : '▼' }}</span> 个人表现</span>
            <span class="text-xs text-gray-400 font-normal">{{ (discussion.participants || []).length }} 人</span>
          </button>
          <div v-show="!collapsed.participants" class="collapsible-body dd-section-body p-6 space-y-8">
            <div
              v-for="(p, idx) in (discussion.participants || [])"
              :id="'dd-participant-' + p.id"
              :key="p.id"
              class="participant-card dd-person-card dd-anchor space-y-4"
            >
              <div class="participant-head flex items-center gap-3 flex-wrap pb-3 border-b border-slate-200/80">
                <img v-if="p.avatar_url" :src="fullAvatarUrl(p.avatar_url)" alt="" class="w-10 h-10 rounded-full object-cover" />
                <span class="font-medium">{{ p.speaker_name || p.student_name || p.student_id || '—' }}</span>
                <span v-if="p.group_inner_id != null" class="text-sm text-gray-500">{{ p.group_inner_id }}号组员</span>
                <span v-if="p.student_id" class="text-sm text-gray-500">学号 {{ p.student_id }}</span>
                <span v-if="p.gender" class="text-sm text-gray-500">{{ p.gender }}</span>
              </div>
              <!-- 比例与熵 + 行为分布：每个图表独立分区 -->
              <div v-if="hasParticipantCharts(p)" class="participant-metrics-charts grid grid-cols-1 md:grid-cols-2 gap-4">
                <div v-if="hasParticipantBar(p)" class="dd-chart-card dd-chart-card--compact chart-module p-3" style="min-height: 200px;">
                  <div class="dd-chart-title dd-chart-title--sm">比例与熵指标</div>
                  <div style="position: relative; height: 192px; width: 100%;"><canvas :ref="el => setParticipantBarRef(el, idx)"></canvas></div>
                </div>
                <div v-if="hasParticipantPie(p)" class="dd-chart-card dd-chart-card--compact chart-module p-3" style="min-height: 200px;">
                  <div class="dd-chart-title dd-chart-title--sm">行为类型分布</div>
                  <div style="position: relative; height: 192px; width: 100%;"><canvas :ref="el => setParticipantPieRef(el, idx)"></canvas></div>
                </div>
              </div>
              <div v-if="p.Ts != null && p.Ts !== ''" class="text-sm">发言次数：<strong>{{ p.Ts }}</strong></div>
              <div v-if="participantSummary(p)" class="participant-metrics-summary text-sm text-gray-600">{{ participantSummary(p) }}</div>
              <div v-if="hasSpeechRates(p)" class="participant-speech-rates dd-chart-card dd-chart-card--compact chart-module p-3" style="min-height: 180px;">
                <div class="dd-chart-title dd-chart-title--sm">语速变化</div>
                <div style="position: relative; height: 160px; width: 100%;"><canvas :ref="el => setSpeechRatesRef(el, idx)"></canvas></div>
              </div>
              <!-- 四张评价卡片 -->
              <div class="eval-cards-wrap grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div v-if="p.ai_evaluation" class="eval-card dd-eval-tile dd-eval-tile--muted">
                  <div class="text-xs font-semibold text-primary-800 mb-2 tracking-wide">💬 AI 评价</div>
                  <div class="text-sm text-gray-700 whitespace-pre-wrap">{{ p.ai_evaluation }}</div>
                </div>
                <div v-if="p.ai_suggestion" class="eval-card dd-eval-tile dd-eval-tile--muted">
                  <div class="text-xs font-semibold text-primary-800 mb-2 tracking-wide">💡 AI 建议</div>
                  <div class="text-sm text-gray-700 whitespace-pre-wrap">{{ p.ai_suggestion }}</div>
                </div>
                <div class="eval-card dd-eval-tile">
                  <div class="text-xs font-semibold text-slate-600 mb-2 tracking-wide">👤 教师评价</div>
                  <template v-if="canEdit">
                    <textarea v-model="participantEvals[p.id].evaluation" class="dd-textarea w-full border border-gray-200 rounded-lg px-2 py-1.5 text-sm focus:ring-2 focus:ring-primary-200 outline-none" rows="2" placeholder="教师评价" />
                  </template>
                  <div v-else class="text-sm text-gray-700 whitespace-pre-wrap">{{ p.teacher_evaluation || '尚待教师点评' }}</div>
                </div>
                <div class="eval-card dd-eval-tile">
                  <div class="text-xs font-semibold text-slate-600 mb-2 tracking-wide">📋 教师建议</div>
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
        <section id="dd-section-utterances" class="dd-section collapsible-section dd-anchor overflow-hidden" :data-collapsed="collapsed.utterances">
          <button type="button" class="dd-section-head collapsible-header w-full flex items-center justify-between px-5 py-4 text-left" @click="collapsed.utterances = !collapsed.utterances">
            <span class="dd-section-head-title"><span class="collapsible-icon mr-2 text-primary-brand font-bold">{{ collapsed.utterances ? '▶' : '▼' }}</span> 发言记录</span>
            <span v-if="!utterancesLoading && utterances.length" class="text-sm font-medium text-primary-brand">共 {{ utterances.length }} 条</span>
          </button>
          <div v-show="!collapsed.utterances" class="collapsible-body dd-section-body p-6">
            <p v-if="utterancesLoading" class="text-gray-500">加载中…</p>
            <div v-else-if="!utterances.length" class="text-gray-500">暂无发言记录</div>
            <ul v-else class="utterance-list max-h-[55vh] overflow-y-auto space-y-3">
              <li v-for="(u, i) in utterances" :key="i" class="utterance-item dd-utterance-row flex gap-4 p-4">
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

      <!-- 可折叠、可拖拽的浮动目录 -->
      <aside
        ref="tocPanel"
        class="dd-toc"
        :class="{ 'dd-toc--collapsed': tocCollapsed, 'dd-toc--dragging': tocDragging }"
        :style="tocPanelStyle"
        aria-label="本页目录"
      >
        <div v-if="!tocCollapsed" class="dd-toc__inner">
          <div class="dd-toc__toolbar">
            <span
              class="dd-toc__handle"
              title="按住拖拽移动面板"
              @mousedown="onTocDragStart"
            >⋮⋮</span>
            <span class="dd-toc__title">目录</span>
            <button
              type="button"
              class="dd-toc__collapse-btn"
              title="收起"
              aria-expanded="true"
              @click="tocCollapsed = true"
            >
              ‹
            </button>
          </div>
          <nav class="dd-toc__nav" aria-label="章节导航">
            <button
              v-for="item in tocNavItems"
              :key="item.id"
              type="button"
              class="dd-toc__link"
              :class="{ 'dd-toc__link--sub': item.indent }"
              @click="scrollToAnchor(item.id)"
            >
              {{ item.label }}
            </button>
          </nav>
        </div>
        <div v-else class="dd-toc__collapsed-wrap">
          <span
            class="dd-toc__handle dd-toc__handle--strip"
            title="按住拖拽"
            @mousedown="onTocDragStart"
          >⋮</span>
          <button
            type="button"
            class="dd-toc__expand-btn"
            title="展开目录"
            aria-expanded="false"
            @click="tocCollapsed = false"
          >
            目录
          </button>
        </div>
      </aside>
    </template>
  </div>
</template>

<script>
import axios from 'axios'
import { Chart } from 'chart.js/auto'
import { chartOpts, safeDestroyChart } from '@/chart/chartLifecycle'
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
      chartInstances: [],
      tocCollapsed: false,
      tocDragging: false,
      tocPos: { top: 120, right: 16 },
      tocDragStart: null,
      /** 为 false 时禁止再创建/更新 Chart（路由离开或 id 切换） */
      isViewActive: true,
      _chartTimerIds: [],
      /** 防止快速切换讨论 id 时旧请求晚返回覆盖新数据、误建 Chart */
      _fetchSerial: 0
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
    },
    tocNavItems() {
      if (!this.discussion) return []
      const subs = (this.discussion.participants || []).map((p, i) => ({
        id: 'dd-participant-' + p.id,
        label: p.speaker_name || p.student_name || '组员 ' + (i + 1),
        indent: true
      }))
      return [
        { id: 'dd-section-overview', label: '讨论概要', indent: false },
        { id: 'dd-section-group', label: '小组表现', indent: false },
        { id: 'dd-section-participants', label: '个人表现', indent: false },
        ...subs,
        { id: 'dd-section-utterances', label: '发言记录', indent: false }
      ]
    },
    tocPanelStyle() {
      return {
        top: this.tocPos.top + 'px',
        right: this.tocPos.right + 'px'
      }
    }
  },
  watch: {
    /** 同一路由组件切换不同讨论 id 时会复用实例，需先清 Chart 再拉数 */
    id(newId, oldId) {
      if (oldId === undefined || newId === oldId) return
      this.clearChartTimers()
      this.destroyCharts()
      this.fetchDetail()
    },
    'collapsed.group'(val) {
      if (!val && this.discussion) {
        this.destroyCharts()
        this.$nextTick(() => this.scheduleChartRun(() => this.doRenderCharts(), 80))
      }
    },
    'collapsed.participants'(val) {
      if (!val && this.discussion) {
        this.destroyCharts()
        this.$nextTick(() => this.scheduleChartRun(() => this.doRenderCharts(), 80))
      }
    }
  },
  mounted() {
    try {
      const raw = localStorage.getItem('discussion_detail_toc_pos')
      if (raw) {
        const p = JSON.parse(raw)
        if (typeof p.right === 'number' && typeof p.top === 'number') {
          this.tocPos = { right: p.right, top: p.top }
        }
      }
    } catch (e) {
      /* ignore */
    }
    this.fetchDetail()
  },
  beforeUnmount() {
    this._fetchSerial++
    this.isViewActive = false
    this.clearChartTimers()
    this.destroyCharts()
    document.removeEventListener('mousemove', this.onTocDragMove)
    document.removeEventListener('mouseup', this.onTocDragEnd)
  },
  methods: {
    scrollToAnchor(id) {
      if (id === 'dd-section-group') this.collapsed.group = false
      if (id === 'dd-section-participants' || id.startsWith('dd-participant-')) this.collapsed.participants = false
      if (id === 'dd-section-utterances') this.collapsed.utterances = false
      this.$nextTick(() => {
        this.scheduleChartRun(() => {
          if (!this.isViewActive) return
          const el = document.getElementById(id)
          if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
          if (id === 'dd-section-group' || id === 'dd-section-participants' || id.startsWith('dd-participant-')) {
            this.destroyCharts()
            this.scheduleChartRun(() => {
              if (!this.isViewActive) return
              this.doRenderCharts()
            }, 100)
          }
        }, 80)
      })
    },
    clearChartTimers() {
      this._chartTimerIds.forEach(tid => clearTimeout(tid))
      this._chartTimerIds = []
    },
    /** 所有与 Chart 相关的延迟任务必须走此函数，离开页面时统一 clear，避免 Chart.js 在已销毁 canvas 上 draw */
    scheduleChartRun(fn, delay) {
      const tid = setTimeout(() => {
        const i = this._chartTimerIds.indexOf(tid)
        if (i >= 0) this._chartTimerIds.splice(i, 1)
        if (!this.isViewActive) return
        fn()
      }, delay)
      this._chartTimerIds.push(tid)
    },
    onTocDragStart(e) {
      if (e.button !== 0) return
      const panel = this.$refs.tocPanel
      if (!panel) return
      this.tocDragging = true
      const rect = panel.getBoundingClientRect()
      this.tocDragStart = {
        clientX: e.clientX,
        clientY: e.clientY,
        origRight: window.innerWidth - rect.right,
        origTop: rect.top
      }
      document.body.style.userSelect = 'none'
      document.addEventListener('mousemove', this.onTocDragMove)
      document.addEventListener('mouseup', this.onTocDragEnd)
      e.preventDefault()
    },
    onTocDragMove(e) {
      if (!this.tocDragStart) return
      const dx = e.clientX - this.tocDragStart.clientX
      const dy = e.clientY - this.tocDragStart.clientY
      let right = this.tocDragStart.origRight - dx
      let top = this.tocDragStart.origTop + dy
      const panel = this.$refs.tocPanel
      const w = panel ? panel.offsetWidth : 220
      const h = panel ? panel.offsetHeight : 280
      right = Math.max(8, Math.min(window.innerWidth - w - 8, right))
      top = Math.max(56, Math.min(window.innerHeight - h - 8, top))
      this.tocPos = { right, top }
    },
    onTocDragEnd() {
      this.tocDragging = false
      this.tocDragStart = null
      document.body.style.userSelect = ''
      document.removeEventListener('mousemove', this.onTocDragMove)
      document.removeEventListener('mouseup', this.onTocDragEnd)
      try {
        localStorage.setItem('discussion_detail_toc_pos', JSON.stringify(this.tocPos))
      } catch (err) {
        /* ignore */
      }
    },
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
      this.chartInstances.forEach(c => {
        safeDestroyChart(c)
      })
      this.chartInstances = []
    },
    renderAllCharts() {
      if (!this.discussion || typeof Chart === 'undefined' || !this.isViewActive) return
      this.destroyCharts()
      this.$nextTick(() => {
        this.scheduleChartRun(() => this.doRenderCharts(), 50)
      })
    },
    doRenderCharts() {
        if (!this.isViewActive || !this.discussion) return
        const d = this.discussion
        const participants = d.participants || []
        const canvasOk = el => el && typeof el.getContext === 'function' && el.isConnected

        // 小组柱状图
        const barEl = this.$refs.chartGroupBar
        if (this.hasGroupBar && canvasOk(barEl)) {
          const barValues = [numVal(d.group_CDI), numVal(d.group_IDI), numVal(d.group_MDI), numVal(d.group_KCI), numVal(d.group_CCI), numVal(d.group_BE), numVal(d.group_entropy_H)]
          const ch = new Chart(barEl, {
            type: 'bar',
            data: { labels: ['CDI', 'IDI', 'MDI', 'KCI', 'CCI', 'BE', '熵H'], datasets: [{ label: '数值', data: barValues, backgroundColor: CHART_COLORS.slice(0, 7), borderWidth: 1 }] },
            options: chartOpts({ responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true }, x: {} } })
          })
          this.chartInstances.push(ch)
        }

        // 小组按组员柱状图
        const groupedEl = this.$refs.chartGroupedBar
        if (this.hasGroupedBar && canvasOk(groupedEl)) {
          const labels = ['CDI', 'IDI', 'MDI', 'KCI', 'CCI', 'BE', '熵H']
          const datasets = participants.map((p, idx) => {
            const name = p.student_name || p.speaker_name || '组员' + (idx + 1)
            const data = [numVal(p.CDI), numVal(p.IDI), numVal(p.MDI), numVal(p.KCI), numVal(p.CCI), numVal(p.BE), numVal(p.entropy_H)].map(v => v != null ? v : 0)
            return { label: name, data, backgroundColor: CHART_COLORS[idx % CHART_COLORS.length], borderWidth: 1 }
          })
          const ch = new Chart(groupedEl, {
            type: 'bar',
            data: { labels, datasets },
            options: chartOpts({ responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'top' } }, scales: { y: { beginAtZero: true }, x: {} } })
          })
          this.chartInstances.push(ch)
        }

        // 小组饼图
        const pieEl = this.$refs.chartGroupPie
        if (this.hasGroupPie && canvasOk(pieEl)) {
          const pieLabels = ['fR', 'fCH', 'fB', 'fCA', 'fIRE', 'fIB', 'fRD', 'fC', 'fE', 'fG']
          const pieV = [numVal(d.group_fR), numVal(d.group_fCH), numVal(d.group_fB), numVal(d.group_fCA), numVal(d.group_fIRE), numVal(d.group_fIB), numVal(d.group_fRD), numVal(d.group_fC), numVal(d.group_fE), numVal(d.group_fG)]
          const filtered = pieLabels.map((l, i) => ({ label: l, value: pieV[i] })).filter(x => x.value != null && x.value > 0)
          if (filtered.length) {
            const ch = new Chart(pieEl, {
              type: 'doughnut',
              data: { labels: filtered.map(x => x.label), datasets: [{ data: filtered.map(x => x.value), backgroundColor: filtered.map(x => colorForBehaviorLabel(x.label)), borderWidth: 1, borderColor: '#fff' }] },
              options: chartOpts({ responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'right' } }, cutout: '55%' })
            })
            this.chartInstances.push(ch)
          }
        }

        // 发言密度与语速
        const densityEl = this.$refs.chartDensitySpeed
        if (this.hasDensitySpeed && canvasOk(densityEl)) {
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
            options: chartOpts({
              responsive: true,
              maintainAspectRatio: false,
              plugins: { legend: { position: 'top' } },
              scales: {
                y: { type: 'linear', position: 'left', min: 0, max: 1, ticks: { callback: v => (v * 100).toFixed(0) + '%' } },
                y1: { type: 'linear', position: 'right', min: 0, grid: { drawOnChartArea: false } },
                x: {}
              }
            })
          })
          this.chartInstances.push(ch)
        }

        // 发言密度随时间
        const densityOverTimeEl = this.$refs.chartDensityOverTime
        if (this.hasDensityOverTime && canvasOk(densityOverTimeEl) && this.utterances.length > 0) {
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
            options: chartOpts({ responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'top' } }, scales: { y: { min: 0, max: 1, ticks: { callback: v => (v * 100).toFixed(0) + '%' } }, x: {} } })
          })
          this.chartInstances.push(ch)
        }

        // 每个参与者的柱状图、饼图、语速图
        for (let idx = 0; idx < participants.length; idx++) {
          if (!this.isViewActive) return
          const p = participants[idx]
          const barValues = [numVal(p.CDI), numVal(p.IDI), numVal(p.MDI), numVal(p.KCI), numVal(p.CCI), numVal(p.BE), numVal(p.entropy_H)]
          if (this.hasParticipantBar(p) && this._participantBarRefs && canvasOk(this._participantBarRefs[idx])) {
            const ch = new Chart(this._participantBarRefs[idx], {
              type: 'bar',
              data: { labels: ['CDI', 'IDI', 'MDI', 'KCI', 'CCI', 'BE', '熵H'], datasets: [{ label: '数值', data: barValues, backgroundColor: CHART_COLORS.slice(0, 7), borderWidth: 1 }] },
              options: chartOpts({ responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true }, x: {} } })
            })
            this.chartInstances.push(ch)
          }
          const pieV = [numVal(p.fR), numVal(p.fCH), numVal(p.fB), numVal(p.fCA), numVal(p.fIRE), numVal(p.fIB), numVal(p.fRD), numVal(p.fC), numVal(p.fE), numVal(p.fG)]
          const pieFiltered = ['fR', 'fCH', 'fB', 'fCA', 'fIRE', 'fIB', 'fRD', 'fC', 'fE', 'fG'].map((l, i) => ({ label: l, value: pieV[i] })).filter(x => x.value != null && x.value > 0)
          if (pieFiltered.length && this._participantPieRefs && canvasOk(this._participantPieRefs[idx])) {
            const ch = new Chart(this._participantPieRefs[idx], {
              type: 'doughnut',
              data: { labels: pieFiltered.map(x => x.label), datasets: [{ data: pieFiltered.map(x => x.value), backgroundColor: pieFiltered.map(x => colorForBehaviorLabel(x.label)), borderWidth: 1, borderColor: '#fff' }] },
              options: chartOpts({ responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'right' } }, cutout: '55%' })
            })
            this.chartInstances.push(ch)
          }
          if (this.hasSpeechRates(p) && this._speechRatesRefs && canvasOk(this._speechRatesRefs[idx])) {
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
              options: chartOpts({ responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true }, x: {} } })
            })
            this.chartInstances.push(ch)
          }
        }
    },
    async fetchDetail() {
      const serial = ++this._fetchSerial
      this.loading = true
      this.error = ''
      try {
        const { data } = await axios.get(this.apiBase + this.id + '/')
        if (serial !== this._fetchSerial || !this.isViewActive) return
        this.discussion = data.discussion || data
        this.teacherGroupEval = this.discussion.teacher_group_evaluation || ''
        const participants = this.discussion.participants || []
        const evals = {}
        participants.forEach(p => { evals[p.id] = { evaluation: p.teacher_evaluation || '', suggestion: p.teacher_suggestion || '' } })
        this.participantEvals = evals
        await this.fetchUtterances(serial)
        if (serial !== this._fetchSerial || !this.isViewActive) return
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
        if (serial === this._fetchSerial) this.loading = false
      }
    },
    async fetchUtterances(requestSerial) {
      this.utterancesLoading = true
      try {
        const { data } = await axios.get(this.apiBase + this.id + '/utterances/')
        if (requestSerial != null && requestSerial !== this._fetchSerial) return
        this.utterances = data.utterances || []
      } catch {
        if (requestSerial == null || requestSerial === this._fetchSerial) {
          this.utterances = []
        }
      } finally {
        if (requestSerial == null || requestSerial === this._fetchSerial) {
          this.utterancesLoading = false
        }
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
/* 讨论详情：商业化分层 — 白底卡片 + 清晰描边 + 轻阴影，与页面灰底形成对比 */
.discussion-detail-page {
  font-feature-settings: 'kern' 1;
  color: #0f172a;
  letter-spacing: 0.01em;
}
.dd-page {
  position: relative;
  /* 在 App 的 #f4f6f9 上略加深内容区条带，仅本栏宽（不铺满视口，避免盖顶栏） */
  background: linear-gradient(180deg, #e6eaf1 0%, #f0f3f8 38%, transparent 100%);
  border-radius: 1rem;
  padding-top: 0.25rem;
  margin-top: -0.25rem;
}
.dd-page-title {
  font-size: 1.375rem;
  font-weight: 700;
  line-height: 1.35;
  color: #0f172a;
  letter-spacing: -0.02em;
}
.dd-page-title--muted {
  color: #94a3b8;
}
.dd-kicker {
  font-size: 0.6875rem;
  font-weight: 600;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: #64748b;
  margin-bottom: 0.875rem;
}
.dd-surface-card {
  background: #ffffff;
  border: 1px solid #d1d9e6;
  border-radius: 0.875rem;
  box-shadow:
    0 1px 2px rgba(15, 23, 42, 0.05),
    0 4px 20px rgba(15, 23, 42, 0.08);
}
.dd-meta-row span .text-gray-400 {
  margin-right: 0.35rem;
}
.dd-stack {
  position: relative;
  z-index: 0;
}
/* 大模块：全框线 + 左侧品牌色条 + 圆角 */
.dd-section {
  background: #ffffff;
  border: 1px solid #d1d9e6;
  border-radius: 0.875rem;
  border-left: 3px solid #9f1239;
  box-shadow:
    0 1px 2px rgba(15, 23, 42, 0.05),
    0 6px 24px rgba(15, 23, 42, 0.07);
}
.dd-section-head {
  background: linear-gradient(180deg, #fafbfc 0%, #f4f6f9 100%);
  border-bottom: 1px solid #d1d9e6;
  font-weight: 600;
  color: #0f172a;
  transition: background 0.15s ease;
}
.dd-section-head:hover {
  background: linear-gradient(180deg, #f1f5f9 0%, #eef2f7 100%);
}
.dd-section-head-title {
  font-size: 1rem;
  font-weight: 600;
  color: #0f172a;
}
.dd-section-body {
  background: #f1f5f9;
  border-top: 1px solid #d1d9e6;
}
.dd-subtitle {
  font-size: 0.9375rem;
  font-weight: 600;
  color: #0f172a;
  margin-bottom: 1rem;
  padding-bottom: 0.625rem;
  border-bottom: 1px solid #cbd5e1;
  letter-spacing: -0.01em;
}
.dd-subsection-divider {
  border-top: 1px solid #cbd5e1;
}
.group-metrics-title.dd-subtitle {
  margin-bottom: 1rem;
}
/* 图表子块：白底 + 实线框，与灰底内容区明显分离 */
.dd-metrics-grid {
  gap: 1.25rem;
}
.dd-chart-card {
  background: #ffffff;
  border: 1px solid #c7d2e0;
  border-radius: 0.75rem;
  box-shadow:
    0 1px 2px rgba(15, 23, 42, 0.04),
    inset 0 1px 0 rgba(255, 255, 255, 0.9);
}
.dd-chart-card--compact {
  background: #f8fafc;
  border-color: #b8c5d8;
}
.dd-chart-title {
  font-size: 0.8125rem;
  font-weight: 600;
  color: #334155;
  margin-bottom: 0.75rem;
  padding-bottom: 0.5rem;
  border-bottom: 1px solid #e2e8f0;
  letter-spacing: -0.01em;
}
.dd-chart-title--sm {
  font-size: 0.8125rem;
  margin-bottom: 0.5rem;
  padding-bottom: 0.375rem;
}
/* 小组评价大卡片 */
.dd-eval-card {
  background: #fff;
  border: 1px solid #c7d2e0;
  border-radius: 0.75rem;
  overflow: hidden;
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.06);
}
.dd-eval-card--ai {
  border-color: #e9c4c8;
}
.dd-eval-card-head {
  border-bottom: 1px solid #e2e8f0;
  background: #f8fafc;
}
.dd-eval-card-head--ai {
  background: linear-gradient(180deg, #fff1f2 0%, #ffe4e6 100%);
  border-bottom-color: #fecdd3;
  color: #881337;
}
.dd-eval-card .eval-card-body {
  background: #fff;
}
/* 个人卡片 */
.dd-person-card {
  background: #ffffff;
  border: 1px solid #c7d2e0;
  border-radius: 0.75rem;
  padding: 1.5rem;
  box-shadow:
    0 1px 2px rgba(15, 23, 42, 0.05),
    0 4px 20px rgba(15, 23, 42, 0.06);
}
.dd-eval-tile {
  background: #ffffff;
  border: 1px solid #d1d9e6;
  border-radius: 0.5rem;
  padding: 0.875rem 1rem;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}
.dd-eval-tile--muted {
  background: #f8fafc;
  border-color: #cbd5e1;
}
/* 发言行 */
.dd-utterance-row {
  border-radius: 0.75rem;
  background: #ffffff;
  border: 1px solid #d1d9e6;
  border-left: 4px solid #9f1239;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
  transition: box-shadow 0.15s ease, border-color 0.15s ease;
}
.dd-utterance-row:hover {
  box-shadow: 0 4px 14px rgba(15, 23, 42, 0.1);
  border-color: #b8c5d8;
}
.dd-card {
  background: #fff;
  border-radius: 0.875rem;
  border: 1px solid #d1d9e6;
  box-shadow: 0 2px 12px rgba(15, 23, 42, 0.06);
}
.dd-card--muted {
  border-style: dashed;
  border-color: #cbd5e1;
  color: #64748b;
  background: #f8fafc;
}
.chart-module {
  background: inherit;
}
/* 锚点：避免被固定顶栏遮挡 */
.dd-anchor {
  scroll-margin-top: 5rem;
}
/* 浮动目录 */
.dd-toc {
  position: fixed;
  z-index: 35;
  width: 15.5rem;
  max-width: calc(100vw - 1.5rem);
  font-size: 0.8125rem;
  transition: box-shadow 0.2s ease, opacity 0.15s ease;
}
.dd-toc--dragging {
  opacity: 0.95;
  cursor: grabbing;
  box-shadow: 0 12px 40px rgba(15, 23, 42, 0.18);
}
.dd-toc--collapsed {
  width: auto;
  min-width: 2.75rem;
}
.dd-toc__inner {
  background: #ffffff;
  border: 1px solid #c7d2e0;
  border-radius: 0.75rem;
  box-shadow:
    0 4px 16px rgba(15, 23, 42, 0.1),
    0 1px 3px rgba(15, 23, 42, 0.06);
  overflow: hidden;
}
.dd-toc__toolbar {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.5rem 0.6rem;
  background: linear-gradient(180deg, #f8fafc 0%, #f1f5f9 100%);
  border-bottom: 1px solid #d1d9e6;
  cursor: grab;
}
.dd-toc--dragging .dd-toc__toolbar {
  cursor: grabbing;
}
.dd-toc__handle {
  color: #94a3b8;
  font-size: 0.75rem;
  line-height: 1;
  padding: 0.2rem 0.25rem;
  border-radius: 0.25rem;
  user-select: none;
}
.dd-toc__handle:hover {
  color: #64748b;
  background: rgba(15, 23, 42, 0.06);
}
.dd-toc__title {
  flex: 1;
  font-weight: 700;
  font-size: 0.8125rem;
  color: #0f172a;
  letter-spacing: 0.06em;
}
.dd-toc__collapse-btn {
  padding: 0.15rem 0.45rem;
  font-size: 1rem;
  line-height: 1;
  color: #64748b;
  background: transparent;
  border: none;
  border-radius: 0.35rem;
  cursor: pointer;
}
.dd-toc__collapse-btn:hover {
  color: #9f1239;
  background: rgba(159, 18, 57, 0.08);
}
.dd-toc__nav {
  max-height: min(60vh, 22rem);
  overflow-y: auto;
  padding: 0.4rem 0;
}
.dd-toc__link {
  display: block;
  width: 100%;
  text-align: left;
  padding: 0.45rem 0.85rem;
  font-size: 0.8125rem;
  color: #334155;
  background: transparent;
  border: none;
  cursor: pointer;
  line-height: 1.35;
  transition: background 0.12s ease, color 0.12s ease;
}
.dd-toc__link:hover {
  background: #f1f5f9;
  color: #9f1239;
}
.dd-toc__link--sub {
  padding-left: 1.35rem;
  font-size: 0.78rem;
  color: #64748b;
}
.dd-toc__collapsed-wrap {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.25rem;
  padding: 0.5rem 0.35rem;
  background: #ffffff;
  border: 1px solid #c7d2e0;
  border-radius: 0.65rem;
  box-shadow: 0 4px 16px rgba(15, 23, 42, 0.1);
}
.dd-toc__handle--strip {
  cursor: grab;
}
.dd-toc__expand-btn {
  writing-mode: vertical-rl;
  text-orientation: mixed;
  letter-spacing: 0.2em;
  padding: 0.35rem 0.15rem;
  font-size: 0.75rem;
  font-weight: 700;
  color: #0f172a;
  background: transparent;
  border: none;
  cursor: pointer;
}
.dd-toc__expand-btn:hover {
  color: #9f1239;
}
@media (max-width: 640px) {
  .dd-toc {
    max-width: min(15.5rem, calc(100vw - 1rem));
  }
  .dd-toc__nav {
    max-height: 40vh;
  }
}
</style>
