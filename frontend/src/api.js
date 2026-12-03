// Access token lives in memory only (not localStorage).
// Browser: the refresh token is an httpOnly cookie. Android app: it cannot use our cookie (different origin),
// so the server hands it the refresh token and the app keeps it in its private storage.
import { apiUrl, isNative } from './lib/config.js'

let accessToken = null
let onAuthLost = () => {}
const RT = 'nihon_rt'

// A request that gets no answer must fail, not hang: with the laptop switched off, a phone would otherwise wait
// for minutes on a blank loading screen. Writing a plan or a chat reply can legitimately take a while.
const SHORT_MS = 10000
const LONG_MS = 45000
const timeoutFor = (path) => (path.startsWith('/api/onboarding') || path.startsWith('/api/chat') || path.startsWith('/api/tts') ? LONG_MS : SHORT_MS)

async function fetchWithTimeout(url, init, ms) {
  const ctl = new AbortController()
  const t = setTimeout(() => ctl.abort(), ms)
  try { return await fetch(url, { ...init, signal: ctl.signal }) } finally { clearTimeout(t) }
}

export const setAuthLostHandler = (fn) => { onAuthLost = fn }
export const setToken = (t) => { accessToken = t }

// call with a login / register / guest / refresh response
export function setSession(r) {
  accessToken = r.access_token
  if (isNative() && r.refresh_token) localStorage.setItem(RT, r.refresh_token)
}
export function clearSession() {
  accessToken = null
  localStorage.removeItem(RT)
}

const baseHeaders = () => ({
  'X-Requested-With': 'nihon',
  ...(isNative() ? { 'X-Client': 'native' } : {}),
  ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
})

async function raw(path, { method = 'GET', body, headers = {} } = {}) {
  const res = await fetchWithTimeout(apiUrl(path), {
    method,
    credentials: isNative() ? 'omit' : 'include',
    headers: { 'Content-Type': 'application/json', ...baseHeaders(), ...headers },
    body: body ? JSON.stringify(body) : undefined,
  }, timeoutFor(path))
  let data = null
  try { data = await res.json() } catch { /* empty body */ }
  return { res, data }
}

export async function tryRefresh() {
  const extra = isNative() ? { 'X-Refresh-Token': localStorage.getItem(RT) || '' } : {}
  if (isNative() && !extra['X-Refresh-Token']) { accessToken = null; return null } // never logged in on this phone
  const { res, data } = await raw('/api/auth/refresh', { method: 'POST', headers: extra })
  if (!res.ok) {
    accessToken = null
    if (isNative() && (res.status === 401 || res.status === 403)) localStorage.removeItem(RT)
    return null
  }
  setSession(data)
  return data
}

export async function api(path, opts) {
  let { res, data } = await raw(path, opts)
  if (res.status === 401 && !path.startsWith('/api/auth/')) {
    if (await tryRefresh()) ({ res, data } = await raw(path, opts))
    else { onAuthLost() }
  }
  if (!res.ok) {
    const err = new Error((data && (typeof data.detail === 'string' ? data.detail : 'request_failed')) || 'request_failed')
    err.status = res.status
    throw err
  }
  return data
}

// Fetch binary data (audio) with the same login + refresh handling as api().
export async function apiBlob(path) {
  const go = () => fetchWithTimeout(apiUrl(path), { credentials: isNative() ? 'omit' : 'include', headers: baseHeaders() }, timeoutFor(path))
  let res = await go()
  if (res.status === 401 && (await tryRefresh())) res = await go()
  if (!res.ok) { const e = new Error('audio_failed'); e.status = res.status; throw e }
  return res.blob()
}

export const tz = () => Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'
