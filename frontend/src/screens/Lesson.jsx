import { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'
import Mascot from '../components/Mascot.jsx'
import { Choice, Intro, Match, Speak, TypeHear, WordBank } from '../components/Exercises.jsx'
import ChatSheet from '../components/ChatSheet.jsx'
import { sfx } from '../lib/media.js'

const CHOICE = new Set(['mc', 'listen', 'fill', 'reading', 'dialogue'])

export default function Lesson({ level, onExit, onFinished }) {
  const [data, setData] = useState(null)
  const [queue, setQueue] = useState([])
  const [idx, setIdx] = useState(0)
  const [ans, setAns] = useState(null)
  const [fb, setFb] = useState(null)
  const [stats, setStats] = useState({ hearts: 5, xp: 0, combo: 0 })
  const [resolved, setResolved] = useState(0)
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState(false)
  const [err, setErr] = useState('')
  const [chat, setChat] = useState(false)

  const begin = useCallback(async () => {
    setData(null); setFailed(false); setErr('')
    try {
      const d = await api(`/api/lesson/${level}/start`, { method: 'POST' })
      setData(d); setQueue(d.exercises); setIdx(0); setAns(null); setFb(null); setResolved(0)
      setStats({ hearts: d.hearts, xp: 0, combo: 0 })
    } catch (e) { setErr(e.message === 'content_not_reviewed' ? 'This lesson is not reviewed yet.' : 'Could not start the lesson.') }
  }, [level])
  useEffect(() => { begin() }, [begin])

  const ex = queue[idx]
  const total = data ? data.exercises.length : 1

  async function finish() {
    try { onFinished(await api(`/api/attempt/${data.attempt_id}/complete`, { method: 'POST' })) }
    catch { setErr('Could not finish the lesson. Please try again.') }
  }

  async function submit(skipped = false) {
    if (busy || !ex) return
    setBusy(true); setErr('')
    try {
      const r = await api(`/api/attempt/${data.attempt_id}/answer`, {
        method: 'POST', body: { exercise_id: ex.id, answer: ex.type === 'intro' ? 'ack' : ans, skipped },
      })
      setStats({ hearts: r.hearts, xp: r.xp, combo: r.combo })
      if (ex.type === 'intro' || r.skipped) { setResolved((n) => n + 1); advance(queue, false) }
      else { r.correct ? sfx.correct() : sfx.wrong(); if (r.correct) setResolved((n) => n + 1); setFb(r) }
    } catch (e) { setErr(e.status === 409 ? 'That step was already answered.' : 'Connection problem. Try again.') }
    finally { setBusy(false) }
  }

  function advance(q, requeue) {
    const nq = requeue ? [...q, ex] : q
    setQueue(nq); setFb(null); setAns(null)
    if (idx + 1 >= nq.length) return finish()
    setIdx(idx + 1)
  }

  function onContinue() {
    if (fb?.failed) { setFailed(true); return }
    advance(queue, !fb.correct && fb.requeue)
  }

  useEffect(() => {
    const h = (e) => {
      if (e.key !== 'Enter' || busy || chat || e.target.tagName === 'BUTTON') return
      if (fb) onContinue(); else if (ex && (ex.type === 'intro' || ans !== null)) submit()
    }
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  })

  if (err && !data) return <div className="app center" style={{ justifyContent: 'center' }}><Mascot mood="oops" /><p>{err}</p><button className="btn" onClick={onExit}>Back</button></div>
  if (!data) return <div className="app center" style={{ justifyContent: 'center' }}><Mascot mood="think" /><p>Getting your lesson ready…</p></div>

  if (failed)
    return (
      <div className="app center" style={{ justifyContent: 'center', gap: 8 }}>
        <Mascot mood="oops" size={140} />
        <h1>Out of hearts</h1>
        <p>Your {stats.xp} XP is saved. Every mistake is practice, so try again!</p>
        <div style={{ width: '100%', display: 'grid', gap: 10, marginTop: 16 }}>
          <button className="btn" onClick={begin}>Try again</button>
          <button className="btn ghost" onClick={() => onExit(true)}>Back home</button>
        </div>
      </div>
    )

  const showRomaji = data.show_romaji
  const canSkip = ex.type === 'listen' || ex.type === 'type_hear' || ex.type === 'speak'
  const isIntro = ex.type === 'intro'
  const common = { ex, onAnswer: setAns, locked: !!fb || busy, showRomaji }

  return (
    <div className="app lesson">
      <div className="topbar">
        <button className="back" aria-label="Quit lesson" onClick={() => (window.confirm('Quit this lesson? Your progress will be lost.') ? onExit() : null)}>✕</button>
        <div className="progress" role="progressbar" aria-valuenow={resolved} aria-valuemax={total}><i style={{ width: `${(resolved / total) * 100}%` }} /></div>
        <span className="hearts" aria-label={`${stats.hearts} hearts`}>❤️ {stats.hearts}</span>
      </div>
      <div className="meta">
        <span className="chip">{level}{data.beta ? ' · beta' : ''}</span>
        <span className="chip n">⭐ {stats.xp} XP</span>
        {stats.combo >= 3 && <span className="chip combo">🔥 combo ×{stats.combo}</span>}
        <button className="chip-btn" style={{ marginLeft: 'auto', padding: '2px 10px', borderBottomWidth: 2 }} onClick={() => setChat(true)} aria-label="Ask Taro a question">💬 Ask Taro</button>
      </div>
      {chat && <ChatSheet onClose={() => setChat(false)} />}

      <main className="stage" key={`${idx}-${ex.id}`}>
        {isIntro && <Intro ex={ex} showRomaji={showRomaji} />}
        {CHOICE.has(ex.type) && <Choice {...common} />}
        {ex.type === 'match' && <Match {...common} attemptId={data.attempt_id} />}
        {ex.type === 'word_bank' && <WordBank {...common} />}
        {ex.type === 'type_hear' && <TypeHear {...common} />}
        {ex.type === 'speak' && <Speak {...common} />}
      </main>

      <div className="error" role="alert">{err}</div>

      {!fb && (
        <div className="footer">
          {canSkip && <button className="btn ghost small" disabled={busy} onClick={() => submit(true)}>{ex.type === 'speak' ? "Can't speak now" : "Can't listen now"}</button>}
          <button className="btn" disabled={busy || (!isIntro && ans === null)} onClick={() => submit()}>{isIntro ? 'Continue' : 'Check'}</button>
        </div>
      )}

      {fb && (
        <div className={`sheet ${fb.correct ? 'good' : 'bad'}`} role="status" aria-live="assertive">
          <div className="sheet-in">
            <h3>{fb.correct ? `✓ ${fb.xp_gained >= 15 ? 'Combo! ' : ''}Correct${fb.xp_gained ? ` +${fb.xp_gained} XP` : ''}` : '✕ Not quite'}</h3>
            {!fb.correct && fb.correct_answer && <p className="ans">Correct answer: <b className="jp">{fb.correct_answer}</b></p>}
            {!fb.correct && ex.type === 'speak' && fb.similarity !== undefined && <p>I heard something about {Math.round(fb.similarity * 100)}% close.</p>}
            {fb.explanation && <p>{fb.explanation}</p>}
            {!fb.correct && fb.requeue && <p><small>You will see this one again at the end.</small></p>}
            <button className="btn sheet-btn" onClick={onContinue} autoFocus>{fb.failed ? 'Continue' : 'Continue'}</button>
          </div>
        </div>
      )}
    </div>
  )
}
