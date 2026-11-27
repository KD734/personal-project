<script setup>
import { ref, watch, onMounted, onBeforeUnmount, computed } from 'vue'

const props = defineProps({
  code: String,
  isStreaming: Boolean,
})

const view = ref('outline') // outline | diagram
const svgContent = ref('')
const error = ref('')
const zoom = ref(1)
const minZoom = 0.3
const maxZoom = 3
const step = 0.15
const RENDER_ID = 'mermaid-svg'

function extractMermaidCode(text) {
  const match = text?.match(/```mermaid\s*\n([\s\S]*?)```/)
  return match ? match[1].trim() : (text || '').trim()
}

function nodeLabel(raw) {
  let t = raw.trim().replace(/::icon\([^)]*\)/g, '').trim()
  const patterns = [/\(\((.+?)\)\)/, /\{\{(.+?)\}\}/, /\[(.+?)\]/, /\((.+?)\)/]
  for (const re of patterns) {
    const m = t.match(re)
    if (m) return m[1].trim()
  }
  // 去掉开头的节点 id（"a1 文本"）
  t = t.replace(/^[\w-]+\s+/, '')
  return t.trim() || raw.trim()
}

/** 把 mermaid mindmap 文本解析成带层级的大纲 */
const outline = computed(() => {
  const code = extractMermaidCode(props.code)
  if (!code) return []
  const rows = []
  const stack = [] // { indent, node }
  for (const line of code.split('\n')) {
    if (!line.trim() || /^\s*mindmap\s*$/.test(line)) continue
    const indent = line.length - line.trimStart().length
    const node = { label: nodeLabel(line), children: [] }

    while (stack.length && indent <= stack[stack.length - 1].indent) stack.pop()
    if (!stack.length) rows.push(node)
    else stack[stack.length - 1].node.children.push(node)
    stack.push({ indent, node })
  }

  // 展平成带 depth 的行，便于渲染
  const flat = []
  const walk = (nodes, depth) => {
    for (const n of nodes) {
      flat.push({ label: n.label, depth })
      walk(n.children, depth + 1)
    }
  }
  walk(rows, 0)
  return flat
})

const nodeCount = computed(() => outline.value.length)

function zoomIn() { zoom.value = Math.min(zoom.value + step, maxZoom) }
function zoomOut() { zoom.value = Math.max(zoom.value - step, minZoom) }
function zoomReset() { zoom.value = 1 }

function clearMermaidErrorNodes() {
  document.getElementById(`d${RENDER_ID}`)?.remove()
  document.querySelectorAll('body > svg[id^="dmermaid-"], body > div[id^="dmermaid-"]')
    .forEach((el) => el.remove())
}

async function renderDiagram() {
  if (!props.code || props.isStreaming) return
  if (svgContent.value) return
  error.value = ''

  try {
    const { default: mermaid } = await import('mermaid')
    mermaid.initialize({ startOnLoad: false, theme: 'base', themeVariables: {
      primaryColor: '#f4f1ea', primaryTextColor: '#14110d', primaryBorderColor: '#c4bcaa',
      lineColor: '#9a9284', secondaryColor: '#f7f4ee', tertiaryColor: '#efe9dd',
    } })
    const cleanCode = extractMermaidCode(props.code)
    const { svg } = await mermaid.render(RENDER_ID, cleanCode)
    svgContent.value = svg
  } catch {
    clearMermaidErrorNodes()
    error.value = '图形渲染失败，已保留大纲'
    view.value = 'outline'
  }
}

function switchView(v) {
  view.value = v
  if (v === 'diagram') renderDiagram()
}

watch(() => props.isStreaming, (val) => { if (!val && view.value === 'diagram') renderDiagram() })
watch(() => props.code, () => { svgContent.value = '' })

onMounted(() => {
  clearMermaidErrorNodes()
})

onBeforeUnmount(() => {
  clearMermaidErrorNodes()
})
</script>

<template>
  <div class="mm-viewer">
    <div class="mm-toolbar">
      <span class="mm-title">思维导图</span>
      <span v-if="nodeCount" class="mm-nodes">{{ nodeCount }} 个节点</span>

      <div class="mm-tabs">
        <button :class="{ active: view === 'outline' }" @click="switchView('outline')">大纲</button>
        <button :class="{ active: view === 'diagram' }" @click="switchView('diagram')">图形</button>
      </div>
    </div>

    <div v-if="isStreaming" class="mm-loading">
      <div class="mm-pulse"></div>
      <span>正在整理这张图…</span>
    </div>

    <template v-else>
      <!-- 默认：可读的大纲 -->
      <div v-if="view === 'outline'" class="mm-outline">
        <div
          v-for="(node, i) in outline"
          :key="i"
          class="mm-row"
          :class="`lv${Math.min(node.depth, 3)}`"
          :style="{ paddingLeft: `${node.depth * 20}px` }"
        >
          <span class="mm-bullet" v-if="node.depth > 0"></span>
          <span class="mm-label">{{ node.label }}</span>
        </div>
        <p v-if="!outline.length" class="mm-empty">还没有可展示的内容</p>
      </div>

      <!-- 图形视图 -->
      <div v-else class="mm-diagram">
        <div class="mm-zoom">
          <button @click="zoomOut" :disabled="zoom <= minZoom">−</button>
          <span>{{ Math.round(zoom * 100) }}%</span>
          <button @click="zoomIn" :disabled="zoom >= maxZoom">+</button>
          <button @click="zoomReset">重置</button>
        </div>
        <div v-if="error" class="mm-error">{{ error }}</div>
        <div v-else class="mm-canvas">
          <div class="mm-svg-wrapper" :style="{ transform: `scale(${zoom})`, transformOrigin: 'top center' }" v-html="svgContent"></div>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.mm-viewer {
  border: 1px solid var(--border-color);
  background: #fffdf8;
  margin: 12px 0;
}

.mm-toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  border-bottom: 1px solid var(--border-color);
}

.mm-title {
  font-size: 12px;
  letter-spacing: 0.08em;
  color: var(--text-primary);
}

.mm-nodes {
  font-size: 11px;
  color: var(--text-placeholder);
}

.mm-tabs {
  margin-left: auto;
  display: flex;
  border: 1px solid var(--border-color);
}

.mm-tabs button {
  border: none;
  background: transparent;
  font-family: inherit;
  font-size: 11px;
  letter-spacing: 0.06em;
  color: var(--text-muted);
  padding: 4px 10px;
  cursor: pointer;
}

.mm-tabs button.active {
  background: var(--text-primary);
  color: var(--bg-main);
}

/* 大纲 */
.mm-outline {
  padding: 16px 18px 18px;
}

.mm-row {
  display: flex;
  align-items: baseline;
  gap: 8px;
  padding: 3px 0;
  line-height: 1.7;
}

.mm-row.lv0 {
  font-family: "Songti SC", "Noto Serif SC", "Source Han Serif SC", SimSun, Georgia, serif;
  font-size: 17px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 6px;
}

.mm-row.lv1 {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-primary);
  margin-top: 8px;
}

.mm-row.lv2,
.mm-row.lv3 {
  font-size: 12.5px;
  color: var(--text-secondary);
}

.mm-bullet {
  width: 3px;
  height: 3px;
  border-radius: 50%;
  background: var(--border-strong);
  flex: none;
  transform: translateY(-3px);
}

.mm-empty {
  font-size: 12px;
  color: var(--text-muted);
  padding: 12px 0;
}

/* 图形 */
.mm-diagram {
  padding: 12px 14px 16px;
}

.mm-zoom {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 8px;
  font-size: 11px;
  color: var(--text-muted);
}

.mm-zoom button {
  border: 1px solid var(--border-color);
  background: transparent;
  font-family: inherit;
  font-size: 11px;
  color: var(--text-muted);
  padding: 2px 8px;
  cursor: pointer;
}

.mm-zoom button:disabled { opacity: 0.4; cursor: default; }

.mm-canvas {
  overflow: auto;
  max-height: 60vh;
}

.mm-svg-wrapper :deep(svg) {
  display: block;
  margin: 0 auto;
  /* mermaid 默认是彩色气泡图，去掉颜色让它回到纸面质感 */
  filter: grayscale(1) contrast(0.92);
}

.mm-error {
  font-size: 12px;
  color: var(--text-muted);
  padding: 18px 0;
}

/* 加载 */
.mm-loading {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 26px 18px;
  font-size: 12px;
  color: var(--text-muted);
}

.mm-pulse {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--accent-color);
  animation: mm-pulse 1.2s infinite;
}

@keyframes mm-pulse {
  0%, 100% { opacity: 0.35; }
  50% { opacity: 1; }
}

@media (prefers-reduced-motion: reduce) {
  .mm-pulse { animation: none; }
}
</style>
