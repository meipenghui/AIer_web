import { reactive } from 'vue'

const ACCESS_TOKEN_KEY = 'aier_token'
const REFRESH_TOKEN_KEY = 'aier_refresh_token'
const USERNAME_KEY = 'aier_user'

function readStorage(key) {
  try {
    return localStorage.getItem(key) || ''
  } catch {
    return ''
  }
}

function writeStorage(key, value) {
  try {
    if (value) localStorage.setItem(key, value)
    else localStorage.removeItem(key)
  } catch {
    // localStorage 不可用时仅保留内存态
  }
}

export const session = reactive({
  accessToken: readStorage(ACCESS_TOKEN_KEY),
  refreshToken: readStorage(REFRESH_TOKEN_KEY),
  username: readStorage(USERNAME_KEY),
})

export function saveSession({ accessToken, refreshToken = '', username }) {
  session.accessToken = accessToken || ''
  session.refreshToken = refreshToken || ''
  session.username = username || ''
  writeStorage(ACCESS_TOKEN_KEY, session.accessToken)
  writeStorage(REFRESH_TOKEN_KEY, session.refreshToken)
  writeStorage(USERNAME_KEY, session.username)
}

export function updateTokens({ access_token, refresh_token }) {
  if (access_token) {
    session.accessToken = access_token
    writeStorage(ACCESS_TOKEN_KEY, access_token)
  }
  if (refresh_token) {
    session.refreshToken = refresh_token
    writeStorage(REFRESH_TOKEN_KEY, refresh_token)
  }
}

export function clearSession() {
  session.accessToken = ''
  session.refreshToken = ''
  session.username = ''
  writeStorage(ACCESS_TOKEN_KEY, '')
  writeStorage(REFRESH_TOKEN_KEY, '')
  writeStorage(USERNAME_KEY, '')
}
