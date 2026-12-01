import { motion } from 'framer-motion'

// Taro: white body, red hinomaru on the chest (Japanese flag colours).
// mood: happy | wave | think | cheer | oops | sleepy
export default function Mascot({ mood = 'happy', size = 120 }) {
  const eyes = {
    happy: <><circle cx="42" cy="58" r="5" fill="#1f1f2e" /><circle cx="78" cy="58" r="5" fill="#1f1f2e" /></>,
    wave: <><circle cx="42" cy="58" r="5" fill="#1f1f2e" /><circle cx="78" cy="58" r="5" fill="#1f1f2e" /></>,
    think: <><circle cx="44" cy="58" r="5" fill="#1f1f2e" /><circle cx="80" cy="56" r="5" fill="#1f1f2e" /></>,
    cheer: <><path d="M36 60 q6 -9 12 0" stroke="#1f1f2e" strokeWidth="4" fill="none" strokeLinecap="round" /><path d="M72 60 q6 -9 12 0" stroke="#1f1f2e" strokeWidth="4" fill="none" strokeLinecap="round" /></>,
    oops: <><path d="M37 56 l10 6 M47 56 l-10 6" stroke="#1f1f2e" strokeWidth="4" strokeLinecap="round" /><path d="M73 56 l10 6 M83 56 l-10 6" stroke="#1f1f2e" strokeWidth="4" strokeLinecap="round" /></>,
    sleepy: <><path d="M36 60 h12 M72 60 h12" stroke="#1f1f2e" strokeWidth="4" strokeLinecap="round" /></>,
  }[mood]
  const mouth = {
    happy: <path d="M52 72 q8 8 16 0" stroke="#1f1f2e" strokeWidth="3.5" fill="none" strokeLinecap="round" />,
    wave: <path d="M52 72 q8 8 16 0" stroke="#1f1f2e" strokeWidth="3.5" fill="none" strokeLinecap="round" />,
    think: <path d="M54 75 h12" stroke="#1f1f2e" strokeWidth="3.5" strokeLinecap="round" />,
    cheer: <path d="M50 70 q10 14 20 0 z" fill="#bc002d" stroke="#1f1f2e" strokeWidth="3" strokeLinejoin="round" />,
    oops: <path d="M52 78 q8 -8 16 0" stroke="#1f1f2e" strokeWidth="3.5" fill="none" strokeLinecap="round" />,
    sleepy: <circle cx="60" cy="76" r="3" fill="#1f1f2e" />,
  }[mood]

  return (
    <motion.svg
      width={size} height={size} viewBox="0 0 120 120" role="img" aria-label="Taro the mascot"
      animate={mood === 'cheer' ? { y: [0, -8, 0] } : mood === 'oops' ? { x: [0, -4, 4, -4, 0] } : { y: [0, -3, 0] }}
      transition={{ duration: mood === 'oops' ? 0.4 : 2.2, repeat: mood === 'oops' ? 0 : Infinity, ease: 'easeInOut' }}
    >
      {/* ears */}
      <path d="M22 40 L26 8 L54 28 Z" fill="#fff" stroke="#e2dccf" strokeWidth="3" strokeLinejoin="round" />
      <path d="M98 40 L94 8 L66 28 Z" fill="#fff" stroke="#e2dccf" strokeWidth="3" strokeLinejoin="round" />
      <path d="M29 30 L30 17 L42 27 Z" fill="#bc002d" />
      <path d="M91 30 L90 17 L78 27 Z" fill="#bc002d" />
      {/* body */}
      <ellipse cx="60" cy="72" rx="46" ry="42" fill="#fff" stroke="#e2dccf" strokeWidth="3" />
      {/* arm */}
      {mood === 'wave' ? (
        <motion.path d="M100 66 q14 -14 8 -30" stroke="#e2dccf" strokeWidth="9" fill="none" strokeLinecap="round"
          animate={{ rotate: [0, 18, 0] }} style={{ originX: '100px', originY: '66px' }} transition={{ duration: 0.8, repeat: Infinity }} />
      ) : null}
      {eyes}
      {mouth}
      <circle cx="30" cy="70" r="6" fill="#ffb3c1" opacity="0.7" />
      <circle cx="90" cy="70" r="6" fill="#ffb3c1" opacity="0.7" />
      {/* hinomaru on the chest */}
      <circle cx="60" cy="102" r="11" fill="#bc002d" />
    </motion.svg>
  )
}
