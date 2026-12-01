import { useEffect, useState } from 'react'
import { api } from '../api.js'
import Mascot from '../components/Mascot.jsx'
import ChatSheet from '../components/ChatSheet.jsx'

export default function Home({ user, level, plan, onLogout, onStart, refreshKey }) {
  const [p, setP] = useState(null)
  const [chat, setChat] = useState(false)
  useEffect(() => { api('/api/progress').then(setP).catch(() => {}) }, [refreshKey])
  const done = p?.levels?.[level]

  return (
    <div className="app center">
      <div className="taro-row" style={{ justifyContent: 'space-between' }}>
        <b>こんにちは, {user.display_name}!</b>
        <button className="btn link" style={{ width: 'auto' }} onClick={onLogout}>Log out</button>
      </div>

      <div className="topstats">
        <div title="Day streak">🔥 <b>{p ? p.streak : 0}</b></div>
        <div title="Total XP">⭐ <b>{p ? p.total_xp : 0}</b></div>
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
      <p style={{ fontSize: 13 }}>Log out and back in to choose a different level.</p>
      <div style={{ height: 56 }} />
      <button className="fab" onClick={() => setChat(true)}>💬 Ask Taro</button>
      {chat && <ChatSheet onClose={() => setChat(false)} />}
    </div>
  )
}
