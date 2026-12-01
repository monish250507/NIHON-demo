// Keeps the phone and the server in step: download the lesson pack, pre-fetch audio, upload finished attempts.
import { api, apiBlob } from '../api.js'
import { clipKeys, dequeue, loadPack, pending, saveClip, savePack, loadSession, saveSession } from './store.js'

const clipKey = (text, slow) => `${text}|${slow ? 1 : 0}`
export const isNetworkError = (e) => !e.status // fetch() itself failed: offline, server down, DNS...

const listeners = new Set()
export const onSyncChange = (fn) => { listeners.add(fn); return () => listeners.delete(fn) }
const notify = () => listeners.forEach((f) => f())
export const touch = notify // call after changing the queue so banners update

// ---------------------------------------------------------------- lesson pack
export async function ensurePack(level, { force = false } = {}) {
  const have = await loadPack(level)
  if (have && !force && !navigator.onLine) return have
  try {
    const fresh = await api(`/api/pack/${level}`)
    if (!have || have.version !== fresh.version) await savePack(level, fresh)
    return fresh
  } catch (e) {
    if (have) return have // offline or server down: use what we stored
    throw e
  }
}

// downloads every clip of the lesson once, a few at a time, so lessons can be heard offline
let prefetching = false
export async function prefetchAudio(pack, onProgress) {
  if (prefetching || !pack) return
  prefetching = true
  try {
    const have = await clipKeys()
    const todo = pack.audio.filter((c) => !have.has(clipKey(c.text, c.slow)))
    let done = 0
    const worker = async () => {
      while (todo.length) {
        const c = todo.shift()
        try {
          const blob = await apiBlob(`/api/tts?text=${encodeURIComponent(c.text)}&slow=${c.slow}`)
          await saveClip(clipKey(c.text, c.slow), blob)
        } catch (e) {
          if (e.status === 429 || e.status === 503 || !e.status) { todo.length = 0; break } // stop quietly; try again next time
        }
        onProgress && onProgress(++done)
      }
    }
    await Promise.all([worker(), worker(), worker()])
  } finally { prefetching = false; notify() }
}

// ---------------------------------------------------------------- attempts
let flushing = null

// Uploads this learner's finished attempts. Returns the server's results (by client id) for what was accepted.
export function flushQueue(userId) {
  if (flushing) return flushing
  flushing = (async () => {
    const out = {}
    try {
      const items = await pending(userId)
      for (let i = 0; i < items.length; i += 20) {
        const batch = items.slice(i, i + 20)
        const body = { attempts: batch.map(({ client_id, level, started_at, finished_at, answers }) => ({ client_id, level, started_at, finished_at, answers })) }
        const { results } = await api('/api/sync/attempts', { method: 'POST', body })
        for (const r of results) {
          out[r.client_id] = r
          await dequeue(r.client_id) // accepted or rejected: either way the server has decided, so stop retrying
        }
      }
      if (items.length) await refreshProgress()
    } catch { /* offline or session expired: everything stays queued */ }
    finally { flushing = null; notify() }
    return out
  })()
  return flushing
}

// pulls the authoritative streak and XP from the server into the on-device snapshot
export async function refreshProgress() {
  const progress = await api('/api/progress')
  const snap = await loadSession()
  if (snap) await saveSession({ ...snap, progress })
  return progress
}
