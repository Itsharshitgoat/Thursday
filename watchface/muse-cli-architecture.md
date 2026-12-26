# muse-cli — Harness and Architecture (Simple Guide)

> **One line:** `muse-cli` is a terminal harness that lets you — or another AI agent — talk to your personal muse.ai agent.

This guide explains three things:

1. **What the harness is**
2. **What the architecture is** — which components are stacked on top of each other
3. **How the harness is made** — languages, files, dependencies, and release steps

---

## 1. What is "this harness"?

Your Muse agent is the **brain**. It lives far away on your **personal VM** (a small private server that belongs to your muse.ai account).

`muse-cli` is the **body and telephone line** around that brain. It does not think. It:

| Job | What it does |
| --- | --- |
| **Log in** | Reads the muse.ai login cookies you already have in your browser, then swaps them for short-lived tokens. |
| **Carry messages** | Opens one encrypted tunnel to your VM and sends requests through it. |
| **Talk to you** | Gives you commands, JSON output, a plain chat, and a full-screen terminal app. |
| **Add extras** | Voice calls, dictation, a Bluetooth watch remote, downloads, approvals, updates, demo mode. |
| **Help other agents** | Ships a skill file so coding agents can drive your Muse agent for you. |

```
   YOU (or another AI agent)
            │
            ▼
   ┌───────────────────────────────────┐
   │         muse-cli  (HARNESS)       │
   │  login · commands · UI · tunnel   │
   └─────────────────┬─────────────────┘
                     │  encrypted
                     ▼
   ┌───────────────────────────────────┐
   │   Muse agent on your personal VM  │
   │      (the brain lives here)       │
   └───────────────────────────────────┘
```

**Short definition:** the harness is everything between the user and the Muse agent: the door, the translator, and the phone line.

---

## 2. The whole stack in one picture

Think of it as **7 stacked layers**. The bottom is the foundation. The top is what you touch.

```
┌──────────────────────────────────────────────────────────────────────┐
│  L7  ENTRY POINTS    muse-cli · trd · bare muse-cli · SKILL.md      │
├──────────────────────────────────────────────────────────────────────┤
│  L6  INTERFACES      JSON CLI        plain chat     full-screen TUI │
│                      cli.py          chat.py        Bun + OpenTUI   │
├──────────────────────────────────────────────────────────────────────┤
│  L5  GLUE            tui.py launcher  ◀── JSON lines ──▶  bridge.py │
├──────────────────────────────────────────────────────────────────────┤
│  L4  CORE            gateway.py · class Gateway                     │
│                      login tokens · Noise tunnel · protobuf frames  │
├──────────────────────────────────────────────────────────────────────┤
│  L3  PROTOCOL DATA   routes.json (457 methods) · desc0.bin · desc1.bin │
├──────────────────────────────────────────────────────────────────────┤
│  L2  FEATURES        auth export · dictation · voice call · watch   │
│                      demo · updates · skill · downloads · approvals │
├──────────────────────────────────────────────────────────────────────┤
│  L1  PACKAGE & OPS   pyproject · installers · tests · CI · site     │
└──────────────────────────────────────────────────────────────────────┘
              │
              ▼
   muse.ai cloud (HTTPS login)  +  your personal VM (the Muse agent)
```

The same stack as a diagram (bottom = foundation):

```mermaid
flowchart BT
  subgraph harness["muse-cli harness — runs on your computer"]
    direction BT
    L1["L1 · Package and ops<br/>pyproject.toml · installers · tests · CI · site"] --> L2
    L2["L2 · Features<br/>auth export · dictation · voice call · watch · demo · updates · skill"] --> L3
    L3["L3 · Protocol data<br/>routes.json (457 methods) · desc0.bin · desc1.bin"] --> L4
    L4["L4 · Core<br/>gateway.py — login tokens · Noise-XX tunnel · protobuf framing"] --> L5
    L5["L5 · Glue<br/>tui.py launcher  <-->  bridge.py (JSON lines over pipes)"] --> L6
    L6["L6 · Interfaces<br/>JSON CLI (cli.py) · plain chat (chat.py) · full-screen TUI"] --> L7
    L7["L7 · Entry points<br/>muse-cli · trd · bare muse-cli · SKILL.md"]
  end
  L4 <-->|"HTTPS + WSS Noise-XX"| VM[("muse.ai cloud + your personal VM<br/>the Muse agent lives here")]
```

### Stack table (bottom → top)

| Layer | Name | Simple job | Main files | Made with |
| --- | --- | --- | --- | --- |
| **L1** | Package & ops | Build, install, test, release | `pyproject.toml`, `install.sh`, `install.ps1`, `tests/`, `.github/workflows/publish.yml` | Python packaging, Shell, PowerShell |
| **L2** | Features | Optional side services around the core | `browsers.py`, `dictation.py`, `voice_call.py`, `media.py`, `devices.py`, `ice_tcp.py`, `audio.py`, `wrist.py`, `demo.py`, `extras.py`, `update.py`, `skill.py` | Python (+ optional extras) |
| **L3** | Protocol data | Describe every server method and message shape | `routes.json`, `desc0.bin`, `desc1.bin`, `docs/PROTOCOL.md` | JSON + Protobuf descriptors |
| **L4** | Core | Log in, open the tunnel, send and receive | `gateway.py` | Python: `curl_cffi`, `noiseprotocol`, `protobuf` |
| **L5** | Glue | Start the UI and connect it to the core | `tui.py`, `bridge.py`, `docs/TUI.md` | Python (launcher + bridge) |
| **L6** | Interfaces | Three ways to use the harness | `cli.py`, `chat.py`, `tui/` | Python; TypeScript + React + OpenTUI on Bun |
| **L7** | Entry points | What the user or agent actually runs | console scripts `muse-cli`, `trd`; `skills/muse-cli/SKILL.md` | Markdown skill + Python entry points |

---

## 3. What each layer does

### L7 — Entry points (the top you touch)

| You type | What happens |
| --- | --- |
| `muse-cli <command>` | Runs a JSON command in `cli.py`. Good for scripts and agents. |
| `muse-cli` (no command) | Opens the **full-screen app** if you are in a terminal and Bun is installed. Otherwise opens the **plain chat**. |
| `trd` | Shortcut for `muse-cli tui` (the full-screen app). |
| `muse-cli chat` | Opens the plain, line-by-line chat. |
| `SKILL.md` | An agent skill. The installer copies it to `~/.agents/skills/muse-cli`. A coding agent reads it and then runs `muse-cli` commands for you. |

```
    ┌─────────────┐   ┌─────────────┐   ┌──────────────┐   ┌───────────────┐
    │  muse-cli   │   │    trd      │   │  bare        │   │  SKILL.md     │
    │  <command>  │   │  (= tui)    │   │  muse-cli    │   │  (for agents) │
    └──────┬──────┘   └──────┬──────┘   └──────┬───────┘   └───────┬───────┘
           │                 │                 │                   │
           ▼                 ▼                 ▼                   ▼
      JSON CLI           full-screen      full-screen app     runs JSON CLI
      (L6)               app (L6)         or plain chat       commands (L6)
```

### L6 — Interfaces (three doors into the same house)

| Interface | File(s) | Made with | Good for |
| --- | --- | --- | --- |
| **JSON command CLI** | `cli.py` | Python `argparse`, 64 `cmd_*` handlers | Scripts, `jq`, cron, other AI agents. Every command prints JSON (except interactive ones). Includes `raw` for all 457 gateway methods. |
| **Plain chat** | `chat.py` | Python, plain text | Screen readers and simple terminals. One message per line. |
| **Full-screen TUI** | `tui/` | TypeScript, React 19, OpenTUI, Bun | Humans. Seven views: Chat, Feed, Goals, Ideas, Tasks, Mail, Files. |

**Important rule:** the full-screen app **never talks to muse.ai directly**. It only draws the screen and sends requests to the bridge (L5).

### L5 — Glue (launcher + bridge)

```
┌──────────────────────────────────────────────────────────────────────┐
│  Terminal  (keyboard, mouse, screen)                                 │
├──────────────────────────────────────────────────────────────────────┤
│  TUI app  —  Bun 1.3.14+ · React 19 · OpenTUI 0.9.12 · TypeScript   │
│  owns the terminal · draws views · reads keys · sends bridge requests │
├──────────────────────────────────────────────────────────────────────┤
│  pipes: one JSON object per line                                     │
│  app → bridge : requests   {"id": 7, "method": "send", "params": …}  │
│  bridge → app : responses + events (no id)                           │
├──────────────────────────────────────────────────────────────────────┤
│  bridge.py  —  34 request methods · 12 event types                   │
│  one worker thread owns the main chat Gateway · polls · side sessions│
├──────────────────────────────────────────────────────────────────────┤
│  Gateway (L4)  →  muse.ai  →  your personal VM                      │
└──────────────────────────────────────────────────────────────────────┘
```

**Launcher (`tui.py`):**

1. Finds Bun (1.3.14 or newer).
2. Copies the app from `src/muse_cli/tui` to `~/.cache/muse-cli/tui/<hash>`.
3. Runs `bun install --frozen-lockfile` there once.
4. Runs `bun src/main.tsx` with the terminal attached.
5. Sets `MUSE_CLI_PYTHON` so the app knows which Python to start.

**Bridge (`bridge.py`) — the TUI's backend process:**

- The app starts it with `python -m muse_cli.bridge` (or `--demo`).
- It speaks **newline-delimited JSON** (one JSON object per line) over stdin/stdout pipes.
- It keeps the protocol on the real stdout and points normal Python `print()` output to stderr, so logs can never corrupt the protocol.
- One worker thread makes every main-chat gateway call. That keeps exactly **one reader** on the encrypted connection.
- It **polls** for new data:
  - chat history every **1 s** after a send until the agent is idle, otherwise every **8 s**
  - approvals every **5 s**
  - unread counts every **30 s**
- It emits events: `ready`, `connection`, `message`, `draft`, `thinking`, `idle`, `unread`, `approvals`, `dictation`, `voice_call`, `watch`, `log`.
- It owns the side jobs: dictation, voice calls, the watch service, and approvals.
- `demo.py` replaces the Gateway for `muse-cli tui --demo`, so you can try the UI with made-up data and no account.

Example lines on the pipe:

```json
{"id": 7, "method": "history", "params": {"session_id": null, "limit": 40}}
{"id": 7, "result": {"messages": [...]}}
{"event": "message", "data": {"session_id": null, "message": {...}}}
```

### L4 — Core Gateway (`gateway.py`)

`Gateway` is **one logged-in connection** to your personal VM. It does four things:

#### A. Login chain (HTTPS to muse.ai)

```
cookies.txt (hatch_sess, …)
      │
      ├─▶ POST https://muse.ai/api/auth/check            → access_token
      ├─▶ GET  https://muse.ai/api/session               → vm_id (your VM)
      ├─▶ POST https://muse.ai/api/hatch/token           → hatch token
      │        {vmAddress, vmName}
      │
      ▼
wss://hatch.metaaivm.com/v1/noise?vm_id=…&auth_token=…&app_id=hatch-web
      │
      ▼
Noise_XX_25519_AESGCM_SHA256 handshake (encrypted tunnel)
      │
      ▼
protobuf envelopes  →  your VM's gateway  →  chat / feed / goals / ideas / …
```

- Requests use `curl_cffi` with a **Chrome TLS fingerprint** (`impersonate="chrome"`), because the edge requires it.
- If your VM is asleep the WebSocket upgrade answers 502/503/504. The client retries, calls `/api/hatch/vm/wake` once, and tries again.
- Cookies live in `~/.config/muse-cli/cookies.txt` (mode 600). Cached tokens live in `tokens.json` (mode 600) for 15 minutes.

#### B. The tunnel in layers

```
┌─ WebSocket binary frame over TLS (curl_cffi, Chrome fingerprint) ─────────┐
│ ┌─ Noise encrypted bytes (Noise_XX_25519_AESGCM_SHA256) ────────────────┐ │
│ │ ┌─ NoiseTransportFrame (protobuf)                                      │ │
│ │ │   chunk_id · chunk_index · total_chunks · payload                    │ │
│ │ │ ┌─ ServiceRequest (protobuf)                                         │ │
│ │ │ │   service id: 0 daemon · 1 sentinel · 2 vault · 3 authd · …       │ │
│ │ │ │ ┌─ ServiceFrame (stream_id)                                        │ │
│ │ │ │ │ ┌─ ApplicationRequest (protobuf)                                 │ │
│ │ │ │ │ │   verb: POST · path: /chat/stream · headers · body             │ │
│ │ │ │ │ └────────────────────────────────────────────────────────────────┘ │
│ │ │ │ └──────────────────────────────────────────────────────────────────┘ │
│ │ │ └──────────────────────────────────────────────────────────────────────┘ │
│ │ └──────────────────────────────────────────────────────────────────────────┘ │
│ └──────────────────────────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────────────────┘
```

- A request is an HTTP-like `ApplicationRequest` (verb, path, headers, body) wrapped in protobuf envelopes.
- The route (verb, path, service, timeout) comes from `routes.json`.
- A reply is `ServiceResponse` + body chunks until `end_body`.
- Big replies (over 65,535 bytes) are split across several frames that share a `chunk_id`. The Gateway joins them.
- Subscriptions (`chat.subscribe`, `chat.stream`, …) stream **newline-delimited JSON** records in the body chunks.
- **One reader at a time.** The Noise state is stateful. Two threads reading at once would break decryption (`BAD_DECRYPT`). The Gateway has a lock as a backstop, and the bridge keeps one worker per connection.

#### C. Methods it offers

| Method | Purpose |
| --- | --- |
| `request(...)` | Send one request, return the body bytes |
| `request_to(file, ...)` | Stream a response straight into a file |
| `call_json(...)` | Send one request, parse the JSON reply |
| `subscribe_raw(...)` / `subscribe_json(...)` | Read a streaming response |
| `download_file(ref, ...)` | Fetch an agent file from `/media/raw/…` on the VM |
| `close()` | Close the tunnel |

#### D. Errors it reports

| Error | Meaning | Exit code in CLI |
| --- | --- | --- |
| `AuthError` | Missing or expired login | 2 |
| `GatewayError` | Server said no (with HTTP status + reason) | 3 |
| `TimeoutError` | No reply in time | 4 |

### L3 — Protocol data (the map of the far side)

| File | What it is | Size / note |
| --- | --- | --- |
| `routes.json` | Every gateway method the web app knows: name, HTTP verb, path, service, timeouts | **457 methods** |
| `desc0.bin`, `desc1.bin` | Protobuf descriptors for the tunnel's message shapes (`NoiseTransportFrame`, `ServiceRequest`, `ServiceResponse`, …) | Loaded at startup to build message classes |
| `docs/PROTOCOL.md` | Notes about every server quirk learned from live errors | Read before changing `gateway.py` |
| `scripts/extract_routes.py` | Rebuilds the three data files from the live muse.ai web bundle | Run this instead of editing them by hand |

The 457 methods are split across **6 services**:

| Service | ID | Routes |
| --- | ---: | ---: |
| `daemon` | 0 | 411 |
| `sentinel` | 1 | 23 |
| `authd` | 3 | 18 |
| `vault` | 2 | 2 |
| `ssh_access` | 4 | 2 |
| `yolk` | 5 | 1 |

Why generated files? The gateway API is **unversioned and reverse engineered**. Keeping the table extracted from the web bundle lets the CLI follow server changes quickly.

### L2 — Feature modules (sidecars around the core)

```
                          ┌────────────────────────────────┐
                          │           bridge.py            │
                          │  main chat Gateway (1 thread)  │
                          └───┬────────┬────────┬──────┬───┘
          ┌───────────────────┘        │        │      └─────────────────────┐
          ▼                            ▼        ▼                            ▼
   dictation.py                 voice_call.py  wrist.py                   demo.py
   Ctrl+G: mic → Voyager ASR    Ctrl+T: call   BLE X-Fit 1 watch          fake gateway
   (WebSocket)                  Cosmos/WebRTC  → Watch chat → notify      (no network)
```

| Module | What it does | Needs |
| --- | --- | --- |
| `browsers.py` | `auth export`: reads muse.ai cookies from Firefox (any OS) or Chromium browsers (macOS, decrypts with the Keychain Safe Storage key), or Chrome via `agent-browser`. Never overwrites a valid login with an empty one. | nothing extra |
| `dictation.py` | `Ctrl+G`: asks for a Voyager token, opens `wss://shortwave.meta.ai/voyager/v1/asr/duplex`, sends 16 kHz mono PCM in 80 ms frames, receives partial and final transcript. | `voice` extra on macOS/Windows for PortAudio; Linux can use `arecord` |
| `voice_call.py` | `Ctrl+T`: gets a media endpoint, sends the Cosmos JOIN (hand-written Thrift payload), runs the call lifecycle. | `voice` extra, Python 3.11+ |
| `media.py` | WebRTC audio with `aiortc`: call, session, loopback, echo. Produces the client's offer. | `aiortc`, `aioice` |
| `devices.py` | Sound card through PortAudio: 10 ms blocks, playout buffer, echo cancellation. | `sounddevice`, `pywebrtc-audio` |
| `ice_tcp.py` | Carries ICE/DTLS/SRTP over one TCP connection (RFC 4571 framing) for Cosmos calls. | patched onto `aiortc` |
| `audio.py` | One shared recorder helper (`arecord` or `ffmpeg`). | system tools |
| `wrist.py` | Noise X-Fit 1 watch daemon: BLE link, tap → record → transcribe → "Watch chat" side chat → notification. | `wrist` extra (`bleak`, `sounddevice`) |
| `extras.py` | Installs the `voice` extra into the running environment the first time a call needs it (pip or uv). | — |
| `update.py` | Checks PyPI once a day, shows a notice, and powers `muse-cli update`. | — |
| `skill.py` | Copies the bundled `SKILL.md` to `~/.agents/skills/muse-cli`. | — |
| `demo.py` | A fake gateway for `muse-cli tui --demo`. Same shapes as the real server, no network. | — |

**Optional extras** (`pyproject.toml`):

- `voice`: `aiortc`, `aioice`, `sounddevice`, `pywebrtc-audio` (Python 3.11+)
- `wrist`: `bleak`, `sounddevice`

### L1 — Package, build, release, and ops

| Piece | What it does |
| --- | --- |
| `pyproject.toml` | Hatchling build. Package name `muse-cli`, version read from `src/muse_cli/__init__.py`. Wheel includes `SKILL.md` via `force-include`. |
| `install.sh` / `install.ps1` | One-line installers: install **uv**, install the CLI with `uv tool install muse-cli`, copy the skill, install **Bun 1.3.14+**, then open the app. |
| `.github/workflows/publish.yml` | CI: install, test, build, `twine check --strict`, smoke-test the wheel. On every push to `main` it bumps the patch version, tags, publishes to PyPI, and makes a GitHub release. |
| `tests/` | 14 Python `unittest` files (network mocked, never calls muse.ai) + TUI tests with `bun:test` against an in-memory fake bridge. |
| `site/` | Static landing page, Firebase Hosting project `muse-cli-web`. |
| `scripts/bump_version.py` | Version bump used by CI. |

---

## 4. How a message travels (main flow)

Example: you type **"summarize my unread"** in the full-screen app.

### Step by step

1. **TUI** — the composer sends the text to the controller. The controller calls bridge method `send`.
2. **App → bridge** — a JSON line goes to Python's stdin:
   `{"id": 42, "method": "send", "params": {"text": "summarize my unread"}}`
3. **Bridge** — the worker thread asks `Gateway` to run the `chat.stream` route. The Gateway builds the protobuf request and sends it through the Noise tunnel.
4. **VM** — your Muse agent receives the message and starts working. The reply becomes visible in chat history as events.
5. **Bridge polls** — every second it asks `Gateway` for `chat.history`. It turns raw events into clean `Message` objects.
6. **Bridge → app** — events go out: `thinking`, then `draft` while the reply is being written, then `message`, then `idle`.
7. **TUI** — redraws the transcript. Markdown, code blocks, attachments, and cards are shown. Done.

### Sequence diagram

```mermaid
sequenceDiagram
  actor U as You
  participant T as TUI app (Bun + React)
  participant B as bridge.py (Python)
  participant G as gateway.py (Gateway)
  participant M as muse.ai + your VM
  U->>T: type message, press Enter
  T->>B: JSON line: send
  B->>G: worker thread calls Gateway
  G->>M: protobuf request over Noise tunnel
  M-->>G: stream echo, reply appears in history
  loop every 1 s until quiet
    B->>G: chat.history
    G->>M: request
    M-->>G: history events
    G-->>B: parsed messages
    B-->>T: thinking, draft, message, idle
  end
  T-->>U: reply appears and streams in
```

### ASCII version

```
 You            TUI app (Bun)        bridge.py           Gateway           muse.ai / VM
  │  type msg       │                    │                   │                  │
  ├────────────────▶│  {"id":42,         │                   │                  │
  │                 │   "method":"send"} │                   │                  │
  │                 ├───────────────────▶│  worker thread    │                  │
  │                 │                    ├──────────────────▶│  Noise tunnel    │
  │                 │                    │                   ├─────────────────▶│
  │                 │                    │                   │◀── reply/events ─┤
  │                 │  thinking          │◀── poll history ──┤                  │
  │                 │◀───────────────────┤  (1 s while busy) │                  │
  │◀────────────────┤  draft → message → idle                │                  │
```

### Why does `send` poll history instead of reading live events?

Because the live `chat.subscribe` stream is not complete. Threaded replies never arrive there, and live events use different shapes. **History is the source of truth.** `send` records the newest history `seq` before sending, then waits for replies after that point. This is a deliberate design choice (see `docs/PROTOCOL.md`).

---

## 5. Process and network map

```
┌──────────────────────────── YOUR COMPUTER ─────────────────────────────┐
│                                                                         │
│   Terminal                                                              │
│      │                                                                  │
│      ▼                                                                  │
│   TUI app (Bun + React + OpenTUI)                                       │
│      │  stdin/stdout: JSON lines (one object per line)                  │
│      ▼                                                                  │
│   bridge.py  ── owns ──▶ dictation · voice call · watch · approvals     │
│      │                                                                  │
│      ▼                                                                  │
│   Gateway (gateway.py)  ◀── reads ──▶ cookies.txt · tokens.json         │
│      │                                                                  │
└──────┼──────────────────────────────────────────────────────────────────┘
       │
       ├── HTTPS ──▶ muse.ai          (login, tokens, VM lookup, wake)
       ├── WSS  ───▶ hatch.metaaivm.com/v1/noise  (encrypted tunnel)
       │                   │
       │                   ▼
       │            your personal VM  (Muse agent, services daemon/sentinel/vault/authd/…)
       │
       ├── WSS  ───▶ shortwave.meta.ai   (Voyager speech-to-text, dictation only)
       ├── ICE-TCP ▶ Cosmos media server (voice calls only)
       └── BLE  ───▶ Noise X-Fit 1 watch (watch remote only)
```

The same map as a diagram:

```mermaid
flowchart LR
  subgraph pc["Your computer"]
    TERM["Terminal"] --> TUI["TUI app<br/>Bun + React + OpenTUI"]
    TUI <-->|"JSON lines over pipes"| BR["bridge.py"]
    BR --- FEAT["Side services<br/>dictation · voice call · watch · approvals"]
    BR --> GW["Gateway<br/>gateway.py"]
    GW --- DISK[("~/.config/muse-cli<br/>cookies · tokens · state")]
  end
  GW -->|"HTTPS"| MUSE["muse.ai<br/>login + tokens"]
  GW <-->|"WSS Noise-XX"| HATCH["hatch.metaaivm.com"]
  HATCH <--> VM["Your personal VM<br/>Muse agent + services"]
  FEAT -.->|"WSS"| ASR["Voyager ASR"]
  FEAT -.->|"ICE-TCP / WebRTC"| COSMOS["Cosmos voice media"]
  FEAT -.->|"BLE"| WATCH["Noise X-Fit 1 watch"]
```

> Note: the plain chat (`chat.py`) and the JSON CLI (`cli.py`) skip the bridge. They use `Gateway` directly.

---

## 6. The two doors into the harness

```
              HUMAN DOOR                              MACHINE DOOR
        ┌──────────────────────┐               ┌────────────────────────┐
        │ muse-cli (full TUI)  │               │ coding agent reads     │
        │ muse-cli chat        │               │ SKILL.md, then runs    │
        │                      │               │ `muse-cli <command>`   │
        └──────────┬───────────┘               └───────────┬────────────┘
                   │                                       │
                   ▼                                       ▼
             bridge.py or chat.py                    cli.py (JSON in/out)
                   │                                       │
                   └───────────────┬───────────────────────┘
                                   ▼
                         gateway.py → your VM
```

- **Human door:** full-screen app, plain chat. Made for eyes and fingers.
- **Machine door:** every other command prints **JSON to stdout**, notices to stderr, and uses clear exit codes. Agents pipe it into `jq` or read it directly.
- **`raw` escape hatch:** `muse-cli raw <method> --body '{}'` can call any of the 457 methods.

---

## 7. Where state lives on your computer

| Path | What it holds | Notes |
| --- | --- | --- |
| `~/.config/muse-cli/cookies.txt` | Your muse.ai browser login (`hatch_sess`, …) | Mode 600. Never printed or logged. |
| `~/.config/muse-cli/tokens.json` | Cached access/gateway tokens | Mode 600, keyed by a hash of the cookies, 15 min. |
| `~/.config/muse-cli/config.json` | CLI config (VM id, node id) | — |
| `~/.config/muse-cli/chat.json` | Last chat open in the TUI | — |
| `~/.config/muse-cli/chat_history` | Plain chat memory | — |
| `~/.config/muse-cli/wrist.json` | Last watch address, primed Watch chats | `wrist` feature |
| `~/.config/muse-cli/update.json` | Last update check | — |
| `~/.config/muse-cli/tui.log` | TUI/bridge log | Logs from Python bridge go here. |
| `~/.cache/muse-cli/tui/<hash>/` | Copied TUI app + installed Bun packages | Rebuilt when app files change. |
| `~/Downloads/muse/` | Default folder for files downloaded from the TUI | `muse-cli download` uses `-o` instead. |

---

## 8. How this harness is made (the recipe)

### Two languages, two runtimes

| Part | Language / runtime | Why |
| --- | --- | --- |
| Everything behind the screen | **Python 3.10+**, standard-library-first | Easy networking, crypto, audio, tests; tiny dependency list. |
| Full-screen interface | **TypeScript + React 19 + OpenTUI**, running on **Bun 1.3.14+** | Fast terminal renderer with real components, Markdown, mouse support. |
| Connection between them | **JSON lines** over stdin/stdout pipes | Simple, debuggable, language-neutral. |

### Dependencies

- **Core Python (3):** `curl_cffi`, `noiseprotocol`, `protobuf`
- **Voice extra:** `aiortc`, `aioice`, `sounddevice`, `pywebrtc-audio`
- **Wrist extra:** `bleak`, `sounddevice`
- **TUI:** `@opentui/core`, `@opentui/react`, `react`, plus `typescript` for dev

### Build and ship

```
source code
   │
   ├── hatchling ──▶ wheel (src/muse_cli + routes.json + desc*.bin + SKILL.md)
   │                    │
   │                    └──▶ PyPI  (muse-cli)
   │
   ├── install.sh / install.ps1 ──▶ uv + muse-cli + skill + Bun
   │
   └── push to main ──▶ publish.yml: test → build → twine check → smoke test
                         → bump patch → tag → PyPI → GitHub release
```

- `muse-cli` and `trd` are **console scripts** defined in `pyproject.toml`:
  - `muse-cli` → `muse_cli.cli:main`
  - `trd` → `muse_cli.cli:main_trd` (which calls `main(["tui", ...])`)
- Merging a PR to `main` **is** a release (unless only README/assets/site changed).
- The bundled skill is also packaged inside the wheel, so `muse-cli update` can refresh it.

### Small numbers worth knowing (this checkout, v0.3.38)

| Thing | Count |
| --- | ---: |
| Gateway methods in `routes.json` | 457 |
| Gateway services | 6 |
| CLI command handlers (`cmd_*`) | 64 |
| Bridge request methods | 34 |
| Bridge event types | 12 |
| Python modules in `src/muse_cli` | 19 (~9,400 lines) |
| Full-screen app source | TypeScript/TSX on OpenTUI + React (~4,800 lines) |
| Python test files | 14 |
| Core Python runtime dependencies | 3 |
| Console commands | 2 (`muse-cli`, `trd`) |

---

## 9. Repository map (where to look)

```
muse-cli/
├── src/muse_cli/
│   ├── cli.py            argparse setup, every cmd_* command, `trd` entry
│   ├── chat.py           plain line-by-line chat
│   ├── tui.py            launcher for the full-screen app (finds Bun, caches app)
│   ├── tui/              full-screen app: TypeScript, React, OpenTUI, Bun
│   │   └── src/          main.tsx, app.tsx, controller.ts, store.ts, bridge.ts, …
│   ├── bridge.py         TUI backend process: JSON lines over pipes, polling, side sessions
│   ├── gateway.py        login, Noise tunnel, protobuf framing, requests, downloads
│   ├── routes.json       457 gateway methods (generated)
│   ├── desc0.bin          protobuf descriptors (generated)
│   ├── desc1.bin
│   ├── browsers.py       cookie export from browsers
│   ├── dictation.py      Voyager speech-to-text
│   ├── voice_call.py     Cosmos call signaling
│   ├── media.py          WebRTC audio
│   ├── devices.py        PortAudio sound card + echo cancellation
│   ├── ice_tcp.py        ICE-TCP media transport
│   ├── audio.py          shared recorder helper
│   ├── wrist.py          Noise X-Fit 1 watch daemon
│   ├── demo.py           fake gateway for --demo
│   ├── extras.py         install voice extra on first use
│   ├── update.py         PyPI update notice and `muse-cli update`
│   ├── skill.py          installs bundled SKILL.md
│   └── __init__.py       __version__
├── docs/
│   ├── PROTOCOL.md       protocol notes and server quirks
│   └── TUI.md            TUI + bridge protocol reference
├── skills/muse-cli/      SKILL.md for coding agents
├── tests/                unittest + TUI bun:test
├── scripts/              bump_version.py, extract_routes.py
├── site/                 landing page (Firebase Hosting)
├── install.sh / install.ps1
├── pyproject.toml
└── AGENTS.md             contributor and release rules
```

---

## 10. Mini dictionary

| Word | Plain meaning |
| --- | --- |
| **Harness** | The tool around the AI agent: login, transport, interface, extras. Here: `muse-cli`. |
| **VM** | Your personal virtual machine at muse.ai. The Muse agent and its services run there. |
| **Gateway** | Two meanings: (1) the muse.ai/VM side that receives requests; (2) the Python class `Gateway` in `gateway.py` that talks to it. |
| **Noise / Noise-XX** | A modern encryption handshake and tunnel protocol. The client and VM use it so nobody in between can read or change traffic. |
| **Protobuf** | Google's binary data format. Messages have typed fields described in `desc0.bin` / `desc1.bin`. |
| **Envelope** | An outer message that carries an inner message. `ServiceRequest` carries `ApplicationRequest`, for example. |
| **Chunk** | One piece of a big reply. Chunks share a `chunk_id` and are joined in order. |
| **Bridge** | The Python process `bridge.py` that sits between the TUI app and the Gateway. |
| **TUI** | Text User Interface — the full-screen terminal app (`muse-cli tui`, `trd`). |
| **CLI** | Command-Line Interface — the normal `muse-cli <command>` commands. |
| **Skill** | A Markdown instruction file that tells a coding agent how to use `muse-cli`. |
| **Extra** | An optional group of Python dependencies (`muse-cli[voice]`, `muse-cli[wrist]`). |
| **Route** | One gateway method entry in `routes.json`: name, verb, path, service. |
| **Side chat** | A separate conversation (thread) beside the main chat. |

---

## 11. The whole thing in one final picture

```
                              YOU / ANOTHER AGENT
                                       │
        ┌──────────────────────────────┼──────────────────────────────┐
        │                              ▼                              │
        │                     muse-cli (entry)                        │
        │          ┌───────────────────┼───────────────────┐          │
        │          ▼                   ▼                   ▼          │
        │    JSON CLI (cli.py)   plain chat (chat.py)   TUI app      │
        │          │                   │                   │          │
        │          │                   │            JSON lines (pipes)│
        │          │                   │                   ▼          │
        │          │                   │             bridge.py        │
        │          │                   │            (poll · sidecars)│
        │          └─────────┬─────────┴───────────┬──────┘          │
        │                    ▼                     ▼                 │
        │              gateway.py  ◀──────  routes.json + desc*.bin   │
        │                    │                                        │
        └────────────────────┼────────────────────────────────────────┘
                             │
                   HTTPS login  +  WSS Noise-XX tunnel
                             │
                             ▼
              muse.ai cloud + your personal VM
              (the Muse agent thinks and remembers here)
```

**In one sentence:** `muse-cli` is a thin, well-layered harness — a Python gateway core, a JSON-lines bridge, and a few terminal interfaces — that turns your encrypted tunnel to a personal Muse VM into commands, a chat, and a full-screen app.
