import { useEffect, useState } from 'react'
import { api } from '../api.js'
import Mascot from './Mascot.jsx'

const MSG = {
  email_taken: 'That email is already used by another account.',
  not_a_guest: 'This account already has an email.',
  rate_limited: 'Too many tries. Please wait a minute.',
}

// A guest has no password, so after logging out the account (and its progress) could never be opened again.
// This turns the guest account into a normal one without losing anything.
export default function UpgradeSheet({ onClose, onDone }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    const h = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [onClose])

  async function submit(e) {
    e.preventDefault()
    setErr('')
    if (password.length < 10) return setErr('Password must be at least 10 characters.')
    setBusy(true)
    try {
      const r = await api('/api/auth/upgrade', { method: 'POST', body: { email, password } })
      onDone(r.user)
    } catch (x) {
      setErr(MSG[x.message] || (x.status === 422 ? 'Please check the email and password.' : !x.status ? "Can't reach the server right now." : 'Something went wrong.'))
    } finally { setBusy(false) }
  }

  return (
    <div className="chat-wrap" role="dialog" aria-modal="true" aria-label="Save your account">
      <div className="chat" style={{ height: 'auto', paddingBottom: 12 }}>
        <div className="chat-head">
          <Mascot mood="happy" size={44} />
          <div><b>Save your account</b><small>So you can log back in and keep your streak</small></div>
          <button className="back" onClick={onClose} aria-label="Close">✕</button>
        </div>
        <form onSubmit={submit} style={{ padding: '4px 18px 18px' }}>
          <div className="field"><label htmlFor="ue">Email</label><input id="ue" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" /></div>
          <div className="field"><label htmlFor="up">Password (10 or more characters)</label><input id="up" type="password" required value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" /></div>
          <div className="error" role="alert">{err}</div>
          <button className="btn" disabled={busy}>Save account</button>
        </form>
      </div>
    </div>
  )
}
