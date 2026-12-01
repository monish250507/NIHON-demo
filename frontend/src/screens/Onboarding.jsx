import { useEffect, useState } from 'react'
import { api } from '../api.js'
import Mascot from '../components/Mascot.jsx'

const STEPS = [
  { key: 'level', q: (n) => `Hi ${n}! Which JLPT level are you aiming for?`, opts: [
    ['N5', '🌱', 'Beginner'], ['N4', '🌿', 'Elementary'], ['N3', '🌳', 'Intermediate'], ['N2', '🏔️', 'Upper-intermediate'], ['N1', '🗻', 'Advanced'] ] },
  { key: 'reason', q: () => 'Why are you learning Japanese?', opts: [
    ['exam', '📝', 'Pass the JLPT exam'], ['work', '💼', 'Work or career'], ['study_abroad', '🎓', 'Study in Japan'], ['travel', '✈️', 'Travel'], ['anime_culture', '🎌', 'Anime and culture'] ] },
  { key: 'experience', q: () => 'How much Japanese do you know now?', opts: [
    ['none', '🥚', 'Brand new'], ['kana', 'あ', 'I can read hiragana'], ['basic_grammar', '💬', 'I know basic grammar'], ['advanced', '📚', 'I read and talk comfortably'] ] },
  { key: 'weak_area', q: () => 'Which part feels hardest?', opts: [
    ['vocabulary', '🔤', 'Vocabulary'], ['grammar', '🧩', 'Grammar'], ['reading', '📖', 'Reading'], ['listening', '🎧', 'Listening'] ] },
  { key: 'daily_minutes', q: () => 'What is your daily goal?', two: true, opts: [
    [5, '☕', '5 min'], [10, '🍙', '10 min'], [15, '🍜', '15 min'], [20, '🍱', '20 min'] ] },
  { key: 'style', q: () => 'How do you like to practise?', opts: [
    ['listening', '🎧', 'Listening'], ['speaking', '🎤', 'Speaking'], ['reading', '📖', 'Reading'] ] },
]

export default function Onboarding({ user, onDone }) {
  const [i, setI] = useState(0)
  const [ans, setAns] = useState({})
  const [prev, setPrev] = useState({}) // answers from an earlier login, offered as defaults
  const [phase, setPhase] = useState('ask') // ask | making | plan
  const [result, setResult] = useState(null)
  const [err, setErr] = useState('')

  useEffect(() => { api('/api/onboarding/defaults').then((d) => setPrev(d.defaults || {})).catch(() => {}) }, [])

  const step = STEPS[i]
  const sel = ans[step.key] ?? prev[step.key]

  async function submit(final) {
    setPhase('making'); setErr('')
    try {
      const [r] = await Promise.all([
        api('/api/onboarding', { method: 'POST', body: final }),
        new Promise((res) => setTimeout(res, 1800)), // let the "creating your plan" moment breathe
      ])
      setResult(r); setPhase('plan')
    } catch (x) {
      setErr(x.message === 'rate_limited' ? 'Slow down a little, then try again.' : 'Could not create your plan. Try again.')
      setPhase('ask')
    }
  }

  function next() {
    const merged = { ...prev, ...ans }
    if (i < STEPS.length - 1) setI(i + 1)
    else submit(Object.fromEntries(STEPS.map((s) => [s.key, merged[s.key]])))
  }

  if (phase === 'making')
    return (
      <div className="app center" style={{ justifyContent: 'center' }}>
        <Mascot mood="think" size={140} />
        <h2>Creating your learning plan</h2>
        <div className="dots" aria-hidden="true"><span /><span /><span /></div>
        <p>Taro is picking the right path for you…</p>
      </div>
    )

  if (phase === 'plan') {
    const p = result.plan
    return (
      <div className="app center">
        <Mascot mood="cheer" size={120} />
        <h2>Your plan is ready!</h2>
        <div className="plan">
          <span className="chip">{p.level}</span><span className="chip n">{p.daily_minutes} min/day</span>
          <h2 style={{ marginTop: 10 }}>{p.title}</h2>
          <p style={{ marginTop: 0 }}>{p.summary}</p>
          <ol>{p.weekly_focus.map((w) => <li key={w}>{w}</li>)}</ol>
          <p><b>{p.motivation}</b></p>
        </div>
        <div className="grow" />
        <button className="btn" onClick={() => onDone(p, result.level)}>Let's go</button>
      </div>
    )
  }

  return (
    <div className="app">
      <div className="topbar">
        <button className="back" aria-label="Back" onClick={() => setI(Math.max(0, i - 1))} disabled={i === 0} style={{ visibility: i === 0 ? 'hidden' : 'visible' }}>←</button>
        <div className="progress" role="progressbar" aria-valuenow={i + 1} aria-valuemax={STEPS.length}><i style={{ width: `${((i + 1) / STEPS.length) * 100}%` }} /></div>
      </div>
      <div className="taro-row">
        <Mascot mood={i === 0 ? 'wave' : 'happy'} size={86} />
        <div className="bubble">{step.q(user.display_name)}</div>
      </div>
      <div className={`opts ${step.two ? 'two' : ''}`}>
        {step.opts.map(([val, ico, label]) => (
          <button key={val} className={`opt ${sel === val ? 'sel' : ''}`} onClick={() => setAns({ ...ans, [step.key]: val })}>
            <span className="ico jp">{ico}</span>
            <span>{step.key === 'level' ? <>{val}<small>{label}</small></> : label}</span>
          </button>
        ))}
      </div>
      {prev[step.key] !== undefined && ans[step.key] === undefined && (
        <p style={{ textAlign: 'center', fontSize: 13 }}>Last time you picked this. Tap Continue to keep it, or choose another.</p>
      )}
      <div className="error" role="alert">{err}</div>
      <div className="grow" />
      <button className="btn" disabled={sel === undefined} onClick={next}>{i === STEPS.length - 1 ? 'Create my plan' : 'Continue'}</button>
    </div>
  )
}
