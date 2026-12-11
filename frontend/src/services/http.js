import { session, clearSession, updateTokens } from './session'

export class ApiError extends Error {
  constructor(message, status = 0, data = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.data = data
  }
}

let refreshPromise = null

async function readJson(response) {
  try {
    return await response.json()
  } catch {
    return {}
  }
}

function buildHeaders({ body, auth, headers = {} }) {
  const merged = { ...headers }
  if (body !== null && body !== undefined) merged['Content-Type'] = 'application/json'
  if (auth && session.accessToken) merged.Authorization = `Bearer ${session.accessToken}`
  return merged
}

async function refreshAccessToken() {
  if (!session.refreshToken) {
    clearSession()
    throw new ApiError('登录已过期，请重新登录', 401)
  }

  if (!refreshPromise) {
    refreshPromise = (async () => {
      const response = await fetch('/api/refresh_token', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: session.refreshToken }),
      })
      const data = await readJson(response)
      if (!response.ok) {
        clearSession()
        throw new ApiError(data.detail || '登录已过期，请重新登录', response.status, data)
      }
      updateTokens(data)
      return data.access_token
    })().finally(() => {
      refreshPromise = null
    })
  }

  return refreshPromise
}

export async function apiRequest(
  path,
  { method = 'GET', body = null, auth = true, headers = {}, signal, retryOnAuth = true } = {},
) {
  const response = await fetch(path, {
    method,
    headers: buildHeaders({ body, auth, headers }),
    body: body === null || body === undefined ? null : JSON.stringify(body),
    signal,
  })

  if (auth && (response.status === 401 || response.status === 403)) {
    if (retryOnAuth && session.refreshToken) {
      await refreshAccessToken()
      return apiRequest(path, { method, body, auth, headers, signal, retryOnAuth: false })
    }
    clearSession()
    throw new ApiError('登录已过期，请重新登录', response.status)
  }

  const data = await readJson(response)
  if (!response.ok || data.error) {
    throw new ApiError(data.detail || data.error || `请求失败（${response.status}）`, response.status, data)
  }
  return data
}

export async function apiStream(
  path,
  { method = 'POST', body = null, headers = {}, signal, retryOnAuth = true } = {},
) {
  const response = await fetch(path, {
    method,
    headers: buildHeaders({ body, auth: true, headers }),
    body: body === null || body === undefined ? null : JSON.stringify(body),
    signal,
  })

  if (response.status === 401 || response.status === 403) {
    if (retryOnAuth && session.refreshToken) {
      await refreshAccessToken()
      return apiStream(path, { method, body, headers, signal, retryOnAuth: false })
    }
    clearSession()
    throw new ApiError('登录已过期，请重新登录', response.status)
  }

  if (!response.ok) {
    const data = await readJson(response)
    throw new ApiError(data.detail || `请求失败（${response.status}）`, response.status, data)
  }

  return response
}
