import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useChatStore = defineStore('chat', () => {
  const sessionId = ref(localStorage.getItem('sessionId') || '')
  const userId = ref(localStorage.getItem('userId') || '')
  const displayName = ref(localStorage.getItem('displayName') || '')
  const userName = ref('')
  const messages = ref([])
  const isStreaming = ref(false)
  const thinkingText = ref('')
  const pendingTopic = ref('')  // 从学习路径跳转时携带的主题

  function setSession(id, name) {
    sessionId.value = id
    localStorage.setItem('sessionId', id)
    if (name) userName.value = name
  }

  function setUser(id, name) {
    userId.value = id
    displayName.value = name || ''
    localStorage.setItem('userId', id)
    localStorage.setItem('displayName', name || '')
  }

  function logout() {
    userId.value = ''
    displayName.value = ''
    sessionId.value = ''
    messages.value = []
    localStorage.removeItem('userId')
    localStorage.removeItem('displayName')
    localStorage.removeItem('sessionId')
  }

  let seq = 0

  function addMessage(msg) {
    seq += 1
    const item = { id: `${Date.now()}_${seq}`, ...msg }
    messages.value.push(item)
    return item
  }

  function findMessage(id) {
    return messages.value.find((m) => m.id === id) || null
  }

  function updateLastMessage(chunk) {
    if (messages.value.length > 0) {
      messages.value[messages.value.length - 1].content += chunk
    }
  }

  function setStreaming(val) {
    isStreaming.value = val
  }

  function clearMessages() {
    messages.value = []
  }

  return {
    sessionId,
    userId,
    displayName,
    userName,
    messages,
    isStreaming,
    thinkingText,
    pendingTopic,
    setSession,
    setUser,
    logout,
    addMessage,
    findMessage,
    updateLastMessage,
    setStreaming,
    clearMessages,
  }
})
