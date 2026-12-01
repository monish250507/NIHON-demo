import { useEffect, useRef, useState } from 'react'
import { hasJapaneseVoice, recognitionSupported, say, sfx, startListening, stopAudio } from '../lib/media.js'

// Every exercise reports its current answer with onAnswer(value | null).
// The player decides when to check it, so all exercises share one CHECK button.

const Speaker = ({ text, big }) => (
  <button type="button" className={`speaker ${big ? 'big' : ''}`} aria-label="Play audio" onClick={() => say(text)}>🔊</button>
)

export function Intro({ ex, showRomaji }) {
  useEffect(() => { say(ex.kana) }, [ex.id])
  return (
    <div className="center card-intro">
      <p className="kicker">New word</p>
      <div className="big-jp jp">{ex.jp}</div>
      {ex.jp !== ex.kana && <div className="kana jp">{ex.kana}</div>}
      {showRomaji && <div className="romaji">{ex.romaji}</div>}
      <Speaker text={ex.kana} big />
      <h2>{ex.en}</h2>
      {ex.note && <p className="note">💡 {ex.note}</p>}
    </div>
  )
}

export function Choice({ ex, onAnswer, locked, showRomaji }) {
  const [sel, setSel] = useState(null)
  useEffect(() => { setSel(null); if (ex.type === 'listen') say(ex.say) }, [ex.id])
  const pick = (o) => { if (locked) return; sfx.tap(); setSel(o); onAnswer(o) }
  return (
    <div>
      <h2 className="prompt">{ex.prompt}</h2>
      {ex.type === 'listen' && <div className="center"><Speaker text={ex.say} big /></div>}
      {ex.type === 'mc' && ex.jp && (
        <div className="center">
          <div className="big-jp jp" style={{ fontSize: 44 }}>{ex.jp}</div>
          {ex.jp !== ex.kana && <div className="kana jp">{ex.kana}</div>}
          {showRomaji && <div className="romaji">{ex.romaji}</div>}
          <Speaker text={ex.kana} />
        </div>
      )}
      {ex.type === 'reading' && (
        <div className="center"><div className="big-jp jp">{ex.jp}</div><Speaker text={ex.kana} /></div>
      )}
      {ex.type === 'fill' && (
        <div className="center">
          <div className="sentence jp">{ex.sentence}</div>
          <p>{ex.gloss}</p>
        </div>
      )}
      {ex.type === 'dialogue' && (
        <div className="dialogue">
          {ex.lines.map((l, i) => (
            <div key={i} className="line"><b>{l.who}</b><div><div className="jp">{l.jp}</div><small>{l.en}</small></div></div>
          ))}
          <div className="line"><b>{ex.blank_speaker}</b><div className="jp">{sel ?? '＿＿＿＿＿＿'}</div></div>
        </div>
      )}
      <div className="opts">
        {ex.options.map((o) => (
          <button key={o} disabled={locked} className={`opt ${sel === o ? 'sel' : ''}`} onClick={() => pick(o)}>
            <span className="lbl">
              <span className={ex.type === 'mc' && ex.jp ? '' : 'jp'}>{o}</span>
              {ex.hints && ex.hints[o] && <small className="rom">{ex.hints[o]}</small>}
            </span>
          </button>
        ))}
      </div>
    </div>
  )
}

export function Match({ ex, checkPair, onAnswer, locked }) {
  const [left, setLeft] = useState(null)
  const [done, setDone] = useState({}) // jp -> en
  const [bad, setBad] = useState(null)
  const mistakes = useRef(0)
  useEffect(() => { setLeft(null); setDone({}); mistakes.current = 0; onAnswer(null) }, [ex.id])

  async function tapRight(r) {
    if (!left || locked) return
    const l = left
    sfx.tap()
    const match = checkPair(ex.id, l, r) // checked on the device, so it works offline
    if (match) {
      sfx.correct()
      const next = { ...done, [l]: r }
      setDone(next); setLeft(null)
      if (Object.keys(next).length === ex.left.length) onAnswer({ pairs: next, mistakes: mistakes.current })
    } else {
      sfx.wrong(); mistakes.current += 1
      setBad(r); setTimeout(() => setBad(null), 450)
    }
  }
  const used = new Set(Object.values(done))
  return (
    <div>
      <h2 className="prompt">{ex.prompt}</h2>
      <div className="match">
        <div>{ex.left.map((l) => (
          <button key={l} disabled={!!done[l]} className={`opt ${left === l ? 'sel' : ''} ${done[l] ? 'gone' : ''}`} onClick={() => { sfx.tap(); setLeft(l); say(l) }}><span className="jp">{l}</span></button>
        ))}</div>
        <div>{ex.right.map((r) => (
          <button key={r} disabled={used.has(r)} className={`opt ${bad === r ? 'shake bad' : ''} ${used.has(r) ? 'gone' : ''}`} onClick={() => tapRight(r)}>{r}</button>
        ))}</div>
      </div>
    </div>
  )
}

export function WordBank({ ex, onAnswer, locked }) {
  const [chosen, setChosen] = useState([])
  useEffect(() => { setChosen([]); onAnswer(null) }, [ex.id])
  const set = (c) => { setChosen(c); onAnswer(c.length ? c.map((x) => x.t) : null) }
  const add = (t, i) => { if (locked) return; sfx.tap(); set([...chosen, { t, i }]) }
  const remove = (k) => { if (locked) return; set(chosen.filter((_, j) => j !== k)) }
  const usedIdx = new Set(chosen.map((c) => c.i))
  return (
    <div>
      <h2 className="prompt">{ex.prompt}</h2>
      <p className="center" style={{ fontWeight: 800, fontSize: 18 }}>{ex.en}</p>
      <div className="tray" aria-label="Your answer">
        {chosen.map((c, k) => (
          <button key={k} className="tile" onClick={() => remove(k)}>
            <span className="jp">{c.t}</span>{ex.hints?.[c.t] && <small className="rom">{ex.hints[c.t]}</small>}
          </button>
        ))}
      </div>
      <div className="bank">
        {ex.tokens.map((t, i) => (
          <button key={i} disabled={usedIdx.has(i)} className={`tile ${usedIdx.has(i) ? 'ghost' : ''}`} onClick={() => add(t, i)}>
            <span className="jp">{t}</span>{ex.hints?.[t] && <small className="rom">{ex.hints[t]}</small>}
          </button>
        ))}
      </div>
    </div>
  )
}

export function TypeHear({ ex, onAnswer, locked }) {
  const [v, setV] = useState('')
  useEffect(() => { setV(''); onAnswer(null); say(ex.say) }, [ex.id])
  return (
    <div>
      <h2 className="prompt">{ex.prompt}</h2>
      <div className="center" style={{ gap: 8 }}><Speaker text={ex.say} big /><button className="btn link" style={{ width: 'auto' }} onClick={() => say(ex.say, 0.5)}>🐢 Slow</button></div>
      <div className="field">
        <input autoFocus disabled={locked} value={v} lang="ja" placeholder="Type here…" aria-label="Your answer"
          onChange={(e) => { setV(e.target.value); onAnswer(e.target.value.trim() || null) }} />
      </div>
    </div>
  )
}

export function Speak({ ex, onAnswer, locked }) {
  const [state, setState] = useState('idle') // idle | listening | heard | error
  const [live, setLive] = useState('')
  const [heard, setHeard] = useState('')
  const [msg, setMsg] = useState('')
  const rec = useRef(null)
  const stopRec = () => { if (rec.current) { rec.current.stop(); rec.current = null } }
  useEffect(() => {
    setState('idle'); setLive(''); setHeard(''); setMsg(''); onAnswer(null)
    return () => { if (rec.current) { rec.current.stop(); rec.current = null } } // never leave the mic open
  }, [ex.id])

  // Press once to start talking, press again to stop.
  function toggle() {
    if (locked) return
    if (state === 'listening') return stopRec()
    stopAudio() // so the microphone does not record our own audio
    setMsg(''); setLive(''); setHeard(''); onAnswer(null)
    rec.current = startListening({
      onText: (final, interim) => setLive(final + interim),
      onEnd: (text) => {
        rec.current = null
        if (text) { setHeard(text); setState('heard'); onAnswer(text) }
        else { setState('error'); setMsg('I did not hear anything. Press the mic and try again.') }
      },
      onError: (code) => {
        rec.current = null
        setState('error')
        setMsg(code === 'not-allowed' || code === 'service-not-allowed' ? 'Microphone is blocked. Allow it in your browser, or skip.'
          : code === 'unsupported' ? 'Speech recognition is not supported in this browser (try Chrome or Edge).'
          : code === 'audio-capture' ? 'No microphone found.' : 'Something went wrong with the microphone. Try again.')
      },
    })
    if (rec.current) setState('listening')
  }
  const listening = state === 'listening'
  return (
    <div className="center">
      <h2 className="prompt">{ex.prompt}</h2>
      <div className="big-jp jp">{ex.jp}</div>
      {ex.jp !== ex.kana && <div className="kana jp">{ex.kana}</div>}
      <div className="romaji">{ex.romaji}</div>
      <p>{ex.en}</p>
      <div style={{ display: 'flex', gap: 14, alignItems: 'center', margin: '10px 0' }}>
        <Speaker text={ex.kana} />
        <button type="button" className={`mic ${listening ? 'on' : ''}`} onClick={toggle} disabled={locked || !recognitionSupported()}
          aria-pressed={listening} aria-label={listening ? 'Stop recording' : 'Start recording'}>{listening ? '⏹' : '🎤'}</button>
      </div>
      <p className="mic-label">{listening ? 'Listening… press ⏹ when you are done' : state === 'heard' ? 'Press 🎤 to try again' : recognitionSupported() ? 'Press 🎤 and speak. Press ⏹ to stop.' : ''}</p>
      <p aria-live="polite" className="heard">
        {listening ? (live ? <b className="jp">{live}</b> : 'Say it now…')
          : state === 'heard' ? <>I heard: <b className="jp">{heard}</b></>
          : msg || (recognitionSupported() ? '' : 'Speaking is not available in this browser.')}
      </p>
    </div>
  )
}

export function VoiceNote() {
  return hasJapaneseVoice() ? null : <p className="note center">No Japanese voice found on this device, so audio may sound off.</p>
}
