import React from 'react'
import { createRoot } from 'react-dom/client'
import { registerSW } from 'virtual:pwa-register'
import App from './App.jsx'
import './styles.css'

// Service worker: makes the app load offline. A new version is announced with a banner, never forced mid-lesson.
const updateSW = registerSW({
  immediate: true,
  onNeedRefresh() { window.dispatchEvent(new Event('nihon-update')) },
})

createRoot(document.getElementById('root')).render(<App updateSW={updateSW} />)
