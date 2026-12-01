// On-device storage (IndexedDB). Falls back to memory if the browser blocks it (for example some private modes).
//
//   kv     : "session" -> snapshot of the signed-in learner (user, level, plan, progress) for offline start-up
//   packs  : level -> the lesson pack (exercises + answer keys + vocabulary)
//   queue  : client attempt id -> finished attempt waiting to be synced
//   audio  : "text|slow" -> mp3 blob

const STORES = ['kv', 'packs', 'queue', 'audio']
const mem = Object.fromEntries(STORES.map((s) => [s, new Map()]))
let dbp = null
let broken = typeof indexedDB === 'undefined'

function open() {
  return new Promise((resolve, reject) => {
    const r = indexedDB.open('nihon', 1)
    r.onupgradeneeded = () => STORES.forEach((s) => r.result.createObjectStore(s))
    r.onsuccess = () => resolve(r.result)
    r.onerror = () => reject(r.error)
    r.onblocked = () => reject(new Error('blocked'))
  })
}

async function run(store, mode, fn) {
  if (broken) return fallback(store, mode, fn)
  try {
    dbp = dbp || open()
    const db = await dbp
    return await new Promise((resolve, reject) => {
      const t = db.transaction(store, mode)
      const req = fn(t.objectStore(store))
      t.oncomplete = () => resolve(req ? req.result : undefined)
      t.onerror = () => reject(t.error)
      t.onabort = () => reject(t.error)
    })
  } catch {
    broken = true
    return fallback(store, mode, fn)
  }
}

// tiny in-memory object store with the same four methods the code below uses
function fallback(store, _mode, fn) {
  const m = mem[store]
  let result
  fn({
    get: (k) => { result = m.get(k); return { get result() { return result } } },
    put: (v, k) => { m.set(k, v) },
    delete: (k) => { m.delete(k) },
    getAllKeys: () => { result = [...m.keys()]; return { get result() { return result } } },
    getAll: () => { result = [...m.values()]; return { get result() { return result } } },
    clear: () => { m.clear() },
  })
  return Promise.resolve(result)
}

export const get = (s, k) => run(s, 'readonly', (st) => st.get(k))
export const set = (s, k, v) => run(s, 'readwrite', (st) => st.put(v, k))
export const del = (s, k) => run(s, 'readwrite', (st) => st.delete(k))
export const keys = (s) => run(s, 'readonly', (st) => st.getAllKeys())
export const all = (s) => run(s, 'readonly', (st) => st.getAll())
export const clear = (s) => run(s, 'readwrite', (st) => st.clear())

// ---- session snapshot
export const saveSession = (snap) => set('kv', 'session', { ...snap, savedAt: Date.now() })
export const loadSession = () => get('kv', 'session')
export const clearSession = () => del('kv', 'session')

// ---- lesson packs
export const savePack = (level, pack) => set('packs', level, pack)
export const loadPack = (level) => get('packs', level)

// ---- attempts waiting to sync (tagged with the user, so one phone can hold several learners safely)
export const enqueue = (item) => set('queue', item.client_id, item)
export const dequeue = (id) => del('queue', id)
export async function pending(userId) {
  const rows = (await all('queue')) || []
  return rows.filter((r) => !userId || r.userId === userId).sort((a, b) => a.finished_at.localeCompare(b.finished_at))
}

// ---- audio clips
export const saveClip = (key, blob) => set('audio', key, blob)
export const loadClip = (key) => get('audio', key)
export const clipKeys = async () => new Set((await keys('audio')) || [])

// ---- storage info
export async function usage() {
  try {
    const e = await navigator.storage.estimate()
    return { used: e.usage || 0, quota: e.quota || 0 }
  } catch { return { used: 0, quota: 0 } }
}
export async function requestPersistence() {
  try { return navigator.storage && navigator.storage.persist ? await navigator.storage.persist() : false } catch { return false }
}
