<script setup>
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useChatStore } from '../stores/chat'
import { useProfileStore } from '../stores/profile'
import { useStreamStore } from '../stores/stream'
import { createSession, getProfile, getChatHistory } from '../api'
import ChatContainer from '../components/chat/ChatContainer.vue'

const router = useRouter()
const chatStore = useChatStore()
const profileStore = useProfileStore()
const stream = useStreamStore()

async function loadHistory() {
  if (!chatStore.sessionId) return
  try {
    const data = await getChatHistory(chatStore.sessionId)
    if (data.messages?.length > 0) {
      chatStore.messages = data.messages.map(m => ({
        id: Date.now() + Math.random(),
        role: m.role,
        content: m.content,
        resourceType: null,
        isStreaming: false,
      }))
    }
  } catch (err) {
    console.error('加载历史失败:', err)
  }
}

onMounted(async () => {
  if (!chatStore.sessionId) {
    try {
      const res = await createSession({
        user_id: chatStore.userId,
        course: 'Python程序设计',
      })
      chatStore.setSession(res.session_id)
      chatStore.addMessage({ role: 'ai', content: res.greeting })
    } catch (err) {
      console.error('创建会话失败:', err)
      if (err.message?.includes('用户不存在')) {
        chatStore.logout()
      }
    }
  } else if (!stream.isStreaming) {
    // 没有在生成时才加载历史：
    // - 登录后 store 里可能只有欢迎语，必须用真实历史覆盖；
    // - 生成中途切回来时不能覆盖，否则正在写的那条会被顶掉。
    await loadHistory()
  }

  if (chatStore.sessionId) {
    try {
      const data = await getProfile(chatStore.sessionId)
      profileStore.updateProfile(data)

      // 如果画像为空且未填过问卷 → 跳转问卷
      const dims = countFilledDimensions(data?.profile)
      if (dims < 2 && !localStorage.getItem('onboarding_done')) {
        router.push('/onboarding')
      }
    } catch (err) {
      console.error('加载画像失败:', err)
    }
  }
})

function countFilledDimensions(profile) {
  if (!profile) return 0
  let count = 0
  const checks = [
    profile.knowledge_base?.level,
    profile.learning_style?.type,
    profile.learning_goal?.primary,
    profile.interest_tendency?.directions?.length > 0,
    profile.learning_pace?.daily_available_hours || profile.learning_pace?.completion_speed,
    profile.cognitive_level?.thinking_style,
  ]
  checks.forEach(c => { if (c) count++ })
  return count
}
</script>

<template>
  <div class="home-view">
    <ChatContainer />
  </div>
</template>

<style scoped>
.home-view {
  height: 100%;
  display: flex;
  flex-direction: column;
}
</style>
