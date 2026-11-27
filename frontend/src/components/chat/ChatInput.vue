<script setup>
import { ref, onMounted } from 'vue'
import { storeToRefs } from 'pinia'
import { useChatStore } from '../../stores/chat'
import { useStreamStore } from '../../stores/stream'

const chatStore = useChatStore()
const stream = useStreamStore()
const { isStreaming } = storeToRefs(stream)

const inputText = ref('')

// 从学习路径跳转过来时，自动发送学习请求
onMounted(() => {
  if (chatStore.pendingTopic) {
    const topic = chatStore.pendingTopic
    chatStore.pendingTopic = ''
    // 延迟确保 session 已就绪
    setTimeout(() => {
      if (chatStore.sessionId && !isStreaming.value) {
        stream.send(chatStore.sessionId, `我想学习：${topic}`)
      }
    }, 300)
  }
})

function handleSend() {
  const text = inputText.value.trim()
  // 页面切走再切回来时 ChatInput 会重新挂载，但流在 store 里，这里只是发起
  if (!text || isStreaming.value || !chatStore.sessionId) return
  if (stream.send(chatStore.sessionId, text)) {
    inputText.value = ''
  }
}
</script>

<template>
  <div class="chat-input-area">
    <div class="input-wrapper">
      <textarea
        v-model="inputText"
        class="chat-textarea"
        placeholder="输入问题…"
        rows="1"
        :disabled="isStreaming"
        @keydown.enter.exact.prevent="handleSend"
      ></textarea>
      <button
        class="send-btn"
        :disabled="!inputText.trim() || isStreaming"
        @click="handleSend"
      >
        {{ isStreaming ? '请稍候' : '发送' }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.chat-input-area {
  max-width: 680px;
  margin: 0 auto;
}

.input-wrapper {
  display: flex;
  gap: 12px;
  align-items: flex-end;
  background: transparent;
  border-bottom: 1px solid var(--text-primary);
  padding: 6px 0 10px;
  transition: border-color 0.15s;
}

.chat-textarea {
  flex: 1;
  border: none;
  outline: none;
  resize: none;
  font-size: 15px;
  line-height: 1.6;
  max-height: 120px;
  background: transparent;
  color: var(--text-primary);
  font-family: inherit;
}

.chat-textarea::placeholder {
  color: var(--text-placeholder);
}

.send-btn {
  border: none;
  border-radius: var(--radius-sm);
  background: var(--text-primary);
  color: var(--bg-primary);
  font-size: 12px;
  letter-spacing: 0.08em;
  padding: 8px 18px;
  cursor: pointer;
  flex-shrink: 0;
  transition: opacity 0.15s;
}

.send-btn:hover:not(:disabled) {
  opacity: 0.8;
}

.send-btn:disabled {
  background: var(--border-color);
  color: var(--text-muted);
  cursor: not-allowed;
}
</style>
