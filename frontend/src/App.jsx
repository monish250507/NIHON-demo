import { useCallback, useEffect, useRef, useState } from 'react'
import { api, clearSession, setAuthLostHandler, setSession, tryRefresh } from './api.js'
import Auth from './screens/Auth.jsx'
import Onboarding from './screens/Onboarding.jsx'
import Home from './screens/Home.jsx'
import Lesson from './screens/Lesson.jsx'
import Complete from './screens/Complete.jsx'
import Mascot from './components/Mascot.jsx'
import { checkServer } from './lib/config.js'
import { clearSession as clearSnapshot, loadPack, loadSession, pending, requestPersistence, saveSession } from './lib/store.js'
import { ensurePack, flushQueue, isNetworkError, onSyncChange, prefetchAudio } from './lib/sync.js'

const LOGGED_OUT = { phase: 'auth', user: null, level: null, plan: null, progress: null }

export default function App({ updateSW }) {
  const [state, setState] = useState({ phase: 'boot', user: null, level: null, plan: null, progress: null })
  const [result, setResult] = useState(null)
  const [navOnline, setNavOnline] = useState(navigator.onLine)
  const [serverOk, setServerOk] = useState(true) // can we actually reach the laptop? (Wi-Fi up is not enough)
  const [pendingCount, setPendingCount] = useState(0)
  const [packReady, setPackReady] = useState(false)
  const [installEvt, setInstallEvt] = useState(null)
  const [updateReady, setUpdateReady] = useState(false)
  const userRef = useRef(null)
  userRef.current = state.user
  const online = navOnline && serverOk

  // ---- housekeeping: install prompt, update prompt, pending counter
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
    if (!snap) return setState(LOGGED_OUT)
    setState({ phase: 'home', user: snap.user, level: snap.level, plan: snap.plan, progress: snap.progress })
    setPackReady(!!(await loadPack(snap.level)))
  }, [])

  const boot = useCallback(async () => {
    try {
      // Is the laptop there at all? Answer in a few seconds instead of waiting on a slow login request.
      if (!(await checkServer())) { setServerOk(false); await bootOffline(); return }
      const r = await tryRefresh()
      setServerOk(true)
      if (!r) return setState(LOGGED_OUT) // server reachable (or never logged in), but no valid login
      await enter(r)
    } catch (e) {
      if (isNetworkError(e)) { setServerOk(false); await bootOffline() } // laptop not reachable: start from what is on the phone
      else setState(LOGGED_OUT)
    }
  }, [enter, bootOffline])

  useEffect(() => {
    setAuthLostHandler(() => setState(LOGGED_OUT))
    boot()
  }, [boot])

  // ---- can we reach the laptop? checked now, every 15 s, and whenever the app comes back to the front
  const ping = useCallback(async () => { const ok = await checkServer(); setServerOk(ok); return ok }, [])
  useEffect(() => {
    ping()
    const t = setInterval(ping, 15000)
    const vis = () => document.visibilityState === 'visible' && ping()
    const up = () => { setNavOnline(true); ping() }
    const down = () => setNavOnline(false)
    document.addEventListener('visibilitychange', vis)
    window.addEventListener('online', up); window.addEventListener('offline', down)
    return () => { clearInterval(t); document.removeEventListener('visibilitychange', vis); window.removeEventListener('online', up); window.removeEventListener('offline', down) }
  }, [ping])

  // back in reach: log in again silently and upload whatever was saved while away
  const wasOnline = useRef(true)
  useEffect(() => {
    const uid = userRef.current?.id
    if (online && !wasOnline.current && uid) {
      ;(async () => {
        try { if (await tryRefresh()) await flushQueue(uid) } catch { /* still flaky */ }
        const snap = await loadSession()
        if (snap) setState((s) => (s.user && s.user.id === uid ? { ...s, progress: snap.progress } : s))
      })()
    }
    wasOnline.current = online
  }, [online])

  // "Try again" button: check the laptop, then start up again from the top
  const retry = useCallback(async () => { if (await ping()) { setState((s) => ({ ...s, phase: 'boot' })); boot() } }, [ping, boot])

  async function logout() {
    const u = state.user
    if (u?.is_guest && !window.confirm('You are using a guest account. Guests cannot log back in, so you would lose your streak and progress.\n\nTap Cancel, then choose "Save your account" first. Log out anyway?')) return
    if (online) { try { await flushQueue(u?.id) } catch { /* keep queued */ } }
    const left = (await pending(u?.id)).length
    if (left && !window.confirm(`${left} lesson(s) have not synced yet. They stay on this phone and upload the next time you log in. Log out anyway?`)) return
    try { await api('/api/auth/logout', { method: 'POST' }) } catch { /* unreachable: the session simply expires */ }
    clearSession()
    await clearSnapshot() // the learner's snapshot goes; lesson packs and audio are not personal and stay for offline use
    setPackReady(false)
    setState(LOGGED_OUT)
  }

  async function guestUpgraded(user) {
    const snap = await loadSession()
    if (snap) await saveSession({ ...snap, user })
    setState((s) => ({ ...s, user }))
  }

  const go = (phase) => setState((s) => ({ ...s, phase }))
  const install = async () => { if (!installEvt) return; installEvt.prompt(); await installEvt.userChoice; setInstallEvt(null) }

  let screen
  if (state.phase === 'boot') screen = <div className="app center" style={{ justifyContent: 'center' }}><Mascot mood="think" /></div>
  else if (state.phase === 'auth')
    screen = <Auth offline={!online} onRetry={retry} install={installEvt} onInstall={install}
      onAuthed={(r) => { setSession(r); setServerOk(true); enter(r).catch(() => setState(LOGGED_OUT)) }} />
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
      packReady={packReady} install={installEvt} onInstall={install} onLogout={logout} onStart={() => go('lesson')}
      onRetry={ping} onGuestUpgraded={guestUpgraded} />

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
