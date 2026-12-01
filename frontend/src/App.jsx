import { useCallback, useEffect, useRef, useState } from 'react'
import { api, setAuthLostHandler, setToken, tryRefresh } from './api.js'
import Auth from './screens/Auth.jsx'
import Onboarding from './screens/Onboarding.jsx'
import Home from './screens/Home.jsx'
import Lesson from './screens/Lesson.jsx'
import Complete from './screens/Complete.jsx'
import Mascot from './components/Mascot.jsx'
import { clearSession, loadPack, loadSession, pending, requestPersistence, saveSession } from './lib/store.js'
import { ensurePack, flushQueue, isNetworkError, onSyncChange, prefetchAudio, touch } from './lib/sync.js'

const LOGGED_OUT = { phase: 'auth', user: null, level: null, plan: null, progress: null }

export default function App({ updateSW }) {
  const [state, setState] = useState({ phase: 'boot', user: null, level: null, plan: null, progress: null })
  const [result, setResult] = useState(null)
  const [online, setOnline] = useState(navigator.onLine)
  const [pendingCount, setPendingCount] = useState(0)
  const [packReady, setPackReady] = useState(false)
  const [installEvt, setInstallEvt] = useState(null)
  const [updateReady, setUpdateReady] = useState(false)
  const [offlineAuthNote, setOfflineAuthNote] = useState(false)
  const userRef = useRef(null)
  userRef.current = state.user

  // ---- housekeeping: install prompt, update prompt, connectivity, pending counter
  useEffect(() => {
    const onInstall = (e) => { e.preventDefault(); setInstallEvt(e) }
    window.addEventListener('beforeinstallprompt', onInstall)
    window.addEventListener('nihon-update', () => setUpdateReady(true))
    return () => window.removeEventListener('beforeinstallprompt', onInstall)
  }, [])

  const refreshPending = useCallback(async () => setPendingCount((await pending(userRef.current?.id)).length), [])
  useEffect(() => onSyncChange(refreshPending), [refreshPending])
  useEffect(() => { refreshPending() }, [state.user, refreshPending])

  // downloads the lesson + audio for offline use, then uploads anything waiting
  const prepareOffline = useCallback(async (level, userId) => {
    try {
      const pack = await ensurePack(level)
      setPackReady(true)
      requestPersistence()
      prefetchAudio(pack).catch(() => {})
    } catch { setPackReady(!!(await loadPack(level))) }
    const flushed = await flushQueue(userId)
    if (Object.keys(flushed).length) {
      const snap = await loadSession()
      if (snap) setState((s) => (s.user && s.user.id === userId ? { ...s, progress: snap.progress } : s))
    }
  }, [])

  // ---- sign-in state
  const enter = useCallback(async (r) => {
    if (!r.onboarded) return setState({ ...LOGGED_OUT, phase: 'onboarding', user: r.user })
    const [me, p, prog] = await Promise.all([api('/api/me'), api('/api/plan'), api('/api/progress')])
    await saveSession({ user: me.user, level: me.level, plan: p.plan, progress: prog })
    setState({ phase: 'home', user: me.user, level: me.level, plan: p.plan, progress: prog })
    prepareOffline(me.level, me.user.id)
  }, [prepareOffline])

  const bootOffline = useCallback(async () => {
    const snap = await loadSession()
    if (!snap) { setOfflineAuthNote(true); return setState(LOGGED_OUT) }
    setState({ phase: 'home', user: snap.user, level: snap.level, plan: snap.plan, progress: snap.progress })
    setPackReady(!!(await loadPack(snap.level)))
  }, [])

  useEffect(() => {
    setAuthLostHandler(() => setState(LOGGED_OUT))
    ;(async () => {
      try {
        const r = await tryRefresh()
        if (!r) return setState(LOGGED_OUT) // server reachable, but no valid login
        await enter(r)
      } catch (e) {
        if (isNetworkError(e)) await bootOffline() // no connection: start from what is stored on the phone
        else setState(LOGGED_OUT)
      }
    })()
  }, [enter, bootOffline])

  // back online: log in again silently and upload whatever was saved offline
  useEffect(() => {
    const up = async () => {
      setOnline(true)
      const uid = userRef.current?.id
      if (!uid) return
      try { if (await tryRefresh()) await flushQueue(uid) } catch { /* still flaky */ }
      const snap = await loadSession()
      if (snap) setState((s) => (s.user && s.user.id === uid ? { ...s, progress: snap.progress } : s))
    }
    const down = () => setOnline(false)
    window.addEventListener('online', up); window.addEventListener('offline', down)
    return () => { window.removeEventListener('online', up); window.removeEventListener('offline', down) }
  }, [])

  async function logout() {
    const uid = state.user?.id
    if (navigator.onLine) { try { await flushQueue(uid) } catch { /* keep queued */ } }
    const left = (await pending(uid)).length
    if (left && !window.confirm(`${left} lesson(s) have not synced yet. They stay on this phone and upload the next time you log in. Log out anyway?`)) return
    try { await api('/api/auth/logout', { method: 'POST' }) } catch { /* offline: the session simply expires */ }
    setToken(null)
    await clearSession() // the learner's snapshot goes; lesson packs and audio are not personal and stay for offline use
    setPackReady(false)
    setState(LOGGED_OUT)
  }

  const go = (phase) => setState((s) => ({ ...s, phase }))
  const install = async () => { if (!installEvt) return; installEvt.prompt(); await installEvt.userChoice; setInstallEvt(null) }

  let screen
  if (state.phase === 'boot') screen = <div className="app center" style={{ justifyContent: 'center' }}><Mascot mood="think" /></div>
  else if (state.phase === 'auth')
    screen = <Auth offline={!online || offlineAuthNote} install={installEvt} onInstall={install} onAuthed={(r) => { setOfflineAuthNote(false); setToken(r.access_token); enter(r).catch(() => setState(LOGGED_OUT)) }} />
  else if (state.phase === 'onboarding')
    screen = <Onboarding user={state.user} onDone={async (plan, level) => {
      const prog = await api('/api/progress').catch(() => null)
      await saveSession({ user: state.user, level, plan, progress: prog })
      setState({ ...state, phase: 'home', plan, level, progress: prog })
      prepareOffline(level, state.user.id)
    }} />
  else if (state.phase === 'lesson')
    screen = <Lesson level={state.level} user={state.user} progress={state.progress} online={online}
      onExit={async () => { const s = await loadSession(); setState((x) => ({ ...x, phase: 'home', progress: s ? s.progress : x.progress })) }}
      onFinished={async (r) => { const s = await loadSession(); setResult(r); setState((x) => ({ ...x, phase: 'complete', progress: s ? s.progress : x.progress })) }} />
  else if (state.phase === 'complete')
    screen = <Complete result={result} level={state.level} onDone={() => go('home')} />
  else
    screen = <Home user={state.user} level={state.level} plan={state.plan} progress={state.progress} online={online} pendingCount={pendingCount}
      packReady={packReady} install={installEvt} onInstall={install} onLogout={logout} onStart={() => go('lesson')} />

  return (
    <>
      {updateReady && (
        <div className="update-bar" role="status">
          A new version of NIHON is ready.
          <button onClick={() => updateSW && updateSW(true)}>Update</button>
        </div>
      )}
      {screen}
    </>
  )
}
