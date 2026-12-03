// Runs the Android app's network layer (frontend/src/api.js + lib/config.js) against a real running server.
// The app is simulated by telling @capacitor/core it is on Android, with an in-memory localStorage.
// Usage:  node tools/native_flow_check.mjs [http://localhost:8000]
globalThis.window = globalThis
globalThis.androidBridge = { postMessage() {} }          // makes Capacitor.isNativePlatform() true
const store = new Map()
globalThis.localStorage = { getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => store.set(k, String(v)), removeItem: (k) => store.delete(k) }

const SERVER = process.argv[2] || 'http://localhost:8000'
const { isNative, normalizeServer, setServer, getServer, checkServer, apiUrl } = await import('../frontend/src/lib/config.js')
const { api, setSession, tryRefresh, clearSession } = await import('../frontend/src/api.js')

let failed = 0
const ok = (cond, msg) => { console.log((cond ? 'PASS ' : 'FAIL ') + msg); if (!cond) failed++ }

ok(isNative() === true, 'the app is detected as native')
ok(normalizeServer('192.168.1.6:8000') === 'http://192.168.1.6:8000', 'address without http:// gets it added')
ok(normalizeServer(' HTTP://Laptop.local:8000/ ') === 'http://laptop.local:8000', 'address is trimmed, lower-cased, no trailing slash')
ok(normalizeServer('http://10.0.2.2:8000/phone?x=1') === 'http://10.0.2.2:8000', 'path and query are dropped')
ok(normalizeServer('') === '' && normalizeServer('http://') === '', 'empty or broken addresses are rejected')

ok(getServer() === '', 'no address saved yet (and no default baked into this run)')
ok(!(await checkServer()), 'with no address the server counts as unreachable')
ok(setServer(SERVER) === SERVER, 'address saved')
ok(apiUrl('/api/me') === SERVER + '/api/me', 'API calls are built from the saved address')
ok(await checkServer(), 'the running server answers /healthz')
ok(!(await checkServer('http://127.0.0.1:9', 1500)), 'a dead address is reported unreachable (the "Can\'t reach your laptop" case)')

// log in as a guest the way the app does: header token instead of a cookie
const login = await api('/api/auth/guest', { method: 'POST', body: { timezone: 'UTC' } })
ok(!!login.access_token && !!login.refresh_token, 'login returns an access token AND a refresh token for the app')
setSession(login)
ok(localStorage.getItem('nihon_rt') === login.refresh_token, 'the refresh token is kept in the app storage')
const me = await api('/api/me')
ok(me.user && me.user.is_guest === true, 'an authenticated call works with the access token')

// refresh rotates the token; the old one must then be refused
const first = localStorage.getItem('nihon_rt')
const r1 = await tryRefresh()
const second = localStorage.getItem('nihon_rt')
ok(!!r1 && second && second !== first, 'refresh works with the header token and rotates it')
store.set('nihon_rt', first)                                   // an attacker (or old copy) replays the previous token
const replay = await tryRefresh()
ok(replay === null, 'replaying the old refresh token is refused')
ok(localStorage.getItem('nihon_rt') === null, '...and the app drops its stored token')
const after = await api('/api/me').then(() => 'worked', (e) => 'status ' + e.status)
ok(after === 'status 401', 'after reuse detection the session is dead (' + after + ')')

// a phone that never logged in must not even try
clearSession()
ok((await tryRefresh()) === null, 'with no stored token the app goes straight to the login screen')

// a server that accepts the connection but never answers must not freeze the app (the "laptop switched off" case)
import http from 'node:http'
const silent = http.createServer(() => { /* never replies */ })
await new Promise((r) => silent.listen(0, '127.0.0.1', r))
setServer('http://127.0.0.1:' + silent.address().port)
localStorage.setItem('nihon_rt', 'some-old-token')
const started = Date.now()
const hung = await tryRefresh().then(() => 'answered', (e) => 'gave up: ' + e.name)
const secs = (Date.now() - started) / 1000
ok(hung.startsWith('gave up') && secs < 14, 'a server that never answers is given up on after ' + secs.toFixed(1) + ' s (' + hung + ')')
silent.closeAllConnections?.(); silent.close()

console.log(failed ? `\n${failed} check(s) FAILED` : '\nAll checks passed')
process.exit(failed ? 1 : 0)
