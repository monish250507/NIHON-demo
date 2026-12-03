import React from 'react'
import { createRoot } from 'react-dom/client'
import { registerSW } from 'virtual:pwa-register'
import '@fontsource/nunito/latin-600.css'
import '@fontsource/nunito/latin-700.css'
import '@fontsource/nunito/latin-800.css'
import '@fontsource/nunito/latin-900.css'
import App from './App.jsx'
import { isNative } from './lib/config.js'
import './styles.css'

// Browser: a service worker makes the page load offline; a new version shows a banner and never reloads mid-lesson.
// Android app: the app files are already inside the phone, so no service worker is needed.
const updateSW = isNative()
  ? null
  : registerSW({ immediate: true, onNeedRefresh() { window.dispatchEvent(new Event('nihon-update')) } })

createRoot(document.getElementById('root')).render(<App updateSW={updateSW} />)
