# NIHON: Architecture

Diagrams are written in Mermaid. They show as pictures on GitHub and in most Markdown viewers (VS Code with a Mermaid extension, for example). The plain-text version under each is for viewers that do not draw them.

## 1. The whole system (as it runs today)

```mermaid
flowchart LR
    subgraph Clients
        W["Website in a browser<br/>http://localhost:8000<br/>(cookie login, service worker)"]
        A["Android app (Capacitor)<br/>header-token login<br/>server address is a setting"]
    end

    subgraph Laptop["Laptop: one FastAPI process, port 8000"]
        MW["Middleware<br/>CORS, request id, security headers, CSP, log line"]
        R["Routers<br/>auth, onboarding, lesson, chat, tts, phone"]
        S["Services<br/>plan, lesson, attempts, streak, chat, tts, accounts"]
        C["Content<br/>lesson1.py (hand-written exercises)"]
        MEM["In-memory cache and rate limits"]
        DB[("SQLite<br/>users, sessions, plans,<br/>attempts, chat, streaks")]
        TTS[("tts_cache/<br/>audio files")]
        STATIC["frontend/dist<br/>(built website)"]
        APK["apk/nihon.apk"]
    end

    subgraph Outside["Outside services (internet)"]
        OR["OpenRouter<br/>LLM: plan and chat"]
        EDGE["edge-tts / Google TTS<br/>Japanese voice"]
    end

    W -->|"/api/*"| MW
    A -->|"/api/* over Wi-Fi"| MW
    W -->|"pages and assets"| STATIC
    A -->|"download once"| APK
    MW --> R --> S
    S --> C
    S --> DB
    S --> MEM
    S --> TTS
    S -->|"guarded prompts"| OR
    S --> EDGE
```

Plain text:

```
 Website (browser) ──┐                      ┌─> OpenRouter (plan, chat)
                     ├─> FastAPI on :8000 ──┤
 Android app (Wi-Fi)─┘    middleware →      └─> edge-tts (voice)
                          routers → services
                                      ├─> SQLite (accounts, attempts, streaks)
                                      ├─> tts_cache/ (audio files)
                                      └─> in-memory cache + rate limits
 Same process also serves: frontend/dist (website), /phone (QR page), /download/nihon.apk
```

## 2. Request path inside the server

```mermaid
flowchart TD
    REQ["Request"] --> CORS["CORS check"]
    CORS --> OBS["Add request id, start timer"]
    OBS --> ROUTE{"Which path?"}
    ROUTE -->|"/api/..."| AUTHZ["deps.py: read token, find user and session"]
    ROUTE -->|"/healthz, /readyz"| H["Health answer"]
    ROUTE -->|"/phone, /download/..."| LOCAL["Local-network-only check"]
    ROUTE -->|"anything else"| SPA["Serve file from dist, or index.html;<br/>404 for missing .js/.apk/.png"]
    AUTHZ --> RL["Rate limit"]
    RL --> LOGIC["Router + service logic"]
    LOGIC --> DBW["Database"]
    LOGIC --> EXT["LLM / TTS (timeouts, retry, circuit breaker)"]
    LOGIC --> RESP["Response"]
    H --> RESP
    LOCAL --> RESP
    SPA --> RESP
    RESP --> HDR["Add nosniff, no-referrer, CSP, Cache-Control, log line"]
```

## 3. Login and onboarding (why Taro asks again at every login)

```mermaid
sequenceDiagram
    participant U as User
    participant App as Web or Android app
    participant API as Server
    participant DB as Database
    participant LLM as OpenRouter

    U->>App: email and password (or guest)
    App->>API: POST /api/auth/login
    API->>DB: create AuthSession (onboarded_at = empty)
    API-->>App: access token (15 min) + refresh token (cookie, or body for the app)
    App->>API: GET /api/me
    API-->>App: onboarded = false
    App->>U: Taro asks level N5-N1 and other questions
    U->>App: answers
    App->>API: POST /api/onboarding
    API->>LLM: closed-choice answers only, JSON schema requested
    LLM-->>API: plan (or timeout)
    API->>API: validate schema, strip links and promises, else template plan
    API->>DB: save plan, set onboarded_at on this session
    API-->>App: plan
    Note over App,DB: Logout revokes the session. Next login makes a new session, so Taro asks again.
```

## 4. One lesson, online and offline

```mermaid
sequenceDiagram
    participant App as App (device)
    participant Store as IndexedDB (device)
    participant API as Server
    participant DB as Database

    App->>API: POST /api/lesson/{level}/start
    API->>DB: create attempt
    API-->>App: exercises
    App->>API: GET /api/lesson/pack/{level}
    API-->>App: offline pack (exercises + audio list)
    App->>Store: save pack and audio clips
    loop each exercise
        App->>App: local engine scores answer (same rules as server)
        App->>Store: queue the answer
        App->>API: POST answer (when reachable)
    end
    App->>API: POST /api/sync/attempts (replay queue)
    API->>DB: server re-scores, idempotent by client_id
    API-->>App: authoritative XP, hearts, streak
    Note over App,API: The server's numbers win if they differ.
```

## 5. Chat guardrails (Sensei Taro)

```mermaid
flowchart LR
    IN["User message"] --> L1["1. Sanitize<br/>length, control characters"]
    L1 --> L2["2. Rules<br/>prompt-injection and self-harm patterns"]
    L2 --> L3["3. Topic check<br/>Japanese-learning only,<br/>typo-tolerant keywords"]
    L3 -->|"on topic"| L4["4. Main model<br/>prompt from guardrails.md"]
    L3 -->|"off topic"| RED["Polite redirect"]
    L2 -->|"blocked"| SAFE["Safe fixed reply"]
    L4 --> L5["5. Output checks<br/>no prompt leak, romaji verified<br/>(pykakasi + vetted vocab)"]
    L5 -->|"fails"| FALL["Local vocabulary answer"]
    L5 -->|"passes"| OUT["Reply"]
```

## 6. Deployment today vs. a production target

```mermaid
flowchart LR
    subgraph Today["Today (home use)"]
        T1["Laptop"] --- T2["uvicorn, 1 process"] --- T3[("SQLite file")]
        T4["Phone, same Wi-Fi, http"] --> T2
    end
    subgraph Target["Production target"]
        P0["Users: web + Android (Play Store)"] --> P1["CDN + HTTPS load balancer"]
        P1 --> P2["API containers x N (stateless)"]
        P2 --> P3[("PostgreSQL + backups")]
        P2 --> P4[("Redis: cache, rate limits")]
        P2 --> P5[("Object storage: audio")]
        P2 --> P6["LLM / TTS providers"]
        P2 --> P7["Logs, metrics, alerts"]
    end
```

The step-by-step path from "Today" to "Production target" is in [production.md](production.md).

## 7. Folder map

```
SAYONARA/
  backend/app/
    main.py            front door: middleware, routers, serves the website
    api/               endpoints: auth, onboarding, lesson, chat, tts, phone
    services/          logic: plan, lesson, attempts, streak, chat, llm, tts, accounts
    core/              config, security (hashing, tokens), cache and rate limits
    content/lesson1.py hand-written lesson content for N5-N1
    db.py, models.py   database connection and tables
    deps.py            "who is calling?" for each request
  backend/tests/       automated tests
  frontend/src/        React app: screens, components, lib (engine, store, sync, media, config)
  frontend/android/    Capacitor Android project
  tools/               build_apk.ps1, run_phone.ps1, checks
  apk/                 built Android app (not in git)
```
