// Where the server is.
//   Browser (http://localhost:8000 on the laptop, or a phone browser): the page and the API share one address, so paths stay relative.
//   Android app: the app lives inside the phone, so it needs the laptop's address. It is saved on the phone and can be changed.
import { Capacitor } from '@capacitor/core'

export const isNative = () => {
  try { return Capacitor.isNativePlatform() } catch { return false }
}

const KEY = 'nihon_server'
// baked in at build time by tools/build_apk.ps1 (the laptop's Wi-Fi address when the app was built)
const DEFAULT_SERVER = ((import.meta.env && import.meta.env.VITE_DEFAULT_SERVER) || '').trim()

export const normalizeServer = (raw) => {
  let v = String(raw || '').trim().replace(/\s+/g, '')
  if (!v) return ''
  if (!/^https?:\/\//i.test(v)) v = 'http://' + v
  try {
    const u = new URL(v)
    if (!u.hostname) return ''
    return (u.protocol + '//' + u.host).toLowerCase() // no path, no trailing slash
  } catch { return '' }
}

export const getServer = () => {
  if (!isNative()) return ''
  return normalizeServer(localStorage.getItem(KEY) || DEFAULT_SERVER)
}

export const setServer = (raw) => {
  const v = normalizeServer(raw)
  if (!v) return ''
  localStorage.setItem(KEY, v)
  return v
}

export const apiUrl = (path) => getServer() + path

// true if the server answers within a few seconds; never throws
export async function checkServer(server = getServer(), ms = 4000) {
  if (isNative() && !server) return false
  const ctl = new AbortController()
  const t = setTimeout(() => ctl.abort(), ms)
  try {
    const res = await fetch((server || '') + '/healthz', { cache: 'no-store', signal: ctl.signal })
    return res.ok
  } catch { return false } finally { clearTimeout(t) }
}
