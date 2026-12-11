<script setup>
import { reactive, ref } from 'vue'
import { useAuth } from '../composables/useAuth'
import { showToast } from '../composables/useToast'

const { login, register } = useAuth()
const tab = ref('login')
const loading = ref(false)
const loginForm = reactive({ username: '', password: '' })
const registerForm = reactive({ username: '', password: '', age: '' })

function switchTab(next) {
  tab.value = next
}

async function doLogin() {
  if (loading.value) return
  const username = loginForm.username.trim()
  if (!username || !loginForm.password) {
    showToast('请输入用户名和密码', 'err')
    return
  }

  loading.value = true
  try {
    await login({ username, password: loginForm.password })
    showToast('登录成功', 'ok')
  } catch (error) {
    showToast(error.message, 'err')
  } finally {
    loading.value = false
  }
}

async function doRegister() {
  if (loading.value) return
  const username = registerForm.username.trim()
  const age = Number.parseInt(registerForm.age, 10)
  if (!username || !registerForm.password || !Number.isInteger(age)) {
    showToast('请完整填写用户名、密码和年龄', 'err')
    return
  }

  loading.value = true
  try {
    const data = await register({ username, password: registerForm.password, age })
    showToast(data.msg || '注册成功，请登录', 'ok')
    loginForm.username = username
    tab.value = 'login'
  } catch (error) {
    showToast(error.message, 'err')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="auth-page">
    <div class="auth-orb auth-orb-one"></div>
    <div class="auth-orb auth-orb-two"></div>
    <div class="auth-grid"></div>

    <section id="auth-view" class="auth-card">
      <div class="auth-brand">
        <div class="auth-logo">⚡</div>
        <div>
          <h1>AIer</h1>
          <div class="sub">智能编程中枢 · Coding Agent</div>
        </div>
      </div>

      <div class="auth-tagline">
        让 Agent 在你的项目里思考、执行与协作。
      </div>

      <div class="tabs auth-tabs">
        <div :class="{ active: tab === 'login' }" @click="switchTab('login')">登录</div>
        <div :class="{ active: tab === 'register' }" @click="switchTab('register')">注册</div>
      </div>

      <form v-if="tab === 'login'" class="auth-form" @submit.prevent="doLogin">
        <label>用户名</label>
        <div class="auth-input-wrap">
          <span class="auth-input-icon">👤</span>
          <input v-model="loginForm.username" placeholder="请输入用户名" autocomplete="username" />
        </div>

        <label>密码</label>
        <div class="auth-input-wrap">
          <span class="auth-input-icon">🔒</span>
          <input
            v-model="loginForm.password"
            type="password"
            placeholder="请输入密码"
            autocomplete="current-password"
          />
        </div>

        <button class="auth-submit" type="submit" :disabled="loading">
          {{ loading ? '登录中…' : '进入 AIer' }}
        </button>
      </form>

      <form v-else class="auth-form" @submit.prevent="doRegister">
        <label>用户名</label>
        <div class="auth-input-wrap">
          <span class="auth-input-icon">👤</span>
          <input v-model="registerForm.username" placeholder="请输入用户名" autocomplete="username" />
        </div>

        <label>密码</label>
        <div class="auth-input-wrap">
          <span class="auth-input-icon">🔒</span>
          <input
            v-model="registerForm.password"
            type="password"
            placeholder="请输入密码"
            autocomplete="new-password"
          />
        </div>

        <label>年龄</label>
        <div class="auth-input-wrap">
          <span class="auth-input-icon">🎂</span>
          <input v-model="registerForm.age" type="number" placeholder="请输入年龄" min="0" />
        </div>

        <button class="auth-submit" type="submit" :disabled="loading">
          {{ loading ? '注册中…' : '创建账号' }}
        </button>
      </form>

      <div class="auth-footer">
        安全令牌 · 多模型配置 · SSE 流式协作
      </div>
    </section>
  </div>
</template>
