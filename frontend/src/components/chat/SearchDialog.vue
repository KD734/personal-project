<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { useChatStore } from '../../stores/chat'
import { getChatHistory } from '../../api'

const props = defineProps({
  open: Boolean,
})

const emit = defineEmits(['close', 'select'])

const chat = useChatStore()
const query = ref('')
const active = ref(0)
const inputRef = ref(null)
const listRef = ref(null)

function clean(text) {
  return (text || '')
    .replace(/```[\s\S]*?```/g, ' [代码] ')
    .replace(/[#*`>|\-]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

const results = computed(() => {
  const q = query.value.trim().toLowerCase()
  const items = chat.messages.map((m) => ({
    id: m.id,
    role: m.role,
    text: clean(m.content),
  }))
  const filtered = q ? items.filter((m) => m.text.toLowerCase().includes(q)) : items
  // 最近的在上面，最多 12 条
  return filtered.slice(-12).reverse()
})

watch(
  () => props.open,
  async (val) => {
    if (!val) return
    query.value = ''
    active.value = 0
    await ensureHistory()
    await nextTick()
    inputRef.value?.focus()
  }
)

// 直接落在别的页面时 store 里还没有消息，先补一次历史，搜索才有内容
async function ensureHistory() {
  if (chat.messages.length || !chat.sessionId) return
  try {
    const data = await getChatHistory(chat.sessionId)
    if (data.messages?.length) {
      chat.messages = data.messages.map((m, i) => ({
        id: `hist_${i}_${Date.now()}`,
        role: m.role,
        content: m.content,
        resourceType: null,
        isStreaming: false,
      }))
    }
  } catch {
    /* 搜索不应因历史加载失败而打不开 */
  }
}

watch(query, () => {
  active.value = 0
})

watch(active, async () => {
  await nextTick()
  listRef.value?.querySelector('.is-active')?.scrollIntoView({ block: 'nearest' })
})

function choose(item) {
  if (!item) return
  emit('select', item)
}

function onKeydown(e) {
  if (e.key === 'Escape') {
    emit('close')
    return
  }
  if (e.key === 'ArrowDown') {
    e.preventDefault()
    active.value = Math.min(active.value + 1, results.value.length - 1)
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    active.value = Math.max(active.value - 1, 0)
  } else if (e.key === 'Enter') {
    e.preventDefault()
    choose(results.value[active.value])
  }
}

function titleOf(text) {
  return text.length > 46 ? text.slice(0, 46) + '…' : (text || '（空消息）')
}

function snippetOf(text) {
  if (text.length <= 46) return ''
  return text.slice(46, 170) + (text.length > 170 ? '…' : '')
}
</script>

<template>
  <Transition name="search-fade">
    <div v-if="open" class="search-overlay" @click.self="emit('close')">
      <div class="search-panel" @keydown="onKeydown">
        <div class="search-head">
          <span class="search-glyph">⌕</span>
          <input
            ref="inputRef"
            v-model="query"
            class="search-field"
            type="text"
            placeholder="搜索对话"
            autocomplete="off"
          />
          <button class="search-close" title="关闭 (Esc)" @click="emit('close')">×</button>
        </div>

        <div ref="listRef" class="search-results">
          <button
            v-for="(item, i) in results"
            :key="item.id"
            class="search-row"
            :class="{ 'is-active': i === active }"
            @mouseenter="active = i"
            @click="choose(item)"
          >
            <span class="row-badge">{{ item.role === 'user' ? '问' : '答' }}</span>
            <span class="row-main">
              <span class="row-title">{{ titleOf(item.text) }}</span>
              <span v-if="snippetOf(item.text)" class="row-snippet">{{ snippetOf(item.text) }}</span>
            </span>
            <span class="row-meta">{{ item.role === 'user' ? '提问' : '回答' }}</span>
          </button>

          <div v-if="results.length === 0" class="search-empty">
            没有找到「{{ query }}」相关的对话
          </div>
        </div>

        <div class="search-foot">
          <span>↑↓ 选择 · ↵ 跳转 · Esc 关闭</span>
          <span class="foot-kbd">Ctrl F</span>
        </div>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.search-overlay {
  position: fixed;
  inset: 0;
  z-index: 120;
  display: flex;
  align-items: flex-start;
  justify-content: center;
  padding-top: 12vh;
  background: rgba(20, 17, 13, 0.28);
}

.search-panel {
  width: min(640px, 92vw);
  max-height: 70vh;
  display: flex;
  flex-direction: column;
  background: var(--bg-primary);
  border: 1px solid var(--border-color);
  box-shadow: 0 40px 90px -50px rgba(0, 0, 0, 0.55);
  overflow: hidden;
}

.search-head {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 54px;
  padding: 0 16px;
  border-bottom: 1px solid var(--border-color);
  flex: none;
}

.search-glyph {
  font-size: 17px;
  color: var(--text-muted);
}

.search-field {
  flex: 1;
  min-width: 0;
  border: none;
  background: transparent;
  outline: none;
  font-family: inherit;
  font-size: 15px;
  color: var(--text-primary);
}

.search-field::placeholder {
  color: var(--text-placeholder);
}

.search-close {
  border: none;
  background: none;
  font-size: 18px;
  line-height: 1;
  color: var(--text-muted);
  cursor: pointer;
  padding: 2px 4px;
}

.search-close:hover {
  color: var(--text-primary);
}

.search-results {
  overflow-y: auto;
  padding: 6px 8px;
  flex: 1;
}

.search-row {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  width: 100%;
  padding: 10px 10px;
  border: none;
  background: transparent;
  text-align: left;
  cursor: pointer;
  font-family: inherit;
}

.search-row.is-active {
  background: var(--bg-hover);
}

.row-badge {
  flex: none;
  width: 26px;
  height: 26px;
  margin-top: 1px;
  border: 1px solid var(--border-color);
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  color: var(--text-muted);
  background: var(--bg-main);
}

.row-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.row-title {
  font-size: 13px;
  line-height: 1.45;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.row-snippet {
  font-size: 12px;
  line-height: 1.45;
  color: var(--text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.row-meta {
  flex: none;
  font-size: 11px;
  letter-spacing: 0.06em;
  color: var(--text-placeholder);
  padding-top: 2px;
}

.search-empty {
  padding: 42px 12px;
  text-align: center;
  font-size: 12px;
  color: var(--text-muted);
}

.search-foot {
  flex: none;
  display: flex;
  justify-content: space-between;
  padding: 9px 16px;
  border-top: 1px solid var(--border-color);
  font-size: 11px;
  letter-spacing: 0.04em;
  color: var(--text-placeholder);
}

.search-fade-enter-active,
.search-fade-leave-active {
  transition: opacity 140ms var(--ease-out);
}

.search-fade-enter-from,
.search-fade-leave-to {
  opacity: 0;
}

@media (prefers-reduced-motion: reduce) {
  .search-fade-enter-active,
  .search-fade-leave-active {
    transition: none;
  }
}
</style>
