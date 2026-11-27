<script setup>
defineProps({
  type: String,
  title: String,
  progress: Number, // 0-1
})

const typeLabels = {
  document: '正在生成讲解文档...',
  mindmap: '正在生成思维导图...',
  quiz: '正在出题...',
  notebook: '正在准备代码案例...',
  reading: '正在整理阅读材料...',
}

const typeIcons = {
  document: '📄',
  mindmap: '🧠',
  quiz: '📝',
  notebook: '💻',
  reading: '📖',
}
</script>

<template>
  <div class="resource-loader">
    <div class="loader-header">
      <span class="loader-icon">{{ typeIcons[type] || '📦' }}</span>
      <div class="loader-info">
        <span class="loader-title">{{ title || typeLabels[type] || '生成中...' }}</span>
        <span class="loader-hint">AI 正在为你生成个性化内容，请稍候</span>
      </div>
    </div>
    <div class="loader-bar-wrapper">
      <div class="loader-bar" :style="{ width: `${(progress || 0) * 100}%` }"></div>
    </div>
  </div>
</template>

<style scoped>
.resource-loader {
  border: 1px solid var(--border-color);
  border-radius: 10px;
  padding: 16px;
  margin: 10px 0;
  background: var(--bg-primary);
}

.loader-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.loader-icon {
  font-size: 28px;
}

.loader-info {
  display: flex;
  flex-direction: column;
}

.loader-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}

.loader-hint {
  font-size: 12px;
  color: var(--text-muted);
}

.loader-bar-wrapper {
  height: 4px;
  background: var(--bg-hover);
  border-radius: 2px;
  overflow: hidden;
}

.loader-bar {
  height: 100%;
  background: linear-gradient(90deg, var(--accent-color), #60a5fa);
  border-radius: 2px;
  transition: width 0.3s;
  animation: shimmer 1.5s infinite;
}

@keyframes shimmer {
  0% { opacity: 1; }
  50% { opacity: 0.6; }
  100% { opacity: 1; }
}
</style>
