// Japanese audio (server TTS with browser fallback), speech recognition and tiny sound effects.
import { apiBlob } from '../api.js'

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
        const blob = await apiBlob(`/api/tts?text=${encodeURIComponent(text)}&slow=${slow}`)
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
export const recognitionSupported = () => !!SR

// Resolves with the best transcript, or rejects with an error code like "no-speech" / "not-allowed".
export function listen() {
  return new Promise((resolve, reject) => {
    if (!SR) return reject(new Error('unsupported'))
    const r = new SR()
    r.lang = 'ja-JP'
    r.interimResults = false
    r.maxAlternatives = 3
    let got = false
    r.onresult = (e) => { got = true; resolve(e.results[0][0].transcript) }
    r.onerror = (e) => reject(new Error(e.error || 'error'))
    r.onend = () => { if (!got) reject(new Error('no-speech')) }
    r.start()
  })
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
