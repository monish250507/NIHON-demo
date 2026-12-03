import { useEffect, useState } from 'react'
import Mascot from '../components/Mascot.jsx'
import ChatSheet from '../components/ChatSheet.jsx'
import UpgradeSheet from '../components/UpgradeSheet.jsx'
import { isNative } from '../lib/config.js'
import { usage } from '../lib/store.js'

const mb = (n) => (n / 1048576).toFixed(1)

export default function Home({ user, level, plan, progress, online, pendingCount, install, onInstall, onLogout, onStart, packReady, onRetry, onGuestUpgraded }) {
  const [chat, setChat] = useState(false)
  const [upgrade, setUpgrade] = useState(false)
  const [store, setStore] = useState(null)
  useEffect(() => { usage().then(setStore) }, [packReady, pendingCount])
  const p = progress || { streak: 0, total_xp: 0, levels: {} }
  const done = p.levels?.[level]
  const ios = /iphone|ipad|ipod/i.test(navigator.userAgent) && !window.navigator.standalone && !window.matchMedia('(display-mode: standalone)').matches

  return (
    <div className="app center">
      <div className="taro-row" style={{ justifyContent: 'space-between' }}>
        <b>こんにちは, {user.display_name}!</b>
        <button className="btn link" style={{ width: 'auto' }} onClick={onLogout}>Log out</button>
      </div>

      {!online && (
        <div className="banner off" role="alert">
          {isNative()
            ? "📴 Can't reach your laptop. Check that the phone is on the same Wi-Fi and the server is running. Your downloaded lesson still works and your progress is saved on this phone."
            : '📴 Offline mode. Your lesson still works and your progress is saved on this phone.'}
          {onRetry && <button type="button" className="btn ghost small" style={{ marginTop: 8 }} onClick={onRetry}>Try again</button>}
        </div>
      )}
      {user.is_guest && (
        <div className="banner wait">
          👤 Guest account: if you log out you cannot log back in.
          <button type="button" className="btn ghost small" style={{ marginTop: 8 }} onClick={() => setUpgrade(true)} disabled={!online}>Save your account</button>
        </div>
      )}
      {pendingCount > 0 && <div className="banner wait">⏳ {pendingCount} lesson{pendingCount > 1 ? 's' : ''} waiting to sync{online ? '…' : ' (will sync when online)'}</div>}

      <div className="topstats">
        <div title="Day streak">🔥 <b>{p.streak}</b></div>
        <div title="Total XP">⭐ <b>{p.total_xp}</b></div>
        <div className="chip" style={{ margin: 0 }}>{level}</div>
      </div>

      <Mascot mood={done ? 'cheer' : 'wave'} size={110} />
      <h2>{plan.title}</h2>
      <div className="plan">
        <p style={{ marginTop: 0 }}>{plan.summary}</p>
        <ol>{plan.weekly_focus.map((w) => <li key={w}>{w}</li>)}</ol>
      </div>

      <div className="path">
        <button className={`node ${done ? 'done' : ''}`} onClick={onStart} aria-label={`Start ${level} Lesson 1`}>{done ? '✓' : '★'}</button>
        <b>Lesson 1{done ? ` · best ${done.accuracy}%` : ''}</b>
        <div className="node locked" aria-hidden="true">🔒</div>
        <small>More lessons coming soon</small>
      </div>

      <button className="btn" onClick={onStart}>{done ? 'Practise Lesson 1 again' : `Start ${level} Lesson 1`}</button>
      {!packReady && online && <p style={{ fontSize: 13 }}>Downloading the lesson for offline use…</p>}
      {packReady && <p style={{ fontSize: 13 }}>✓ Lesson saved on this phone{store && store.used ? ` · ${mb(store.used)} MB used` : ''}</p>}

      {install && <button className="btn ghost" style={{ marginTop: 8 }} onClick={onInstall}>📲 Install NIHON on this device</button>}
      {!install && ios && <p className="note">To install: tap the Share button, then “Add to Home Screen”.</p>}
      <p style={{ fontSize: 13 }}>Log out and back in to choose a different level.</p>
      <div style={{ height: 56 }} />
      <button className="fab" onClick={() => setChat(true)}>💬 Ask Taro</button>
      {chat && <ChatSheet level={level} online={online} onClose={() => setChat(false)} />}
      {upgrade && <UpgradeSheet onClose={() => setUpgrade(false)} onDone={(u) => { setUpgrade(false); onGuestUpgraded(u) }} />}
    </div>
  )
}
