<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useChatStore } from '../stores/chat'
import { saveQuestionnaire } from '../api'

const router = useRouter()
const chatStore = useChatStore()

const currentStep = ref(0)
const submitting = ref(false)
const done = ref(false)
const savedDimensions = ref([])

const questions = [
  {
    key: 'programming_level',
    title: '你的编程基础如何？',
    options: [
      { value: 'zero', label: '完全零基础' },
      { value: 'little', label: '了解过一点' },
      { value: 'some', label: '有一定基础' },
      { value: 'proficient', label: '比较熟练' },
    ],
  },
  {
    key: 'interest_area',
    title: '你对哪个方向感兴趣？',
    options: [
      { value: 'data_ai', label: '数据分析 / AI' },
      { value: 'web', label: 'Web 开发' },
      { value: 'game', label: '游戏开发' },
      { value: 'automation', label: '自动化脚本' },
      { value: 'algorithm', label: '算法' },
    ],
  },
]

const totalSteps = questions.length
const answers = ref({})

function selectOption(qkey, value) {
  answers.value[qkey] = value
  if (currentStep.value < totalSteps - 1) {
    setTimeout(() => currentStep.value++, 250)
  } else {
    submitAll()
  }
}

function prevStep() {
  if (currentStep.value > 0) currentStep.value--
}

async function submitAll() {
  if (submitting.value || done.value) return
  submitting.value = true
  try {
    const res = await saveQuestionnaire({
      user_id: chatStore.userId,
      session_id: chatStore.sessionId,
      answers: answers.value,
    })
    savedDimensions.value = res.dimensions_filled || []
    done.value = true
  } catch (err) {
    console.error('问卷提交失败:', err)
  }
  submitting.value = false
}

function goHome() {
  localStorage.setItem('onboarding_done', '1')
  router.push('/')
}

function skip() {
  localStorage.setItem('onboarding_done', '1')
  router.push('/')
}
</script>

<template>
  <div class="onboarding-page">
    <div class="card">
      <template v-if="done">
        <h2>完成</h2>
        <p class="note">已记录 {{ savedDimensions.length }} 个维度</p>
        <button class="primary" @click="goHome">开始学习</button>
      </template>

      <template v-else>
        <div class="top">
          <div class="progress-track">
            <div class="progress-fill" :style="{ width: `${((currentStep + 1) / totalSteps) * 100}%` }"></div>
          </div>
          <button class="skip" @click="skip">跳过</button>
        </div>

        <transition name="step" mode="out-in">
          <div :key="currentStep" class="step">
            <h2>{{ questions[currentStep].title }}</h2>

            <div class="options">
              <button
                v-for="opt in questions[currentStep].options"
                :key="opt.value"
                class="option"
                :class="{ selected: answers[questions[currentStep].key] === opt.value }"
                :disabled="submitting"
                @click="selectOption(questions[currentStep].key, opt.value)"
              >
                {{ opt.label }}
              </button>
            </div>

            <div class="footer">
              <button v-if="currentStep > 0" class="link" @click="prevStep">上一题</button>
            </div>
          </div>
        </transition>
      </template>
    </div>
  </div>
</template>

<style scoped>
.onboarding-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--bg-main);
  padding: 24px;
}

.card {
  width: 100%;
  max-width: 420px;
}

.top {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 28px;
}

.progress-track {
  flex: 1;
  height: 3px;
  background: var(--border-color);
  border-radius: 2px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: var(--accent-color);
  transition: width 0.2s;
}

.skip {
  background: none;
  border: none;
  font-size: 13px;
  color: var(--text-muted);
  cursor: pointer;
  padding: 4px;
}

.skip:hover {
  color: var(--text-primary);
}

.card h2 {
  font-size: 18px;
  font-weight: 600;
  margin: 0 0 20px;
  color: var(--text-primary);
}

/* 题目切换 */
.step-enter-active {
  transition: opacity 160ms var(--ease-out), transform 160ms var(--ease-out);
}
.step-leave-active {
  transition: opacity 80ms ease;
}
.step-enter-from {
  opacity: 0;
  transform: translateX(6px);
}
.step-leave-to {
  opacity: 0;
  transform: translateX(-6px);
}

.options {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.option {
  text-align: left;
  padding: 11px 14px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  background: var(--bg-primary);
  font-size: 14px;
  color: var(--text-primary);
  cursor: pointer;
  transition: border-color 0.12s, background 0.12s;
}

.option:hover {
  border-color: var(--border-strong);
}

.option.selected {
  border-color: var(--accent-color);
  background: var(--accent-light);
}

.footer {
  margin-top: 20px;
  min-height: 20px;
}

.link {
  background: none;
  border: none;
  padding: 0;
  font-size: 13px;
  color: var(--text-muted);
  cursor: pointer;
}

.link:hover {
  color: var(--text-primary);
}

.note {
  font-size: 13px;
  color: var(--text-muted);
  margin: 0 0 24px;
}

.primary {
  width: 100%;
  padding: 10px;
  border: none;
  border-radius: var(--radius-md);
  background: var(--accent-color);
  color: #fff;
  font-size: 14px;
  cursor: pointer;
}

.primary:hover {
  background: var(--accent-hover);
}
</style>
