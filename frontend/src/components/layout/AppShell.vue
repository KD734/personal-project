<script setup>
import { computed, ref, watch, onMounted, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Sidebar from './Sidebar.vue'
import TopBar from './TopBar.vue'
import ChatInput from '../chat/ChatInput.vue'
import SearchDialog from '../chat/SearchDialog.vue'
import { useStreamStore } from '../../stores/stream'

const route = useRoute()
const router = useRouter()
const sidebarCollapsed = ref(false)

const isFullScreen = computed(() => route.name === 'auth' || route.name === 'onboarding')
const showChatInput = computed(() => route.name === 'home')

// ── 后台生成状态：在别的页面也要能看见 ──
const stream = useStreamStore()
const showStreamChip = computed(() => stream.isStreaming && route.name !== 'home')

const toast = ref('')
let toastTimer = null
watch(
  () => stream.finishedAt,
  (val) => {
    if (!val) return
    toast.value = stream.finishedLabel || '生成完成'
    clearTimeout(toastTimer)
    toastTimer = setTimeout(() => { toast.value = '' }, 3600)
  }
)

// ── 对话搜索（左侧入口 / Ctrl+F）──
const searchOpen = ref(false)

function onGlobalKeydown(e) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'f') {
    if (isFullScreen.value) return
    e.preventDefault()
    searchOpen.value = true
  }
}

onMounted(() => document.addEventListener('keydown', onGlobalKeydown))
onBeforeUnmount(() => document.removeEventListener('keydown', onGlobalKeydown))

async function handleSearchSelect(item) {
  searchOpen.value = false
  if (route.name !== 'home') {
    await router.push('/')
    await new Promise((r) => setTimeout(r, 260))
  }
  // 等消息列表渲染出来再滚动（切页时可能还没挂载）
  let tries = 0
  const reveal = () => {
    const el = document.querySelector(`[data-mid="${item.id}"]`)
    if (el) {
      el.scrollIntoView({ block: 'center', behavior: 'smooth' })
      el.classList.add('search-hit')
      setTimeout(() => el.classList.remove('search-hit'), 1600)
      return
    }
    if (tries++ < 20) setTimeout(reveal, 100)
  }
  reveal()
}

let busy = false
const flipping = ref(false)

function prefersReduced() {
  return window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

/**
 * 翻页：把当前页克隆一层盖在新页上方，沿左边缘（书脊）向外翻走。
 * 新页在底下，随旧页翻起逐渐露出——只有这样才能看见「下一页」。
 */
function navigateTo(path) {
  if (busy || path === route.path) return

  if (prefersReduced() || window.innerWidth < 768) {
    router.push(path)
    return
  }

  const pageEl = document.querySelector('.page-body')
  const scroller = document.querySelector('.main-content')
  if (!pageEl || !scroller) {
    router.push(path)
    return
  }

  busy = true
  flipping.value = true

  const rect = pageEl.getBoundingClientRect()
  const scrollTop = scroller.scrollTop

  const stage = document.createElement('div')
  stage.style.cssText = [
    'position:fixed',
    `left:${rect.left}px`,
    `top:${rect.top}px`,
    `width:${rect.width}px`,
    `height:${rect.height}px`,
    'overflow:hidden',
    'z-index:90',
    'pointer-events:none',
    'perspective:1800px',
  ].join(';')

  const sheet = document.createElement('div')
  sheet.style.cssText = [
    'position:absolute',
    'inset:0',
    `margin-top:-${scrollTop}px`,
    `height:${scroller.scrollHeight}px`,
    'transform-origin:left center',
    'transform-style:preserve-3d',
    'background:var(--bg-main)',
    'box-shadow:18px 0 34px -22px rgba(0,0,0,.5)',
    'will-change:transform',
  ].join(';')

  // 正面：旧页克隆（转过 90° 看不到背面——见下方注释）
  const front = pageEl.cloneNode(true)
  front.style.backfaceVisibility = 'hidden'
  sheet.appendChild(front)

  // 说明：书脊在内容区左边缘，而目录栏要求完全不动。
  // 一旦转过 90°，纸面就跑到书脊左侧（目录栏上方）去了，
  // 所以这里的角度封顶 88°：翻到侧立、即将越界前结束。

  const shade = document.createElement('div')
  shade.style.cssText = [
    'position:absolute',
    'inset:0',
    'pointer-events:none',
    'opacity:0',
    'transition:opacity 600ms ease',
    'background:linear-gradient(90deg, rgba(0,0,0,.16), rgba(0,0,0,.02) 26%, rgba(255,255,255,0) 70%)',
  ].join(';')
  sheet.appendChild(shade)

  stage.appendChild(sheet)
  document.body.appendChild(stage)
  window.__flipStage = stage

  // 新页先就位，旧页从上面翻走
  router.push(path)

  // 强制一次布局，确保后面的 transition 能真正从 0° 开始
  void sheet.offsetWidth

  sheet.style.transition = 'transform 520ms cubic-bezier(0.5, 0, 0.35, 1)'
  sheet.style.transform = 'rotateY(-88deg)'
  shade.style.opacity = '1'

  window.setTimeout(() => {
    stage.remove()
    window.__flipStage = null
    flipping.value = false
    busy = false
  }, 560)
}
</script>

<template>
  <!-- 登录/问卷页：无壳渲染 -->
  <div v-if="isFullScreen" class="fullscreen-only">
    <router-view />
  </div>

  <!-- 其他页面：完整布局 -->
  <div v-else class="app-shell">
    <TopBar :sidebar-collapsed="sidebarCollapsed" @toggle-sidebar="sidebarCollapsed = !sidebarCollapsed" />
    <div class="app-body">
      <Sidebar :collapsed="sidebarCollapsed" @navigate="navigateTo" @search="searchOpen = true" />
      <main class="main-content">
        <div class="page-body" :class="{ flipping }">
          <router-view />
        </div>
      </main>
    </div>
    <div v-if="showChatInput" class="bottom-bar">
      <ChatInput />
    </div>

    <!-- 后台生成：在别的页面也能看见，点一下回对话 -->
    <button v-if="showStreamChip" class="stream-chip" @click="router.push('/')">
      <span class="stream-dot"></span>
      <span>正在生成</span>
    </button>

    <div v-if="toast" class="toast-line">{{ toast }}</div>

    <SearchDialog
      :open="searchOpen"
      @close="searchOpen = false"
      @select="handleSearchSelect"
    />
  </div>
</template>

<style scoped>
.app-shell {
  display: flex;
  flex-direction: column;
  height: 100vh;
  background: var(--bg-primary);
}

.app-body {
  display: flex;
  flex: 1;
  overflow: hidden;
}

.main-content {
  flex: 1;
  overflow-y: auto;
  padding: 32px clamp(20px, 4vw, 56px) 16px;
  background: var(--bg-main);
  box-shadow: inset 16px 0 20px -20px rgba(0, 0, 0, 0.35);
  display: flex;
  flex-direction: column;
}

.page-body {
  flex: 1;
  min-height: 0;
}

.bottom-bar {
  border-top: 1px solid var(--border-color);
  padding: 12px clamp(20px, 4vw, 56px) 18px;
  background: var(--bg-primary);
}

/* ── 后台生成提示 ── */
.stream-chip {
  position: fixed;
  top: 62px;
  right: 28px;
  z-index: 60;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  border: 1px solid var(--border-color);
  background: rgba(251, 250, 247, 0.94);
  font-family: inherit;
  font-size: 11px;
  letter-spacing: 0.12em;
  color: var(--text-muted);
  cursor: pointer;
  transition: border-color var(--dur-fast), color var(--dur-fast);
}

.stream-chip:hover {
  border-color: var(--border-strong);
  color: var(--text-primary);
}

.stream-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--accent-color);
  animation: stream-pulse 1.4s ease-in-out infinite;
}

@keyframes stream-pulse {
  0%, 100% { opacity: 0.35; transform: scale(0.9); }
  50% { opacity: 1; transform: scale(1.15); }
}

.toast-line {
  position: fixed;
  right: 28px;
  bottom: 84px;
  z-index: 60;
  padding: 8px 14px;
  background: #fffdf8;
  border: 1px solid var(--border-color);
  border-left: 2px solid var(--accent-color);
  font-size: 12px;
  color: var(--text-secondary);
  box-shadow: 0 10px 24px -20px rgba(0, 0, 0, 0.5);
  animation: toast-in 180ms var(--ease-out) both;
}

@keyframes toast-in {
  from { opacity: 0; transform: translateY(4px); }
  to { opacity: 1; transform: none; }
}

@media (prefers-reduced-motion: reduce) {
  .stream-dot { animation: none; }
  .toast-line { animation: none; }
}

@media (max-width: 768px) {
  .main-content {
    padding: 12px;
  }
  .bottom-bar {
    padding: 8px 12px;
  }
}

@media (min-width: 1200px) {
  .main-content { padding-top: 40px; }
}
</style>
