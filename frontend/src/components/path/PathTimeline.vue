<script setup>
defineProps({
  phases: Array,
  recommendedNext: Object,
})
</script>

<template>
  <div class="path-timeline">
    <div v-if="recommendedNext?.topic" class="next-step">
      <span class="next-badge">推荐下一步</span>
      <div class="next-card">
        <strong>{{ recommendedNext.topic }}</strong>
        <p>{{ recommendedNext.reason }}</p>
      </div>
    </div>

    <div class="timeline">
      <div
        v-for="phase in phases"
        :key="phase.order"
        class="phase-node"
        :class="{ completed: phase.status === 'completed', active: phase.status === 'in_progress', locked: phase.status === 'locked' }"
      >
        <div class="phase-indicator">
          <span v-if="phase.status === 'completed'" class="phase-check">✓</span>
          <span v-else-if="phase.status === 'in_progress'" class="phase-dot"></span>
          <span v-else class="phase-lock"></span>
        </div>
        <div class="phase-content">
          <div class="phase-title">{{ phase.order }}. {{ phase.title }}</div>
          <div class="phase-meta">
            <span>{{ phase.estimated_hours }}小时</span>
            <span v-if="phase.progress > 0"> · {{ Math.round(phase.progress * 100) }}%</span>
          </div>
          <div v-if="phase.topics" class="phase-topics">
            <span
              v-for="topic in phase.topics"
              :key="topic.topic_id || topic.title"
              class="topic-tag"
              :class="topic.status"
            >
              {{ topic.title }}
            </span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.path-timeline {
  padding: 8px;
}

.next-step {
  margin-bottom: 24px;
}

.next-badge {
  font-size: 12px;
  font-weight: 600;
  color: var(--accent-color);
}

.next-card {
  border: 2px solid var(--accent-color);
  border-radius: 10px;
  padding: 14px 16px;
  margin-top: 6px;
  background: var(--accent-light);
}

.next-card strong {
  font-size: 15px;
  color: var(--text-primary);
}

.next-card p {
  font-size: 13px;
  color: var(--text-secondary);
  margin: 4px 0 0;
}

.timeline {
  display: flex;
  flex-direction: column;
  gap: 0;
  border-left: 2px solid var(--border-color);
  padding-left: 20px;
}

.phase-node {
  display: flex;
  gap: 12px;
  padding: 12px 0;
  position: relative;
}

.phase-indicator {
  position: absolute;
  left: -29px;
  top: 12px;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  background: var(--bg-primary);
  border: 2px solid var(--border-color);
}

.phase-lock {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--border-strong);
}

.phase-node.completed .phase-indicator {
  background: var(--accent-color);
  border-color: var(--accent-color);
  color: white;
}

.phase-node.active .phase-indicator {
  background: var(--accent-color);
  border-color: var(--accent-color);
}

.phase-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: white;
  animation: pulse 1.5s infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 0.5; transform: scale(1); }
  50% { opacity: 1; transform: scale(1.3); }
}

.phase-content {
  flex: 1;
}

.phase-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
}

.phase-meta {
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 2px;
}

.phase-topics {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}

.topic-tag {
  font-size: 12px;
  padding: 3px 10px;
  border-radius: 12px;
  background: var(--bg-hover);
  color: var(--text-secondary);
}

.topic-tag.completed {
  background: #e8f5e9;
  color: #2e7d32;
}

.topic-tag.in_progress {
  background: var(--accent-light);
  color: var(--accent-color);
  font-weight: 600;
}

.topic-tag.locked {
  opacity: 0.5;
}

.phase-node.locked .phase-title,
.phase-node.locked .phase-meta {
  opacity: 0.5;
}
</style>
