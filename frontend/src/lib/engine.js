// Plays a lesson entirely on the device. This is a port of the server's scoring (backend/app/services/attempts.py),
// so what the learner sees offline matches what the server later awards. The server re-scores every attempt on sync,
// so the numbers shown here are provisional.

export const XP = { correct: 10, combo: 5, redeem: 5, perfect: 20 }
export const MAX_HEARTS = 5
export const SKIPPABLE = new Set(['listen', 'type_hear', 'speak'])
const SPEAK_PASS = 0.75

const PUNCT = /[\s。、，．,.!?！？'’"「」『』・~〜-]+/g

export function norm(s) {
  let t = String(s ?? '').normalize('NFKC').toLowerCase()
  let out = ''
  for (const ch of t) {
    const o = ch.codePointAt(0)
    out += o >= 0x30a1 && o <= 0x30f6 ? String.fromCodePoint(o - 0x60) : ch // katakana -> hiragana
  }
  return out.replace(PUNCT, '')
}

// Same measure as Python's difflib.SequenceMatcher(None, a, b).ratio()
export function similarity(a, b) {
  const A = Array.from(a), B = Array.from(b)
  if (!A.length && !B.length) return 1
  const matches = (alo, ahi, blo, bhi) => {
    if (alo >= ahi || blo >= bhi) return 0
    let bi = alo, bj = blo, bk = 0
    for (let i = alo; i < ahi; i++) {
      for (let j = blo; j < bhi; j++) {
        let k = 0
        while (i + k < ahi && j + k < bhi && A[i + k] === B[j + k]) k++
        if (k > bk) { bi = i; bj = j; bk = k }
      }
    }
    if (!bk) return 0
    return bk + matches(alo, bi, blo, bj) + matches(bi + bk, ahi, bj + bk, bhi)
  }
  return (2 * matches(0, A.length, 0, B.length)) / (A.length + B.length)
}

export function check(key, answer) {
  const t = key.type
  const extra = {}
  if (t === 'intro') return [true, '', extra]
  if (['mc', 'listen', 'fill', 'reading', 'dialogue'].includes(t)) return [norm(answer) === norm(key.answer), key.answer, extra]
  if (t === 'word_bank') {
    const toks = Array.isArray(answer) ? answer : String(answer).split(/\s+/)
    return [norm(toks.join('')) === norm(key.answer), key.answer, extra]
  }
  if (t === 'type_hear') return [key.accept.some((a) => norm(a) === norm(answer)), key.answer, extra]
  if (t === 'speak') {
    const said = norm(answer)
    const best = Math.max(0, ...key.targets.map((x) => similarity(said, norm(x))))
    extra.similarity = Math.round(best * 100) / 100
    return [best >= SPEAK_PASS && !!said, key.answer, extra]
  }
  if (t === 'match') {
    const pairs = answer && answer.pairs
    const ok = !!pairs && Object.keys(key.pairs).length === Object.keys(pairs).length && Object.entries(key.pairs).every(([k, v]) => pairs[k] === v)
    extra.mistakes = Number((answer && answer.mistakes) || 0)
    return [ok, '', extra]
  }
  return [false, '', extra]
}

export const checkPair = (pack, exId, left, right) => !!pack.keys[exId] && pack.keys[exId].pairs[left] === right

const uuid = () => (crypto.randomUUID ? crypto.randomUUID() : 'a' + Date.now().toString(36) + Math.random().toString(36).slice(2, 12))

export function newAttempt(pack) {
  return {
    id: uuid(), level: pack.level, startedAt: new Date().toISOString(), hearts: MAX_HEARTS, xp: 0, combo: 0,
    correctFirst: 0, wrongCount: 0, gradable: 0, resolved: [], wrong: [], redeemed: [], log: [], status: 'active',
  }
}

// Scores one answer and mutates the attempt. Returns the same shape the server returns.
export function applyAnswer(pack, att, eid, answer, skipped = false) {
  const key = pack.keys[eid]
  if (!key || att.status !== 'active' || att.resolved.includes(eid)) return null
  const out = { correct: true, correct_answer: '', explanation: '', xp_gained: 0, requeue: false, skipped: false, failed: false }
  const entry = { exercise_id: eid, answer: key.type === 'intro' ? 'ack' : answer ?? null, skipped: !!skipped }

  if (key.type === 'intro') {
    att.resolved.push(eid)
  } else if (skipped) {
    if (!SKIPPABLE.has(key.type)) return null
    att.resolved.push(eid)
    out.skipped = true
  } else {
    const [ok, shown, extra] = check(key, answer)
    Object.assign(out, { correct: ok, correct_answer: shown, explanation: key.why || '' })
    if (extra.similarity !== undefined) out.similarity = extra.similarity
    const first = !att.wrong.includes(eid)
    if (first) att.gradable += 1
    if (ok) {
      let gain
      if (first) {
        att.correctFirst += 1
        const clean = key.type !== 'match' || (extra.mistakes || 0) === 0
        gain = clean ? XP.correct : Math.floor(XP.correct / 2)
        att.combo = clean ? att.combo + 1 : 0
        if (clean && att.combo % 3 === 0) gain += XP.combo
      } else {
        gain = XP.redeem
        att.redeemed.push(eid)
        att.combo = 0
      }
      att.xp += gain
      out.xp_gained = gain
      att.resolved.push(eid)
    } else {
      att.hearts -= 1
      att.combo = 0
      if (first) { att.wrongCount += 1; att.wrong.push(eid) }
      out.requeue = att.hearts > 0
      if (att.hearts <= 0) { att.status = 'failed'; out.failed = true }
    }
  }
  att.log.push(entry)
  return { ...out, hearts: att.hearts, combo: att.combo, xp: att.xp }
}

export function isFinished(pack, att) {
  return att.resolved.length === Object.keys(pack.keys).length
}

// Called when every exercise is resolved (or hearts ran out). Provisional numbers; the server decides on sync.
export function finish(att) {
  const completed = att.status !== 'failed'
  const perfect = completed && att.wrongCount === 0 && att.gradable > 0
  const bonus = perfect ? XP.perfect : 0
  if (completed) att.status = 'completed'
  att.xp += bonus
  const seconds = Math.max(1, Math.round((Date.now() - Date.parse(att.startedAt)) / 1000))
  return {
    status: att.status, xp: att.xp, perfect, perfect_bonus: bonus, seconds, hearts: att.hearts,
    accuracy: att.gradable ? Math.round((100 * att.correctFirst) / att.gradable) : 100,
  }
}

// ---- streak (provisional, mirrors backend/app/services/streak.py using the device's calendar day)
export const dayStr = (d = new Date()) => d.toLocaleDateString('en-CA') // YYYY-MM-DD in local time

export function buildWeek(activeDates, today = dayStr()) {
  const set = new Set(activeDates)
  const out = []
  for (let i = 6; i >= 0; i--) {
    const d = new Date(); d.setHours(12, 0, 0, 0); d.setDate(d.getDate() - i)
    const s = dayStr(d)
    out.push({ date: s, label: d.toLocaleDateString('en-US', { weekday: 'short' })[0], active: set.has(s), today: s === today })
  }
  return out
}

export function applyCompletion(progress, result, level, completed) {
  const p = { ...(progress || { total_xp: 0, streak: 0, longest: 0, last_active_date: null, week: [], levels: {} }) }
  const today = dayStr()
  p.total_xp = (p.total_xp || 0) + result.xp
  let extended = false
  if (completed) {
    const last = p.last_active_date
    const gap = last ? Math.round((Date.parse(today) - Date.parse(last)) / 86400000) : null
    if (gap === null || gap >= 2) { p.streak = 1; extended = true }
    else if (gap === 1) { p.streak = (p.streak || 0) + 1; extended = true }
    else if (gap === 0 && !p.streak) { p.streak = 1; extended = true }
    p.longest = Math.max(p.longest || 0, p.streak)
    p.last_active_date = today
    const active = new Set((p.week || []).filter((d) => d.active).map((d) => d.date)); active.add(today)
    p.week = buildWeek(active, today)
    const prev = (p.levels || {})[level]
    p.levels = { ...(p.levels || {}), [level]: { completed: true, accuracy: Math.max(result.accuracy, prev ? prev.accuracy : 0) } }
  }
  p.today = today
  return { progress: p, streak: { extended, current: p.streak || 0, longest: p.longest || 0, total_xp: p.total_xp } }
}
