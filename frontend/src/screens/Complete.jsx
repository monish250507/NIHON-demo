import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import Mascot from '../components/Mascot.jsx'
import { sfx } from '../lib/media.js'

const COLORS = ['#bc002d', '#ffffff', '#ffb3c1', '#4a90e2', '#f2c14e']

function Confetti() {
  const bits = Array.from({ length: 36 }, (_, i) => i)
  return (
    <div className="confetti" aria-hidden="true">
      {bits.map((i) => (
        <motion.i key={i} style={{ left: `${(i * 97) % 100}%`, background: COLORS[i % COLORS.length] }}
          initial={{ y: -20, rotate: 0, opacity: 1 }} animate={{ y: 700, rotate: 360 + i * 20, opacity: 0.9 }}
          transition={{ duration: 2.2 + (i % 5) * 0.3, delay: (i % 9) * 0.08, ease: 'easeIn' }} />
      ))}
    </div>
  )
}

export default function Complete({ result, level, onDone }) {
  const [stage, setStage] = useState('result') // result | streak
  useEffect(() => { sfx.done() }, [])
  const mm = Math.floor(result.seconds / 60), ss = String(result.seconds % 60).padStart(2, '0')

  if (stage === 'result')
    return (
      <div className="app center">
        <Confetti />
        <Mascot mood="cheer" size={150} />
        <h1>Lesson complete!</h1>
        <p>{level} · Lesson 1</p>
        <div className="stats3">
          <div className="stat xp"><small>TOTAL XP</small><b>⭐ {result.xp}</b></div>
          <div className="stat acc"><small>ACCURACY</small><b>🎯 {result.accuracy}%</b></div>
          <div className="stat time"><small>TIME</small><b>⏱ {mm}:{ss}</b></div>
        </div>
        {result.perfect && <p><b style={{ color: 'var(--ok)' }}>Perfect lesson! +{result.perfect_bonus} bonus XP</b></p>}
        <p className={`syncnote ${result.synced ? 'ok' : ''}`}>{result.synced ? '✓ Saved to your account' : '📴 Saved on this phone. It will sync when you are back online.'}</p>
        <div className="grow" />
        <button className="btn" onClick={() => setStage('streak')}>Continue</button>
      </div>
    )

  const s = result.streak
  return (
    <div className="app center">
      <motion.div className="flame" initial={{ scale: 0.3, rotate: -15 }} animate={{ scale: 1, rotate: 0 }} transition={{ type: 'spring', stiffness: 160 }}>🔥</motion.div>
      <h1 className="streak-n">{s.current}</h1>
      <h2>{s.current === 1 ? 'day streak!' : 'day streak!'}</h2>
      <p>{s.extended ? 'You practised today. Come back tomorrow to keep it going!' : 'You have already kept your streak alive today.'}</p>
      <div className="week">
        {result.week.map((d) => (
          <div key={d.date} className={`day ${d.active ? 'on' : ''} ${d.today ? 'today' : ''}`}>
            <span>{d.label}</span><i>{d.active ? '✓' : ''}</i>
          </div>
        ))}
      </div>
      <p><small>Longest streak: {s.longest} · Total XP: {s.total_xp}</small></p>
      <div className="grow" />
      <button className="btn" onClick={onDone}>Done</button>
    </div>
  )
}
