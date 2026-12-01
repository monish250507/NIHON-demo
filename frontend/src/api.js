// Access token lives in memory only (not localStorage); the refresh token is an httpOnly cookie.
let accessToken = null
let onAuthLost = () => {}

export const setAuthLostHandler = (fn) => { onAuthLost = fn }
export const setToken = (t) => { accessToken = t }

async function raw(path, { method = 'GET', body, headers = {} } = {}) {
  const res = await fetch(path, {
    method,
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      'X-Requested-With': 'nihon',
      ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
      ...headers,
    },
    body: body ? JSON.stringify(body) : undefined,
  })
  let data = null
  try { data = await res.json() } catch { /* empty body */ }
  return { res, data }
}

export async function tryRefresh() {
  const { res, data } = await raw('/api/auth/refresh', { method: 'POST' })
  if (!res.ok) { accessToken = null; return null }
  accessToken = data.access_token
  return data
}

export async function api(path, opts) {
  let { res, data } = await raw(path, opts)
  if (res.status === 401 && !path.startsWith('/api/auth/')) {
    if (await tryRefresh()) ({ res, data } = await raw(path, opts))
    else { onAuthLost(); }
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
  const go = () => fetch(path, { credentials: 'include', headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {} })
  let res = await go()
  if (res.status === 401 && (await tryRefresh())) res = await go()
  if (!res.ok) { const e = new Error('audio_failed'); e.status = res.status; throw e }
  return res.blob()
}

export const tz =() => Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'
