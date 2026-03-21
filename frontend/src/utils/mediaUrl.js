/**
 * 将 Django 返回的媒体绝对 URL 转为当前站点可用的地址。
 *
 * 原因：后端常用 request.build_absolute_uri()，在经 Vue devServer 代理时 Host 往往是
 * 127.0.0.1:8000，返回形如 http://127.0.0.1:8000/media/... 。
 * 用户若用局域网 IP（如 http://192.168.x.x:8080）访问前端，img 仍会请求 127.0.0.1，
 * 在另一台电脑或部分环境下会加载失败（裂图）。
 *
 * 对「本地回环上的 /media/」路径改为相对路径 /media/...，由当前页面源 + 代理拉取。
 * 生产环境若媒体在独立域名且非本机回环，则保留完整 URL。
 */
export function normalizeMediaUrl(url) {
  if (url == null || url === '') return ''
  const s = String(url).trim()
  if (!s.startsWith('http')) return s
  try {
    const u = new URL(s)
    const h = u.hostname
    const isLoopback =
      h === '127.0.0.1' ||
      h === 'localhost' ||
      h === '0.0.0.0' ||
      h === '[::1]'
    if (isLoopback && u.pathname.startsWith('/media/')) {
      return u.pathname + u.search + u.hash
    }
  } catch (e) {
    /* ignore */
  }
  return s
}

/**
 * 头像 / 媒体：相对路径补全；绝对路径经 normalizeMediaUrl。
 */
export function resolveMediaUrl(url, djangoBase) {
  if (url == null || url === '') return ''
  const s = String(url).trim()
  if (s.startsWith('http://') || s.startsWith('https://')) {
    return normalizeMediaUrl(s)
  }
  const base = djangoBase != null ? djangoBase : process.env.VUE_APP_DJANGO_URL || ''
  const path = s.startsWith('/') ? s : '/media/' + s.replace(/^\/+/, '')
  return (base || '') + path
}
