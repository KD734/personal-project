<script setup>
import { onMounted, ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useChatStore } from '../stores/chat'
import { usePathStore } from '../stores/path'
import { getLearningPath, getRecommendations, startPractice, submitPractice } from '../api'
import PathTimeline from '../components/path/PathTimeline.vue'
import TopicCard from '../components/path/TopicCard.vue'
import QuizCard from '../components/resources/QuizCard.vue'

const router = useRouter()
const chatStore = useChatStore()
const pathStore = usePathStore()
const loading = ref(true)
const practicingTopic = ref(null)      // 当前正在练习的主题名
const practiceQuiz = ref(null)          // 题目数据
const practiceLoading = ref(false)      // 题目生成中
const practiceResult = ref(null)        // { passed, score_pct, message }
const practiceTopicTitle = ref('')      // 当前练习的主题标题
const quizCardRef = ref(null)            // QuizCard 组件引用

// ── 学习计时：开始学习 → 练练手完成 ──
const STUDY_TIMER_KEY = 'study_timer_start'

// 从 phases 中收集所有 topic
const allTopics = computed(() => {
  const topics = []
  for (const phase of pathStore.phases) {
    if (phase.topics) {
      for (const t of phase.topics) {
        topics.push({ ...t, phaseOrder: phase.order, phaseTitle: phase.title })
      }
    } else {
      // 没有子 topic，phase 本身就是 topic
      topics.push({
        topic_id: `phase_${phase.order}`,
        title: phase.title,
        status: phase.status,
        phaseOrder: phase.order,
        phaseTitle: phase.title,
      })
    }
  }
  return topics
})

// 统计进度：只算「主线」（未锁定的阶段），锁定的方向不计入分母，
// 否则永远到不了 100%。「已学过的内容」作为已完成阶段自然计入。
const progressStats = computed(() => {
  const topics = pathStore.phases
    .filter((p) => p.status !== 'locked')
    .flatMap((p) => p.topics || [])
  const completed = topics.filter(t => t.status === 'completed').length
  const available = topics.filter(t => t.status === 'available' || t.status === 'in_progress').length
  const total = topics.length
  const pct = total > 0 ? Math.round((completed / total) * 100) : 0
  return { completed, available, total, pct }
})

onMounted(async () => {
  if (!chatStore.sessionId) {
    loading.value = false
    return
  }

  try {
    const [pathData, recData] = await Promise.all([
      getLearningPath(chatStore.sessionId),
      getRecommendations(chatStore.sessionId, 5),
    ])
    pathStore.setPath(pathData)
    pathStore.setRecommendations(recData)
  } catch (err) {
    console.error(err)
  }
  loading.value = false
})

// 开始在聊天中学习某个主题 — 记录开始时间
function startLearning(topic) {
  // 将开始时间存入 sessionStorage（跨页面保持）
  sessionStorage.setItem(STUDY_TIMER_KEY, JSON.stringify({
    topic: topic.title,
    start: Date.now(),
  }))
  chatStore.pendingTopic = topic.title
  router.push('/')
}

// 练练手 — 开始练习
async function beginPractice(topic) {
  practiceTopicTitle.value = topic.title
  practicingTopic.value = topic.topic_id || topic.title
  practiceQuiz.value = null
  practiceResult.value = null
  practiceLoading.value = true

  try {
    const quizData = await startPractice(chatStore.sessionId, topic.title)
    practiceQuiz.value = quizData
  } catch (err) {
    console.error('生成练习失败:', err)
    practiceResult.value = { passed: false, score_pct: 0, message: '题目生成失败，请重试' }
  }
  practiceLoading.value = false
}

// 练练手 — 提交答案
async function handleQuizSubmit({ correct, total }) {
  console.log('[LearningPathView] handleQuizSubmit 被调用:', { correct, total })
  const topicName = practiceTopicTitle.value

  // 从 sessionStorage 读取计时：点过"开始学习"用实际跨度，否则默认 5 分钟
  let elapsedMin = 5  // 默认值
  try {
    const raw = sessionStorage.getItem(STUDY_TIMER_KEY)
    if (raw) {
      const timer = JSON.parse(raw)
      // 只匹配同一个 topic
      if (timer.topic === topicName) {
        elapsedMin = Math.max(1, Math.round((Date.now() - timer.start) / 60000))
      }
    }
  } catch {}
  sessionStorage.removeItem(STUDY_TIMER_KEY)  // 用后即清

  try {
    const result = await submitPractice(chatStore.sessionId, {
      topic: topicName,
      correct,
      total,
      resource_id: practiceQuiz.value?.resource_id || '',
      time_spent_minutes: elapsedMin,
    })
    practiceResult.value = result

    // 通过 → 更新本地状态
    if (result.passed && result.path_updated) {
      const topicKey = practicingTopic.value
      for (const phase of pathStore.phases) {
        if (phase.topics) {
          for (const t of phase.topics) {
            if ((t.topic_id || t.title) === topicKey) {
              t.status = 'completed'
            }
          }
        }
        if (`phase_${phase.order}` === topicKey || phase.title === topicName) {
          phase.status = 'completed'
        }
      }
      // 自动解锁下一个
      for (const phase of pathStore.phases) {
        const topics = phase.topics || []
        for (let i = 0; i < topics.length; i++) {
          if ((topics[i].topic_id || topics[i].title) === topicKey) {
            if (i + 1 < topics.length && topics[i + 1].status === 'locked') {
              topics[i + 1].status = 'available'
            }
            break
          }
        }
      }
    }
  } catch (err) {
    console.error('提交练习失败:', err)
    practiceResult.value = { passed: false, score_pct: 0, message: '提交失败，请重试' }
  }
}

// 关闭练习弹窗
function closePractice() {
  practicingTopic.value = null
  practiceQuiz.value = null
  practiceResult.value = null
  practiceTopicTitle.value = ''
}

// 重新作答（不重新生成题目，用已保存的）
function retryPractice() {
  practiceResult.value = null
  quizCardRef.value?.resetQuiz()
}
</script>

<template>
  <div class="path-view">
    <div class="page-header">
      <h2>路径</h2>
    </div>

    <div v-if="loading">加载中...</div>

    <div v-else>
      <!-- 进度概览 -->
      <div v-if="progressStats.total > 0" class="progress-overview">
        <div class="progress-bar-wrapper">
          <div class="progress-bar" :style="{ width: `${progressStats.pct}%` }"></div>
        </div>
        <div class="progress-text">
          已完成 {{ progressStats.completed }}/{{ progressStats.total }} 个主题（{{ progressStats.pct }}%）
        </div>
      </div>

      <PathTimeline
        :phases="pathStore.phases"
        :recommended-next="pathStore.recommendedNext"
      />

      <!-- 主题操作面板 -->
      <div v-if="allTopics.length > 0" class="topics-panel">
        <h3>任务</h3>
        <div
          v-for="topic in allTopics"
          :key="topic.topic_id || topic.title"
          class="topic-row"
          :class="{ completed: topic.status === 'completed' }"
        >
          <span class="topic-status-icon">
            {{ topic.status === 'completed' ? '✓' : topic.status === 'locked' ? '·' : '›' }}
          </span>
          <div class="topic-info">
            <span class="topic-name">{{ topic.title }}</span>
            <span class="topic-phase">{{ topic.phaseTitle }}</span>
          </div>
          <div class="topic-actions">
            <button
              v-if="topic.status !== 'locked' && topic.status !== 'completed'"
              class="action-btn start"
              @click="startLearning(topic)"
            >
              学习
            </button>
            <button
              v-if="topic.status === 'in_progress' || topic.status === 'available'"
              class="action-btn practice"
              @click="beginPractice(topic)"
            >
              练练手
            </button>
            <span v-if="topic.status === 'completed'" class="done-label">已完成</span>
          </div>
        </div>
      </div>

      <div v-if="pathStore.recommendations.length > 0" class="recommendations-section">
        <h3>推荐</h3>
        <div class="rec-grid">
          <TopicCard
            v-for="rec in pathStore.recommendations"
            :key="rec.resource_id"
            :topic="rec"
            :status="'recommend'"
          />
        </div>
      </div>

      <!-- 练练手弹窗 -->
      <div v-if="practicingTopic" class="practice-overlay" @click.self="closePractice">
        <div class="practice-modal">
          <div class="practice-modal-header">
            <h3>练练手 · {{ practiceTopicTitle }}</h3>
            <button class="close-btn" @click="closePractice">✕</button>
          </div>

          <!-- 加载中 -->
          <div v-if="practiceLoading" class="practice-loading">
            <p>⏳ 正在生成练习题...</p>
          </div>

          <!-- 题目 -->
          <div v-else-if="practiceQuiz" class="practice-quiz-wrapper">
            <QuizCard
              ref="quizCardRef"
              :data="practiceQuiz"
              :on-submitted="handleQuizSubmit"
              @quiz-submitted="handleQuizSubmit"
            />
          </div>

          <!-- 结果提示（未通过） -->
          <div v-if="practiceResult && !practiceResult.passed && !practiceLoading" class="practice-result fail">
            <p>{{ practiceResult.message }}</p>
            <button class="retry-btn" @click="retryPractice">重做</button>
          </div>

          <!-- 结果提示（通过） -->
          <div v-if="practiceResult && practiceResult.passed" class="practice-result pass">
            <p>{{ practiceResult.message }}</p>
            <button class="close-practice-btn" @click="closePractice">关闭</button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.path-view {
  max-width: 700px;
  margin: 0 auto;
  padding-bottom: 40px;
}

.page-header {
  margin-bottom: 20px;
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

/* 进度条 */
.progress-overview {
  margin-bottom: 20px;
  padding: 14px 16px;
  border: 1px solid var(--border-color);
  border-radius: 10px;
  background: var(--bg-primary);
}

.progress-bar-wrapper {
  height: 8px;
  background: var(--bg-hover);
  border-radius: 4px;
  overflow: hidden;
  margin-bottom: 8px;
}

.progress-bar {
  height: 100%;
  background: var(--accent-color);
  border-radius: 4px;
  transition: width 0.5s ease;
}

.progress-text {
  font-size: 13px;
  color: var(--text-secondary);
}

/* 任务清单 */
.topics-panel {
  margin-top: 24px;
}

.topics-panel h3 {
  font-size: 16px;
  color: var(--text-primary);
  margin: 0 0 12px;
}

.topic-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  border: 1px solid var(--border-color);
  border-radius: 10px;
  margin-bottom: 8px;
  background: var(--bg-primary);
  transition: border-color 150ms var(--ease-out), transform 150ms var(--ease-out);
}

.topic-row:hover {
  border-color: var(--border-strong);
  transform: translateY(-1px);
}

.topic-row.completed {
  opacity: 0.7;
  background: #f5fdf5;
}

.topic-status-icon {
  font-size: 18px;
  flex-shrink: 0;
}

.topic-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.topic-name {
  font-size: 14px;
  font-weight: 500;
  color: var(--text-primary);
}

.topic-phase {
  font-size: 11px;
  color: var(--text-muted);
  margin-top: 2px;
}

.topic-actions {
  display: flex;
  gap: 6px;
  flex-shrink: 0;
}

.action-btn {
  padding: 6px 12px;
  border-radius: 6px;
  font-size: 12px;
  cursor: pointer;
  border: 1px solid var(--border-color);
  background: transparent;
  color: var(--text-secondary);
  transition: all 0.15s;
  white-space: nowrap;
}

.action-btn.start {
  border-color: var(--accent-color);
  color: var(--accent-color);
}

.action-btn.start:hover {
  background: var(--accent-light);
}

.action-btn.practice {
  border-color: #f59e0b;
  color: #d97706;
}

.action-btn.practice:hover {
  background: #fffbeb;
}

.action-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.done-label {
  font-size: 12px;
  color: var(--text-secondary);
  font-weight: 500;
}

.recommendations-section {
  margin-top: 24px;
}

.recommendations-section h3 {
  font-size: 16px;
  color: var(--text-primary);
  margin: 0 0 12px;
}

.rec-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 8px;
}

/* 练习弹窗 */
.practice-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.practice-modal {
  background: var(--bg-primary);
  border-radius: 12px;
  width: 90%;
  max-width: 700px;
  max-height: 85vh;
  overflow-y: auto;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
}

.practice-modal-header {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px 20px;
  border-bottom: 1px solid var(--border-color);
  position: sticky;
  top: 0;
  background: var(--bg-primary);
  z-index: 1;
}

.practice-modal-header h3 {
  flex: 1;
  font-size: 16px;
  margin: 0;
  color: var(--text-primary);
}

.pass-line {
  font-size: 12px;
  color: #d97706;
  background: #fffbeb;
  padding: 3px 10px;
  border-radius: 10px;
  border: 1px solid #fcd34d;
}

.close-btn {
  background: none;
  border: none;
  font-size: 18px;
  cursor: pointer;
  color: var(--text-muted);
  padding: 4px 8px;
  border-radius: 4px;
}

.close-btn:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.practice-loading {
  padding: 40px;
  text-align: center;
  color: var(--text-muted);
}

.practice-quiz-wrapper {
  padding: 0;
}

.practice-quiz-wrapper :deep(.quiz-card) {
  border: none;
  margin: 0;
  border-radius: 0;
}

.practice-result {
  padding: 20px;
  text-align: center;
  border-top: 1px solid var(--border-color);
}

.practice-result.pass {
  background: #f0fdf4;
}

.practice-result.fail {
  background: #fef2f2;
}

.practice-result p {
  font-size: 15px;
  margin: 0 0 14px;
  color: var(--text-primary);
}

.retry-btn, .close-practice-btn {
  padding: 8px 24px;
  border-radius: 8px;
  font-size: 14px;
  cursor: pointer;
  border: 1px solid var(--border-color);
  background: var(--bg-primary);
  color: var(--text-primary);
  transition: all 0.15s;
}

.retry-btn:hover, .close-practice-btn:hover {
  background: var(--bg-hover);
}
</style>
