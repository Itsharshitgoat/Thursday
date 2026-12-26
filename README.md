<div align="center">

# Thursday

### Calling Thursday from the watch.

A **Noise X-Fit 1 (HRX Edition)** smartwatch turned into a wrist trigger for a personal
[Muse (muse.ai)](https://muse.ai) AI agent — together with the terminal harness that powers it,
the custom animated watchface toolchain built for it, and the complete reverse-engineering report
behind it.

</div>

---

## What is this repository?

**Thursday** is Harshit's personal Muse agent. This repository is the full working report of the
project **"Calling Thursday from the watch"**: press a button on your wrist, say what you want, and
Thursday does the task and sends a short reply back to your wrist.

The watch itself is a closed, sealed fitness band with no microphone, no speaker and no way to run
custom code. So the architecture is:

> **watch = wrist trigger + notification display** ·
> **Mac / phone = recording, reasoning, task execution, speech**

This repo contains three things:

| Folder | What it is |
| --- | --- |
| [`muse-cli/`](muse-cli/) | The terminal harness for muse.ai — CLI, plain chat, full-screen TUI, encrypted gateway tunnel, voice calls, dictation, **and the Noise X-Fit 1 wrist daemon** (`muse-cli wrist` / `/watch`). |
| [`watchface/`](watchface/) | Custom animated watchface toolchain for the X-Fit 1: builder (`make_face.py`), BLE uploader (`upload_watchface.py`), read-only diagnostics (`watch_diag.py`, `probe_prepare.py`), previews, binaries, upload logs, and the `muse-cli` architecture guide. |
| [`xfit 1 info/ReadME.md`](xfit%201%20info/ReadME.md) | The **X-Fit 1 knowledge base**: 30 sections (~2,000 lines) documenting everything learned about the watch — BLE GATT profile, the AB and protobuf protocols, health data, watchface binary formats, OTA/SDK findings, SoC identification, emoji rendering, and every watchface revision. |

The root [`LICENSE`](LICENSE) is MIT (© 2026 Harshit). `muse-cli/` is MIT-licensed open-source
software by Nik Ships (see [`muse-cli/LICENSE`](muse-cli/LICENSE)).

---

## The idea: "Calling Thursday from the watch"

```
   TAP watch                     SPEAK                         THINK & ACT
┌───────────────┐        ┌─────────────────────┐        ┌─────────────────────────┐
│ Noise X-Fit 1 │  BLE   │ Mac / phone         │  WSS   │ Thursday (Muse agent)   │
│ "find my      │───────▶│ shows "Thursday"    │───────▶│ "Watch chat" side chat  │
│  phone" (0x07)│        │ incoming call,      │ Noise  │ does the task, replies  │
│               │        │ records microphone, │ tunnel │ in 2 short ASCII lines  │
│               │        │ transcribes (ASR)   │        │                         │
└───────────────┘        └─────────┬───────────┘        └────────────┬────────────┘
       ▲                           │                                 │
       │  notification (0x7F)      │  transcript                     │ 2-line reply
       └───────────────────────────┴─────────────────────────────────┘
              the reply lands on the watch as a tiny notification
```

**The loop (as implemented in `muse-cli/src/muse_cli/wrist.py`):**

1. **Tap "find my phone"** on the watch. The watch sends the AB key `0x07` over BLE.
2. The daemon pushes an incoming call screen from **"Thursday"** to the watch (`0x7F 01 00`) and
   starts recording the Mac microphone (transcribed with the Voyager ASR WebSocket).
3. **End the call on the watch** (end button `0x0C`, quick reply `0x40`, or dismiss echo
   `0x7F 21 00`). Recording stops, the audio is transcribed, and the transcript is sent to the
   agent's **"Watch chat"** side chat (created if missing, primed once with a setup brief).
4. Thursday acts on the request and replies in **two short plain-ASCII lines** (line 1: what it
   did, ≤ 45 chars; line 2: where it is / what happens next, ≤ 110 chars). The reply is pushed to
   the watch as a notification (`0x7F 1D 06`).
5. The same thing is available inside the full-screen app: it auto-connects the watch on launch and
   the sidebar shows `● Watch connected` (`/watch`, `/watch off`).

Why the watch is only a trigger: it has no microphone, no speaker, no standard HID/Battery/Heart-Rate
services and a closed RTOS with no practical custom-OS path (see the knowledge base §3, §5, §17,
§19–21). The watch is a "dumb terminal": the host sets state, the watch renders it and reports taps
back.

---

## Repository map

```
Thursday/
├── README.md                          ← this file
├── LICENSE                            ← MIT (© 2026 Harshit)
├── .gitignore
│
├── muse-cli/                          ← terminal harness for muse.ai (v0.3.38)
│   ├── README.md · README.zh.md       ← user guide (install, login, commands, TUI, wrist trigger)
│   ├── AGENTS.md                      ← contributor / release rules and repo map
│   ├── pyproject.toml · uv.lock       ← packaging (hatchling), extras: voice, wrist
│   ├── install.sh · install.ps1       ← one-line installers (uv, CLI, skill, Bun)
│   ├── docs/PROTOCOL.md               ← gateway protocol notes (auth, Noise tunnel, framing)
│   ├── docs/TUI.md                    ← full-screen app + bridge protocol reference
│   ├── skills/muse-cli/SKILL.md       ← agent skill for coding agents
│   ├── src/muse_cli/
│   │   ├── cli.py                     ← argparse + 64 cmd_* handlers (muse-cli, trd)
│   │   ├── chat.py                    ← plain line-by-line chat
│   │   ├── tui.py · bridge.py         ← TUI launcher + JSON-lines backend process
│   │   ├── tui/                       ← full-screen app: TypeScript, React 19, OpenTUI, Bun
│   │   ├── gateway.py                 ← login tokens, Noise-XX tunnel, protobuf framing
│   │   ├── wrist.py                   ← Noise X-Fit 1 watch daemon (tap → record → ask → notify)
│   │   ├── dictation.py · voice_call.py · media.py · devices.py · ice_tcp.py · audio.py
│   │   ├── browsers.py                ← cookie export from Firefox / Chromium / agent-browser
│   │   ├── demo.py · extras.py · update.py · skill.py
│   │   └── routes.json · desc0.bin · desc1.bin   ← 457 gateway methods + protobuf descriptors
│   ├── tests/                         ← 14 Python unittest files + TUI bun:test tests
│   ├── scripts/ · site/ · assets/     ← version bump, route extractor, landing page, artwork
│   └── .github/workflows/publish.yml  ← CI: test → build → PyPI → GitHub release
│
├── watchface/                         ← custom animated watchface for the X-Fit 1
│   ├── make_face.py                   ← builds animated_face.bin from layout_F.png (+ previews, --self-test)
│   ├── upload_watchface.py            ← BLE uploader: PB handshake, PREPARE, BigData blocks (+ --self-test, --dry-run)
│   ├── watch_diag.py                  ← read-only BLE health probe (PING / GET_INSTALLED_LIST RTT)
│   ├── probe_prepare.py               ← PREPARE size-acceptance probe
│   ├── layout_F.png                   ← 360×400 reference face (two rounded eyes + smile arc)
│   ├── New face.gif                   ← original single-frame source art (280×456, rotated 90° CW)
│   ├── animated_face.bin              ← current binary: revision 8 (1,363,536 B)
│   ├── animated_face_rev5.bin         ← kept revision 5 (1,836,336 B)
│   ├── animated_face_rev6.bin         ← kept revision 6 (980,456 B)
│   ├── preview_full.png · preview_half.png · preview_closed.png · preview_states.png
│   ├── upload_run8.log … upload_run13.log   ← live upload logs for every revision
│   └── muse-cli-architecture.md       ← simple 7-layer guide to how muse-cli is built
│
└── xfit 1 info/
    └── ReadME.md                      ← the Noise X-Fit 1 knowledge base (30 sections)
```

---

## Part 1 — `muse-cli/`: the terminal harness

`muse-cli` is everything between you (or another AI agent) and your Muse agent on your personal
muse.ai VM. It logs in with your browser cookies, opens one encrypted Noise-XX WebSocket tunnel, and
exposes the agent through three interfaces:

- **JSON CLI** — `muse-cli <command>` prints JSON, for scripts, `jq`, cron and other agents.
  `muse-cli raw <method>` reaches all **457** gateway methods.
- **Plain chat** — `muse-cli chat` (line-by-line, screen-reader friendly).
- **Full-screen TUI** — `muse-cli tui` (also `trd`, or bare `muse-cli` with Bun installed):
  TypeScript + React 19 + OpenTUI on Bun, with Chat, Feed, Goals, Ideas, Tasks, Mail and Files views.
  It never talks to muse.ai directly; it speaks newline-delimited JSON to `bridge.py`, which owns
  the `Gateway`.

**The 7 layers** (full explanation with diagrams in
[`watchface/muse-cli-architecture.md`](watchface/muse-cli-architecture.md)):

| Layer | Name | Main files |
| --- | --- | --- |
| L7 | Entry points (`muse-cli`, `trd`, bare `muse-cli`, `SKILL.md`) | console scripts, `skills/muse-cli/SKILL.md` |
| L6 | Interfaces (JSON CLI, plain chat, full-screen TUI) | `cli.py`, `chat.py`, `tui/` |
| L5 | Glue (TUI launcher + bridge, 34 request methods, 12 event types) | `tui.py`, `bridge.py` |
| L4 | Core gateway (login chain, Noise tunnel, protobuf envelopes) | `gateway.py` |
| L3 | Protocol data (457 routes, 6 services, protobuf descriptors) | `routes.json`, `desc0.bin`, `desc1.bin` |
| L2 | Feature modules (dictation, voice call, watch, browsers, demo, updates…) | `dictation.py`, `voice_call.py`, `wrist.py`, … |
| L1 | Package & ops (packaging, installers, tests, CI, site) | `pyproject.toml`, `install.sh`, `.github/` |

### The wrist feature (`muse-cli wrist`)

- Install the extra: `pip install 'muse-cli[wrist]'` (`bleak` for BLE, `sounddevice` for the mic;
  falls back to `ffmpeg` / `arecord` for audio).
- Run `muse-cli wrist` in the foreground, or open the full-screen app (`trd`) and the watch is
  searched for automatically. `/watch` reconnects, `/watch off` disconnects.
- Last watch BLE address and primed side chats live in `~/.config/muse-cli/wrist.json`.
- Only one device can hold the watch's single BLE link — turn phone Bluetooth off and keep the
  watch awake. On macOS, allow Bluetooth and microphone access for your terminal.
- Watch protocol constants used by the daemon (from the knowledge base): advertised name
  `XFit 1_384B`, AB write characteristic `00000002-…`, notify `00000003-…`, host category `0x01`,
  keys `0x07` find-my-phone, `0x0C` end call, `0x40` quick reply, `0x7F` notification, 20-byte ATT
  write chunks.

For installation, login (Firefox / Chromium on macOS / agent-browser / cookies by hand), the full
command reference and development notes, read [`muse-cli/README.md`](muse-cli/README.md) and
[`muse-cli/AGENTS.md`](muse-cli/AGENTS.md). `muse-cli` is a copy of the MIT-licensed
[`nikships/muse-cli`](https://github.com/nikships/muse-cli) project (v0.3.38) with the watch
integration added.

---

## Part 2 — `watchface/`: the animated X-Fit 1 watchface

The X-Fit 1 cannot play GIFs and its firmware only re-reads one thing every second: the **seconds
digit** (`sec_ones`) of the clock widget. The watchface exploits that:

- The face is a 360×400 clockless picture from [`layout_F.png`](watchface/layout_F.png): two big
  white rounded eyes high left/right and a small smile arc below, on black.
- All clock/battery/step widgets are zeroed **except** the `sec_ones` slot at header offset
  `0x01E8`. Its **10 frames** (one per seconds digit 0–9) hold a ping-pong loop of three distinct
  pictures:

  ```
  digit  0     1      2       3      4     5      6       7      8     9
  state  full  half   closed  half   full  half   closed  half   full  half
  ```

  → two blinks per 10 s (closed at digits 2 and 6), 1 s per state — the hardware's 1 fps limit.
- `sec_tens` and every other widget stay zeroed (so the clock is completely gone).
- Every frame is a **complete opaque eye-silhouette picture** (art for visible rows, near-black
  `0x0001` cover for the lid), so it renders correctly whether the firmware treats `0x0000` as
  transparent or black and whether or not it restores the background under the widget.

### Current binary — revision 8 (user-confirmed working)

| Property | Value |
| --- | --- |
| File | `watchface/animated_face.bin` — **1,363,536 B** (`0x14CDD0`) |
| SHA-256 | `70877f1c828bc0581b3470cd5db4e88a893a8960cf2b0b75f0af0a79ef8d6197` |
| Layout (native 360×400) | eyes `(27,46)–(123,207)` and `(237,46)–(333,207)` (97×162 each, 113 px gap); mouth `(142,286)–(217,300)` (76×15) |
| `sec_ones` record (`0x01E8`) | `x=27, y=46, w=307, h=152, count=10, offset=0x690B0` |
| Frame size | 307×152×2 = 93,328 B → 10 frames = 933,280 B |
| Distinct pictures | exactly 3 (`full`, `half`, `closed`); 27,413 opaque px per frame |
| Visible white px full / half / closed | 27,793 / 13,939 / 1,210 |
| Upload (run 13) | `PrepareStatus=0`, **353/353 blocks**, 5,641 chunks, 0 reissues, `current=1`, `SET_WATCH_FACE` accepted |
| On-watch result | **confirmed by Harshit** — "everything is okay in there" |

**Binary layout** (unwrapped DIY ZJW format; big-endian header fields, little-endian RGB565 pixels):

| Range | Bytes | Content |
| --- | ---: | --- |
| `0x0000..0x0470` | 1,136 | ZJW header: `dial_id` `00100202020010000000` at `0x00`, thumbnail metadata at `0x64`, background record at `0x7E`, `sec_ones` record at `0x01E8`, all other widget slots zero |
| `0x0470..0x22BB0` | 141,120 | thumbnail, 252×280 RGB565-LE |
| `0x22BB0..0x690B0` | 288,000 | background, 360×400 RGB565-LE (the full-open face) |
| `0x690B0..0x14CDD0` | 933,280 | 10 × 307×152 RGB565-LE eye-sprite frames |

### Revision history

| Rev | Size | Design | Outcome |
| --- | ---: | --- | --- |
| 5 | 1,836,336 B | Full-screen face (336×369, 93%×92% of screen), 3-frame ping-pong, fully opaque 338×208 sprites | Showed all 3 states but the watch became laggy / "almost looked bricked" (`upload_run8–10.log`) |
| 6 | 980,456 B | Compact face (210×283, 58% wide), sparse `0x0000`-transparent diff sprites, 55,020 B/frame | Clean upload, ran fine, but rejected by user as "very bad" visually (`upload_run11.log`); kept as `animated_face_rev6.bin` |
| 7 | 1,424,936 B | `layout_F.png` positions, sparse transparent diff sprites | Uploaded cleanly (369 blocks) but **only half-eyes blinked** — `0x0000` shows black inside the sprite rect, so sparse frames broke (`upload_run12.log`); binary not kept |
| **8** | **1,363,536 B** | **`layout_F.png` positions, complete opaque eye-silhouette frames (307×152), 27,413 opaque px/frame** | **Works — confirmed on watch** (`upload_run13.log`); current `animated_face.bin` |

Why rev 8: it repaints 61% fewer pixels per tick than rev 5 and fetches a 34% smaller frame
(93,328 B vs 140,608 B), while keeping the only property that worked on hardware — complete opaque
frames — and the exact `layout_F.png` layout.

### Files

| File | Purpose |
| --- | --- |
| `make_face.py` | Builds `animated_face.bin` from `layout_F.png` (detects the two eyes + mouth, synthesizes `full`/`half`/`closed`, writes header/thumbnail/background/sprites, saves previews). `--self-test` verifies size, layout, frame plan, and all three possible firmware rendering models. |
| `upload_watchface.py` | BLE uploader: PB ping/request handshake on `16186f02`/`16186f01`, `PREPARE_INSTALL_WATCH_FACE`, BigData stream on `16186f04` (22-byte header + payload + CRC-32 trailer, 244-byte MTU payload, 16 chunks/block, 3,868 B/block), slow start on blocks 1–3 (0.15/0.10/0.05 s per chunk), `GET_INSTALLED_LIST`, optional `--activate` (`SET_WATCH_FACE`). `--self-test`, `--dry-run`, `--log`. |
| `watch_diag.py` | Read-only wellness probe: connects, subscribes to notify chars, optionally queries `GET_INSTALLED_LIST` repeatedly, prints RTT stats, logs disconnects. No state-changing writes. |
| `probe_prepare.py` | Sends `PREPARE` for sizes 4 MiB … 128 MiB with no data; proved the firmware returns `PrepareStatus=0` for every size (so PREPARE is not a free-space probe). Restores the active face afterwards. |
| `layout_F.png` | The chosen 360×400 reference face (rev 7/8 source). |
| `New face.gif` | Original single-frame 280×456 source art from earlier revisions (stored 90° clockwise). |
| `animated_face.bin` | Current upload payload (rev 8). |
| `animated_face_rev5.bin`, `animated_face_rev6.bin` | Kept earlier builds for reference. |
| `preview_full.png`, `preview_half.png`, `preview_closed.png`, `preview_states.png` | The three distinct faces + side-by-side contact sheet, generated by `make_face.py`. |
| `upload_run8.log` … `upload_run13.log` | Complete live upload logs (rev 5 → rev 8). |
| `muse-cli-architecture.md` | Plain-English guide to the `muse-cli` harness: 7 layers, message flow, process/network map, state files, repo map. |

### Usage

Offline checks (no watch, no BLE — verified passing):

```bash
cd watchface

# build self-test: size 1,363,536 B, layout, frame plan, 3 firmware models
uv run --with pillow python make_face.py --self-test

# uploader protocol self-test + dry run (353 blocks / 5,641 chunks)
uv run --with bleak python upload_watchface.py --self-test
uv run --with bleak python upload_watchface.py animated_face.bin --dry-run
```

Rebuild the face (writes `animated_face.bin` + the four preview PNGs):

```bash
uv run --with pillow python make_face.py                 # from layout_F.png
uv run --with pillow python make_face.py -o my_face.bin --preview-dir previews
```

Upload to the watch:

```bash
# close the full-screen app / `muse-cli wrist` first — only one BLE central at a time
uv run --with bleak python -u upload_watchface.py animated_face.bin \
    --chunk-delay 0.004 --activate --log upload_run13.log
```

Read-only diagnostics:

```bash
uv run --with bleak python watch_diag.py --duration 15 --interval 1.0 --query
```

**Hardware checklist for any BLE work on the watch:**

- Mac Bluetooth **ON**; phone Bluetooth **OFF** (NoiseFit holds the single BLE link).
- Watch **awake** and near the Mac; **do not** pair it in macOS System Settings.
- The terminal app has macOS Bluetooth permission (System Settings → Privacy & Security → Bluetooth).
- Close `trd` / `muse-cli wrist` while uploading a watchface (it holds the BLE connection).
- Keep `--chunk-delay 0.004`; do not drop to `0.0` on macOS CoreBluetooth.

---

## Part 3 — `xfit 1 info/ReadME.md`: the X-Fit 1 knowledge base

The full reverse-engineering report on the watch (30 sections, last updated 25 Dec 2026). Every
claim is labelled **CONFIRMED** (tested on this unit), **REPORTED** (specs/prior art), **INFERENCE**
or **UNKNOWN**. Highlights by theme:

### The unit & hardware (§1–3, §19–21)

- **Noise X-Fit 1 (HRX Edition)**, model `E10`, firmware `D25.3.8`, serial `SWXF11118624`,
  BLE name `XFit 1_384B`, MAC `D4:1B:04:30:38:4B`. 1.52″ 360×400 IPS, heart rate + SpO2 +
  accelerometer, 180 mAh, IP68, 20 mm strap, vibration motor, one side button, pogo charging.
- Sealed case, power-only pogo pins, no USB data, no speaker/mic, no GPS.
- **SoC (inference):** reading `0002`/`0003` returns 247 bytes of live RAM containing `"XFit 1_384B"`,
  `"PXP Reporter"` (Dialog/Renesas SmartBond FreeRTOS demo), FreeRTOS stack fill `0xa5`, SRAM/flash
  pointers, plus `0xFEF5` in advertising → **Dialog/Renesas SmartBond DA1469x family** (Cortex-M33F).
- **OEM:** Chongqing Zhouhai Intelligent Technology (`zhouhaismart.com`, `zhbraceletsdk`); FCC ID
  `2A2X9-BRIO` (shared with ColorFit Brio / E10 / E12); BIS `R-41189049`.
- **Custom OS verdict:** impractical/high brick risk (sealed case, signed OTP boot, no public
  firmware, undocumented display/touch GPIOs). Safe path is driving the watch over BLE.

### BLE GATT & the two protocols (§4–7, §13–15)

No standard HID `1812`, Battery `180F`, Device Info `180A` or Heart Rate `180D` services —
everything is proprietary.

| Service | Characteristics | Role |
| --- | --- | --- |
| `00000001-…` (legacy ZJW) | `0002` write, `0003` notify | **Main NoiseFit protocol ("AB")**: phone → watch category `0x01`, watch → phone category `0x03` |
| `16186f00-…` (ZH Apricot / Mulan) | `16186f01` notify/ACK, `16186f02` write, `16186f03`, `16186f04` BigData | Watchfaces & bulk transfers (`PREPARE`, `GET_INSTALLED_LIST`, `SET_WATCH_FACE`), some commands |
| `0000aa01-…` | `aa02`, `aa03` (`NUS TX/RX`) | Silent; possible OTA, unverified |
| `0000fee7-…` (Tencent) | `fea1`, `fec9` | Unused ODM leftover |

**AB frame** (`AB 00 <len-8:u16 BE> <hdr4..7> <category> 00 <key> <dlen:u16 BE> <payload>`):

- `hdr4` on watch → host = CRC-8 (poly `0x97`, init `0x00`) over `data` (with two firmware quirks);
  `hdr7 = 0x4e` for some keys. Phone → watch frames use `00 00 00 00`.
- Long frames are split into **20-byte ATT chunks**; reassemble by the length field.
- **Watch → phone keys:** `0x31` connect status (6 B, sent on connect), `0x07` **find-my-phone**
  (auto-repeats every **3.00 s** after one tap — debounce needed), `0x1E` `00` = music screen,
  `0x1E 01` = play/pause (fires once per tap, no repeat), `0x42` ACK, `0x40` quick-reply tap,
  plus history/health keys `0x02` steps, `0x37` active minutes, `0x0D` whole-day HR (292 B),
  `0x27` SpO2, `0x38` stress, `0x08` battery/firmware, `0x09` MAC, `0x04` end-of-dump, `0x03` sleep.
- **Phone → watch keys:** `0x7F` notification push (`1d 06 <tlen> <title> <blen> <body>`;
  incoming call `01 00 <nlen> <name> <numlen> <number>`; dismiss `21 00`), `0x7B` quick replies
  (5-button wrist menu: set strings + push an incoming call → tapping a reply sends `0x40` back),
  `0x01` time sync (32-bit bit-packed local datetime), `0x7A` alarms, `0x55` music state,
  `0x30`/`0x58` camera open/close, `0x18` find-watch, `0x1C` keepalive/status poll, `0x56 → 0x1F`
  capabilities, `0x6C` enter sync mode.
- **Sync handshake** to trigger the health dump: `0x6C 00` → `0x01 <packed datetime>` → `0x04 <4 B>`.

### Health data over BLE (§24)

Readable without NoiseFit on the legacy AB channel: **steps** (`0x02`, hourly + daily), **active
minutes** (`0x37`), **whole-day heart rate** (`0x0D`, 288 × 5-minute buckets), **SpO2** (`0x27`),
**stress** (`0x38`), **battery + firmware** (`0x08`: live 92%, `D25.3.8`), **MAC** (`0x09`).
A **sleep** decoder (`0x03`) exists from the SDK but has not been tested with a real overnight
record (the watch was not worn overnight). The section includes full parser code, the packed date
format, and live output from 12 Dec 2026.

### Watchface formats & upload protocol (§22–23, §25–30)

Two formats travel over `16186f02`/`16186f04`:

1. **Cloud faces** (`af af af 01` magic + RLE + a 4-byte verification tag at `0x08..0x0B`). The tag's
   algorithm is **unknown** — changing one pixel LSB makes the watch show `"can't updpadte it
   failed"`; dozens of checksums were ruled out.
2. **SDK-generated DIY faces** (the path used here): flat, unwrapped binary — 1,136-byte ZJW header
   + raw thumbnail + raw background + optional widget sprite frames, **no wrapper and no CRC**.
   Accepted and displayed by the watch.

**Upload wire protocol** (verified bit-for-bit against an Android HCI capture, 0 diffs across 752
TX packets):

- `16186f02`: `000000000100` (PING) → `000001010000`; `01 00 + protobuf` → `000001000000`.
- `16186f01`: responses as `00000000 <nchunks:u16 LE>` + `<idx:u16 LE> + data`; host ACKs with
  `000001010000` / `000001000000`.
- `PREPARE_INSTALL_WATCH_FACE` (`WearPacket{1:4, 2:4, 6: WatchFace{6: PrepareInfo{1:"170", 2:size,
  3:1}}}`) → `PrepareStatus=0` means ready.
- BigData on `16186f04`: `[0x00,0x10] + 16×0x00 + len:u32 LE + payload + crc32:u32 LE`; blocks of
  16 chunks at MTU 247 (244-byte payload); announce `<0,0,nchunks:3×u16 LE>`, wait for
  `000001010000`, stream chunks, wait for `000001000000` (or reissue index).
- `GET_INSTALLED_LIST` = `080410003200`; `SET_WATCH_FACE` activates slot
  `00100202020010000000` (4 built-in faces + 1 removable custom slot).

### Other findings (§16–18)

- **5-button wrist picker**: push 5 custom strings with `0x7B` and trigger the incoming-call screen
  (`0x7F 01 00`); tapping a quick reply on the watch returns `0x40` with tag, title and reply text.
- **Emoji rendering**: the watch only has a curated bitmap table. Confirmed missing (show `□`):
  `✓ ✔ ✗ ★ ☆ ♥ ▲ ▼ ● → ← ⤷`, `🔔 ⏰ 📅 📝 💬 📞`, `👎`; `🔥` and most face emojis (`😀 😂 😭 😍 😎 🤔 👍 👏 🙏`)
  rendered. Prefer plain ASCII (`[OK]`, `->`, `:)`) plus verified emojis.
- **MCP + daemon stack** (`xfit_daemon.py`, `xfit_mcp.py`) was verified live over streamable HTTP
  `/mcp`, legacy SSE `/sse` and stdio against the physical watch (`watch_status`, `watch_alarms`,
  `watch_set_menu`, `watch_notify`, `watch_dismiss`), reading battery 62% and the MAC.

> **Note on earlier scripts:** the knowledge base refers to the original `~/Desktop/mfw/`
> workspace (`scan_xfit.py`, `listen_xfit.py`, `trigger_xfit.py`, `trigger_record.py`,
> `notify_test.py`, `notify_test2.py`, `test_everything.py`, `read_health.py`, `probe_ab.py`,
> `xfit_daemon.py`, `xfit_mcp.py`, `make_blink_watchface.py`, …). That folder no longer exists and
> those scripts are **not** part of this repository — only their findings and protocol notes are
> preserved in the knowledge base. The watchface tooling in [`watchface/`](watchface/) was rebuilt
> from that spec and lives here; the wrist daemon lives in
> [`muse-cli/src/muse_cli/wrist.py`](muse-cli/src/muse_cli/wrist.py).

---

## Status at a glance

| Item | Status |
| --- | --- |
| Wrist trigger loop (tap → record → transcribe → Thursday → notify) | **Working** — confirmed live on 10 Dec 2026; implemented in `muse-cli wrist` and the TUI |
| Watch identity, GATT profile, AB protocol, health data | **Confirmed** on this unit (see knowledge base) |
| Quick-reply wrist menu, emoji rendering, time sync, alarms | **Confirmed** live (§16, §18, §24) |
| Animated watchface rev 8 (`layout_F.png` 3-state blink) | **Built, uploaded (run 13), user-confirmed working** on the watch |
| Watchface blink speed | 1 fps (hardware `sec_ones` rate limit); 2 blinks per 10 s |
| Cloud watchface `afafaf01` checksum (`0x08..0x0B`) | **Unknown** — DIY unwrapped format is used instead |
| Sleep data (`0x03`) | Decoder present; no real overnight capture yet |
| Custom OS / firmware replacement | **Impractical** — sealed case, signed boot, undocumented GPIOs |
| Android bridge app (phone holds BLE, away from Mac) | Planned (knowledge base §11) |

---

## Credits & license

- **Project, research & watchface:** Harshit (`Itsharshitgoat`).
- **`muse-cli/`:** MIT © 2026 Nik Ships — [`nikships/muse-cli`](https://github.com/nikships/muse-cli),
  with the Noise X-Fit 1 wrist integration added. See [`muse-cli/LICENSE`](muse-cli/LICENSE).
- **This repository:** MIT © 2026 Harshit — see [`LICENSE`](LICENSE).

> *"Calling Thursday from the watch."* — the wrist tap goes out, the task gets done, and a two-line
> reply comes back to your wrist.
