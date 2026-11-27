<script setup>
import { computed } from 'vue'
import MarkdownCard from '../resources/MarkdownCard.vue'
import MermaidViewer from '../resources/MermaidViewer.vue'
import NotebookViewer from '../resources/NotebookViewer.vue'
import QuizCard from '../resources/QuizCard.vue'
import { useChatStore } from '../../stores/chat'
import { submitPractice } from '../../api'

const props = defineProps({
  message: Object,
})

const chatStore = useChatStore()

// 在对话里交卷也要记账：写学习记录、更新画像
async function handleQuizSubmitted({ correct, total }) {
  const data = quizData.value
  if (!chatStore.sessionId || !data) return
  try {
    await submitPractice(chatStore.sessionId, {
      topic: data.topic || String(data.title || '').replace(/\s*分层练习题$/, '') || '练习题',
      correct,
      total,
      resource_id: data.resource_id || '',
    })
  } catch (e) {
    console.warn('[quiz] 提交练习失败:', e)
  }
}

const isUser = computed(() => props.message.role === 'user')
const isStreaming = computed(() => props.message.isStreaming)

// 检测内容是否包含 mermaid 思维导图
const isMermaid = computed(() => {
  if (props.message.resourceType === 'mindmap') return true
  const content = props.message.content || ''
  return content.includes('```mermaid') || content.startsWith('mindmap')
})

// 检测内容是否包含 notebook JSON 结构
const isNotebook = computed(() => {
  if (props.message.resourceType === 'notebook') return true
  const content = props.message.content || ''
  return content.includes('"cells"') && content.includes('"cell_type"')
})

// ── 旧版消息兜底：有些历史消息把模型原始 JSON（带 ```json 包裹）存进了聊天 ──
function parseJsonLoose(text) {
  try { return JSON.parse(text) } catch {}
  const fenced = text.match(/```(?:json)?\s*([\s\S]*?)```/i)
  if (fenced) {
    try { return JSON.parse(fenced[1]) } catch {}
  }
  const obj = text.match(/\{[\s\S]*\}/)
  if (obj) {
    try { return JSON.parse(obj[0]) } catch {}
  }
  return null
}

function normalizeOption(opt) {
  if (typeof opt === 'string') {
    const m = opt.match(/^\s*([A-Da-d])[.、．)]\s*(.*)$/)
    return m ? { key: m[1].toUpperCase(), text: m[2] } : { key: opt, text: opt }
  }
  if (opt && typeof opt === 'object') {
    return {
      key: String(opt.key ?? opt.label ?? opt.value ?? ''),
      text: String(opt.text ?? opt.label ?? opt.content ?? ''),
    }
  }
  return { key: '', text: '' }
}

// 把模型原始结构（choice/code/open 或 questions）统一成 QuizCard 的形状
function normalizeQuiz(raw) {
  if (!raw || typeof raw !== 'object') return null
  let questions = Array.isArray(raw.questions) ? raw.questions : []

  if (!questions.length && raw.choice && typeof raw.choice === 'object') {
    for (const [kind, arr] of Object.entries(raw.choice)) {
      for (const q of (Array.isArray(arr) ? arr : [arr])) {
        if (!q || typeof q !== 'object') continue
        questions.push({
          id: q.id,
          type: kind,
          stem: q.stem || q.question || q.description || '',
          options: (q.options || []).map(normalizeOption),
          answer: q.answer,
          explanation: q.explanation || q.analysis,
        })
      }
    }
  }

  if (!questions.length) return null

  questions = questions.map((q, i) => ({
    id: q.id || `q${i + 1}`,
    type: q.type || 'single_choice',
    level: q.level || '',
    stem: q.stem || q.question || q.description || '',
    options: (q.options || []).map(normalizeOption),
    answer: q.answer,
    explanation: q.explanation || q.analysis || '',
  })).filter((q) => q.stem)

  if (!questions.length) return null
  return { ...raw, questions, title: raw.title || '练习题' }
}

// 解析 quiz JSON 数据供 QuizCard 使用
const quizData = computed(() => {
  const content = props.message.content || ''
  if (!content) return null

  // 1) 纯 JSON / ```json 包裹的整条消息
  const isFencedWhole = /^\s*```(?:json)?[\s\S]*```\s*$/i.test(content)
  if (!isFencedWhole && !content.trim().startsWith('{')) return null

  const parsed = parseJsonLoose(content)
  return normalizeQuiz(parsed)
})

const isQuiz = computed(() => !!quizData.value)
</script>

<template>
  <div class="message-bubble" :class="{ user: isUser, ai: !isUser }">
    <div class="bubble-body">
      <!-- 检测到 思维导图 Mermaid → 用 MermaidViewer 渲染 -->
      <MermaidViewer
        v-if="isMermaid && message.content"
        :code="message.content"
        :is-streaming="isStreaming"
      />
      <!-- 检测到 Notebook JSON → 用 NotebookViewer 渲染 -->
      <NotebookViewer
        v-else-if="isNotebook && message.content"
        :content="message.content"
        :is-streaming="isStreaming"
      />
      <!-- 检测到 Quiz JSON → 用 QuizCard 渲染 -->
      <QuizCard
        v-else-if="isQuiz && quizData"
        :data="quizData"
        :on-submitted="handleQuizSubmitted"
      />
      <!-- 普通 Markdown / 纯文本 -->
      <MarkdownCard
        v-else-if="message.content"
        :content="message.content"
        :is-streaming="isStreaming"
      />
      <span v-if="isStreaming && !message.content" class="streaming-cursor">▊</span>
    </div>
  </div>
</template>

<style scoped>
.message-bubble {
  display: flex;
  padding: 9px 0;
  font-size: 15px;
  line-height: 1.75;
  color: var(--text-primary);
  animation: rise 180ms var(--ease-out) both;
}

.message-bubble.user {
  justify-content: flex-end;
}

.message-bubble.user .bubble-body {
  max-width: 78%;
  background: var(--bg-hover);
  border-radius: var(--radius-sm);
  padding: 7px 13px;
  font-size: 14px;
}

.bubble-body {
  min-width: 0;
}

.message-bubble.ai .bubble-body {
  width: 100%;
}

.streaming-cursor {
  display: inline-block;
  animation: blink 0.7s infinite;
  color: var(--accent-color);
}

@keyframes blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0; }
}
</style>
