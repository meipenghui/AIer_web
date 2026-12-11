import { computed } from 'vue'
import { session, saveSession, clearSession } from '../services/session'
import { apiRequest } from '../services/http'

export function useAuth() {
  const isAuthenticated = computed(() => Boolean(session.accessToken && session.username))

  async function login(credentials) {
    const data = await apiRequest('/api/login', {
      method: 'POST',
      body: credentials,
      auth: false,
    })
    saveSession({
      accessToken: data.access_token,
      refreshToken: data.refresh_token,
      username: credentials.username,
    })
    return data
  }

  async function register(payload) {
    return apiRequest('/api/register', {
      method: 'POST',
      body: payload,
      auth: false,
    })
  }

  async function logout() {
    try {
      if (session.accessToken || session.refreshToken) {
        await apiRequest('/api/logout', { method: 'POST' })
      }
    } catch {
      // 令牌已失效或网络异常时仍然清理本地会话
    } finally {
      clearSession()
    }
  }

  async function deleteAccount() {
    const data = await apiRequest('/api/account', { method: 'DELETE' })
    clearSession()
    return data
  }

  return { session, isAuthenticated, login, register, logout, deleteAccount }
}
