import { useEffect, useState } from 'react'
import { api, tz } from '../api.js'
import Mascot from '../components/Mascot.jsx'
import { checkServer, getServer, isNative, setServer } from '../lib/config.js'

const MSG = {
  invalid_credentials: 'Wrong email or password.',
  email_taken: 'That email is already registered. Try logging in.',
  rate_limited: 'Too many tries. Please wait a minute.',
  request_failed: 'Something went wrong. Please try again.',
  unreachable: "Can't reach the server. Is your laptop on the same Wi-Fi with the server running?",
}

// Android app only: the address of the laptop that runs the server.
function ServerBox({ onChange }) {
  const [server, setSrv] = useState(getServer())
  const [edit, setEdit] = useState(!getServer())
  const [val, setVal] = useState(getServer())
  const [state, setState] = useState('idle') // idle | checking | ok | bad | invalid

  const test = async (addr) => {
    setState('checking')
    const ok = await checkServer(addr)
    setState(ok ? 'ok' : 'bad')
    onChange && onChange(ok)
    return ok
  }
  useEffect(() => { if (server) test(server) }, []) // eslint-disable-line react-hooks/exhaustive-deps

  async function save() {
    const n = setServer(val)
    if (!n) return setState('invalid')
    setSrv(n); setVal(n)
    if (await test(n)) setEdit(false)
  }

  const badge = { checking: '… checking', ok: '✓ connected', bad: "✕ can't reach it", invalid: '✕ not a valid address', idle: '' }[state]
  return (
    <div className={`serverbox ${state}`}>
      <div className="row">
        <span>Laptop server: <code>{server || 'not set'}</code></span>
        <b>{badge}</b>
        <button type="button" className="btn link" style={{ width: 'auto', padding: '2px 8px' }} onClick={() => setEdit((e) => !e)}>{edit ? 'Close' : 'Change'}</button>
      </div>
      {edit && (
        <div style={{ marginTop: 8 }}>
          <div className="field"><label htmlFor="srv">Server address</label>
            <input id="srv" inputMode="url" autoCapitalize="none" autoCorrect="off" placeholder="http://192.168.x.x:8000" value={val} onChange={(e) => setVal(e.target.value)} /></div>
          <small>Open <code>http://localhost:8000/phone</code> on the laptop to see the address. The phone and the laptop must be on the same Wi-Fi.</small>
          <button type="button" className="btn ghost small" style={{ marginTop: 8 }} onClick={save}>Save and test</button>
        </div>
      )}
    </div>
  )
}

export default function Auth({ onAuthed, offline, onRetry, install, onInstall }) {
  const [mode, setMode] = useState('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [name, setName] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const native = isNative()

  const fail = (x) => setErr(MSG[x.message] || (x.status === 422 ? 'Please check your email and password.' : !x.status ? MSG.unreachable : MSG.request_failed))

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
    } catch (x) { fail(x) } finally { setBusy(false) }
  }

  async function guest() {
    setBusy(true); setErr('')
    try { onAuthed(await api('/api/auth/guest', { method: 'POST', body: { timezone: tz() } })) }
    catch (x) { fail(x) } finally { setBusy(false) }
  }

  return (
    <div className="app center">
      <div style={{ marginTop: 24 }}><Mascot mood="wave" size={130} /></div>
      <h1><span className="jp" style={{ color: 'var(--red)' }}>日本</span> NIHON</h1>
      <p>Learn Japanese, one small win at a time.</p>

      {native && <ServerBox onChange={(ok) => { if (ok && offline && onRetry) onRetry() }} />}
      {offline && (
        <div className="banner off" role="alert">
          {native
            ? "📴 Can't reach your laptop. Check that the phone is on the same Wi-Fi and the server is running, then try again."
            : '📴 You are offline. Log in once while online, and NIHON will work offline after that.'}
          {onRetry && <button type="button" className="btn ghost small" style={{ marginTop: 8 }} onClick={onRetry}>Try again</button>}
        </div>
      )}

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
