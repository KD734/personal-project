<script setup>
import { useRoute } from 'vue-router'

defineProps({
  collapsed: Boolean,
})

const emit = defineEmits(['navigate', 'search'])

const route = useRoute()

const navItems = [
  { path: '/', name: 'home', label: '对话' },
  { path: '/profile', name: 'profile', label: '画像' },
  { path: '/resources', name: 'resources', label: '资源' },
  { path: '/learning-path', name: 'learning-path', label: '路径' },
  { path: '/evaluation', name: 'evaluation', label: '评估' },
]

function navigate(path) {
  emit('navigate', path)
}
</script>

<template>
  <aside class="sidebar" :class="{ collapsed }">
    <button class="search-entry" title="搜索对话 (Ctrl+F)" @click="emit('search')">
      <span class="search-glyph">⌕</span>
      <span class="search-text">搜索</span>
      <span class="search-kbd">Ctrl F</span>
    </button>

    <div class="toc-title">目录</div>
    <nav class="sidebar-nav">
      <button
        v-for="(item, idx) in navItems"
        :key="item.name"
        class="nav-item"
        :class="{ active: route.name === item.name }"
        :title="collapsed ? item.label : ''"
        @click="navigate(item.path)"
      >
        <span class="nav-num">{{ String(idx + 1).padStart(2, '0') }}</span>
        <span class="nav-label">{{ item.label }}</span>
        <span v-if="route.name === item.name" class="bookmark"></span>
      </button>
    </nav>
  </aside>
</template>

<style scoped>
.sidebar {
  width: 176px;
  min-width: 176px;
  background: var(--bg-sidebar);
  border-right: 1px solid var(--border-color);
  padding: 22px 0 20px;
  transition: width 0.15s, min-width 0.15s;
  overflow: hidden;
}

.sidebar.collapsed {
  width: 52px;
  min-width: 52px;
}

/* 搜索入口：放在目录上方 */
.search-entry {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  height: 34px;
  padding: 0 20px;
  margin-bottom: 16px;
  border: none;
  background: none;
  color: var(--text-muted);
  font-family: inherit;
  text-align: left;
  cursor: pointer;
  transition: color var(--dur-fast);
}

.search-entry:hover {
  color: var(--text-primary);
}

.search-glyph {
  font-size: 16px;
  line-height: 1;
}

.search-text {
  font-size: 13px;
  letter-spacing: 0.02em;
  white-space: nowrap;
}

.search-kbd {
  margin-left: auto;
  font-size: 10px;
  letter-spacing: 0.05em;
  color: var(--text-placeholder);
  white-space: nowrap;
}

.toc-title {
  padding: 0 20px 14px;
  font-size: 11px;
  letter-spacing: 0.18em;
  color: var(--text-muted);
}

.sidebar-nav {
  display: flex;
  flex-direction: column;
}

.nav-item {
  position: relative;
  display: flex;
  align-items: baseline;
  gap: 10px;
  height: 38px;
  padding: 0 20px;
  border: none;
  background: none;
  cursor: pointer;
  text-align: left;
  color: var(--text-muted);
  transition: color 0.12s;
}

.nav-item::before {
  content: '';
  position: absolute;
  left: 0;
  top: 8px;
  bottom: 8px;
  width: 2px;
  background: var(--accent-color);
  transform: scaleY(0);
  transition: transform var(--dur-fast) var(--ease-out);
}

.nav-item.active::before {
  transform: scaleY(1);
}

.nav-item:hover {
  color: var(--text-primary);
}

.nav-item.active {
  color: var(--text-primary);
  font-weight: 700;
}

.nav-num {
  width: 18px;
  font-size: 10px;
  letter-spacing: 0.04em;
  color: var(--text-muted);
  font-variant-numeric: tabular-nums;
}

.nav-label {
  font-size: 13px;
  letter-spacing: 0.02em;
  white-space: nowrap;
}

/* 书签：挂在当前章右侧的小丝带 */
.bookmark {
  position: absolute;
  right: 14px;
  top: 0;
  width: 11px;
  height: 24px;
  background: var(--accent-color);
  clip-path: polygon(0 0, 100% 0, 100% 100%, 50% 76%, 0 100%);
}

.sidebar.collapsed .nav-label,
.sidebar.collapsed .nav-num,
.sidebar.collapsed .toc-title,
.sidebar.collapsed .search-text,
.sidebar.collapsed .search-kbd {
  opacity: 0;
  pointer-events: none;
}

@media (max-width: 768px) {
  .sidebar {
    width: 52px;
    min-width: 52px;
  }
  .sidebar .nav-label,
  .sidebar .nav-num,
  .sidebar .toc-title,
  .sidebar .search-text,
  .sidebar .search-kbd {
    opacity: 0;
  }
}
</style>
