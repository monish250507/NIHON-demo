import { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import Mascot from './Mascot.jsx'
import { say } from '../lib/media.js'
import { localAnswer } from '../lib/localChat.js'
import { loadPack } from '../lib/store.js'

const SUGGEST = ['How do I say thank you?', 'Is it konichiwa or konnichiwa?', "Why is は read 'wa'?", 'How do I pronounce ありがとう?']
const ERR = {
  rate_limited: 'You are asking very fast. Take a breath and try again in a moment.',
  daily_limit: 'That is all the questions for today. Come back tomorrow!',
}

export default function ChatSheet({ onClose, level, online = true }) {
  const [msgs, setMsgs] = useState([])
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const end = useRef(null)

  useEffect(() => {
    api('/api/chat/history').then((d) => setMsgs(d.messages.map((m) => ({ role: m.role, reply: { reply: m.content } })))).catch(() => {})
  }, [])
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth' }) }, [msgs, busy])
  useEffect(() => {
    const h = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', h); return () => window.removeEventListener('keydown', h)
  }, [onClose])

  async function send(raw) {
    const m = (raw ?? text).trim()
    if (!m || busy) return
    setText(''); setBusy(true)
    setMsgs((x) => [...x, { role: 'user', reply: { reply: m } }])
    const offlineReply = async () => {
      const pack = level ? await loadPack(level) : null
      return localAnswer(m, pack && pack.vocab)
    }
    try {
      if (!online || !navigator.onLine) throw Object.assign(new Error('offline'), { offline: true })
      const r = await api('/api/chat', { method: 'POST', body: { message: m } })
      setMsgs((x) => [...x, { role: 'assistant', reply: r.reply }])
    } catch (e) {
      if (e.offline || !e.status) { // no connection: answer from the words stored on the phone
        const reply = await offlineReply()
        setMsgs((x) => [...x, { role: 'assistant', reply }])
      } else {
        setMsgs((x) => [...x, { role: 'assistant', reply: { reply: ERR[e.message] || 'Taro could not answer just now. Please try again.' } }])
      }
    } finally { setBusy(false) }
  }

  return (
    <div className="chat-wrap" role="dialog" aria-modal="true" aria-label="Chat with Taro">
      <div className="chat">
        <div className="chat-head">
          <Mascot mood="happy" size={44} />
          <div><b>Sensei Taro</b><small>{online ? 'Ask about Japanese words, spelling and pronunciation' : '📴 Offline: I can look up your lesson words'}</small></div>
          <button className="back" onClick={onClose} aria-label="Close chat">✕</button>
        </div>

        <div className="chat-body" aria-live="polite">
          {msgs.length === 0 && (
            <div className="center" style={{ gap: 6 }}>
              <Mascot mood="wave" size={90} />
              <p>Type in English or romaji. I can check a spelling or how to say something.</p>
              <div className="suggest">{SUGGEST.map((s) => <button key={s} className="chip-btn" onClick={() => send(s)}>{s}</button>)}</div>
            </div>
          )}
          {msgs.map((m, i) => (
            <div key={i} className={`msg ${m.role}`}>
              <div className="bub">
                {m.reply.japanese && (
                  <div className="rich">
                    <span className="jp big">{m.reply.japanese}</span>
                    <button className="speaker" aria-label="Play audio" onClick={() => say(m.reply.reading || m.reply.japanese)}>🔊</button>
                    {m.reply.reading && m.reply.reading !== m.reply.japanese && <div className="jp kana">{m.reply.reading}</div>}
                    {m.reply.romaji && <div className="romaji">{m.reply.romaji}</div>}
                  </div>
                )}
                <div>{m.reply.reply}</div>
                {m.reply.tip && <div className="tip">💡 {m.reply.tip}</div>}
              </div>
            </div>
          ))}
          {busy && <div className="msg assistant"><div className="bub"><span className="dots"><span /><span /><span /></span></div></div>}
          <div ref={end} />
        </div>

        <form className="chat-in" onSubmit={(e) => { e.preventDefault(); send() }}>
          <input value={text} maxLength={500} onChange={(e) => setText(e.target.value)} placeholder="Ask Taro…" aria-label="Your question" autoFocus />
          <button className="btn" disabled={busy || !text.trim()}>Send</button>
        </form>
      </div>
    </div>
  )
}
