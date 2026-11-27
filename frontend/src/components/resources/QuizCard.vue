<script setup>
import { ref, computed } from 'vue'

const props = defineProps({
  data: Object,
  passLine: { type: Number, default: 60 },
  onSubmitted: { type: Function, default: null },
})

const emit = defineEmits(['quiz-submitted'])

const userAnswers = ref({})
const submitted = ref(false)
const score = ref(null)

const isPassed = computed(() => {
  if (!score.value || score.value.total === 0) return false
  return (score.value.correct / score.value.total * 100) >= props.passLine
})

function selectAnswer(questionId, key) {
  if (submitted.value) return
  userAnswers.value[questionId] = key
}

function checkAnswers() {
  if (!props.data?.questions) return
  let correct = 0
  props.data.questions.forEach(q => {
    if (userAnswers.value[q.id] === q.answer) correct++
  })
  const total = props.data.questions.length
  score.value = { correct, total }
  submitted.value = true
  const payload = { correct, total }
  console.log('[QuizCard] 提交答案:', payload)
  // 通过回调 prop 通知父组件
  if (props.onSubmitted) {
    props.onSubmitted(payload)
  }
}

function resetQuiz() {
  userAnswers.value = {}
  submitted.value = false
  score.value = null
}

defineExpose({ resetQuiz })
</script>

<template>
  <div v-if="data" class="quiz-card">
    <div class="quiz-header">
      <span class="quiz-label">{{ data.title || '练习题' }}</span>
    </div>

    <div v-for="(q, idx) in data.questions" :key="q.id" class="question-item">
      <div class="question-stem">
        <span class="q-number">{{ idx + 1 }}.</span>
        {{ q.stem }}
      </div>

      <!-- 选择题选项 -->
      <div v-if="q.options" class="options-list">
        <div
          v-for="opt in q.options"
          :key="opt.key"
          class="option-item"
          :class="{
            selected: userAnswers[q.id] === opt.key,
            correct: submitted && opt.key === q.answer,
            wrong: submitted && userAnswers[q.id] === opt.key && opt.key !== q.answer,
          }"
          @click="selectAnswer(q.id, opt.key)"
        >
          <span class="option-key">{{ opt.key }}</span>
          <span class="option-text">{{ opt.text }}</span>
        </div>
      </div>

      <!-- 编程题占位 -->
      <div v-if="q.type === 'code'" class="code-question">
        <pre class="starter-code">{{ q.starter_code }}</pre>
        <textarea class="code-input" placeholder="在此编写你的答案..."></textarea>
      </div>

      <!-- 开放题占位 -->
      <div v-if="q.type === 'open'" class="open-question">
        <textarea class="open-input" placeholder="请输入你的思考..."></textarea>
      </div>

      <!-- 解析 -->
      <div v-if="submitted && q.explanation" class="explanation">
        {{ q.explanation }}
      </div>
    </div>

    <div class="quiz-actions">
      <button v-if="!submitted" class="submit-btn" @click="checkAnswers">提交答案</button>
      <div v-else class="score-display">
        <span class="score-text">
          得分: {{ score?.correct }} / {{ score?.total }}
          <span v-if="isPassed" class="pass-badge">通过</span>
          <span v-else class="fail-badge">未通过</span>
        </span>
        <button class="retry-btn" @click="resetQuiz">重新作答</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.quiz-card {
  border: 1px solid var(--border-color);
  border-radius: 10px;
  padding: 16px;
  margin: 10px 0;
  background: var(--bg-primary);
}

.quiz-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
  flex-wrap: wrap;
  gap: 8px;
}

.quiz-label {
  font-weight: 600;
  font-size: 15px;
}

.quiz-levels {
  display: flex;
  gap: 4px;
}

.level-tag {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 10px;
}

.level-tag.basic { background: #e8f5e9; color: #2e7d32; }
.level-tag.mid { background: #fff3e0; color: #e65100; }
.level-tag.adv { background: #fce4ec; color: #c62828; }

.question-item {
  padding: 12px 0;
  border-bottom: 1px solid var(--border-color);
}

.question-item:last-child {
  border-bottom: none;
}

.question-stem {
  font-size: 14px;
  color: var(--text-primary);
  margin-bottom: 8px;
  line-height: 1.6;
}

.q-number {
  font-weight: 700;
  margin-right: 4px;
}

.q-type-badge {
  font-size: 10px;
  padding: 1px 6px;
  border-radius: 8px;
  margin-right: 4px;
}

.options-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.option-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.15s;
}

.option-item:hover {
  border-color: var(--accent-color);
  background: var(--accent-light);
}

.option-item.selected {
  border-color: var(--accent-color);
  background: var(--accent-light);
}

.option-item.correct {
  border-color: #2e7d32;
  background: #e8f5e9;
}

.option-item.wrong {
  border-color: #c62828;
  background: #ffebee;
}

.option-key {
  font-weight: 600;
  width: 20px;
  text-align: center;
  color: var(--text-secondary);
}

.code-question, .open-question {
  margin-top: 8px;
}

.starter-code {
  background: var(--bg-code);
  padding: 10px;
  border-radius: 6px;
  font-size: 12px;
  margin-bottom: 6px;
  overflow-x: auto;
}

.code-input, .open-input {
  width: 100%;
  min-height: 60px;
  border: 1px solid var(--border-color);
  border-radius: 6px;
  padding: 10px;
  font-family: 'Fira Code', 'Consolas', monospace;
  font-size: 13px;
  resize: vertical;
  background: var(--bg-input);
  color: var(--text-primary);
}

.explanation {
  margin-top: 8px;
  padding: 8px 12px;
  background: #e3f2fd;
  border-radius: 6px;
  font-size: 13px;
  color: #1565c0;
}

.quiz-actions {
  margin-top: 16px;
  display: flex;
  justify-content: center;
}

.submit-btn {
  padding: 8px 32px;
  border: none;
  border-radius: 8px;
  background: var(--accent-color);
  color: white;
  font-size: 14px;
  cursor: pointer;
}

.submit-btn:hover {
  background: var(--accent-hover);
}

.score-display {
  display: flex;
  align-items: center;
  gap: 12px;
}

.score-text {
  font-weight: 600;
  color: var(--text-primary);
  display: flex;
  align-items: center;
  gap: 8px;
}

.pass-badge {
  font-size: 14px;
  color: #059669;
}

.fail-badge {
  font-size: 14px;
  color: #dc2626;
}

.retry-btn {
  padding: 6px 16px;
  border: 1px solid var(--border-color);
  border-radius: 6px;
  background: transparent;
  cursor: pointer;
  color: var(--text-secondary);
  font-size: 13px;
}
</style>
