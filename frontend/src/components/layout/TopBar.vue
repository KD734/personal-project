<script setup>
import { useRouter } from 'vue-router'
import { useChatStore } from '../../stores/chat'
import { useStreamStore } from '../../stores/stream'

defineProps({
  sidebarCollapsed: Boolean,
})

defineEmits(['toggle-sidebar'])

const router = useRouter()
const chatStore = useChatStore()
const stream = useStreamStore()

function handleLogout() {
  // 退出前中止正在收的流，避免后台继续往已清空的会话里写
  stream.reset()
  chatStore.logout()
  router.push('/auth')
}
</script>

<template>
  <header class="topbar">
    <div class="topbar-left">
      <button class="icon-btn" @click="$emit('toggle-sidebar')" aria-label="切换侧栏">☰</button>

      <svg class="brand-page" width="18" height="22" viewBox="0 0 18 22" fill="none" aria-hidden="true">
        <path d="M1 1h10.5L17 6.5V21H1V1Z" stroke="currentColor" stroke-width="1.1" />
        <path d="M11.5 1v5.5H17" stroke="currentColor" stroke-width="1.1" />
      </svg>

      <div class="brand-text">
        <span class="brand-name">一页</span>
        <span class="brand-course">Python 程序设计</span>
      </div>
    </div>
    <div class="topbar-right">
      <span v-if="chatStore.displayName" class="user-name">{{ chatStore.displayName }}</span>
      <span v-if="chatStore.displayName" class="dot" aria-hidden="true">·</span>
      <button class="text-btn" @click="handleLogout">退出</button>
    </div>
  </header>
</template>

<style scoped>
.topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 56px;
  padding: 0 20px;
  background: var(--bg-primary);
  border-bottom: 1px solid var(--border-color);
  flex-shrink: 0;
}

.topbar-left,
.topbar-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.icon-btn {
  background: none;
  border: none;
  font-size: 15px;
  line-height: 1;
  cursor: pointer;
  padding: 4px 6px;
  color: var(--text-muted);
}

.icon-btn:hover {
  color: var(--text-primary);
}

/* 品牌：一枚纸页轮廓 + 书名 */
.brand-page {
  margin-left: 2px;
  color: var(--text-primary);
}

.brand-text {
  display: flex;
  flex-direction: column;
  gap: 1px;
  line-height: 1;
}

.brand-name {
  font-family: "Songti SC", "Noto Serif SC", "Source Han Serif SC", SimSun, Georgia, serif;
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.16em;
  color: var(--text-primary);
}

.brand-course {
  font-size: 9px;
  letter-spacing: 0.18em;
  color: var(--text-placeholder);
  text-transform: uppercase;
}

.user-name {
  font-size: 12px;
  letter-spacing: 0.04em;
  color: var(--text-muted);
}

.dot {
  color: var(--border-strong);
  font-size: 12px;
}

.text-btn {
  background: none;
  border: none;
  padding: 4px 2px;
  font-size: 12px;
  letter-spacing: 0.04em;
  color: var(--text-muted);
  cursor: pointer;
}

.text-btn:hover {
  color: var(--text-primary);
  text-decoration: underline;
}
</style>
