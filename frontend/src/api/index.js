/** API 调用封装 */

const BASE_URL = '/api'

// ============ 认证 ============

export async function register(data) {
  const res = await fetch(`${BASE_URL}/auth/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || '注册失败')
  }
  return res.json()
}

export async function login(data) {
  const res = await fetch(`${BASE_URL}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || '登录失败')
  }
  return res.json()
}

// ============ 基础 ============

export async function createSession(data) {
  const res = await fetch(`${BASE_URL}/session`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || '创建会话失败')
  }
  return res.json()
}

export async function getSession(sessionId) {
  const res = await fetch(`${BASE_URL}/session/${sessionId}`)
  return res.json()
}

// ============ 流式对话（核心） ============

export async function getChatHistory(sessionId) {
  const res = await fetch(`${BASE_URL}/chat/history/${sessionId}`)
  if (!res.ok) return { messages: [], resources: [] }
  return res.json()
}

export function streamChat(sessionId, message, callbacks, signal) {
  const { onThinking, onProfile, onContent, onResourceStart, onResourceDone, onPathUpdate, onDone, onError } = callbacks

  fetch(`${BASE_URL}/chat/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      session_id: sessionId,
      message,
      context: {},
    }),
    signal,
  }).then(async (response) => {
    if (!response.ok) {
      onError?.(`HTTP ${response.status}`)
      return
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      let currentEvent = ''
      for (const line of lines) {
        if (line.startsWith('event: ')) {
          currentEvent = line.slice(7).trim()
        } else if (line.startsWith('data: ')) {
          try {
            const data = JSON.parse(line.slice(6))

            switch (currentEvent) {
              case 'thinking':
                onThinking?.(data)
                break
              case 'profile':
                onProfile?.(data)
                break
              case 'content':
                onContent?.(data)
                break
              case 'resource_start':
                onResourceStart?.(data)
                break
              case 'resource_done':
                onResourceDone?.(data)
                break
              case 'path_update':
                onPathUpdate?.(data)
                break
              case 'done':
                onDone?.(data)
                break
            }
          } catch {
            // skip parse errors
          }
        }
      }
    }
  }).catch(err => {
    // 主动 abort（切换账号 / 登出）不是错误
    if (err?.name === 'AbortError') return
    onError?.(err.message)
  })
}

// ============ 画像 ============

export async function getProfile(sessionId) {
  const res = await fetch(`${BASE_URL}/profile/${sessionId}`)
  return res.json()
}

export async function getProfileHistory(sessionId, dimension) {
  const res = await fetch(`${BASE_URL}/profile/${sessionId}/history?dimension=${dimension}`)
  return res.json()
}

// 入门问卷
export async function saveQuestionnaire(data) {
  const res = await fetch(`${BASE_URL}/profile/questionnaire`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || '提交失败')
  }
  return res.json()
}

// ============ 资源 ============

export async function getResources(sessionId, params = {}) {
  // 过滤掉 undefined/null/空字符串，避免发送 type=undefined
  const clean = {}
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '') clean[k] = v
  }
  const query = new URLSearchParams(clean).toString()
  const res = await fetch(`${BASE_URL}/resources/${sessionId}${query ? '?' + query : ''}`)
  return res.json()
}

export async function getResourceDetail(sessionId, resourceId) {
  const res = await fetch(`${BASE_URL}/resources/${sessionId}/${resourceId}`)
  return res.json()
}

export async function submitFeedback(sessionId, resourceId, data) {
  const res = await fetch(`${BASE_URL}/resources/${sessionId}/${resourceId}/feedback`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  return res.json()
}

// ============ 学习路径 ============

export async function getLearningPath(sessionId) {
  const res = await fetch(`${BASE_URL}/learning-path/${sessionId}`)
  return res.json()
}

export async function getRecommendations(sessionId, count = 5) {
  const res = await fetch(`${BASE_URL}/learning-path/${sessionId}/recommendations?count=${count}`)
  return res.json()
}

export async function completeTopic(sessionId, data) {
  const res = await fetch(`${BASE_URL}/learning-path/${sessionId}/complete`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  return res.json()
}

// 练练手 — 闯关测验
export async function startPractice(sessionId, topic) {
  const res = await fetch(`${BASE_URL}/learning-path/${sessionId}/practice/start`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ topic }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || '题目生成失败')
  }
  return res.json()
}

export async function submitPractice(sessionId, data) {
  const res = await fetch(`${BASE_URL}/learning-path/${sessionId}/practice/submit`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  return res.json()
}

// ============ 评估 ============

export async function getEvaluation(sessionId, scope = 'overall') {
  const res = await fetch(`${BASE_URL}/evaluation/${sessionId}?scope=${scope}`)
  return res.json()
}

export async function getStats(sessionId) {
  const res = await fetch(`${BASE_URL}/evaluation/${sessionId}/stats`)
  return res.json()
}
