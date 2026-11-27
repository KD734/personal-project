<script setup>
import { onMounted, ref } from 'vue'
import { useChatStore } from '../stores/chat'
import { getResources, getResourceDetail } from '../api'
import MarkdownCard from '../components/resources/MarkdownCard.vue'
import MermaidViewer from '../components/resources/MermaidViewer.vue'
import NotebookViewer from '../components/resources/NotebookViewer.vue'
import QuizCard from '../components/resources/QuizCard.vue'

const chatStore = useChatStore()
const resources = ref([])
const loading = ref(true)
const filterType = ref('')

// 资源详情弹窗
const showDetail = ref(false)
const detailLoading = ref(false)
const currentResource = ref(null)

const typeLabels = {
  document: '文档',
  mindmap: '导图',
  quiz: '题目',
  notebook: '代码',
}

// 贴纸的轻微倾斜，按顺序循环，避免随机导致每次刷新位置乱跳
const ROTATIONS = ['-1.4deg', '0.9deg', '-0.6deg', '1.5deg', '0.3deg', '-1deg']
function rotation(i) {
  return ROTATIONS[i % ROTATIONS.length]
}

onMounted(async () => {
  if (chatStore.sessionId) {
    await loadResources()
  }
  loading.value = false
})

async function loadResources() {
  try {
    const data = await getResources(chatStore.sessionId, {
      type: filterType.value || undefined,
      size: 50,
    })
    resources.value = data.resources || []
  } catch (err) {
    console.error(err)
  }
}

async function openResource(res) {
  showDetail.value = true
  detailLoading.value = true
  currentResource.value = null
  try {
    const detail = await getResourceDetail(chatStore.sessionId, res.resource_id)
    currentResource.value = detail
  } catch (err) {
    console.error(err)
    currentResource.value = { ...res, content: '加载失败，请重试' }
  }
  detailLoading.value = false
}

function closeDetail() {
  showDetail.value = false
  currentResource.value = null
}

function getTypeLabel(type) {
  return typeLabels[type] || '📦 资源'
}

function tryParseQuiz(content) {
  if (!content) return null
  try {
    const parsed = JSON.parse(content)
    if (parsed.questions || parsed.title) return parsed
  } catch {}
  return null
}

function tryExtractMermaid(content) {
  if (!content) return ''
  return content
}
</script>

<template>
  <div class="resources-view">
    <div class="page-header">
      <h2>资源</h2>
    </div>

    <div class="filter-bar">
      <button :class="{ active: !filterType }" @click="filterType = ''; loadResources()">全部</button>
      <button v-for="(label, key) in typeLabels" :key="key"
        :class="{ active: filterType === key }"
        @click="filterType = key; loadResources()">{{ label }}</button>
    </div>

    <div v-if="loading">加载中...</div>

    <div v-else-if="resources.length === 0" class="empty-state">
      <p>还没有资源，回对话页生成一份</p>
    </div>

    <div v-else class="sticker-wall">
      <div
        v-for="(res, i) in resources"
        :key="res.resource_id"
        class="sticker"
        :class="`sticker-${res.type}`"
        :style="{ '--rot': rotation(i) }"
        @click="openResource(res)"
      >
        <span class="tape"></span>
        <div class="sticker-type">{{ typeLabels[res.type] || '资源' }}</div>
        <div class="sticker-title">{{ res.title }}</div>
        <div class="sticker-meta">
          <span v-if="res.topic">{{ res.topic }}</span>
          <span v-if="res.metadata?.estimated_minutes"> · {{ res.metadata.estimated_minutes }} 分钟</span>
        </div>
      </div>
    </div>

    <!-- 资源详情弹窗 -->
    <Teleport to="body">
      <div v-if="showDetail" class="modal-overlay" @click.self="closeDetail">
        <div class="modal-container">
          <div class="modal-header">
            <div class="modal-title-row">
              <div>
                <h3>{{ currentResource?.title || '资源详情' }}</h3>
                <span class="modal-meta">
                  {{ currentResource?.topic }} · {{ currentResource?.difficulty || '入门' }}
                </span>
              </div>
            </div>
            <button class="modal-close" @click="closeDetail">✕</button>
          </div>

          <div class="modal-body">
            <div v-if="detailLoading" class="modal-loading">加载中...</div>

            <!-- 文档/阅读 → Markdown 渲染 -->
            <MarkdownCard
              v-else-if="currentResource?.type === 'document' || currentResource?.type === 'reading'"
              :content="currentResource.content"
            />

            <!-- 思维导图 → Mermaid 渲染 -->
            <MermaidViewer
              v-else-if="currentResource?.type === 'mindmap'"
              :code="tryExtractMermaid(currentResource.content)"
            />

            <!-- 题目 → QuizCard -->
            <QuizCard
              v-else-if="currentResource?.type === 'quiz'"
              :data="tryParseQuiz(currentResource.content)"
            />

            <!-- 代码/Notebook → NotebookViewer -->
            <NotebookViewer
              v-else-if="currentResource?.type === 'notebook'"
              :content="currentResource.content"
            />

            <!-- 兜底：纯文本 -->
            <pre v-else class="raw-content">{{ currentResource?.content }}</pre>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.resources-view {
  max-width: 900px;
  margin: 0 auto;
  padding-bottom: 40px;
}

.page-header {
  margin-bottom: 16px;
}

.page-header h2 {
  font-size: 20px;
  color: var(--text-primary);
  margin: 0 0 4px;
}

.page-desc {
  font-size: 13px;
  color: var(--text-muted);
  margin: 0;
}

.filter-bar {
  display: flex;
  gap: 6px;
  margin-bottom: 20px;
  flex-wrap: wrap;
}

.filter-bar button {
  padding: 6px 14px;
  border: 1px solid var(--border-color);
  border-radius: 16px;
  background: transparent;
  font-size: 13px;
  cursor: pointer;
  color: var(--text-secondary);
  transition: all 0.15s;
}

.filter-bar button:hover {
  border-color: var(--accent-color);
  color: var(--accent-color);
}

.filter-bar button.active {
  background: var(--accent-color);
  color: white;
  border-color: var(--accent-color);
}

.empty-state {
  text-align: center;
  padding: 60px 20px;
  color: var(--text-muted);
}

.empty-icon {
  font-size: 40px;
}

.empty-hint {
  font-size: 13px;
}

.resource-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 12px;
}

.resource-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px;
  border: 1px solid var(--border-color);
  border-radius: 10px;
  cursor: pointer;
  background: var(--bg-primary);
  transition: border-color 150ms var(--ease-out), transform 150ms var(--ease-out);
}

.resource-card:hover {
  border-color: var(--border-strong);
  transform: translateY(-1px);
}

.card-type-icon {
  font-size: 24px;
  flex-shrink: 0;
}

.card-body {
  flex: 1;
  min-width: 0;
}

.card-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.card-meta {
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 2px;
}

.card-rating {
  font-size: 12px;
  color: #f59e0b;
  flex-shrink: 0;
}

/* ====== 弹窗样式 ====== */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.45);
  z-index: 1000;
  display: flex;
  justify-content: center;
  align-items: flex-start;
  padding: 40px 20px;
  overflow-y: auto;
}

.modal-container {
  background: var(--bg-primary);
  border-radius: 14px;
  width: 100%;
  max-width: 820px;
  max-height: 85vh;
  display: flex;
  flex-direction: column;
  box-shadow: 0 12px 40px rgba(0,0,0,0.15);
}

.modal-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  padding: 20px 24px 16px;
  border-bottom: 1px solid var(--border-color);
  flex-shrink: 0;
}

.modal-title-row {
  display: flex;
  align-items: center;
  gap: 12px;
}

.modal-type-icon {
  font-size: 28px;
}

.modal-header h3 {
  margin: 0 0 4px;
  font-size: 18px;
  color: var(--text-primary);
}

.modal-meta {
  font-size: 12px;
  color: var(--text-muted);
}

.modal-close {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  border: 1px solid var(--border-color);
  background: transparent;
  font-size: 16px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-secondary);
  transition: all 0.15s;
  flex-shrink: 0;
}

.modal-close:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.modal-body {
  padding: 20px 24px 24px;
  overflow-y: auto;
  flex: 1;
}

.modal-loading {
  text-align: center;
  padding: 40px;
  color: var(--text-muted);
}

.raw-content {
  white-space: pre-wrap;
  font-size: 13px;
  color: var(--text-primary);
  line-height: 1.6;
}
/* ── 贴纸墙 ── */
.sticker-wall {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
  gap: 22px 20px;
  padding: 10px 2px 32px;
}

.sticker {
  position: relative;
  padding: 24px 16px 16px;
  background: #fffdf6;
  border: 1px solid var(--border-color);
  box-shadow: 0 1px 0 rgba(0, 0, 0, 0.04), 0 8px 18px -16px rgba(0, 0, 0, 0.5);
  transform: rotate(var(--rot, 0deg));
  transition: transform 0.18s var(--ease-out), box-shadow 0.18s var(--ease-out);
  cursor: pointer;
}

.sticker:hover {
  transform: rotate(0deg) translateY(-2px);
  box-shadow: 0 14px 26px -20px rgba(0, 0, 0, 0.6);
}

.sticker-mindmap { background: #f3f7ee; }
.sticker-quiz { background: #fdf4ef; }
.sticker-notebook { background: #f2f4f8; }

.tape {
  position: absolute;
  top: -9px;
  left: 50%;
  width: 58px;
  height: 16px;
  margin-left: -29px;
  background: rgba(250, 144, 0, 0.22);
  transform: rotate(-2deg);
}

.sticker-type {
  font-size: 10px;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--text-muted);
  margin-bottom: 8px;
}

.sticker-title {
  font-size: 15px;
  font-weight: 700;
  line-height: 1.4;
  color: var(--text-primary);
}

.sticker-meta {
  margin-top: 10px;
  font-size: 11px;
  color: var(--text-muted);
}
</style>
