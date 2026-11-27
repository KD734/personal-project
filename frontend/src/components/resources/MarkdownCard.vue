<script setup>
import { computed, ref, onMounted, nextTick } from 'vue'
import { marked } from 'marked'
import 'highlight.js/styles/atom-one-light.css'

const props = defineProps({
  content: String,
  isStreaming: Boolean,
})

// ── 语法高亮：highlight.js ──
let hljs = null
const hljsReady = ref(false)

async function ensureHljs() {
  if (hljs) return
  try {
    hljs = await import('highlight.js')
    hljsReady.value = true
  } catch { /* 不可用时静默降级 */ }
}

// 配置 marked（highlight 在 marked v12 中仍可用）
marked.setOptions({
  breaks: true,
  gfm: true,
})

// ── HTML 消毒：模型输出里可能混入 <img onerror> 之类的东西 ──
// 没引第三方库（沙箱装不了），用 DOMParser 做白名单式清理：
// 删除危险标签、所有 on* 事件属性、javascript: 协议。
const BLOCKED_TAGS = ['script', 'iframe', 'object', 'embed', 'form', 'input', 'button', 'link', 'meta', 'style', 'base']

function sanitizeHtml(html) {
  if (!html || typeof DOMParser === 'undefined') return html
  try {
    const doc = new DOMParser().parseFromString(html, 'text/html')
    doc.querySelectorAll(BLOCKED_TAGS.join(',')).forEach((el) => el.remove())
    doc.querySelectorAll('*').forEach((el) => {
      for (const attr of Array.from(el.attributes)) {
        const name = attr.name.toLowerCase()
        const value = String(attr.value || '')
        if (name.startsWith('on')) {
          el.removeAttribute(attr.name)
        } else if ((name === 'href' || name === 'src') && /^\s*(javascript|data:text\/html):/i.test(value)) {
          el.removeAttribute(attr.name)
        }
      }
    })
    return doc.body.innerHTML
  } catch {
    return html
  }
}

const renderedHtml = computed(() => {
  if (!props.content) return ''
  // 依赖 hljsReady 确保 hljs 加载后重新渲染
  const ready = hljsReady.value
  try {
    const html = marked.parse(props.content, {
      highlight: function (code, lang) {
        if (ready && hljs && lang && hljs.default.getLanguage(lang)) {
          try { return hljs.default.highlight(code, { language: lang }).value } catch {}
        }
        if (ready && hljs) {
          try { return hljs.default.highlightAuto(code).value } catch {}
        }
        return code
      },
    })
    return sanitizeHtml(html)
  } catch {
    return props.content
  }
})

// ── 代码块复制 ──
const containerRef = ref(null)

function attachCopyButtons() {
  if (!containerRef.value) return
  const blocks = containerRef.value.querySelectorAll('pre')
  blocks.forEach(pre => {
    if (pre.querySelector('.code-copy-btn')) return // 已有按钮则跳过

    // 语言标签：从 <code class="language-python"> 提取
    const codeEl = pre.querySelector('code')
    const lang = codeEl?.className.match(/language-([\w-]+)/)?.[1]
    if (lang) pre.dataset.lang = lang

    const btn = document.createElement('button')
    btn.className = 'code-copy-btn'
    btn.textContent = '复制'
    btn.title = '复制代码'
    btn.addEventListener('click', () => {
      const code = codeEl?.textContent || pre.textContent || ''
      navigator.clipboard.writeText(code).then(() => {
        btn.textContent = '已复制'
        setTimeout(() => { btn.textContent = '复制' }, 1500)
      }).catch(() => {
        btn.textContent = '失败'
        setTimeout(() => { btn.textContent = '复制' }, 1500)
      })
    })
    pre.appendChild(btn)
  })
}

onMounted(async () => {
  await ensureHljs()
  // 如果内容已经渲染好了（非流式），立即添加复制按钮
  if (!props.isStreaming) {
    nextTick(() => attachCopyButtons())
  }
})

// 流式结束后或内容变化时，延迟添加复制按钮
import { watch } from 'vue'
watch(() => props.isStreaming, async (streaming) => {
  if (!streaming) {
    await ensureHljs()
    nextTick(() => setTimeout(attachCopyButtons, 100))
  }
})
watch(() => props.content, async () => {
  await ensureHljs()
  nextTick(() => setTimeout(attachCopyButtons, 100))
})
</script>

<template>
  <div ref="containerRef" class="markdown-card" :class="{ streaming: isStreaming }">
    <div class="markdown-body" v-html="renderedHtml"></div>
    <span v-if="isStreaming" class="streaming-dot">●</span>
  </div>
</template>

<style>
/* ── 全局样式 — marked 生成的 HTML ── */
.markdown-body {
  line-height: 1.8;
  color: var(--text-primary);
  word-break: break-word;
}

.markdown-body h1 { font-size: 1.4em; font-weight: 700; margin: 1em 0 0.5em; }
.markdown-body h2 { font-size: 1.2em; font-weight: 600; margin: 0.8em 0 0.4em; padding-bottom: 4px; border-bottom: 1px solid var(--border-color); }
.markdown-body h3 { font-size: 1.05em; font-weight: 600; margin: 0.6em 0 0.3em; }

.markdown-body p { margin: 0.5em 0; }
.markdown-body strong { font-weight: 600; }
.markdown-body em { font-style: italic; }

/* 内联代码 */
.markdown-body code {
  background: #f2f2ef;
  padding: 1px 5px;
  border-radius: 0;
  font-size: 0.88em;
  font-family: 'Fira Code', 'Consolas', 'Courier New', monospace;
  color: var(--text-primary);
}

/* 代码块：纸上的印刷清单 */
.markdown-body pre {
  background: #fafaf8;
  border: 1px solid var(--border-color);
  border-left: 2px solid var(--text-primary);
  border-radius: 0;
  padding: 16px 18px;
  overflow-x: auto;
  margin: 16px 0;
  position: relative;
}

.markdown-body pre code {
  background: transparent;
  color: var(--text-primary);
  padding: 0;
  font-size: 0.84em;
  line-height: 1.7;
  font-family: 'Fira Code', 'Consolas', 'Courier New', monospace;
}

/* 代码块顶部语言标签 */
.markdown-body pre::before {
  content: attr(data-lang);
  position: absolute;
  top: 6px;
  right: 12px;
  font-size: 10px;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.12em;
}

/* 复制按钮 */
.code-copy-btn {
  position: absolute;
  top: 6px;
  right: 8px;
  background: var(--bg-primary);
  border: 1px solid var(--border-color);
  color: var(--text-muted);
  border-radius: 0;
  padding: 3px 7px;
  font-size: 12px;
  cursor: pointer;
  opacity: 0;
  transition: opacity 0.2s, color 0.15s;
  z-index: 1;
}
.markdown-body pre:hover .code-copy-btn {
  opacity: 1;
}
.code-copy-btn:hover {
  color: var(--text-primary);
  border-color: var(--text-primary);
}

/* ── 引用块 ── */
.markdown-body blockquote {
  border-left: 2px solid var(--text-primary);
  padding: 6px 14px;
  margin: 12px 0;
  background: #fafaf8;
  border-radius: 0;
  color: var(--text-secondary);
}

/* ── 列表 ── */
.markdown-body ul, .markdown-body ol {
  padding-left: 1.5em;
  margin: 6px 0;
}
.markdown-body li { margin: 2px 0; }

/* ── 表格 ── */
.markdown-body table {
  border-collapse: collapse;
  width: 100%;
  margin: 10px 0;
  font-size: 0.9em;
}
.markdown-body th, .markdown-body td {
  border: 1px solid var(--border-color);
  padding: 8px 12px;
  text-align: left;
}
.markdown-body th {
  background: var(--bg-hover);
  font-weight: 600;
}

/* ── 链接、分割线、图片 ── */
.markdown-body a {
  color: var(--accent-color);
  text-decoration: none;
}
.markdown-body a:hover { text-decoration: underline; }
.markdown-body hr {
  border: none;
  border-top: 1px solid var(--border-color);
  margin: 16px 0;
}
.markdown-body img {
  max-width: 100%;
  border-radius: 6px;
}
</style>

<style scoped>
.markdown-card { position: relative; }

.streaming-dot {
  display: inline-block;
  animation: blink 1s infinite;
  color: var(--accent-color);
  font-size: 14px;
  margin-left: 2px;
}

@keyframes blink {
  0%, 100% { opacity: 0.3; }
  50% { opacity: 1; }
}
</style>
