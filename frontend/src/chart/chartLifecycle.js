/**
 * Chart.js 生命周期守卫 + 安全销毁（Vue / 路由场景）
 *
 * npm 上无广泛使用的「chartjs-plugin-animation」包；Chart.js 4 已将动画纳入可插拔架构。
 * 此处用官方 Plugin API：在销毁前标记 + stop 动画器，并在 beforeDraw 拦截已废弃实例的绘制，
 * 避免偶发「canvas 已从 DOM 移除仍 draw → getContext null」。
 *
 * 使用：在应用入口 registerChartLifecycleGuard(Chart) 一次；
 *      销毁实例时用 safeDestroyChart(chart) 替代裸调 chart.destroy()。
 */

let registered = false

/** @type {import('chart.js').Plugin} */
export const chartLifecycleGuardPlugin = {
  id: 'chartLifecycleGuard',

  /**
   * 任意绘制前：已标记废弃的实例不再绘制（Animator 若仍排队一帧，此处可挡掉）
   */
  beforeDraw(chart) {
    if (chart._lifecycleDisposed) {
      return false
    }
  }
}

/**
 * @param {import('chart.js').Chart} Chart - 从 'chart.js/auto' 导入的 Chart
 */
export function registerChartLifecycleGuard(Chart) {
  if (registered) return
  Chart.register(chartLifecycleGuardPlugin)
  registered = true
}

/**
 * 标记即将销毁：停止内部动画循环，后续 beforeDraw 将跳过
 * @param {import('chart.js').Chart | null | undefined} chart
 */
export function markChartDisposed(chart) {
  if (!chart) return
  try {
    chart._lifecycleDisposed = true
    if (typeof chart.stop === 'function') {
      chart.stop()
    }
  } catch (e) {
    /* ignore */
  }
}

/**
 * 安全销毁：先标记 + stop，再同步 destroy。
 * 不使用 requestAnimationFrame 延迟 destroy，否则同一 canvas 上若已 new 了下一张图，会误销毁新实例。
 * @param {import('chart.js').Chart | null | undefined} chart
 */
export function safeDestroyChart(chart) {
  if (!chart) return
  markChartDisposed(chart)
  try {
    if (typeof chart.destroy === 'function') {
      chart.destroy()
    }
  } catch (e) {
    /* canvas 可能已不可用 */
  }
}

/**
 * 讨论详情页图表：完全静态（无数据更新动画、无 tooltip/legend 动画）。
 * @param {Record<string, unknown>} partial - 各图自己的 options
 */
export function chartOpts(partial) {
  const p = partial || {}
  const prevPlugins = p.plugins || {}
  return {
    ...p,
    animation: false,
    plugins: {
      ...prevPlugins,
      tooltip: { animation: false, ...(prevPlugins.tooltip || {}) },
      legend: { animation: false, ...(prevPlugins.legend || {}) }
    }
  }
}
