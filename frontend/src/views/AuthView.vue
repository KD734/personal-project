<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useChatStore } from '../stores/chat'
import { useProfileStore } from '../stores/profile'
import { useStreamStore } from '../stores/stream'
import { register, login, createSession, getProfile } from '../api'

const router = useRouter()
const chatStore = useChatStore()
const profileStore = useProfileStore()
const stream = useStreamStore()

const mode = ref('login') // 'login' | 'register'
const form = ref({ username: '', password: '', display_name: '' })
const error = ref('')
const loading = ref(false)

const steps = [
  { num: '01', title: '画像', desc: '先知道你在哪一页' },
  { num: '02', title: '讲解', desc: '讲到你点头为止' },
  { num: '03', title: '练习', desc: '错了就翻回去，再讲一遍' },
  { num: '04', title: '路径', desc: '读完一章，下一页自己翻开' },
]

onMounted(() => {
  if (chatStore.userId) {
    router.replace('/')
  }
})

async function submit() {
  error.value = ''

  if (!form.value.username || !form.value.password) {
    error.value = '请填写用户名和密码'
    return
  }
  if (mode.value === 'register' && form.value.password.length < 6) {
    error.value = '密码长度至少6位'
    return
  }

  loading.value = true
  try {
    let res
    if (mode.value === 'register') {
      res = await register({
        username: form.value.username,
        password: form.value.password,
        display_name: form.value.display_name,
      })
    } else {
      res = await login({
        username: form.value.username,
        password: form.value.password,
      })
    }

    // 切换账号：先掐断上一个用户的流、清空对话，避免生成结果串到新账号
    stream.reset()
    chatStore.logout()

    chatStore.setUser(res.user_id, res.display_name || res.username)

    // Create or resume session
    const sessionRes = await createSession({
      user_id: res.user_id,
      course: 'Python程序设计',
    })
    chatStore.setSession(sessionRes.session_id)
    chatStore.addMessage({ role: 'ai', content: sessionRes.greeting })

    // Load profile
    try {
      const profileData = await getProfile(sessionRes.session_id)
      profileStore.updateProfile(profileData)
    } catch {}

    // 注册后先进问卷，登录直接进主页
    router.replace(mode.value === 'register' ? '/onboarding' : '/')
  } catch (err) {
    error.value = err.message || '操作失败，请重试'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="auth-page">
    <!-- 左页：这本书是什么 -->
    <section class="book-side">
      <div class="book-inner">
        <div class="eyebrow">一页 · Python 程序设计</div>
        <h1>把一门课，<br />读成你自己的书。</h1>
        <p class="lede">
          先听听你在哪儿起步，再把同一门课，写成你读得顺、练得动的那一本。
        </p>

        <ol class="steps">
          <li v-for="s in steps" :key="s.num">
            <span class="step-num">{{ s.num }}</span>
            <span class="step-title">{{ s.title }}</span>
            <span class="step-desc">{{ s.desc }}</span>
          </li>
        </ol>

        <div class="sample">
          <div class="sample-head">
            <span class="sample-tag">第一章 · 试读</span>
            <span class="sample-title">列表是什么</span>
          </div>
          <p class="sample-body">
            列表像一排带编号的盒子。你可以往里放东西、换顺序，也可以只取其中几个。
          </p>
          <p class="sample-cite">参考1 · 教材《第5章 组合数据类型》幻灯片 41~49</p>
          <div class="sample-quiz">
            <span class="quiz-label">试一道</span>
            <span class="quiz-q">for i in range(3) 会打印几次？</span>
            <span class="quiz-opt">A　3 次</span>
            <span class="quiz-opt">B　4 次</span>
          </div>
        </div>

        <p class="stats">书里已经有 51 个知识点、206 道题，和 214 条排好的路。</p>
      </div>
    </section>

    <!-- 右页：表单 -->
    <section class="form-side">
      <form class="auth-card" @submit.prevent="submit">
        <h2>{{ mode === 'login' ? '欢迎回来' : '写一本新的' }}</h2>
        <p class="form-sub">
          {{ mode === 'login' ? '上次读到哪儿，回来接着读。' : '先问你三个问题，再动笔。' }}
        </p>

        <label class="field">
          <span class="field-label">用户名</span>
          <input
            v-model="form.username"
            type="text"
            placeholder="你的用户名"
            autocomplete="username"
            :disabled="loading"
          />
        </label>

        <label class="field">
          <span class="field-label">密码</span>
          <input
            v-model="form.password"
            type="password"
            placeholder="至少 6 位"
            autocomplete="current-password"
            :disabled="loading"
          />
        </label>

        <label v-if="mode === 'register'" class="field">
          <span class="field-label">昵称（选填）</span>
          <input
            v-model="form.display_name"
            type="text"
            placeholder="想让我怎么称呼你"
            :disabled="loading"
          />
        </label>

        <p v-if="error" class="error-msg">{{ error }}</p>

        <button type="submit" class="submit-btn" :disabled="loading">
          {{ loading ? '请稍候…' : (mode === 'login' ? '继续读' : '开始写') }}
        </button>

        <button
          type="button"
          class="link-btn"
          @click="mode = mode === 'login' ? 'register' : 'login'; error = ''"
        >
          {{ mode === 'login' ? '还没有账号？创建一本' : '已经有账号？接着读' }}
        </button>
      </form>
    </section>
  </div>
</template>

<style scoped>
.auth-page {
  display: flex;
  min-height: 100vh;
  background: var(--bg-main);
}

/* ── 左页 ── */
.book-side {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: clamp(32px, 6vw, 96px);
  position: relative;
}

/* 书脊：载入时自上而下画出来，只播一次 */
.book-side::after {
  content: '';
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 1px;
  background: var(--border-color);
  transform-origin: top center;
  animation: spine-draw 900ms var(--ease-out) both;
}

@keyframes spine-draw {
  from { transform: scaleY(0); }
  to { transform: scaleY(1); }
}

.book-inner {
  width: 100%;
  max-width: 560px;
}

.book-inner h1 {
  font-family: "Songti SC", "Noto Serif SC", "Source Han Serif SC", SimSun, Georgia, serif;
  font-size: clamp(32px, 3.6vw, 44px);
  line-height: 1.3;
  letter-spacing: -0.02em;
  margin: 14px 0 18px;
  color: var(--text-primary);
}

.lede {
  max-width: 40ch;
  font-size: 14px;
  line-height: 1.9;
  color: var(--text-secondary);
}

/* 四步机制 */
.steps {
  list-style: none;
  margin: 40px 0 0;
  padding: 0;
  border-top: 1px solid var(--border-color);
}

.steps li {
  display: grid;
  grid-template-columns: 30px 52px 1fr;
  align-items: baseline;
  padding: 11px 0;
  border-bottom: 1px solid var(--border-color);
}

.step-num {
  font-size: 10px;
  letter-spacing: 0.08em;
  color: var(--text-placeholder);
  font-variant-numeric: tabular-nums;
}

.step-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-primary);
}

.step-desc {
  font-size: 12px;
  color: var(--text-muted);
}

/* 示例页 */
.sample {
  margin-top: 36px;
  max-width: 460px;
  padding: 18px 20px 16px;
  background: #fffdf8;
  border: 1px solid var(--border-color);
  box-shadow: 0 12px 30px -28px rgba(0, 0, 0, 0.5);
}

.sample-head {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-bottom: 10px;
}

.sample-tag {
  font-size: 10px;
  letter-spacing: 0.14em;
  color: var(--text-placeholder);
}

.sample-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-primary);
}

.sample-body {
  font-size: 13px;
  line-height: 1.85;
  color: var(--text-secondary);
}

.sample-cite {
  margin-top: 8px;
  font-size: 11px;
  color: var(--text-placeholder);
}

.sample-quiz {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 10px;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--border-color);
  font-size: 12px;
}

.quiz-label {
  color: var(--accent-color);
  letter-spacing: 0.08em;
}

.quiz-q {
  color: var(--text-primary);
}

.quiz-opt {
  color: var(--text-muted);
}

.stats {
  margin-top: 32px;
  font-size: 11px;
  letter-spacing: 0.08em;
  color: var(--text-placeholder);
}

/* ── 右页 ── */
.form-side {
  width: 400px;
  flex: none;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px clamp(24px, 4vw, 56px);
}

.auth-card {
  width: 100%;
  max-width: 300px;
  display: flex;
  flex-direction: column;
  animation: form-rise 260ms var(--ease-out) both;
}

@keyframes form-rise {
  from { opacity: 0; transform: translateY(6px); }
  to { opacity: 1; transform: none; }
}

.auth-card h2 {
  font-family: "Songti SC", "Noto Serif SC", "Source Han Serif SC", SimSun, Georgia, serif;
  font-size: 24px;
  font-weight: 700;
  letter-spacing: -0.01em;
  margin: 0 0 6px;
  color: var(--text-primary);
}

.form-sub {
  margin: 0 0 26px;
  font-size: 12px;
  color: var(--text-muted);
}

.field {
  display: block;
  margin-bottom: 18px;
}

.field-label {
  display: block;
  margin-bottom: 6px;
  font-size: 11px;
  letter-spacing: 0.08em;
  color: var(--text-muted);
}

.field input {
  width: 100%;
  padding: 7px 0;
  border: none;
  border-bottom: 1px solid var(--border-color);
  border-radius: 0;
  background: transparent;
  font-family: inherit;
  font-size: 14px;
  color: var(--text-primary);
  outline: none;
  transition: border-color var(--dur-fast);
}

.field input::placeholder {
  color: var(--text-placeholder);
}

.field input:focus {
  border-bottom-color: var(--accent-color);
}

.field input:disabled {
  opacity: 0.6;
}

.error-msg {
  color: var(--error-color);
  font-size: 12px;
  margin: 0 0 14px;
}

.submit-btn {
  margin-top: 6px;
  padding: 11px;
  background: var(--text-primary);
  color: var(--bg-main);
  border: none;
  border-radius: 999px;
  font-family: inherit;
  font-size: 13px;
  letter-spacing: 0.1em;
  cursor: pointer;
  transition: opacity var(--dur-fast);
}

.submit-btn:hover:not(:disabled) {
  opacity: 0.86;
}

.submit-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.link-btn {
  margin-top: 14px;
  background: none;
  border: none;
  color: var(--text-muted);
  font-family: inherit;
  font-size: 12px;
  cursor: pointer;
  padding: 4px 0;
  text-align: left;
}

.link-btn:hover {
  color: var(--text-primary);
}

/* ── 窄屏：只留一句话和表单 ── */
@media (max-width: 900px) {
  .auth-page {
    flex-direction: column;
  }

  .book-side {
    flex: none;
    align-items: flex-start;
    justify-content: flex-start;
    padding: 48px 24px 0;
  }

  .book-side::after {
    display: none;
  }

  .book-inner h1 {
    font-size: 28px;
  }

  .lede {
    font-size: 13px;
  }

  .steps,
  .sample,
  .stats {
    display: none;
  }

  .form-side {
    width: 100%;
    flex: none;
    align-items: flex-start;
    justify-content: flex-start;
    padding: 28px 24px 48px;
  }

  .auth-card {
    max-width: 340px;
    margin: 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .book-side::after,
  .auth-card {
    animation: none;
  }
}
</style>
