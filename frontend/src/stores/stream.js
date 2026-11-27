import { defineStore } from 'pinia'
import { ref } from 'vue'
import { streamChat } from '../api'
import { useChatStore } from './chat'
import { useProfileStore } from './profile'

/**
 * 全局流式状态
 *
 * 关键点：SSE 的所有权放在 store，而不是 ChatInput 组件。
 * 组件卸载（切换页面）不会中断 fetch，回调继续按 message.id 写回 chat store，
 * 所以切页回来还能看到「已经写到一半」的内容。
 */
export const useStreamStore = defineStore('stream', () => {
  const chat = useChatStore()
  const profile = useProfileStore()

  const isStreaming = ref(false)
  const thinkingText = ref('')
  const streamContent = ref('')
  const resourceType = ref('')
  const resourceId = ref('')
  const activeMessageId = ref(null)

  // 完成信号：AppShell 监听它弹一条提示
  const finishedAt = ref(0)
  const finishedLabel = ref('')

  function _syncChatState() {
    chat.isStreaming = isStreaming.value
    chat.thinkingText = thinkingText.value
  }

  function _applyToMessage() {
    const msg = chat.findMessage(activeMessageId.value)
    if (!msg) return
    msg.content = streamContent.value
    msg.isStreaming = isStreaming.value
    if (resourceType.value) msg.resourceType = resourceType.value
  }

  function _finish(label, ok = true) {
    if (!isStreaming.value) return
    isStreaming.value = false
    thinkingText.value = ''

    const msg = chat.findMessage(activeMessageId.value)
    if (msg) {
      msg.content = streamContent.value
      msg.isStreaming = false
    }

    _syncChatState()
    finishedLabel.value = label
    finishedAt.value = Date.now()
  }

  /**
   * 发一条消息并开始接收流
   * @returns {boolean} 是否成功发起（正在生成时返回 false）
   */
  let controller = null
  let runToken = 0

  function send(sessionId, text) {
    if (isStreaming.value || !sessionId) return false

    chat.addMessage({ role: 'user', content: text })
    const placeholder = chat.addMessage({ role: 'ai', content: '', isStreaming: true })

    activeMessageId.value = placeholder.id
    streamContent.value = ''
    resourceType.value = ''
    resourceId.value = ''
    thinkingText.value = ''
    isStreaming.value = true
    _syncChatState()

    // 每次发送一个 token：切换账号/登出后，旧的 SSE 回调即使还在跑也不会再写状态
    const token = ++runToken
    const alive = () => token === runToken
    controller = new AbortController()

    streamChat(sessionId, text, {
      onThinking(data) {
        if (!alive()) return
        thinkingText.value = data.status || ''
        _syncChatState()
      },
      onProfile(data) {
        if (!alive()) return
        if (data.dimension_updated && data.field && data.value !== undefined) {
          profile.applySSEUpdate(data.dimension_updated, data.field, data.value)
        }
      },
      onContent(data) {
        if (!alive() || !data.chunk) return
        streamContent.value += data.chunk
        _applyToMessage()
      },
      onResourceStart(data) {
        if (!alive()) return
        resourceId.value = data.resource_id || ''
        resourceType.value = data.type || ''
        streamContent.value = ''
        _applyToMessage()
      },
      onResourceDone(data) {
        if (!alive()) return
        const msg = chat.findMessage(activeMessageId.value)
        if (msg) msg.metadata = data
        _finish('已生成')
      },
      onPathUpdate() {
        if (!alive()) return
        _finish('路径已更新')
      },
      onDone(data) {
        if (!alive()) return
        const msg = chat.findMessage(activeMessageId.value)
        if (msg && data) msg.metadata = data
        _finish('已完成')
      },
      onError(err) {
        if (!alive()) return
        const msg = chat.findMessage(activeMessageId.value)
        if (msg) {
          msg.content = `❌ 出错了: ${err}`
          msg.isStreaming = false
        }
        isStreaming.value = false
        thinkingText.value = ''
        _syncChatState()
        finishedLabel.value = '生成失败'
        finishedAt.value = Date.now()
      },
    }, controller.signal)

    return true
  }

  /** 登出 / 切换账号：中止当前流，作废所有回调 */
  function reset() {
    runToken++
    if (controller) {
      try { controller.abort() } catch { /* 忽略 */ }
      controller = null
    }
    isStreaming.value = false
    thinkingText.value = ''
    streamContent.value = ''
    resourceType.value = ''
    resourceId.value = ''
    activeMessageId.value = null
    _syncChatState()
  }

  return {
    isStreaming,
    thinkingText,
    streamContent,
    resourceType,
    resourceId,
    activeMessageId,
    finishedAt,
    finishedLabel,
    send,
    reset,
  }
})
