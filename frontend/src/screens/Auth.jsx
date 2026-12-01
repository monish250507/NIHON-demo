import { useState } from 'react'
import { api, tz } from '../api.js'
import Mascot from '../components/Mascot.jsx'

const MSG = {
  invalid_credentials: 'Wrong email or password.',
  email_taken: 'That email is already registered. Try logging in.',
  rate_limited: 'Too many tries. Please wait a minute.',
  request_failed: 'Something went wrong. Is the server running?',
}

export default function Auth({ onAuthed, offline, install, onInstall }) {
  const [mode, setMode] = useState('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [name, setName] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setErr('')
    if (mode === 'signup' && password.length < 10) return setErr('Password must be at least 10 characters.')
    setBusy(true)
    try {
      const body = mode === 'signup'
        ? { email, password, display_name: name || 'Learner', timezone: tz() }
        : { email, password, timezone: tz() }
      onAuthed(await api(`/api/auth/${mode === 'signup' ? 'register' : 'login'}`, { method: 'POST', body }))
    } catch (x) {
      setErr(MSG[x.message] || (x.status === 422 ? 'Please check your email and password.' : MSG.request_failed))
    } finally { setBusy(false) }
  }

  async function guest() {
    setBusy(true); setErr('')
    try { onAuthed(await api('/api/auth/guest', { method: 'POST', body: { timezone: tz() } })) }
    catch (x) { setErr(MSG[x.message] || MSG.request_failed) }
    finally { setBusy(false) }
  }

  return (
    <div className="app center">
      <div style={{ marginTop: 24 }}><Mascot mood="wave" size={130} /></div>
      <h1><span className="jp" style={{ color: 'var(--red)' }}>日本</span> NIHON</h1>
      <p>Learn Japanese, one small win at a time.</p>
      {offline && <div className="banner off">📴 You are offline. Log in once while online, and NIHON will work offline after that.</div>}

      <div className="tabs" role="tablist">
        <button role="tab" aria-selected={mode === 'login'} className={mode === 'login' ? 'on' : ''} onClick={() => setMode('login')}>Log in</button>
        <button role="tab" aria-selected={mode === 'signup'} className={mode === 'signup' ? 'on' : ''} onClick={() => setMode('signup')}>Sign up</button>
      </div>

      <form onSubmit={submit} style={{ width: '100%' }}>
        {mode === 'signup' && (
          <div className="field"><label htmlFor="n">Name</label><input id="n" value={name} maxLength={40} onChange={(e) => setName(e.target.value)} autoComplete="nickname" /></div>
        )}
        <div className="field"><label htmlFor="e">Email</label><input id="e" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" /></div>
        <div className="field"><label htmlFor="p">Password</label><input id="p" type="password" required value={password} onChange={(e) => setPassword(e.target.value)} autoComplete={mode === 'signup' ? 'new-password' : 'current-password'} /></div>
        <div className="error" role="alert">{err}</div>
        <button className="btn" disabled={busy}>{mode === 'signup' ? 'Create account' : 'Log in'}</button>
      </form>

      <div style={{ width: '100%', marginTop: 12, display: 'grid', gap: 10 }}>
        <button className="btn ghost" onClick={guest} disabled={busy}>Continue as guest</button>
        <button className="btn ghost" disabled title="Needs a Google client ID (coming later)">Continue with Google (soon)</button>
        {install && <button className="btn ghost" onClick={onInstall}>📲 Install NIHON on this device</button>}
      </div>
    </div>
  )
}
