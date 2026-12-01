import { useEffect, useState } from 'react'
import { api, setAuthLostHandler, setToken, tryRefresh } from './api.js'
import Auth from './screens/Auth.jsx'
import Onboarding from './screens/Onboarding.jsx'
import Home from './screens/Home.jsx'
import Lesson from './screens/Lesson.jsx'
import Complete from './screens/Complete.jsx'
import Mascot from './components/Mascot.jsx'

const LOGGED_OUT = { phase: 'auth', user: null, level: null, plan: null }

export default function App() {
  const [state, setState] = useState({ phase: 'boot', user: null, level: null, plan: null })
  const [result, setResult] = useState(null)
  const [tick, setTick] = useState(0)

  useEffect(() => {
    setAuthLostHandler(() => setState(LOGGED_OUT))
    ;(async () => {
      try {
        const r = await tryRefresh()
        if (!r) return setState(LOGGED_OUT)
        await enter(r)
      } catch { setState(LOGGED_OUT) } // server down: show the login screen instead of a forever spinner
    })()
  }, [])

  // Called with an auth response ({user, onboarded}). Decides onboarding vs home.
  async function enter(r) {
    if (!r.onboarded) return setState({ phase: 'onboarding', user: r.user, level: null, plan: null })
    const [me, p] = await Promise.all([api('/api/me'), api('/api/plan')])
    setState({ phase: 'home', user: me.user, level: me.level, plan: p.plan })
  }

  async function logout() {
    try { await api('/api/auth/logout', { method: 'POST' }) } catch { /* already gone */ }
    setToken(null)
    setState(LOGGED_OUT)
  }

  const go = (phase) => setState((s) => ({ ...s, phase }))

  if (state.phase === 'boot')
    return <div className="app center" style={{ justifyContent: 'center' }}><Mascot mood="think" /></div>
  if (state.phase === 'auth')
    return <Auth onAuthed={(r) => { setToken(r.access_token); enter(r).catch(() => setState(LOGGED_OUT)) }} />
  if (state.phase === 'onboarding')
    return <Onboarding user={state.user} onDone={(plan, level) => setState({ ...state, phase: 'home', plan, level })} />
  if (state.phase === 'lesson')
    return <Lesson level={state.level} onExit={() => { setTick((t) => t + 1); go('home') }} onFinished={(r) => { setResult(r); go('complete') }} />
  if (state.phase === 'complete')
    return <Complete result={result} level={state.level} onDone={() => { setTick((t) => t + 1); go('home') }} />
  return <Home user={state.user} level={state.level} plan={state.plan} onLogout={logout} onStart={() => go('lesson')} refreshKey={tick} />
}
