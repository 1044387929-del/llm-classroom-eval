import DOMPurify from 'dompurify'
import { marked, setOptions } from 'marked'

setOptions({
  gfm: true,
  breaks: true,
  async: false
})

function escapeHtml(s) {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

/**
 * 流式输出时若 ``` 未闭合，临时补一行闭合，避免整段被当成普通文本或 DOM 畸形。
 */
export function balanceFencedCode(md) {
  if (!md) return md
  const lines = md.split('\n')
  let n = 0
  for (const line of lines) {
    if (/^\s*```/.test(line)) n += 1
  }
  if (n % 2 === 1) return `${md}\n\`\`\`\n`
  return md
}

const PURIFY = {
  ALLOWED_TAGS: [
    'p',
    'br',
    'strong',
    'em',
    'del',
    'h1',
    'h2',
    'h3',
    'h4',
    'h5',
    'h6',
    'ul',
    'ol',
    'li',
    'blockquote',
    'code',
    'pre',
    'a',
    'hr',
    'table',
    'thead',
    'tbody',
    'tr',
    'th',
    'td'
  ],
  ALLOWED_ATTR: ['href', 'target', 'rel', 'class']
}

/**
 * 助手正文：Markdown → 安全 HTML（支持流式时未闭合代码块）。
 */
export function renderAssistantMarkdown(text, streaming = false) {
  const raw = text == null ? '' : String(text)
  if (!raw.trim()) return ''
  const src = streaming ? balanceFencedCode(raw) : raw
  let html
  try {
    html = marked.parse(src)
  } catch {
    return DOMPurify.sanitize(`<pre class="chat-md-fallback">${escapeHtml(raw)}</pre>`, PURIFY)
  }
  if (typeof html !== 'string') {
    return DOMPurify.sanitize(`<pre class="chat-md-fallback">${escapeHtml(raw)}</pre>`, PURIFY)
  }
  return DOMPurify.sanitize(html, PURIFY)
}
