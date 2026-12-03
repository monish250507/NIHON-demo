// Japanese audio (server TTS with browser fallback), speech recognition and tiny sound effects.
import { apiBlob } from '../api.js'
import { SpeechRecognition as NativeSR } from '@capacitor-community/speech-recognition'
import { isNative } from './config.js'
import { loadClip, saveClip } from './store.js'

let jaVoice = null
function pickVoice() {
  if (!('speechSynthesis' in window)) return null
  const voices = window.speechSynthesis.getVoices()
  jaVoice = voices.find((v) => v.lang === 'ja-JP') || voices.find((v) => v.lang.startsWith('ja')) || null
  return jaVoice
}
if ('speechSynthesis' in window) window.speechSynthesis.onvoiceschanged = pickVoice

export const ttsSupported = () => 'speechSynthesis' in window
export const hasJapaneseVoice = () => !!(jaVoice || pickVoice())

// Preferred: natural Japanese audio from our server (edge-tts / optional Google TTS), cached in memory.
// Fallback: the browser's own voice, which only works if the device has a Japanese voice installed.
const audioCache = new Map() // "text|slow" -> object URL
let current = null
let serverTtsDown = 0 // timestamp until which we skip the server after a failure

export function stopAudio() {
  if (current) { current.pause(); current = null }
  if (ttsSupported()) window.speechSynthesis.cancel()
}

export async function say(text, rate = 0.85) {
  stopAudio()
  const slow = rate < 0.7
  const key = `${text}|${slow ? 1 : 0}`
  if (Date.now() > serverTtsDown) {
    try {
      let url = audioCache.get(key)
      if (!url) {
        let blob = await loadClip(key) // downloaded earlier: works offline
        if (!blob) {
          blob = await apiBlob(`/api/tts?text=${encodeURIComponent(text)}&slow=${slow}`)
          saveClip(key, blob).catch(() => {})
        }
        url = URL.createObjectURL(blob)
        audioCache.set(key, url)
      }
      const a = new Audio(url)
      current = a
      await a.play()
      return
    } catch (e) {
      if (e.name === 'NotAllowedError') return // autoplay blocked until the user taps: stay silent
      if (e.status === 503 || e.status === 429 || !e.status) serverTtsDown = Date.now() + 30000
    }
  }
  browserSay(text, rate)
}

function browserSay(text, rate) {
  if (!ttsSupported()) return
  window.speechSynthesis.cancel()
  const u = new SpeechSynthesisUtterance(text)
  u.lang = 'ja-JP'
  u.rate = rate
  const v = jaVoice || pickVoice()
  if (v) u.voice = v
  window.speechSynthesis.speak(u)
}

const SR = typeof window !== 'undefined' ? window.SpeechRecognition || window.webkitSpeechRecognition : null
// In the Android app the WebView has no web speech API, so the native plugin is used instead.
export const recognitionSupported = () => isNative() || !!SR

// Press-to-talk: keeps the microphone open until stop() is called (the browser normally cuts off after a short pause,
// so we restart it silently). Calls onText(finalText, interimText) while talking and onEnd(transcript) when it stops.
// Returns { stop() }, or null if speech recognition is not supported.
const MAX_LISTEN_MS = 45000 // safety: never leave the microphone open forever

export function startListening({ onText, onEnd, onError }) {
  if (isNative()) return startNativeListening({ onText, onEnd, onError })
  if (!SR) { onError('unsupported'); return null }
  const r = new SR()
  r.lang = 'ja-JP'
  r.continuous = true
  r.interimResults = true
  r.maxAlternatives = 1
  let finalText = ''
  let lastInterim = ''
  let wantStop = false
  let failed = false
  let restarts = 0
  let done = false

  const finish = () => {
    if (done) return
    done = true
    clearTimeout(timer)
    if (!failed) onEnd((finalText || lastInterim).trim())
  }
  const timer = setTimeout(() => { wantStop = true; try { r.stop() } catch { /* already stopped */ } }, MAX_LISTEN_MS)

  r.onresult = (e) => {
    let interim = ''
    for (let i = e.resultIndex; i < e.results.length; i++) {
      const t = e.results[i][0].transcript
      if (e.results[i].isFinal) finalText += t
      else interim += t
    }
    lastInterim = interim
    onText(finalText, interim)
  }
  r.onerror = (e) => {
    if (e.error === 'no-speech' || e.error === 'aborted') return // keep waiting for the learner
    failed = true; wantStop = true
    onError(e.error || 'error')
  }
  r.onend = () => {
    if (!wantStop && restarts < 30) { restarts += 1; try { r.start(); return } catch { /* fall through */ } }
    finish()
  }
  try { r.start() } catch { onError('error'); return null }
  return { stop() { wantStop = true; try { r.stop() } catch { finish() } } }
}

// Android: press to start, press to stop. Android ends a recording after a short silence on its own, so a finished
// segment is kept and listening is restarted until the learner presses stop (or the safety limit is reached).
function startNativeListening({ onText, onEnd, onError }) {
  let finalText = ''
  let last = ''
  let stopped = false
  let failed = false
  let finished = false
  let restarts = 0
  const handles = []

  const finish = () => {
    if (finished) return
    finished = true
    clearTimeout(timer)
    handles.forEach((h) => { try { h.remove() } catch { /* already removed */ } })
    if (!failed) onEnd((finalText + last).trim())
  }
  const fail = (code) => { if (failed) return; failed = true; stopped = true; finished = true; clearTimeout(timer); handles.forEach((h) => { try { h.remove() } catch { /* ok */ } }); onError(code) }
  const begin = () => NativeSR.start({ language: 'ja-JP', maxResults: 1, partialResults: true, popup: false })
  const timer = setTimeout(() => { stopped = true; NativeSR.stop().catch(() => {}).finally(finish) }, MAX_LISTEN_MS)

  ;(async () => {
    try {
      const avail = await NativeSR.available()
      if (!avail.available) return fail('unsupported')
      let perm = await NativeSR.checkPermissions()
      if (perm.speechRecognition !== 'granted') perm = await NativeSR.requestPermissions()
      if (perm.speechRecognition !== 'granted') return fail('not-allowed')
      handles.push(await NativeSR.addListener('partialResults', (d) => {
        last = (d && d.matches && d.matches[0]) || ''
        onText(finalText, last)
      }))
      handles.push(await NativeSR.addListener('listeningState', async (d) => {
        if (d && d.status === 'stopped' && !finished) {
          finalText += last ? last + ' ' : '' // Android closed this segment: keep it
          last = ''
          if (stopped) return finish()
          if (restarts < 30) { restarts += 1; try { await begin() } catch { finish() } } else finish()
        }
      }))
      if (stopped) return finish()
      await begin()
    } catch (e) {
      fail(/permission|denied/i.test(String(e && e.message)) ? 'not-allowed' : 'error')
    }
  })()

  return {
    stop() {
      stopped = true
      NativeSR.stop().catch(() => {}).finally(() => setTimeout(finish, 300)) // let the last words arrive
    },
  }
}

let ctx = null
function tone(freq, start, dur, type = 'sine', gain = 0.12) {
  try {
    ctx = ctx || new (window.AudioContext || window.webkitAudioContext)()
    const o = ctx.createOscillator(), g = ctx.createGain()
    o.type = type; o.frequency.value = freq
    g.gain.setValueAtTime(gain, ctx.currentTime + start)
    g.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + start + dur)
    o.connect(g); g.connect(ctx.destination)
    o.start(ctx.currentTime + start); o.stop(ctx.currentTime + start + dur)
  } catch { /* audio blocked: ignore */ }
}
let muted = false
export const setMuted = (m) => { muted = m }
export const sfx = {
  tap: () => !muted && tone(520, 0, 0.06, 'triangle'),
  correct: () => { if (muted) return; tone(660, 0, 0.12); tone(880, 0.11, 0.2) },
  wrong: () => { if (muted) return; tone(220, 0, 0.2, 'sawtooth', 0.08); tone(165, 0.15, 0.25, 'sawtooth', 0.08) },
  done: () => { if (muted) return; [523, 659, 784, 1047].forEach((f, i) => tone(f, i * 0.12, 0.25)) },
}
