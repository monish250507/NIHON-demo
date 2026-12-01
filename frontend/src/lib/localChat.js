// Offline study buddy: looks words up in the lesson pack stored on the phone. No internet, no AI, only vetted vocabulary.
import { norm } from './engine.js'

const MACRON = { ō: ['o', 'ou', 'oo'], ū: ['u', 'uu'], ā: ['a', 'aa'], ī: ['i', 'ii'], ē: ['e', 'ei', 'ee'] }

function romajiVariants(r) {
  let outs = new Set([r.replace(/\s+/g, '').toLowerCase()])
  for (const [ch, reps] of Object.entries(MACRON)) {
    for (const o of [...outs]) if (o.includes(ch)) reps.forEach((rp) => outs.add(o.split(ch).join(rp)))
  }
  return [...outs]
}

function reply(v, text) {
  return { on_topic: true, reply: text, japanese: v.jp, reading: v.kana, romaji: v.romaji, tip: v.note || null }
}

export const OFFLINE_NOTE = 'You are offline, so I can only look up words from your lesson. Ask me again when you are back online for the full Taro!'

export function localAnswer(message, vocab) {
  if (!vocab || !vocab.length) return { on_topic: true, reply: OFFLINE_NOTE, japanese: null, reading: null, romaji: null, tip: null }
  const low = message.toLowerCase()
  const toks = low.match(/[a-zāīūēō]+|[぀-ヿ㐀-鿿]+/g) || []
  for (const v of vocab) {
    const keys = new Set([norm(v.jp), norm(v.kana), ...romajiVariants(v.romaji)])
    if (toks.some((t) => keys.has(norm(t)) || keys.has(t))) return reply(v, `${v.jp} (${v.romaji}) means “${v.en}”.`)
  }
  for (const v of vocab) {
    for (const alt of v.en.split(/[;,]/).map((a) => a.replace(/\(.*?\)/g, '').trim().toLowerCase()).filter((a) => a.length >= 3)) {
      if (new RegExp('\\b' + alt.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '\\b').test(low)) return reply(v, `“${v.en}” is ${v.jp} (${v.romaji}).`)
    }
  }
  return { on_topic: true, reply: OFFLINE_NOTE, japanese: null, reading: null, romaji: null, tip: null }
}
