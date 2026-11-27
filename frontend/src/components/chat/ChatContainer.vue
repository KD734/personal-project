<script setup>
import { computed, onMounted, ref, watch, nextTick } from 'vue'
import { useChatStore } from '../../stores/chat'
import { useStreamStore } from '../../stores/stream'
import { getLearningPath } from '../../api'
import MessageBubble from './MessageBubble.vue'

const chatStore = useChatStore()
const stream = useStreamStore()
const containerRef = ref(null)

const FALLBACK_TOPICS = ['什么是列表', '出 5 道循环题', '画一张思维导图']

function todayKey() {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

// 每天第一次进入对话页时显示封面；刷新不会重复出现（看过即打标）
const coverSeen = ref(localStorage.getItem('coverDate') === todayKey())
const topics = ref([])

// 「没有真正聊过」= 只有欢迎语、没有用户消息。
// 这种空会话无论今天是否看过封面，都显示封面——否则就是一大片空白加一句欢迎。
const hasConversation = computed(() => chatStore.messages.some((m) => m.role === 'user'))
const showCover = computed(() => !hasConversation.value || !coverSeen.value)

const lastMessage = computed(() => {
  for (let i = chatStore.messages.length - 1; i >= 0; i--) {
    const text = (chatStore.messages[i].content || '').trim()
    if (text) return text
  }
  return ''
})

const continueHint = computed(() => {
  const t = lastMessage.value
    .replace(/```[\s\S]*?```/g, ' [代码] ')
    .replace(/[#*`>|\-]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
  return t.length > 42 ? t.slice(0, 42) + '…' : t
})

function scrollToBottom() {
  if (containerRef.value) {
    containerRef.value.scrollTop = containerRef.value.scrollHeight
  }
}

async function dismissCover() {
  if (!showCover.value) return
  coverSeen.value = true
  localStorage.setItem('coverDate', todayKey())

  // 封面收起后消息才挂载，滚到底部要从「最新一輪」开始。
  // 富文本/代码高亮会晚一点改变高度，所以补两次。
  await nextTick()
  scrollToBottom()
  requestAnimationFrame(scrollToBottom)
  setTimeout(scrollToBottom, 120)
}

async function loadUnlearnedTopics() {
  if (!chatStore.sessionId) return
  try {
    const data = await getLearningPath(chatStore.sessionId)
    const list = []
    for (const phase of data.phases || []) {
      for (const t of phase.topics || []) {
        if (t.status !== 'completed' && t.title) {
          list.push({ title: t.title, phase: phase.title || '' })
        }
      }
    }
    topics.value = list.slice(0, 3)
  } catch {
    topics.value = []
  }
}

function startTopic(topic) {
  if (stream.isStreaming) return
  dismissCover()
  stream.send(chatStore.sessionId, `我想学习：${topic}`)
}

onMounted(() => {
  if (showCover.value) {
    loadUnlearnedTopics()
    return
  }
  // 从别的页面切回对话：组件重新挂载，消息数量没变，watch 不会触发，
  // 这里要主动落到最新一轮。
  nextTick(() => {
    scrollToBottom()
    requestAnimationFrame(scrollToBottom)
    setTimeout(scrollToBottom, 120)
  })
})

// 真正开始生成（发消息 / 点建议）时才收起封面；
// 不能用 messages.length 判断——历史加载也会让它从 0 变成 N。
watch(
  () => stream.isStreaming,
  (streaming) => {
    if (streaming) dismissCover()
  }
)

// 自动滚到底部
watch(
  () => chatStore.messages.length,
  async () => {
    await nextTick()
    scrollToBottom()
  }
)
</script>

<template>
  <div class="chat-container" ref="containerRef">
    <!-- 每日封面 / 空会话封面 -->
    <div v-if="showCover" class="cover">
      <div class="eyebrow">开始学习</div>
      <h1>今天想学什么？</h1>

      <ul class="suggestions">
        <li
          v-for="(item, i) in (topics.length ? topics : FALLBACK_TOPICS)"
          :key="i"
          class="suggestion-row"
          @click="startTopic(typeof item === 'string' ? item : item.title)"
        >
          <span class="suggestion-num">{{ String(i + 1).padStart(2, '0') }}</span>
          <span class="suggestion-text">{{ typeof item === 'string' ? item : item.title }}</span>
        </li>
      </ul>

      <button v-if="hasConversation && lastMessage" class="continue-row" @click="dismissCover">
        <span class="continue-label">继续上次对话</span>
        <span class="continue-hint">{{ continueHint }}</span>
        <span class="continue-arrow">→</span>
      </button>
    </div>

    <!-- 对话内容 -->
    <template v-else>
      <div v-for="msg in chatStore.messages" :key="msg.id" class="message-wrapper" :data-mid="msg.id">
        <MessageBubble :message="msg" />
      </div>

      <div v-if="chatStore.isStreaming && chatStore.thinkingText" class="thinking-bar">
        <span class="thinking-dot"></span>
        {{ chatStore.thinkingText }}
      </div>
    </template>
  </div>
</template>

<style scoped>
.chat-container {
  max-width: 680px;
  margin: 0 auto;
  height: 100%;
  overflow-y: auto;
  padding: 28px 0 12px;
}

.cover {
  padding: 84px 0 0;
}

.cover h1 {
  font-size: 30px;
  font-weight: 700;
  letter-spacing: -0.02em;
  margin: 10px 0 28px;
  color: var(--text-primary);
}

.suggestions {
  list-style: none;
  padding: 0;
  margin: 0;
  border-top: 1px solid var(--border-color);
}

.suggestion-row {
  display: flex;
  align-items: baseline;
  gap: 14px;
  padding: 11px 0;
  border-bottom: 1px solid var(--border-color);
  cursor: pointer;
  color: var(--text-secondary);
  transition: color var(--dur-fast);
}

.suggestion-row:hover {
  color: var(--text-primary);
}

.suggestion-num {
  font-size: 10px;
  letter-spacing: 0.08em;
  color: var(--text-placeholder);
  font-variant-numeric: tabular-nums;
}

.suggestion-text {
  font-size: 14px;
  line-height: 1.5;
}

.continue-row {
  display: flex;
  align-items: baseline;
  gap: 10px;
  width: 100%;
  margin-top: 34px;
  padding: 0;
  border: none;
  background: none;
  text-align: left;
  font-family: inherit;
  color: var(--text-muted);
  cursor: pointer;
}

.continue-row:hover {
  color: var(--text-primary);
}

.continue-label {
  font-size: 12px;
  letter-spacing: 0.04em;
  white-space: nowrap;
}

.continue-hint {
  flex: 1;
  min-width: 0;
  font-size: 12px;
  color: var(--text-placeholder);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.continue-arrow {
  font-size: 13px;
  color: var(--text-placeholder);
}

.message-wrapper {
  margin-bottom: 2px;
}

/* 搜索命中后的短暂高亮 */
.search-hit {
  animation: search-hit 1.6s ease-out;
}

@keyframes search-hit {
  0%, 40% { background: var(--accent-light); }
  100% { background: transparent; }
}

.thinking-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 14px 0;
  color: var(--text-muted);
  font-size: 12px;
  letter-spacing: 0.04em;
}

.thinking-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--accent-color);
  animation: pulse 1.2s infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 0.35; }
  50% { opacity: 1; }
}

@media (prefers-reduced-motion: reduce) {
  .search-hit {
    animation: none;
    background: var(--accent-light);
  }
}
</style>
