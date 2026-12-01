import { useCallback, useEffect, useRef, useState } from 'react'
import Mascot from '../components/Mascot.jsx'
import ChatSheet from '../components/ChatSheet.jsx'
import { Choice, Intro, Match, Speak, TypeHear, WordBank } from '../components/Exercises.jsx'
import * as engine from '../lib/engine.js'
import { sfx } from '../lib/media.js'
import { enqueue, loadSession, saveSession } from '../lib/store.js'
import { ensurePack, flushQueue, touch } from '../lib/sync.js'

const CHOICE = new Set(['mc', 'listen', 'fill', 'reading', 'dialogue'])
const timeout = (ms) => new Promise((r) => setTimeout(() => r(null), ms))

// The lesson runs on the device (works offline). When it ends, the attempt is saved and uploaded;
// the server re-scores it, so the numbers it returns replace the provisional ones shown here.
export default function Lesson({ level, user, progress, online, onExit, onFinished }) {
  const [pack, setPack] = useState(null)
  const att = useRef(null)
  const [queue, setQueue] = useState([])
  const [idx, setIdx] = useState(0)
  const [ans, setAns] = useState(null)
  const [fb, setFb] = useState(null)
  const [stats, setStats] = useState({ hearts: engine.MAX_HEARTS, xp: 0, combo: 0 })
  const [resolved, setResolved] = useState(0)
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState(false)
  const [err, setErr] = useState('')
  const [chat, setChat] = useState(false)

  const begin = useCallback(async () => {
    setPack(null); setFailed(false); setErr('')
    try {
      const p = await ensurePack(level)
      att.current = engine.newAttempt(p)
      setPack(p); setQueue(p.exercises); setIdx(0); setAns(null); setFb(null); setResolved(0)
      setStats({ hearts: engine.MAX_HEARTS, xp: 0, combo: 0 })
    } catch (e) {
      setErr(e.message === 'content_not_reviewed' ? 'This lesson is not reviewed yet.'
        : !e.status ? 'This lesson is not on your phone yet. Connect to the internet once to download it.' : 'Could not load the lesson.')
    }
  }, [level])
  useEffect(() => { begin() }, [begin])

  const ex = queue[idx]
  const total = pack ? pack.exercises.length : 1

  // save the attempt on the device, update the on-device progress, then try to sync right away
  async function wrapUp() {
    setBusy(true)
    const a = att.current
    const res = engine.finish(a)
    const completed = res.status === 'completed'
    await enqueue({ client_id: a.id, userId: user.id, level, started_at: a.startedAt, finished_at: new Date().toISOString(), answers: a.log })
    const { progress: np, streak } = engine.applyCompletion(progress, res, level, completed)
    const snap = await loadSession()
    if (snap) await saveSession({ ...snap, progress: np })
    touch()
    let result = { ...res, streak, week: np.week, synced: false }
    if (online) {
      const flushed = await Promise.race([flushQueue(user.id), timeout(7000)])
      const s = flushed && flushed[a.id]
      if (s && s.status !== 'rejected') result = { ...s, synced: true }
    }
    setBusy(false)
    if (completed) onFinished(result)
    else { setFailed(true) }
  }

  function submit(skipped = false) {
    if (busy || !ex) return
    const r = engine.applyAnswer(pack, att.current, ex.id, ans, skipped)
    if (!r) return
    setStats({ hearts: r.hearts, xp: r.xp, combo: r.combo })
    if (ex.type === 'intro' || r.skipped) { setResolved((n) => n + 1); advance(queue, false) }
    else { r.correct ? sfx.correct() : sfx.wrong(); if (r.correct) setResolved((n) => n + 1); setFb(r) }
  }

  function advance(q, requeue) {
    const nq = requeue ? [...q, ex] : q
    setQueue(nq); setFb(null); setAns(null)
    if (idx + 1 >= nq.length) return wrapUp()
    setIdx(idx + 1)
  }

  function onContinue() {
    if (fb?.failed) { setFb(null); wrapUp(); return }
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

  if (err && !pack) return <div className="app center" style={{ justifyContent: 'center' }}><Mascot mood="oops" /><p>{err}</p><button className="btn" onClick={onExit}>Back</button></div>
  if (!pack) return <div className="app center" style={{ justifyContent: 'center' }}><Mascot mood="think" /><p>Getting your lesson ready…</p></div>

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

  const showRomaji = pack.show_romaji
  const canSkip = engine.SKIPPABLE.has(ex.type)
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
        <span className="chip">{level}{pack.beta ? ' · beta' : ''}</span>
        <span className="chip n">⭐ {stats.xp} XP</span>
        {stats.combo >= 3 && <span className="chip combo">🔥 combo ×{stats.combo}</span>}
        {!online && <span className="chip off">📴 offline</span>}
        <button className="chip-btn" style={{ marginLeft: 'auto', padding: '2px 10px', borderBottomWidth: 2 }} onClick={() => setChat(true)} aria-label="Ask Taro a question">💬 Ask Taro</button>
      </div>
      {chat && <ChatSheet level={level} online={online} onClose={() => setChat(false)} />}

      <main className="stage" key={`${idx}-${ex.id}`}>
        {isIntro && <Intro ex={ex} showRomaji={showRomaji} />}
        {CHOICE.has(ex.type) && <Choice {...common} />}
        {ex.type === 'match' && <Match {...common} checkPair={(id, l, r) => engine.checkPair(pack, id, l, r)} />}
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
            <button className="btn sheet-btn" onClick={onContinue} autoFocus>Continue</button>
          </div>
        </div>
      )}
    </div>
  )
}
