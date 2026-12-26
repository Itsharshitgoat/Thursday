# Noise X-Fit 1 (HRX Edition) — Knowledge Base

Everything learned about Harshit's watch, 10 December 2026.
Goal: use the watch as a wrist trigger for Thursday (Muse) — press on wrist,
record a voice message on phone/Mac, Thursday does the task, short spoken
reply comes back. "Calling Thursday from the watch."

Status labels used below: **CONFIRMED** = observed/tested on Harshit's unit.
**REPORTED** = from official specs / prior art, not verified on this unit.
**INFERENCE** = reasoned guess, not a fact. **UNKNOWN** = not yet determined.

---

## 1. The unit

- Model: Noise X-Fit 1 (HRX Edition), rectangular, silver-grey. **CONFIRMED** (photos)
- BLE advertised name: `XFit 1_384B` **CONFIRMED**
- Hardware BLE MAC address: `D4:1B:04:30:38:4B` **CONFIRMED**
  (HCI `LE Enhanced Connection Complete` + AB key `0x09`; matches `_384B` suffix)
- macOS CoreBluetooth UUID: `7001D74E-7805-BBCC-C0C7-8FBBED9A7DB2`
  (macOS-assigned peripheral UUID)
- Case back engraved: `X-FIT 1`, `OPTICAL HEART RATE`, `BLOOD OXYGEN`,
  `IP68`, `180mAh` **CONFIRMED** (photos)
- HRX logo embossed on grey silicone strap; Noise branding on strap keeper
  and case back **CONFIRMED**
- Two gold charging pogo pins on case back; power only, no USB data **CONFIRMED/INFERENCE**
- No visible speaker or microphone holes **CONFIRMED** (photos)
- No visible case screws; glued/sealed IP68 case. Opening it would likely
  destroy the seal and possibly damage display/sensor connections.
- Silver frame looks metallic, back is black polycarbonate: likely
  metal-look coated/plated frame or mixed construction, not proof of a
  fully metal case. **INFERENCE**
- Device info screen (**CONFIRMED**, photos `1796934112438.jpg`–`1796934112475.jpg`):
  Device name `XFit 1`, Bluetooth name `XFit 1_384B`, Version no. `D25.3.8`,
  Model `E10`, SN `SWXF11118624`, Power `DC 5V-1A`, BIS `R-41189049`
- Battery state note: had not been charged for almost two months before
  10 Dec 2026; revived on charge and was advertising/connecting over BLE
  the same evening. **CONFIRMED**

## 2. Official specs (Noise product page) — REPORTED

Source: https://www.gonoise.com/products/noisefit-x-fit-1-fitness-tracker

- Bluetooth v5.0
- Display: 1.52-inch IPS LCD, 360×400
- Sensors: heart rate, accelerometer, SpO2
- Battery: 180mAh, ~7 days typical use, 30 days standby, up to 2 hours charging
- Case: polycarbonate, 35g with strap, 39×35×9mm, 20mm silicone strap, IP68
- OTA firmware upgrades (through NoiseFit app)
- NoiseFit app sync over Bluetooth
- No GPS
- No on-watch music storage/playback; remote control of phone music only
- Five built-in watch faces plus cloud-downloaded/customisable faces
- Vibration motor, single side button, magnetic/pogo charging

Conflicts resolved:
- Launch coverage (Nov 2021) claimed 210mAh, 10-day battery, metal finish,
  ~30g (e.g. https://www.gizmochina.com/2021/11/22/noise-with-hrx-launch-x-fit-1-smartwatch/).
  The engraving on Harshit's unit wins: **180mAh**.

## 3. Internals — what is known / not known

- Exact SoC/chipset: **UNKNOWN**. Noise does not publish it; no teardown found.
- CPU architecture/clock, RAM size, flash/storage size: **UNKNOWN**.
- Sensor part numbers, touch/display controllers: **UNKNOWN**.
- Working model (**INFERENCE**, not confirmed spec): low-power Bluetooth
  microcontroller/SoC, ARM Cortex-M class, kilobyte-scale integrated SRAM,
  small flash (single-digit to low-tens of MB) for firmware, fonts,
  watch-face assets and logs. Do NOT quote a specific chipset
  (e.g. a Realtek RTL8762 variant) as fact.
- It is NOT an Android/Wear OS computer. Closed proprietary firmware/RTOS;
  the phone app does most of the work.
- No microphone, no speaker, no Bluetooth calling hardware. It cannot
  record voice or speak replies by itself. **CONFIRMED** by design/specs.
- No public firmware images, flashing tools, or custom-OS path found.
- Conclusion: installing Muse on the watch / replacing its OS is
  impractical. Correct architecture: **watch = wrist trigger +
  notification display; phone/Mac = recording, reasoning, task execution,
  speech.**

## 4. How the watch + NoiseFit app actually work

- The watch is a dumb terminal: the phone sets state, the watch renders it
  and reports taps back. **CONFIRMED** by behaviour below.
- Camera shutter UI only appears on the watch when the in-app camera inside
  NoiseFit is open; NoiseFit tells the watch to enter camera mode.
  Otherwise there is no camera menu on the watch. **CONFIRMED** (Harshit)
- Music next/previous/volume controls only become accessible when NoiseFit
  is connected to the phone AND music is playing; otherwise disabled.
  Play/pause button remains tappable on the music screen. **CONFIRMED**
- System-events hypothesis (Harshit's): **CONFIRMED in substance.**
  Chain is:
  1. Tap on watch sends a proprietary BLE command packet.
  2. NoiseFit app receives it.
  3. NoiseFit calls Android media/camera APIs.
  4. Android dispatches the system media event / camera action.
  The watch does NOT send standard Bluetooth media keys (see §5: no HID).
- Optional test not yet done: force-stop NoiseFit, check music control stops.

## 5. BLE GATT profile — CONFIRMED (scanned from Mac, 10 Dec 2026)

Advertisement: name `XFit 1_384B`, RSSI −57 next to the Mac. Connects fine
with no pairing/binding from a generic BLE client.
- Raw ADV (`0x13` from HCI snoop): flags `0x06`, 16-bit service UUIDs `0xFEF5`
  and `0xFEE7`, manufacturer data `c5 fe d4 1b 04 30 38 4b`, service data
  `68 fe 39 4e 26 60 00 00`. Scan response (`0x1b`): local name `XFit 1_384B`.
- Negotiated ATT MTU: `247` (both NoiseFit on Android and `BleakClient` on Mac).
- Android connection intervals observed: `45ms` → `7.5ms` → `30ms` active,
  stepping to `135ms` idle (`supervision timeout = 6000ms`). **CONFIRMED**

Services and characteristics:

1. Service `0000aa01-0000-1000-8000-00805f9b34fb` (vendor specific)
   - `0000aa02-...` [read, write]
   - `0000aa03-...` [read, notify, write]
   - Purpose unknown (possibly OTA). Silent during listen sessions.
2. Service `0000fee7-0000-1000-8000-00805f9b34fb` (Tencent Holdings)
   - `0000fea1-...` [read, notify, write]
   - `0000fec9-...` [read]
   - Interpreted as Tencent WeChat AirSync, likely an ODM-platform leftover
     unused by NoiseFit. Silent during listen sessions.
3. Service `16186f00-0000-1000-8000-00807f9b34fb` (vendor, "protobuf")
   - `16186f01` … `16186f05`, all [write-without-response, read, notify]
   - Main NoiseFit app protocol on newer models (see §7). Silent during
     listen sessions with no app session-init.
4. Service `00000001-0000-1000-8000-00805f9b34fb` (labelled SDP)
   - `00000002-...` [write-without-response, read, write]
   - `00000003-...` [read, notify, write] (labelled RFCOMM)
   - **This is the live control channel on the X-Fit 1** (see §6):
     watch → host notifications arrive on `0003`; `0002` is the presumed
     host → watch write side (untested).

Important absences:
- No HID service `1812`, no Battery `180F`, no Device Information `180A`,
  no Heart Rate `180D`. => No standard media keys, no standard battery/HR.
  Everything is proprietary.

Open question: whether the watch allows simultaneous BLE connections
(NoiseFit + custom app) or only one central at a time. **UNKNOWN**

## 6. The "AB" protocol on characteristic 0003 — CONFIRMED on this unit

All watch → host packets observed arrived on `0003`. Nothing arrived on
`16186f01`, `aa03`, or `fea1` during listen sessions without NoiseFit.

Frame format (matches the "AB" protocol family used by WO-SMART /
Gadgetbridge-supported watches):

```
AB 00 <length:2 bytes BE> <2 bytes> <2 bytes> <payload>
payload = 03 00 <key> <data-length:2 bytes BE> <data>
```

- `length` = payload length in bytes. Verified on every packet.
- Header bytes 4–7 (`hdr4..7`) — **CONFIRMED (solved from HCI snoop, 11 Dec 2026)**:
  - Host → watch (`cat=0x01`): NoiseFit always sends `00 00 00 00`.
  - Watch → host (`cat=0x03`):
    - `hdr4` = **CRC-8** (MSB-first polynomial `0x97`, init `0x00`, no reflection/xorout)
      over `data` (bytes after `dlen`). Verified across all RX packets, including
      two firmware quirks:
      1. `0x42` ACKs (`<cmd_key> 00 <status>`): CRC-8 computed only over `[status]`
         (`0x00 → 0x00`, `0x01 → 0x97`).
      2. Frames >255 bytes (`0x0d`, 292B): firmware truncates length to `uint8_t`
         (`292 & 0xFF = 36`), so `hdr4 = crc8(data[:36]) = 0xae`.
    - `hdr5..6` = `00 00`.
    - `hdr7` = `0x4e` (`'N'`) for keys `0x31, 0x07, 0x08, 0x1f, 0x34, 0x39, 0x40, 0x42, 0x7f, 0x06`;
      `0x00` for keys `0x02, 0x37, 0x0d, 0x27, 0x38, 0x09, 0x04, 0x1e`.
- See §14–§16 for the full bidirectional AB command/event map.

### Confirmed key map (labelled taps by Harshit)

| Key | Data | Meaning |
|-----|------|---------|
| `0x31` | `00 f7 00 3f 01 fc` | Sent automatically immediately on connect (status/hello). Identical bytes every session. `0x3f` = 63, possibly battery %. |
| `0x07` | (none) | **Find-my-phone tap.** Works with no app session, no media playing. Best wrist trigger. |
| `0x1e` | `00` | Entering the music player screen (watch asking "what's playing?"). Not a tap. |
| `0x1e` | `01` | Play/pause button press. |

### Raw packets observed

Connect status (every session, ~1–4s after connect):
```
ab 00 00 0b 35 00 00 4e 03 00 31 00 06 00 f7 00 3f 01 fc   (19 bytes)
```
Find-my-phone:
```
ab 00 00 05 00 00 00 4e 03 00 07 00 00                      (13 bytes)
```
Enter music screen:
```
ab 00 00 06 00 00 00 00 03 00 1e 00 01 00                   (14 bytes)
```
Play/pause press:
```
ab 00 00 06 97 00 00 00 03 00 1e 00 01 01                   (14 bytes)
```

Session history:
- Session 1 (unlabelled): `0x31` on connect; `0x1e/00` ×2; `0x1e/01`;
  `0x07` ×3 at ~3s intervals.
- Session 2 (play/pause taps ×3): `0x31`; `0x1e/00`; `0x1e/01`; `0x1e/01`.
  No `0x07` — so `0x07` is a tap, not a heartbeat.
- Session 3 (labelled): `0x31` on connect; `0x07` = find-my-phone;
  `0x1e/00` = entering music screen; `0x1e/01` = play/pause press.
  This reinterpreted sessions 1–2 consistently.

Not yet captured: next/prev/volume packets (need NoiseFit + media playing,
or host-side state commands), camera shutter packet (need NoiseFit in-app
camera open), call reject, other smart-feature controls.

## 7. Prior art: protobuf protocol on 16186f00 — REPORTED, unverified here

Reverse-engineering writeup for a NoiseFit watch (probably a newer model
with speaker/ringtone) exposing the same `16186f00` service:
- https://hacktheprotocol.ddns.net/posts/noisefit-ble-reverse-engineering/
- https://medium.com/@linusthomas5420/i-replaced-my-smartwatchs-official-app-by-reverse-engineering-its-bluetooth-protocol-e1f0c6aa1a80

Reported findings (do NOT assume they apply to the 2021 X-Fit 1):
- `16186f02` = phone → watch commands; `16186f01` = watch → phone
  notifications, and ACK packets are written TO `16186f01`.
- Frame: `01 00 08 <opcode_varint> <protobuf payload>`; opcodes >127 must
  be protobuf-varint encoded (`0xB3` → `B3 02`, `0xA1` → `A1 01`).
- Ping/ACK handshake wraps every command:
  `PING=000000000100` → f02, wait 150ms, command → f02, wait 80ms,
  `ACK_OK=000001010000` → f01, wait 30ms, `ACK_END=000001000000` → f01.
- 9-frame session init after connect, opcodes
  `0x00, 0x10, 0x11, 0x12, 0x13, 0x21, 0x30, 0x20, 0x22`.
- Opcodes: `0xB3` notification injection, `0xA1` find watch/vibration,
  `0xB2` call metadata, `0xB4` telecom session, `0xB5` ring keepalive,
  `0xB6` call UI keepalive.
- Warning from that writeup: partial/out-of-order telecom sequences froze
  that watch and required restart. Do not blindly send call sequences.
- No commands have intentionally been written to Harshit's watch yet.
  Only scan/connect/GATT discovery/notification subscription so far.

## 8. Working setup on Harshit's Mac — CONFIRMED

- MacBook Air M2, 16GB RAM. Project folder: `/Users/xlr-01/Desktop/MFW/`
  (terminal prompt shows `mfw`).
- Python: Homebrew Python 3.15.2. Venv `.venv`, activated with his custom
  `openvenv` command.
- Installed in venv: `bleak 3.1.0`, `pyobjc-core 13.1`,
  `pyobjc-framework-Cocoa 13.1`, `pyobjc-framework-libdispatch 13.1`,
  `pyobjc-framework-corebluetooth 13.1`, `sounddevice`.
- NOT installed: `ffmpeg`, `numpy`. Recording works without both
  (sounddevice `RawInputStream`); `sd.rec()` would need numpy.
- Gotchas hit:
  - First scan run: `zsh: abort` — macOS Bluetooth permission for the
    terminal app (System Settings → Privacy & Security → Bluetooth).
  - `BleakBluetoothNotAvailableError: Bluetooth device is turned off` —
    meant Mac Bluetooth was off, not the watch.
  - For clean experiments: Mac Bluetooth ON, do NOT pair in Settings,
    watch awake and near, phone Bluetooth OFF so NoiseFit doesn't hold
    the connection.

## 9. Scripts built (in `mfw` on the Mac)

- `scan_xfit.py` — BLE discovery + GATT profile dump. Worked; produced §5.
- `listen_xfit.py` — subscribes to notify characteristics
  (`16186f01`, `aa03`, `fea1`, `0003`), prints timestamped hex packets.
  Read-only. Produced §6.
- `trigger_xfit.py` — on find-my-phone packet (key `0x07`), Mac runs
  `say "Thursday here. I'm listening."` **Worked, confirmed twice**
  (10 Dec 2026, 22:41 IST).
- `trigger_record.py` — on key `0x07`: Mac says "Listening", records 6s
  from Mac mic (16kHz mono WAV via sounddevice RawInputStream), saves
  `voice_note.wav`, says "Got it". **Worked** (22:49 IST): Harshit sent
  the WAV to Thursday; transcript received ("let's go bro"); Thursday
  replied with a voice note. Manual loop complete:
  **wrist tap → Mac records → Thursday hears it → spoken reply.**
- `notify_test.py` — initial Stage 1–4 write test (wrong `0x04` AB category;
  protobuf `16186f00` ACKed `0x11/0x12/0x13/0xA1/0xB3` with no visible effect).
- `notify_test2.py` — round-2 AB write test using HCI capture findings.
  Stage A (`0x7f`) worked. Note: contains two outdated assumptions corrected
  in §15: `0x01` used Unix epoch instead of bit-packed local datetime, and
  Stage B (`0x55 1a 04 xx`) is music-state response, not find-watch.
- `test_everything.py` — 9-stage interactive diagnostic suite (logs to
  `test_everything.log`; `--self-test` verifies framing/CRC/time packing
  offline). Live run results documented in §16.
- `idea.md` — Harshit's product vision, UX, Phase 1–3 roadmap, and open questions.

## 10. Architecture decisions

- Watch = trigger + notification display only. Phone/Mac + Muse do
  recording, reasoning, task execution, speech.
- Trigger button: **find-my-phone (key `0x07`)** — dedicated, always
  available, works without app session or media, nothing else uses it.
- Desired final experience: press wrist → phone records voice → Thursday
  receives task → acts → short (1–2 sentence) spoken reply via
  phone/earbuds, watch vibration/display as confirmation.
- A dedicated short-reply chat ("Thursday on my wrist") was described
  during a voice call; its actual configuration still needs verification.

## 11. Next steps / open questions

1. Automate the Mac loop: auto-transcribe recording, auto-send to
   Thursday, auto-play spoken reply. (No manual file sending.)
2. Android bridge app on the Redmi: hold the BLE connection (instead of,
   or alongside, NoiseFit if the watch permits), detect key `0x07`,
   start phone/earbud recording, send task to Thursday, speak reply,
   vibrate/notify watch. This is the real "away from Mac" goal.
3. Reverse direction (host → watch): test writing to `0002` (AB protocol)
   and/or the protobuf channel — notification injection, find-watch
   vibration. Cautiously, one command at a time; see §7 warnings.
4. Capture remaining packets: next/prev/volume (with NoiseFit + media),
   camera shutter (NoiseFit in-app camera open).
5. Decode `0x31` connect-status payload fully (battery %? firmware? steps?).
6. Get firmware version from watch Settings → Device info.
7. Determine single vs multi central BLE connection behaviour.
8. Force-stop NoiseFit test for music control (confirm app mediation live).

## 12. Working preferences (Harshit)

- Technical/hands-on replies: **points only**, no story prose, ending with
  exactly what is needed from him.
- Step-by-step instructions for procedures, from the first step.
- Direct, analytical, slightly sceptical; challenge assumptions; separate
  confirmed facts from inference.
- Learns by experimenting and understanding how things work.

---
Last updated: 11 December 2026, 00:07 IST.

## 13. Host → watch test results (10 Dec 2026, 22:55 IST) — CONFIRMED

Script: `notify_test.py`, 4 stages, phone Bluetooth off.

- Stage 1: AB find-device (`04/61`) written to `0002` → no reply, no vibration.
- Stage 2: AB notification (`04/52`, "Thursday") to `0002` → no reply, nothing.
  => AB writes to `0002` appear ignored (wrong keys, wrong characteristic,
  or AB channel is watch → host events only).
- Stage 3: protobuf session init + find-watch `0xA1` → watch **replied**
  on `16186f01` to feature_flags `0x11`, registration `0x12`,
  device_id `0x13`, and find_watch `0xA1`. Reply shape:
  `00 00 00 00 01 00` then `01 00 08 <opcode> 10 00 a0 06 01`.
  No reply seen for `0x00`, `0x10`, `0x21`, `0x20`, `0x22`.
  **No vibration.**
- Stage 4: protobuf notification `0xB3` ("Hello from Thursday") → same
  ACK-style reply. **No notification shown on watch.**
- Encoding note: varint(0xB3) = `b3 01`, varint(0xA1) = `a1 01`; the watch
  echoed our encoding. (Writeup's `b3 02` appears to be an error.)
- Interpretation: protobuf channel is alive and ACKing, but commands are
  not executed visibly. Suspects: missing time-sync step `0x30` (payload
  format unknown), registration/binding mismatch (test used the writeup
  author's device ID `282e89d13748`), per-app notification permission
  settings in NoiseFit, or unauthenticated session.
- Next step: capture real NoiseFit traffic with Android HCI snoop log
  while triggering find-watch + a notification from the app, then compare
  exact bytes/sequence against our test.

## 14. Real NoiseFit protocol from HCI capture (10 Dec 2026, 23:26 IST) — CONFIRMED

Source: Android bug report → nested zip →
`FS/data/misc/bluetooth/logs/hci_snoop*.cfa` (btsnoop format; the plain
`btsnoop_hci.log` was a 16-byte rotated stub). Capture window
23:02–23:21 IST. Only the Bluetooth snoop file was opened.

Corrections to earlier sections:
- The AB channel on `0002`/`0003` IS the main NoiseFit protocol.
  The protobuf `16186f00` channel is barely used by NoiseFit
  (only opcodes `0x04` and `0x08` seen in capture).
- Phone → watch AB frames use **category `0x01`**; watch → phone use
  category `0x03`. Header bytes 4–7 are all zero in phone → watch frames.
  Our failed Stage 1–2 test used category `0x04` (OVTouch) — wrong.
- Long AB frames are split into **20-byte ATT write/notification chunks**
  on the same characteristic; reassemble by the AB length field.

Phone → watch keys observed (category `0x01`, characteristic `0002`):
- `0x7F` notification push. App notification data:
  `1d 06 <title_len> <title> <body_len> <body>`.
  Call/contact data: `01 00 <name_len> <name> <number_len> <number>`.
  Data `21 00` appears to clear/dismiss.
- `0x55` data `1a 04 01` / `1a 04 00`: find-watch vibrate on/off (candidate,
  seen as on, on, off in capture).
- `0x7B` quick-reply canned messages: data `01 05 (<len> <text>)×5` to set,
  data `00` to query; watch replies category `0x03` key `0x40` with the list.
- `0x01` data = epoch seconds, big-endian (time sync).
- `0x1C` no data, frequent: keepalive/status query (inference).
- `0x7A` alarm sync (contains epoch timestamps).
- Others seen: `0x6C`, `0x04`, `0x56`, `0x59`, `0x09`, `0x69`, `0x03`,
  `0x6F`, `0x08`, `0x1B`, `0x30`, `0x31`, `0x58`, `0x18` — purposes TBD.

Watch → phone keys observed (category `0x03`, characteristic `0003`):
`0x31` connect status, `0x07` find-my-phone, `0x1E` music screen/play-pause,
plus `0x02`, `0x37`, `0x0D`, `0x27`, `0x38`, `0x08`, `0x09`, `0x04`, `0x42`
(ACK-like, echoes command key), `0x39`, `0x40`, `0x7F`, `0x06`, `0x34`, `0x1F`.

Result 10 Dec 2026 23:33 IST: `notify_test2.py` **Stage A worked** —
notification (`0x7F`) alone, no init/handshake needed. Stage B find-watch
(`0x55`) and Stage C not separately confirmed. Stage C init did trigger
the watch's full sync dump, same as NoiseFit. Host → watch notification
is PROVEN. Note: watch only advertises when disconnected from phone and
awake; phone Bluetooth must be off for Mac connection.

*(Corrections to §14 initial notes — `0x01` time encoding, `0x55` correlation
with `0x1e`, and `16186f04` bulk transfer — are detailed in §15 below.)*

---

## 15. Deep decode of HCI capture (`hci_snoop20261210230233.cfa`) — CONFIRMED / INFERENCE

Full reassembly of all 1,364 ATT events and 201 AB frames from the
23:02–23:21 IST capture revealed the following corrections and encodings:

### Corrections to §14
- **Time sync `0x01` and alarms `0x7A`/`0x39` do NOT use Unix epoch seconds.**
  Confirmed across all 7 `0x01` packets and 3 alarm entries: they use a
  **32-bit big-endian bit-packed local datetime**:
  `(year - 2000) << 26 | month << 22 | day << 17 | hour << 12 | minute << 6 | second`.
  Example: `6b 15 70 b1` at `23:02:50` = `26, 12, 10, 23, 02, 49` (`2026-12-10 23:02:49`).
- **`0x55` (`1a 04 01` / `1a 04 00`) is NOT find-watch vibrate.**
  In capture: sent **37 ms** after `RX 0x1e 00` (`23:10:45`), **44 ms**
  after `RX 0x1e 00` (`23:10:48`), and **35 ms** after `RX 0x1e 01`
  (`23:10:49`). **INFERENCE:** NoiseFit updating watch music playback state
  in direct response to music screen/play-pause events. Standalone `0x55 27 06 00`
  was sent once at `23:17:37` (purpose **UNKNOWN**).
- **`16186f00` protobuf service IS actively used for watchfaces / bulk transfers.**
  At `23:13:17.270`, NoiseFit sent protobuf opcode `0x04` (`"170"`) on
  `16186f02`, then uploaded **170,680 bytes** (`0x00029ab8`) over **`16186f04`**
  (`0x0024`) in 45 blocks (`2d 00 01 00` .. `2d 00 2d 00`, 244B writes, with
  `00 00 00 00 10 00` / `00 00 01 01 00 00` / `00 00 01 00 00 00` block handshakes).
  Opcode `0x08` (`sub=2`, `sub=1`) on `16186f02`/`16186f01` also runs ~2s after
  every sync (`0x59`).

### Decoded AB payloads & flows
- **Initial/sync burst (`0x01` trigger)**:
  - Phone sends `0x6C (00)` → `0x01 (<packed_dt:4B>)` → `0x04 (4B)` (followed by
    `0x56 ()`, `0x59 ()` on connect).
  - Watch dumps: `0x31` (6B) → `0x02` (52B) → `0x37` (28B) → `0x0D` (292B) →
    `0x27` (3B) → `0x38` (3B) → `0x08` (22B) → `0x09` (`d4 1b 04 30 38 4b`, MAC) →
    `0x04` (0B, end-of-dump marker) → `0x42` (`01 00 01`, ACK).
- **Daily history date header (`0x02`, `0x37`, `0x0D`)**:
  - First 2 bytes = **16-bit BE bit-packed date**:
    `(year - 2000) << 9 | month << 5 | day` (`35 8a` = `2026-12-10`).
  - Followed by `00 18` (`24` hourly buckets: 2B×24 in `0x02`, 1B×24 in `0x37`)
    and `00 00` + `288B` (5-minute buckets in `0x0D`).
- **Live status poll (`0x1C` TX `0B` → `0x08` RX `22B`)**:
  - Byte 0 incremented across the night (`0x15 → 0x16 → 0x17` in capture;
    `0x1d` = 29 in `test_everything.py`); byte 16 = `0x3e` (`62`, alongside
    `0x3f` = `63` in `0x31`). Exact field layout **UNKNOWN**.
- **Capabilities query (`0x56` TX `0B` → `0x1F` RX `8B`)**:
  - Watch returns `08 01 40 01 81 06 00 f0` (`0x00f0` = 240; exact fields **UNKNOWN**).
- **Alarms (`0x7A` TX → `0x39` RX)**:
  - Query: `TX 0x7A 00` → `RX 0x39 00 <count> (<packed_dt:4B> <3B>)×count`
    (e.g. `02 47 68`, `02 47 67`).
  - Set: `TX 0x7A 01 <count> (<packed_dt:4B> <3B>)×count` → `RX 0x39 01`.
- **Quick replies (`0x7B` TX → `0x40` RX)**:
  - Query: `TX 0x7B 00` → `RX 0x40 00 <count> (<len:1B> <utf8>)×count`.
  - Set: `TX 0x7B 01 <count> (<len:1B> <utf8>)×count` → `RX 0x40 01`.
- **Notifications (`0x7F` TX)**:
  - App notification: `1d 06 <title_len:1B> <title> <body_len:1B> <body>`.
    NoiseFit truncated a long WhatsApp title to **49 bytes** (`0x31`) and sent
    raw UTF-8 `⤷` (`e2 a4 b7`) and `😭😭` (`f0 9f 98 ad f0 9f 98 ad`).
    Max payload observed from NoiseFit: `71` bytes.
  - Incoming call: `01 00 <name_len:1B> <name> <number_len:1B> <number>`.
  - Clear/dismiss: `21 00` → watch echoes `RX 0x7F: 21 00`.
- **Camera / mode sequence candidate (`23:12:14–23:12:36`)**:
  - `TX 0x30 ()` → `ACK 30 00 00`; watch emitted `RX 0x06 ()` ×2; then
    `TX 0x58 ()` → `ACK 58 00 00`; `TX 0x18 ()` → `ACK 18 00 01`.
- **Remaining unmapped NoiseFit TX keys**:
  `0x03 (00 00 0b b8)` (`3000`, step goal candidate), `0x04 (98 aa 41 00` /
  `93 b3 34 00)`, `0x08 (01)`, `0x09 (00)`, `0x1b (00 00)`, `0x31 ()`,
  `0x69 (16)`, `0x6f (00 00 00 00 78 / 01 00 00 0b b8 / 03 00 00 00 08)`.

---

## 16. Comprehensive live test run (`test_everything.py`, 10 Dec 23:58 – 11 Dec 00:02 IST)

Source log: `test_everything.log`. All BLE exchanges verified (`crc=OK` on every RX frame):

- **Fast cached UUID connect & reconnect (CONFIRMED)**:
  - Initial find: `0.33s`; connect: `0.87s` (`mtu_size=247`).
  - Stage 9 disconnect → reconnect: find `0.12s`, connect `0.94s`, immediately
    pushed `"Reconnected OK"` (`0x7f`).
- **`0x07` Find-My-Phone auto-repeat behavior (CONFIRMED — critical for daemon)**:
  - A single tap causes the watch to **automatically repeat `0x07` every 3.00s**
    (Stage 1: `18.26s → 21.26s`; Stage 8: `200.72s → 204.83s → 207.83s → 210.83s`).
  - Phase 1/2 daemons must debounce/cooldown `0x07` while recording/processing;
    cannot distinguish double-tap solely from 3s repeats.
- **`0x1e 01` Play/Pause behavior (CONFIRMED)**:
  - Fires once per tap with **no auto-repeat**; rapid taps down to `150ms` apart
    all arrived cleanly (`50.05s, 50.59s, 50.86s, 51.01s`). Clean secondary button.
- **Two-way wrist picker via `0x7b` + `0x7f 01 00` → `0x40` (CONFIRMED)**:
  - Stage 4a (`0x7b 00`) returned the 5 stored quick replies.
  - During Stage 4b (`0x7f 01 00` incoming call `"Thursday"`), tapping a quick
    reply on the watch sent `RX 0x40` (`100.70s`) back with:
    `<tag:1B> <title_len:1B> "Thursday" <reply_len:1B> "Sorry, can not talk right now."`.
  - **Unlock**: Pushing 5 custom strings via `0x7b` + triggering `0x7f 01 00`
    gives a real **5-button interactive menu on the wrist**.
  - Note: parser in `test_everything.py` assumed list format (`count = data[1]`),
    cutting off `'T'` on quick-reply tap; real parser must branch on `data[0]`.
- **`0x01` bit-packed time sync live-verified (CONFIRMED)**:
  - Stage 5c sent `6b 16 00 11` (`2026-12-11 00:00:17`); watch rolled its
    history packets (`0x02`, `0x37`, `0x0d`) to `2026-12-11` and returned `ACK 0x01 status=1`.
- **Stage 6 (`0x30` / `0x06` / `0x58`) confirmed on wire**:
  - `0x30` (`ACK 0`), watch tap produced `RX 0x06` (`178.94s`), `0x58` (`ACK 0`).
- **Stage 7 (`0x7a 00`) & Stage 8 audio loop confirmed**:
  - Read 2 stored alarms (`23:11:00`, `23:14:00`).
  - `0x07` tap → `0x7f` `"Listening (4s)..."` → Mac `say` → 4s 16 kHz mono mic
    (`128,310B`, peak `1978/32767`) → `afplay` → `0x7f` `"Audio test complete!"`.
- **Visual / haptic results still UNKNOWN (pending Harshit's observations)**:
  - Stage 2: whether 3 rapid `0x7f` bursts overwrite/stack and whether `21 00`
    visually clears the screen banner.
  - Stage 3: exact `[NN]` cutoff for 60B title & 160B body, and whether UTF-8
    emoji / Hindi Devanagari rendered or showed `□`.
  - Stage 4b/4c: whether `21 00` dismissed the call screen cleanly.
  - Stage 6: exact screen/vibration behavior for `0x55 27 06 00`, `0x55 1a 04 01/00`,
    `0x18`, `0x30` (Camera UI?), and `0x58`.

---

## 17. Remote OS / UI modifiability — CONFIRMED limits & options

- **Replacing the watch OS / firmware: impractical / high brick risk.**
  Closed proprietary RTOS, small SRAM/flash, sealed IP68 case with power-only
  pogo pins (no USB data or SWD/UART recovery), no public SDK or firmware source,
  and OTA images are typically signed/encrypted (**INFERENCE**; `0xFEF5` and
  `0000aa01` exist but unverified).
- **Remote UI / behavior customization WITHOUT changing OS: CONFIRMED viable.**
  - Custom watchfaces/dial graphics via `16186f02` (`0x04`) + `16186f04`
    (visual layouts/widgets only, not arbitrary code).
  - Live notifications & status screens (`0x7f 1d 06`, dismiss `0x7f 21 00`).
  - 5-button wrist action menus (`0x7b` + `0x7f 01 00` → `0x40`).
- Secondary mode / shutter / play-pause triggers (`0x1e 01`, `0x30`/`0x06`/`0x58`).
- Scheduled buzzers/alarms (`0x7a`) and clock sync (`0x01`).

---

## 18. MCP Stack Verification & Emoji Rendering Results (11 Dec 2026, 00:25–00:56 IST) — CONFIRMED

- **MCP + Daemon stack live test (`test_top_to_bottom.py --auto`, `test_top_to_bottom.log`)**:
  - `xfit_daemon.py` connected to `XFit 1_384B` in `1.02s`, read `battery_pct = 62%` (`0x08`), `mac = D4:1B:04:30:38:4B`.
  - Streamable HTTP (`/mcp`), Legacy SSE (`/sse` + `/messages`), and `stdio` (`xfit_mcp.py --no-autostart`) all succeeded live against the physical watch (`watch_status`, `watch_alarms`, `watch_set_menu`, `watch_notify`, `watch_dismiss`).
  - **Variable quick-reply count (`0x7b` with `count=2`) CONFIRMED on firmware**: `set_quick_replies(["Yes", "No"], pad_to_5=False)` returned `ACK=True` and `0x7b 00` readback returned `['Yes', 'No']`. (Visual rendering of `<5` buttons on `0x7f 01 00` still pending.)
- **Emoji / Unicode rendering (`test_emojis.py`, Harshit's visual checks)**:
  - **Screen 1 (`E1/5 BMP`: `✓ ✔ ✗ ★ ☆ ♥ ▲ ▼ ● → ← ⤷`)**: **NONE rendered** — all 12 showed `□` boxes. **CONFIRMED**
  - **Screen 2 (`E2/5 Faces`: `😀 😂 😭 😍 😎 🤔 👍 👎 👏 🙏`)**: `👎` (`#8`) failed (`□` box); others (`😀 😂 😭 😍 😎 🤔 👍 👏 🙏`) reportedly worked (exact per-item check for `#1–7, #9–10` to be double-confirmed). **CONFIRMED / PARTIAL**
  - **Screen 3 (`E3/5 Icons`: `🔥 ⚡ ✅ ❌ 🔔 ⏰ 📅 📝 💬 📞`)**: **ONLY `🔥` (`#1`) rendered**; all other 9 showed `□` boxes. **CONFIRMED**
  - **Screens 4–5 (`VS16` & Hindi Devanagari)**: pending live check.
  - **Takeaway for Muse (`MUSE-AGENT-SETUP.md`)**: X-Fit 1 contains a curated bitmap table for a small set of popular emojis (e.g. `🔥`, `👍`, classic faces); avoid generic Unicode symbols (`✓`, `→`, `🔔`, `✅`, `👎`) unless explicitly tested, and prefer plain ASCII (`[OK]`, `->`, `:)`) plus verified emojis.

---

## 19. Platform / SoC Identification & Custom OS Feasibility (11 Dec 2026, 01:30 IST)

### Live GATT Read & Memory Leak Discovery — CONFIRMED
Reading all readable characteristics and `0x2901` User Descriptions over BLE (`read_gatt_all.py`) revealed:
- `0000aa02`/`aa03` (`0000aa01` service) and `00000002`/`0003` (`00000001` service) all carry `0x2901` User Descriptions `"NUS TX Data"` / `"NUS RX Data"`.
- `16186f00` service matches the **ZH Apricot** protocol (referenced in open-source `Vestcodes/blerivo`).
- **ATT Read RAM leak on `0002` and `0003`**: reading either characteristic returns **247 bytes (full ATT MTU) of live watch RAM**, containing:
  - ASCII strings `"XFit 1_384B"` and **`"PXP Reporter"`** (Dialog/Renesas SmartBond SDK `pxp_reporter` FreeRTOS demo base).
  - `0xa5` repeated bytes (FreeRTOS stack fill pattern).
  - ARM Cortex-M SRAM-range pointers (`0x20003a20` .. `0x20020938`, >128 KB offset) and Flash-range Thumb pointers (`0x0000e343`, `0x0001732d`, `0x0006bcc9`), plus `0x80000070`.
- **INFERENCE — SoC identification**: `PXP Reporter` + FreeRTOS + `0xFEF5` (Dialog SPOTA/SUOTA 16-bit UUID in advertising) + `0x20020938` SRAM strongly indicates a **Dialog/Renesas SmartBond DA1469x** family SoC (Cortex-M33F + M0+ + Sensor Node Controller; exact part number **UNKNOWN** without teardown).
- Standard Dialog SUOTA GATT service (`0000fef5-...`) is **not** exposed in the GATT table during normal operation; OTA presumably uses `0xaa01` or `16186f00` (**UNKNOWN** without OTA capture).

### Custom OS / Firmware Paths & Hard Blockers
1. **BLE OTA Path (no teardown)**:
   - Requires capturing a NoiseFit OTA update (or reverse-engineering `0xaa01`/`16186f00` OTA + fetching a stock `.bin`) to check if OTP Secure Boot (ECDSA signature) is enforced and to map display/touch/sensor GPIOs.
   - **Blocker/Risk**: Flashing unverified firmware over BLE with unknown display/pinout drivers will brick a sealed watch permanently (no USB data pins on the 2 charging pogo pins).
2. **Physical Teardown + SWD / UART Path (only true custom-OS path)**:
   - DA1469x has native open-source **Zephyr RTOS** support (`boards/renesas/da1469x_dk_pro`) and public SDK examples (`renesas/ble-sdk10-da1469x-examples`).
   - Opening the glued IP68 case and soldering to PCB SWD (`SWDIO`/`SWCLK`) or UART boot pins allows dumping full QSPI flash first (safe backup + Ghidra pinout/driver extraction), checking if SWD/Secure Boot OTP fuses are unlocked, and flashing custom Zephyr/FreeRTOS firmware.
   - **Blocker/Risk**: Destroys IP68 seal, risks tearing delicate display/touch flex cables, and OTP fuses may still lock SWD/Secure Boot (**UNKNOWN**).
3. **Zero-Risk Custom Watchface Path (BLE, no OS change)**:
   - Captured `"170"` watchface payload (`16186f02` `0x04` + `16186f04`) is 170,616 bytes starting with `af af af 01` magic + RLE/RGB565 pixel data. Reverse-engineering that format allows custom Muse/Tamagotchi watchfaces over BLE without risking bricking.

---

## 20. `NoiseFit.apk` & Watch Device Info OTA/SDK Findings (11 Dec 2026) — CONFIRMED

Analysis of `NoiseFit.apk` (decompiled `classes4.dex`, `classes5.dex`, `classes6.dex`, `classes10.dex`, `classes18.dex`, `classes19.dex`) combined with Harshit's 4 Device Info photos and `hci_snoop.cfa` resolved the SDK wiring and OTA update path:

- **Watch Identity & Version Math (`DeviceType` + `zhbraceletsdk`)**:
  - `DeviceType.XFIT("XFit 1", "xfit1")` (`classes6.dex`) routes through `SDKWatchType.SDK_NAV_PLUS` (`com.noisefit_nav_plus.*`), which wraps `com.zjw.zhbraceletsdk.service.ZhBraceletService` (`classes10.dex`).
  - `zhbraceletsdk.service.e.a(int i2, int i3)` decodes `0x1c -> 0x08` (`DeviceInfo`) version strings:
    `10000 < i2 < 20000` => `"R"` (Realtek), `20000 < i2 < 30000` => `"D"` (Dialog, `i2 - 20000`), otherwise `"N"` (Nordic); `versionName = prefix + i2 + "." + ((i3 / 10) + 1) + "." + (i3 % 10)`.
  - Harshit's live `0x1c -> 0x08` packet (`h7=0x4e`, `raw[1]=0x39`, `raw[2]=0x1c`, `raw[7]=0x1a`) decodes to `deviceType = 0x4e39 = 20025` (`D` + `25`), `deviceVersionNumber = 0x1c = 28` (`(28/10)+1 = 3`, `28%10 = 8` => **`D25.3.8`**), matching the photo verbatim, with `DevicePlatformType = 2`.
- **Newly Confirmed AB Keys (`a.java` / `c.java` / `h.java`)**:
  - `0x0c` (`inputDfu()`): exists in `ZhBraceletService`, **unused** anywhere in `NoiseFit.apk` outside `classes10.dex`.
  - `0x18` (`findDevice()`): triggers phone-initiated Find-My-Watch.
  - `0x30` (`openPhoto()`) & `0x58` (`closePhoto()`): remote camera open/close.
  - `0x31` (`c.y(bArr)`): `[13..14]` = ATT MTU (`0x00f7 = 247`), `[15]` = checksum mode (`0` = CRC8), `[16]` = single-packet ack flag.
  - `0x55` (`syncMusicInfo()`): volume/playstate/track title push (opens/syncs Music screen).
  - `0x56 -> 0x1f` (`getDeviceThemeInfo()`): returns watchface theme capabilities (`bArr[20]` = `0xf0`).
- **GATT Services & Protobuf Wire Proof (`hci_snoop.cfa`)**:
  - Watch GATT table exposes `0x1800`, `0x1801`, `0xaa01`, `16186f00-0000-1000-8000-00807f9b34fb` (`6f01`–`6f04`), and `0x0001`. Dialog SUOTA (`0xFEF5` / `8082caa8-...`) is **not** exposed in the normal GATT table.
  - `16186f02` (`0x001b` in capture) carries `WearProtos.WearPacket` protobuf requests (e.g., watchface `PREPARE` for ID `"170"`, size `549884`), and `16186f03` / `16186f01` (`0x001e`) returns responses (`PrepareStatus = 0` READY).
  - `16186f04` (`0x0024`) streams big-data blobs (`"watch"`, `"lto"`, `"ota"`) framed by `k.java` (`[0]=0x00`, `[1]=0x10`/`0x01`/`0x20`, 16x`0x00`, 4-byte LE raw length, payload, and standard IEEE CRC-32 `g.java` trailer).
- **OTA Firmware Check & Flashing Path (`CheckForUpdatesViewModel` & `NavPlusUpdateDeviceUnitsHandler`)**:
  - Firmware check (`CheckForUpdatesViewModel.u()`) calls `POST https://app-eks.gonoise.com/core/watch/firmware_versions` (authenticated via `NetworkConnectionInterceptor` `access-token` Bearer header) with JSON `{version: 28, firmware_id: 20025, device_type: "xfit1", platform: "android", mac: ...}`. No `xfit1`/`E10`/`D25` firmware `.bin` is bundled in `NoiseFit.apk`.
  - OTA flash (`NavPlusUpdateDeviceUnitsHandler.P1()`) calls `ZhBraceletService.getDeviceProtoOtaPrepareStatus(true, "443", "121412511", ...)` (`SystemProtos.PrepareOta` on `16186f02`) and, on `PrepareStatus == 0`, streams the downloaded `.bin` via `startUploadBigData("ota", bytes, ...)`.
- **Custom OS / Firmware Verdict**:
  - **BLE custom OS flash is blocked / unsafe without an official `.bin` + hardware teardown**: DA1469x BootROM enforces OTP ECDSA signature + QSPI encryption verification when OTP Secure Boot is burned (**REPORTED** Renesas DA1469x docs), and `E10` display/touch/HR/PMIC GPIOs are undocumented; flashing unverified code risks bricking a sealed watch with no wired USB/SWD recovery.
  - **Viable safe paths**: (1) keep driving the watch interactively from Python/Muse over BLE (`0x7f`/`0x7b`/`0x07`/`0x1e`), (2) inspect a stock `E10`/`D25` `.bin` if captured cleanly during an official NoiseFit update on phone (read-only analysis), and (3) build custom `wf170`-style watchfaces using `zhbraceletsdk.service.o` (`16186f02`/`16186f04`).

---

## 21. Web / OEM / Regulatory Research (11 Dec 2026)

- **OEM & BIS/FCC Identity — CONFIRMED (public trade & FCC filings)**:
  - **OEM Manufacturer:** **Chongqing Zhouhai Intelligent Technology Co., Ltd.** (`zhouhaismart.com`; Chinese name `舟海` seen in `zhbraceletsdk`, FCC Grantee code `2A3HK`; BIS `R-41189049` importer: Nexxbase Marketing Pvt. Ltd.).
  - **FCC ID covering `E10` (`XFit`):** **`2A2X9-BRIO`** (granted 12 Nov 2021; `fccid.io/2A2X9-BRIO`). Groups `ColorFit Brio`, `XFit`, `ColorFit Brio SE`, `ColorFit Brio-P`, `ColorFit Brio-B`, `ColorFit-G`, `SW2`, `N003`, `E10`, and `E12` as sharing the same hardware/RF platform.
  - **Public Internal Photos exhibit (`09_ColorFit Brio IntPho`)** is listed under FCC ID `2A2X9-BRIO` (useful to inspect PCB/chip markings without opening Harshit's watch; block diagrams/operational descriptions are typically confidential).
- **Firmware / Custom OS Search Results — CONFIRMED (negative finding)**:
  - No public `.bin` firmware files, `D25.3.8` dumps, schematics, pinout maps, Gadgetbridge drivers, or custom OS ports (InfiniTime/AsteroidOS/WaspOS/Zephyr board files) exist on GitHub, XDA, 4PDA, or public Noise CDNs for `E10` / `XFit 1` / `ColorFit Brio` / `2A2X9-BRIO`.
  - Open-source `Vestcodes/blerivo` (`blerivo_core::zh_apricot` on docs.rs) implements only the phone-side `16186F00` BLE protobuf companion protocol (`ZH Apricot`), not watch-side firmware.

---

## 22. Custom Clockless Watchface Builder & BLE Upload Guide (12 Dec 2026) — CONFIRMED

Complete end-to-end documentation for generating and uploading clockless photo watchfaces onto Harshit's **Noise X-Fit 1** (`XFit 1_384B`, `D25.3.8`, `E10`) directly from Mac over BLE without the NoiseFit app or any clock/time/widget overlay.

**Current workspace caveat:** the historical image builder `make_watchface.py` and
source images are missing from this directory. The image-build commands below
are documented from the earlier verified workflow but cannot run until those
inputs are restored. The prebuilt `blink_watchface.bin` can be uploaded with
`upload_watchface.py` (the uploader’s `.bin` path no longer imports the missing
image builder).

### Quickstart — Uploading Any New Image in the Future

1. **Prepare hardware & permissions (CONFIRMED)**:
   - Mac Bluetooth **ON**, phone Bluetooth **OFF** (so NoiseFit cannot hold the single BLE link).
   - Keep the watch awake and near the Mac; do **not** pair it in macOS System Settings.
   - Ensure the terminal app has macOS Bluetooth permission (`System Settings → Privacy & Security → Bluetooth`).
   - Run commands inside `/Users/xlr-01/Desktop/mfw` using `.venv` (Python `3.15.2`, `bleak 3.1.0`, `Pillow 13.0.0`).
2. **Option A — One command build + upload (`.png` / `.gif` / `.jpg`)**:
   ```bash
   .venv/bin/python -u upload_watchface.py <image_path> --rotate 90 --fit contain --save-bin custom_watchface.bin
   ```
   - Use `--rotate 0` (the default) if the image is already upright portrait (`360×400`), or `90`/`180`/`270` for counter-clockwise (CCW) rotation (`c97f9fc9.png` needed `--rotate 90`).
   - `--fit` options:
     - `contain` (default): scales image to fit inside `360×400` without cropping, padded on solid black `(0, 0, 0)`.
     - `cover`: fills `360×400` edge-to-edge by center-cropping (`ImageOps.fit`, LANCZOS).
     - `stretch`: resizes directly to `360×400`.
3. **Option B — Two-step build, visual preview, and upload**:
   ```bash
   # 1. Build .bin + PNG preview without touching BLE
   .venv/bin/python make_watchface.py <image_path> --rotate 90 --fit contain -o custom_watchface.bin --preview preview.png

   # 2. Visually verify preview.png looks right, then upload prebuilt .bin
   .venv/bin/python -u upload_watchface.py custom_watchface.bin
   ```
4. **Offline checks (no watch required)**:
   ```bash
   .venv/bin/python make_watchface.py --self-test
   .venv/bin/python upload_watchface.py --self-test
   .venv/bin/python upload_watchface.py <image_path> --rotate 90 --save-bin test.bin --dry-run
   ```
5. **Expected live output on success (observed `task-595`, `430,256` B in `1m13s`)**:
   - `PREPARE response PrepareStatus=0`
   - `Streaming 430282 bytes across 112 blocks...` (`Block 1/112` .. `Block 112/112`)
   - Watch screen displays **`"Uploaded"`** and immediately switches to the new clockless image.
   - `GET_INSTALLED_LIST` prints 4 built-in entries (`99991200021001000000`..`1004000000`, `removable=0`) plus slot `id='00100202020010000000' name='null' removable=1 current=1`.

---

### Why `NoiseFit` Has Two Watchface Formats (and Why Cloud `afafaf01` Fails Custom Edits)

Decompiling `NoiseFit.apk` (`NavPlusUpdateDeviceUnitsHandler.java` in `classes6.dex` + `com.zjw.zhbraceletsdk.service.*` in `classes10.dex`) alongside `hci_snoop.cfa` and controlled live watch uploads proved two distinct formats travel over the same `16186f02`/`16186f04` channel:

1. **Cloud-downloaded watchfaces (`y(WatchFace)` → `af af af 01` + RLE + strict integrity check)**:
   - Captured in `hci_snoop.cfa` as `wf170_exact.bin` (`170,680` B).
   - Starts with a **44-byte container (`0x0000..0x002C`)**:
     - `0x00..0x04`: `af af af 01` magic.
     - `0x04..0x08`: `u32 BE` uncompressed ZJW size (`0x00110908` = `1,116,424` B).
     - `0x08..0x0C`: `u32` verification tag (`0e b2 c5 0d` in `wf170_exact.bin`).
     - `0x18..0x2C`: `struct >HIIBIIB` = `(2, 0x2C, 0x0470, 0, 0x049C, rle_len, 1)` describing the uncompressed `0x0470` header at `0x2C` followed by the `(count:u8, pixel_le16:2B)` 16-bit RLE stream at `0x049C`. (All offsets inside the `0x0470` header count from `0x002C`, not `0x0000`.)
   - **Controlled live failure proof (`test_1px.bin`)**: modifying **1 pixel LSB** in the RLE payload while keeping `wf170_exact.bin`'s entire `0x0000..0x049C` header, exact size (`170,680` B), `0e b2 c5 0d` tag, and RLE run lengths identical caused the watch to show **`"can't updpadte it failed"`** — whereas unmodified `wf170_exact.bin` showed **`"Uploaded"`**. Firmware strictly validates `0x08..0x0B` (algorithm **UNKNOWN**; tested and ruled out: IEEE/Castagnoli/BZIP2/MPEG2/POSIX/Koopman/CRC32Q/XFER/AUTOSAR/CRC32D/CDROM-EDC CRCs, `adler32`, `fletcher32`, STM32 CRC, `LzoCrcUtils.table_32`, `CrcUtils.getCrcData()`, MD5/SHA1/SHA256, FNV/DJB2/SDBM/Jenkins, and simple byte/word sums).
2. **SDK-generated DIY custom photo watchfaces (`q0(DiyCustomWatchFace)` → `zhbraceletsdk.service.o` → unwrapped flat binary, NO CRC — WORKS LIVE)**:
   - Path: `NavPlusUpdateDeviceUnitsHandler.q0()` → `ZhBraceletService.getMyCustomClockDialData()` → `com.zjw.zhbraceletsdk.service.o.{b,c,h,g,d,i}` → `onResponseCustomDialData(byte[])` → `F2()` → `PREPARE("170", len)` → `x2()` → `startUploadBigData("watch", byte[])`.
   - `o/h.java` allocates a **flat, uncompressed, unwrapped `byte[]`** (`System.arraycopy` of a `0x0470`-byte ZJW index header, uncompressed thumbnail, and uncompressed background — **no `af af af 01` header and no checksum bytes**).
   - **Confirmed live on Harshit's watch (`12 Dec 2026`, `task-595`)**: stripping the `af af af 01` wrapper, keeping the `0x0470` header at offset `0x0000`, zeroing all widget entries, and appending raw RGB565-LE thumbnail + background pixels (`430,256` B total) installed cleanly with **`"Uploaded"`** and displayed the clockless rotated robot face.

**Format clarification (12 Dec 2026, verified while building the blink face):**
- The `afafaf01` RLE stream at `0x049C` decodes to **pixel payload only**, `1,115,288` B = `1,116,424 − 1,136` (`0x0470`). The `0x0470` ZJW header is stored raw at container offset `0x2C` and is **not** part of the RLE.
- Every widget/background `pixel_offset` is relative to the **uncompressed ZJW header start**. Therefore, when indexing into the RLE-decoded buffer, use `payload_index = pixel_offset − 0x0470`; in the unwrapped DIY file (no wrapper) the same value is the absolute file offset.
- A widget record is exactly 13 bytes (`>HHHHBI`: `x, y, w, h, count, pixel_offset`). Its `count` frames are **contiguous** at `pixel_offset`, each `w × h × 2` B, RGB565-LE, `0x0000` transparent. `sec_ones` at ZJW `0x01E8` has no extra offset words; the next 13-byte widget record begins immediately after it.
- In `wf170_exact.bin`, `sec_tens` (`0x01DB`) and `sec_ones` (`0x01E8`) **share the same 10-frame font offset** (`0x09A868`, 34×45 digits). When hijacking `sec_ones`, zero `sec_tens` or the same sprite set is drawn twice.

---

### Exact Binary Specification (`make_watchface.py` — `430,256` Bytes / `0x0690B0`) — CONFIRMED

Every multi-byte header field inside the ZJW watchface binary is **big-endian**; every pixel word is **little-endian RGB565**:

| Offset Range | Size | Field / Struct | Exact Value / Semantics |
|---|---|---|---|
| `0x0000..0x0014` | `20` B | `dial_id` (ASCII) | `b"00100202020010000000"` — removable slot ID shown in `GET_INSTALLED_LIST` |
| `0x0014..0x0064` | `80` B | Reserved | All `0x00` |
| `0x0064..0x007E` | `26` B | Thumbnail metadata | `01 00 80 80 40 40 40 40 00 00 00 04 70 60 d8 e0 00 c0 ff ec f0 ec 00 00 00 00` (from `wf170_exact.bin[0x90:0xAA]`; includes thumbnail start offset `0x00000470` at relative bytes `+9..+13`) |
| `0x007E..0x008B` | `13` B | Background record (`>HHHHBI`) | `x=0` (`u16`), `y=0` (`u16`), `width=360` (`u16`), `height=400` (`u16`), `count=1` (`u8`), `offset=0x00022BB0` (`u32`, `= 0x0470 + 141,120`) |
| `0x008B..0x0470` | `997` B | Widget table | **All `0x00`** (`0` clock, battery, step, or HR widgets = completely clean clockless watchface) |
| `0x0470..0x022BB0` | `141,120` B | Thumbnail pixels | `252 × 280` `RGB565 LE` (`70,560 × 2` B), LANCZOS-resized from the `360×400` canvas |
| `0x022BB0..0x0690B0` | `288,000` B | Background pixels | `360 × 400` `RGB565 LE` (`144,000 × 2` B), row-major top-to-bottom |

- **Pixel packing (`image_to_rgb565_le` & `zhbraceletsdk.service.o.d.b`)**:
  - 16-bit value: `val = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)`
  - Stored as little-endian: `[val & 0xFF, (val >> 8) & 0xFF]`.
  - Matches `com.zjw.zhbraceletsdk.service.c.a(b)` returning `false` when `ClockDialDataFormat == 1` (`d.b()` path).
- **Widget record format (reference from `wf170_exact.bin`, if widgets were ever wanted)**:
  - Each widget slot starts at `0x008B` (`0x00B7` inside `afafaf01` files) with a 13-byte `>HHHHBI` header (`x, y, w, h, frame_count, pixel_offset`), optional extra offsets, and RGBA/RGB565 sprite pixels where `0x0000` is transparent. Keeping `0x008B..0x0470` all zeros removes the clock completely.

---

### Exact BLE Upload Wire Protocol (`upload_watchface.py`) — CONFIRMED Bit-for-Bit

Verified with `0` diffs across all `752` TX packets against Android `hci_snoop.cfa`, and live-tested on hardware:

1. **Characteristics & MTU**:
   - `16186f01` (`PB_NOTIFY_UUID`): receives protobuf notifications; host writes 6-byte flow ACKs here.
   - `16186f02` (`PB_WRITE_UUID`): host writes `000000000100` (`PING`) and `01 00 + pb_payload`; watch notifies flow ACKs (`000001010000`, `000001000000`) here.
   - `16186f04` (`BIGDATA_UUID`): host writes BigData start headers and chunks (`write-without-response`); watch notifies block ready / chunk reissue / block complete.
   - `00000003` (`AB_NOTIFY_UUID`): subscribed passively on connect.
   - Negotiated ATT MTU = `247` → `mtu_payload = min(max(mtu - 3, 20), 244) = 244` B/write.
2. **Protobuf transport handshake (`16186f02` / `16186f01`)**:
   - Host → `16186f02`: `00 00 00 00 01 00` → Watch notifies `16186f02`: `00 00 01 01 00 00`.
   - Host → `16186f02`: `01 00 + <pb_payload>` → Watch notifies `16186f02`: `00 00 01 00 00 00`.
   - Watch → `16186f01`: `00 00 00 00 <expected_chunks: u16 LE>` → Host writes `00 00 01 01 00 00` to `16186f01` → Watch streams `<chunk_idx: u16 LE> + data` → once `chunk_idx >= expected_chunks`, Host writes `00 00 01 00 00 00` to `16186f01`.
3. **`PREPARE_INSTALL_WATCH_FACE` (`WearProtos.WearPacket`)**:
   - Message bytes built by `build_prepare_watchface_pb("170", len(wf_bytes), 1)`:
     - `field 1 = 4` (`WatchFace`), `field 2 = 4` (`PREPARE_INSTALL_WATCH_FACE`), `field 6 -> field 6` (`PrepareInfo { field 1: "170", field 2: size, field 3: 1 }`).
   - Example: for `size = 549884`, hex = `08041004320d320b0a0331373010fcc7211801`.
   - Watch returns `PrepareStatus` (`field 5` of inner `WatchFace`); **`0` = ready** (`1`/`4`/`5` = error/busy/low space).
4. **BigData Stream Framing (`k.java` + `g.java`) & Chunking on `16186f04`**:
   - **22-byte header**: `[0x00, 0x10]` (`0x10` = `"watch"`, `0x01` = `"lto"`, `0x20` = `"ota"`) + `16 × 0x00` + `<len(wf_bytes): u32 LE>`.
   - **4-byte trailer**: `<zlib.crc32(header + wf_bytes) & 0xFFFFFFFF: u32 LE>`.
   - For `430,256` B payload: `22 + 430,256 + 4 = 430,282` B total stream.
   - **Block geometry (`mtu_payload = 244`)**:
     - `chunks_per_block = 4000 // 244 = 16`
     - `first_cap = 244 - 6 = 238` B, `next_cap = 244 - 2 = 242` B
     - `block_cap = 15 * 242 + 238 = 3,868` B → `ceil(430,282 / 3,868) = 112` blocks.
     - Chunk 1 prefix (`6` B): `<u16 LE: 1, total_blocks, block_idx>`
     - Chunks `2..N` prefix (`2` B): `<u16 LE: chunk_idx>`
   - **Block loop**:
     - Send `<0, 0, len(chunks): 3×u16 LE>` to `16186f04`.
     - Wait for notification `ctrl`:
       - `ctrl[2]==1, ctrl[3]==1`: stream all `chunks` via `write_gatt_char(..., response=False)` with `chunk_delay` (`0.004s` default).
       - `ctrl[2]==1, ctrl[3]==0`: `reissue = u16 LE ctrl[4:6]`. If `reissue == 0`, advance to next block; if `reissue > 0`, resend `chunks[reissue - 1]`.
5. **Post-Upload Verification**:
   - Monitor `16186f01` up to 12s for optional `REPORT_INSTALL_RESULT` (`cmd=5`; note X-Fit 1 commonly reports `"Uploaded"` / `"can't update"` on the watch screen only without sending `cmd=5`).
   - Query `GET_INSTALLED_LIST` (`080410003200`). `extract_dial_id(wf_bytes)` reads bytes `0x00..0x14` for unwrapped binaries (or `0x2C..0x40` for `afafaf01` binaries); if matched with `current == 0`, `upload_watchface.py` activates it with `SET_WATCH_FACE` (`cmd=1`).

---

### Workspace Files & Pitfalls (12 Dec 2026)

- **Workspace files in `/Users/xlr-01/Desktop/mfw/` (checked 12 Dec 2026)**:
  - `upload_watchface.py` — uploader for prebuilt `.bin` files; image input still requires the separate `make_watchface.py` module.
  - `blink_watchface.bin` — present, `1,063,696` bytes, ready to upload.
  - `make_blink_watchface.py` — present, but depends on the missing `make_watchface.py` and original `1.gif`; the blink cannot currently be rebuilt from source in this folder.
  - `make_watchface.py`, `custom_watchface.bin`, `c97f9fc9.png`, and `1.gif` — absent now. The earlier `430,256`-byte custom-face upload and `task-595` are historical verified results, not current local files.
  - `analyze_watchface.py` — present; original analysis inputs may not be.
- **Image quirk (`c97f9fc9.png`)**: `280×456` single-frame `GIF89a` with `.png` extension, stored 90° clockwise; `prepare_canvas(..., rotate_deg=90)` calls `src.seek(0)` + `convert("RGBA")` and flattens onto solid black `(0, 0, 0)` before resizing/padding to `360×400`.
- **macOS pacing (`--chunk-delay`)**: CoreBluetooth `write_gatt_char(response=False)` does not throttle on `isReadyToSendWriteWithoutResponse`; keeping `--chunk-delay 0.004` finished `112` blocks (`430 KB`) in `1m13s` with `0` chunk retries. Do not drop to `0.0` unless testing packet loss tolerance.

---

## 23. Animated Blinking-Eye Watchface (sec_ones Widget Hijack) — 12 Dec 2026

The X-Fit 1 cannot play GIFs, but the firmware *does* re-read the `sec_ones` clock-digit sprites once per second. We exploit that to animate a blink without any firmware/OTA changes.

### Result (CONFIRMED transport / user-facing blink pending visual check)

- `make_blink_watchface.py` builds `blink_watchface.bin` = **1,063,696 bytes (1,039 KiB)**, unwrapped DIY ZJW format.
- Live upload (`12 Dec 2026`, twice): first the plain sprite build, then the robust fallback build. Both runs: `PREPARE size=1063696 → PrepareStatus=0`, **276/276 BigData blocks**, then `GET_INSTALLED_LIST` showed `id='00100202020010000000' removable=1 current=1`. Logs: `blink_upload.log`, `blink_upload2.log`.
- Blink speed is limited to **1 frame per second** (the seconds digit changes once per second). The plan below blinks every 5 s (2 s close/open cycle).

### Face redesign (from `1.gif` frames 0 / 3 / 4)

Source: `1.gif` is `280×456`, 174 frames, stored 90° clockwise. Prepared exactly like `prepare_canvas(..., rotate_deg=90, fit_mode="contain")` → 360×400 black canvas. Frame indices used:
- `0` = open eyes
- `3` = 3/4 open (eyelid coming down)
- `4` = fully closed (thin white slit at the **bottom** of each eye)
- `6` = 1/4 open (optional)

Element crops in the 360×400 canvas: left eye `(58,144,62,101)`, right eye `(245,144,62,101)`, mouth `(140,234,81,19)`.

Target layout (“eyes a little up, mouth a little bottom”):
| Element | x | y | w | h |
|---|---:|---:|---:|---:|
| Left eye | 32 | 74 | 71 | 106 |
| Right eye | 256 | 74 | 71 | 106 |
| Mouth | 112 | 269 | 136 | 26 |

The closed slit is bottom-anchored, so the eye appears to open upward from the lower lid line.

### Binary layout

Same `0x0470`-byte ZJW header + raw thumbnail + raw background as §22, then the sprite frames appended after the background:

| Range | Bytes | Content |
|---|---:|---|
| `0x0000..0x0690B0` | 430,256 | Header + `252×280` thumbnail + `360×400` background (mouth + open eyes) |
| `0x0690B0..0x103B10` | 633,440 | 10 × `296×107` RGB565-LE sprite frames (63,344 B/frame) |

- Background record at `0x007E`: `>HHHHBI` = `(0, 0, 360, 400, 1, 0x00022BB0)`.
- **`sec_ones` record at `0x01E8`**: `>HHHHBI` = `(32, 74, 296, 107, 10, 0x000690B0)`.
  - This is the union of both eyes with a 1-px margin (x `32..327`, y `74..180`).
  - `count = 10` means the firmware picks frame `seconds_digit % 10` (digits 0..9).
  - Every other widget slot `0x008B..0x01E8` and `0x01F5..0x0470` stays `0x00`.
- `sec_tens` at `0x01DB` is left zeroed. (In the cloud face `wf170_exact.bin`, `sec_tens` and `sec_ones` share the same 10-frame font offset `0x09A868`; zeroing `sec_tens` prevents a second copy of the eyes.)
- `0x0000` in a sprite is transparent over the background. The eye rectangles are filled with `(0,0,8)` (RGB565 `0x0008`), so the lid is opaque even if a firmware build treats `0x0000` as black instead of transparent.

### Frame plan (digit 0..9 → source frame)

```
0 open | 1 open | 2 open | 3 frame3 (3/4) | 4 frame4 (closed)
5 open | 6 open | 7 open | 8 frame3 (3/4) | 9 frame4 (closed)
```
→ two slow blinks per 10 seconds (one every 5 s), each 2 s long.

### Robust fallback

The background already contains the **open eyes** (and mouth). The sprite redraws the same open eyes on frames 0–2/5–7, so:
- if `sec_ones` widgets render → the eyelid frames blink over the background;
- if a firmware build ignores the widget table → the face still looks normal (static open eyes), never eyeless.

### Commands (Mac BT ON, phone BT OFF, watch awake)

```bash
cd /Users/xlr-01/Desktop/mfw
.venv/bin/python make_blink_watchface.py --self-test   # offline
.venv/bin/python make_blink_watchface.py               # writes .bin + previews
.venv/bin/python -u upload_watchface.py blink_watchface.bin --chunk-delay 0.004
```

Outputs:
- `blink_watchface.bin` — upload payload.
- `blink_preview.png` — side-by-side open (left) / closed (right).
- `blink_frames.png` — 10-frame contact sheet (5×2).
- `decode_frame0.png` / `decode_frame4.png` — rendered from the binary itself for offline verification.

### New format findings (12 Dec 2026)

- **RLE payload excludes the header (CONFIRMED offline)**: decoding `wf170_exact.bin[0x049C:]` yields exactly `1,115,288` B (`= 1,116,424 − 0x0470`). The `0x0470` ZJW header is *not* RLE-compressed.
  - Consequence: widget `pixel_offset` values are relative to the uncompressed ZJW header, so `payload_index = pixel_offset − 0x0470`. Reading `pix[0x09A868]` directly produced a diagonal-artefact sprite; `pix[0x09A868 − 0x0470]` decoded clean digits `0,1,2,3`.
  - In the unwrapped DIY file there is no wrapper, so the same offset is the absolute file offset (`bg=0x22BB0`, `sprites=0x690B0`).
- **`sec_tens` and `sec_ones` share one 10-frame font** at `0x09A868` (34×45 each). Their records are adjacent (`0x01DB` and `0x01E8`). When hijacking `sec_ones`, `sec_tens` must be zeroed or the same sprite set renders twice.
- **Widget records are 13-byte `>HHHHBI` and frames are contiguous** (`w*h*2` each, no per-frame header). Verified by ASCII-decoding frames 0–3 of the shared font as digits `0,1,2,3`.
- **`PREPARE` accepts 1,063,696 B** (status `0`), so the DIY path has at least ~1.04 MB of headroom on this firmware — the earlier 549,884 B APK example was not a hard limit.
- **Robust opacity trick**: eye rectangles are filled with RGB565 `0x0008` before compositing the eye layer, so the eyelid is opaque whether the firmware treats `0x0000` as transparent or as black. Background also keeps the open eyes as a fallback.
- **Offline decode of the built .bin**: background eye center `(255,255,255)`; frame 4 eye-cover `(0,0,8)`, closed slit `(255,255,255)`, gap `(0,0,0)`; frame 0 redraws the background eyes exactly.
- **Still UNVERIFIED**: whether the X-Fit 1 firmware actually renders non-zero widget records on a DIY unwrapped face. Transport/install are confirmed; the blink itself needs eyes-on confirmation. If it never blinks, the next path is the cloud `afafaf01` format (blocked by the unknown `0x08..0x0B` checksum) or firmware work.

### Known limits / open questions

- **1 fps blink only**: `sec_ones` changes once per second, so the eye stays closed ≈1 s. A 100–200 ms blink is impossible with this widget.
- **Widget rendering on DIY faces is UNVERIFIED on-screen** (transport + install are confirmed). If the watch shows open eyes that never blink, the firmware is ignoring the widget table for DIY faces and the next path is a cloud-format `afafaf01` face (blocked by the unknown `0x08..0x0B` checksum) or an OTA/firmware route.
- **Size**: 1,063,696 B was accepted live (`PrepareStatus=0`, 276/276 blocks). If a future/other unit reports `PrepareStatus != 0`, a five-frame, two-eye version would be about 746,976 B, and a ten-frame, single-eye version about 580,776 B. These smaller variants are estimates and have not been tested.

---

## 24. Health Data Over BLE — CONFIRMED (12 Dec 2026)

**Short answer: yes.** The X-Fit 1 exposes steps, whole-day heart rate,
active minutes, SpO2 list, stress list, battery, firmware version and MAC over
BLE without the NoiseFit app. The daily health feed is **not** on the standard
GATT health services and **not** on the Mulan protobuf `FITNESS` channel — it
is the legacy ZJW **AB** protocol on service `00000001`.

### What is readable (verified live)

| Metric | AB key | Status | Live example (12 Dec 2026) |
|---|---|---|---|
| Steps (hourly + daily) | `0x02` | **CONFIRMED** | 78 steps, busiest 14:00–15:00 |
| Active minutes (hourly) | `0x37` | **CONFIRMED** | 24 hourly bytes (0 today) |
| Whole-day heart rate (288 × 5 min) | `0x0D` | **CONFIRMED** | 80 / 82 / 84 bpm (min/avg/max) |
| Offline SpO2 list | `0x27` | **CONFIRMED (empty)** | 0 readings recorded |
| Offline stress list | `0x38` | **CONFIRMED (empty)** | 0 readings recorded |
| Battery / firmware version | `0x08` | **CONFIRMED** | 92 %, `D25.3.8` |
| MAC address | `0x09` | **CONFIRMED** | `d4 1b 04 30 38 4b` |
| Sleep stages | `0x03` | **decoder present, not tested with a sleep record** | no data expected; the watch was not worn overnight |
| Connect/device params | `0x31` | **CONFIRMED** | `00 f7 00 3f 01 fc` |
| End-of-dump | `0x04` | **CONFIRMED** | empty payload |
| Music control events | `0x1E` | **CONFIRMED** | `00` = entering music screen |

> **Why there is no sleep data right now:** Harshit does not wear the watch
> while sleeping, so the watch has no overnight session to report. The ZJW SDK
> contains a `0x03` sleep-frame decoder/callback, but we have not captured a
> real sleep record and have not confirmed whether this watch requires an
> additional request or sends sleep as part of a later sync. The decoder below
> is based on the SDK layout; test it against a real frame after wearing the
> watch overnight. Nothing in the current capture suggests a sensor or BLE
> failure.

### Why not the obvious channels?

1. **Standard GATT is absent.** The watch has no `180D` (Heart Rate) or
   `180F` (Battery) service (see §5), so `bleak`/`nRF Connect` cannot read
   health the normal way.
2. **Mulan `FITNESS` is sport-sessions only.** Live tests proved the watch
   answers `WearPacket(type=FITNESS=8)` requests, but
   `GET_TODAY_FITNESS_IDS` / `GET_HISTORY_FITNESS_IDS` return only 7-byte
   sport-session records — not daily steps/HR/sleep. The NoiseFit app uses
   Mulan for `startSyncTodayDeviceSport()` / `startSyncHistoryDeviceSport()`
   and the legacy AB channel for the daily summary.
3. **The legacy AB channel is alive.** The watch pushes `0x31` on connect and
   a full dump after the sync handshake, all on `00000003`.

### Transport

| Role | UUID | Notes |
|---|---|---|
| Service | `00000001-0000-1000-8000-00805f9b34fb` | legacy ZJW service |
| Phone → watch | `00000002-0000-1000-8000-00805f9b34fb` | AB requests |
| Watch → phone | `00000003-0000-1000-8000-00805f9b34fb` | AB notifications |

`16186f02` also accepts AB requests on this unit, but `00000002` is what the
SDK uses (`BleProtocol.b0 = d.c`) and what worked reliably in testing.

### The sync handshake (this is what triggers the dump)

The NoiseFit app sends three AB frames right after connecting:

```
0x6C  payload = 00                 enter sync mode
0x01  payload = <packed datetime>  time sync — THIS starts the dump
0x04  payload = 4 bytes            sync flag (NoiseFit sends random-looking
                                   bytes; zeros work fine)
```

The datetime is a **32-bit big-endian bit-packed local time**, not Unix time:

```
value = (year - 2000) << 26 | month << 22 | day << 17
      | hour << 12 | minute << 6 | second
```

Example: `2026-12-12 15:47:30` → `6b 18 f7 1a`.

```python
import datetime as dt

def pack_datetime(when: dt.datetime) -> bytes:
    value = (
        ((when.year - 2000) & 0x3F) << 26
        | (when.month & 0x0F) << 22
        | (when.day & 0x1F) << 17
        | (when.hour & 0x1F) << 12
        | (when.minute & 0x3F) << 6
        | (when.second & 0x3F)
    )
    return value.to_bytes(4, "big")
```

### AB frame format

Every frame is a 13-byte header + payload:

```
AB 00 <total-8: u16 BE> <hdr4> <hdr5> <hdr6> <hdr7> <category> 00 <key>
   <payload_len: u16 BE> <payload ...>
```

| Byte | Meaning |
|---|---|
| 0 | `0xAB` magic |
| 1 | `0x00` |
| 2–3 | total frame length − 8, big-endian (authoritative; use this to reassemble) |
| 4–7 | SDK/check fields on watch → phone; request frames use `00 00 00 00`. They are not an extra trailer or part of the payload. The `0x08` parser also uses byte 7 as the high byte of the firmware number. The check algorithm is not needed to parse frames. |
| 8 | category (`0x01` phone → watch, `0x03` watch → phone) |
| 9 | `0x00` |
| 10 | command/key |
| 11–12 | payload length, big-endian |
| 13… | payload |

Example — today's steps frame (65 B):

```
ab 00 00 39 16 00 00 00 03 00 02 00 34
35 8c 00 18 00 00 ... 24 hourly step counts ...
```

`0x39 + 8 = 65` bytes, key `0x02`, payload 52 B, date `0x358C` = 2026-12-12.

```python
AB_MAGIC = 0xAB
AB_HEADER = 13

def ab_frame(key: int, payload: bytes = b"", category: int = 1) -> bytes:
    """Build a phone → watch AB request (CRC byte stays 0)."""
    total = AB_HEADER + len(payload)
    out = bytearray(total)
    out[0] = AB_MAGIC
    out[2] = ((total - 8) >> 8) & 0xFF
    out[3] = (total - 8) & 0xFF
    out[8] = category
    out[10] = key
    out[11] = (len(payload) >> 8) & 0xFF
    out[12] = len(payload) & 0xFF
    out[13:] = payload
    return bytes(out)


class ABReassembler:
    """Notifications are MTU-sized; cut complete frames by the length field."""

    def __init__(self) -> None:
        self.buf = bytearray()

    def feed(self, data: bytes) -> list[bytes]:
        self.buf.extend(data)
        frames = []
        while True:
            if not self.buf:
                break
            if self.buf[0] != AB_MAGIC:
                idx = self.buf.find(bytes([AB_MAGIC]))
                if idx < 0:
                    self.buf.clear()
                    break
                del self.buf[:idx]
            if len(self.buf) < 4:
                break
            total = ((self.buf[2] << 8) | self.buf[3]) + 8
            if total < AB_HEADER or total > 4096:
                del self.buf[0]          # resync on garbage
                continue
            if len(self.buf) < total:
                break
            frames.append(bytes(self.buf[:total]))
            del self.buf[:total]
        return frames
```

`0x0D` (HR) is 305 B and therefore arrives split across several notifications
at MTU 247; the reassembler is mandatory.

### Dump order

After `0x01` the watch sends, in order:

```
0x31  connect params
0x02  steps        (one frame per day with unsent data)
0x37  active mins  (one frame per day)
0x0D  whole-day HR (one frame per day, 288 buckets)
0x27  SpO2 list
0x38  stress list
0x08  device info
0x09  MAC
0x04  end-of-dump
0x42  ACK
```

If the watch has two unsent days (e.g. yesterday + today), `0x02`, `0x37`
and `0x0D` arrive twice.

### Date decoding (steps / activity / HR / sleep)

Those frames start with a 16-bit big-endian packed date:

```
value = (year - 2000) << 9 | month << 5 | day
```

`0x358C` → `26 << 9 | 12 << 5 | 12` → `2026-12-12`.

```python
def decode_date(frame: bytes, offset: int = 13):
    b0, b1 = frame[offset], frame[offset + 1]
    year = ((b0 & 0x7E) >> 1) + 2000
    month = ((b0 & 0x01) << 3) | ((b1 & 0xE0) >> 5)
    day = b1 & 0x1F
    return dt.date(year, month, day)
```

### Steps — `0x02`

Payload layout: `date(2) 00(1) count(1) count × u16 BE steps`.
`count` is `frame[16] & 31` (24 hourly buckets). Sum = daily steps.

```python
def parse_motion(frame: bytes) -> dict:
    n = frame[16] & 31
    hourly = []
    for i in range(n):
        off = 17 + 2 * i
        hourly.append((frame[off] << 8) | frame[off + 1])
    return {"date": decode_date(frame), "hourly_steps": hourly,
            "steps": sum(hourly)}
```

### Active minutes — `0x37`

Same date header; `count` at `frame[16] & 31`; one byte of active minutes per
hour starting at 17.

```python
def parse_activity(frame: bytes) -> dict:
    n = frame[16] & 31
    minutes = [frame[17 + i] for i in range(n)]
    return {"date": decode_date(frame), "hourly_active_minutes": minutes}
```

### Whole-day heart rate — `0x0D`

`date(2) 00 00 288 × u8`. Each byte is one 5-minute bucket; `0` = no sample.
Bucket *i* covers `i*5 // 60`:`i*5 % 60`.

```python
def parse_whole_day_hr(frame: bytes) -> dict:
    values = [frame[17 + i] for i in range(288)]
    nonzero = [v for v in values if v]
    return {
        "date": decode_date(frame),
        "samples": values,
        "min": min(nonzero, default=None),
        "max": max(nonzero, default=None),
        "avg": round(sum(nonzero) / len(nonzero), 1) if nonzero else None,
    }
```

### SpO2 — `0x27` / Stress — `0x38`

No date header here: `count` at `frame[15]`, then `count` × 5-byte records:

```
byte 0: year (>>2) + 2000
byte 1: month = ((b0 & 3) << 2) | (b1 >> 6)
        day   = (b1 >> 1) & 31
byte 2: hour  = ((b1 & 1) << 4) | (b2 >> 4)
byte 3: minute = ((b2 & 15) << 2) | (b3 >> 6)
        second = b3 & 63
byte 4: value (% SpO2, or stress score)
```

```python
def parse_5byte_records(frame: bytes, value_name: str) -> dict:
    count = frame[15]
    records = []
    for i in range(count):
        off = 16 + 5 * i
        b0, b1, b2, b3, b4 = frame[off:off + 5]
        year = (b0 >> 2) + 2000
        month = ((b0 & 0x03) << 2) | (b1 >> 6)
        day = (b1 >> 1) & 0x1F
        hour = ((b1 & 0x01) << 4) | (b2 >> 4)
        minute = ((b2 & 0x0F) << 2) | (b3 >> 6)
        second = b3 & 0x3F
        records.append({"time": dt.datetime(year, month, day,
                                             hour, minute, second),
                        value_name: b4})
    return {"records": records}
```

### Battery / firmware version — `0x08`

From `a.a(b, byte[])` in the SDK:

- `battery = payload[0]` (`frame[13]`)
- `version_number = (frame[7] << 8) | frame[14]`
- `build = frame[15]`
- prefix: `R` for 10000–19999, `D` for 20000–29999, else `N`
- version string: `f"{prefix}{n}.{(build // 10) + 1}.{build % 10}"`

Live: `frame[13]=0x5c` (decimal 92) → **92 %**; `version_raw=20025/28` → **D25.3.8**.

```python
def parse_device_info(frame: bytes) -> dict:
    version_number = ((frame[7] & 0xFF) << 8) | (frame[14] & 0xFF)
    build = frame[15]
    prefix = "R" if 10000 < version_number < 20000 else (
        "D" if 20000 <= version_number < 30000 else "N")
    base = version_number - (10000 if prefix == "R"
                             else 20000 if prefix == "D" else 0)
    return {
        "battery": frame[13],
        "version": f"{prefix}{base}.{(build // 10) + 1}.{build % 10}",
        "version_raw": f"{version_number}/{build}",
    }
```

### Sleep — `0x03` (SDK parser; real-frame capture pending)

Payload: `date(2) count(1) count × 2-byte records`, starting at 16.

Each record packs a start time + stage. The **next record's start time is the
current record's end time**:

```
start_hour   = b0 >> 3
start_minute = ((b0 & 7) << 3) | (b1 >> 5)
stage        = b1 & 0x0F
```

Stage codes used by the SDK: `1` awake/edge, `2` light, `3` deep,
`4` REM/wake, `6` stay-up.

```python
SLEEP_STAGES = {1: "awake/edge", 2: "light", 3: "deep",
                4: "rem/wake", 6: "stay-up"}

def parse_sleep(frame: bytes) -> dict:
    n = frame[15]
    points = []
    for i in range(n):
        off = 16 + 2 * i
        b0, b1 = frame[off], frame[off + 1]
        start = ((b0 & 0xF8) >> 3,
                 ((b0 & 0x07) << 3) | ((b1 & 0xE0) >> 5))
        stage = b1 & 0x0F
        if i + 1 < n:
            c0, c1 = frame[off + 2], frame[off + 3]
            end = ((c0 & 0xF8) >> 3,
                   ((c0 & 0x07) << 3) | ((c1 & 0xE0) >> 5))
        else:
            end = start
        points.append({"start": start, "end": end,
                       "stage": stage,
                       "stage_name": SLEEP_STAGES.get(stage, f"code {stage}")})
    return {"date": decode_date(frame), "intervals": points}
```

### Running the reader

```bash
cd /Users/xlr-01/Desktop/mfw
.venv/bin/python read_health.py --self-test          # offline parser checks
.venv/bin/python read_health.py --listen 25          # full sync + summary
.venv/bin/python read_health.py --no-trigger         # listen only (debug)
.venv/bin/python read_health.py --write-char 16186f02-0000-1000-8000-00807f9b34fb
```

`read_health.py` prints a summary and writes every raw AB frame to
`health_raw.txt`. `probe_ab.py` sends extra candidate triggers (including
`0x59`, `0x56`, `0x49`, `0x1C`, and a few `0x6F` payloads) and logs whatever
comes back — useful for investigating unmapped commands. It is exploratory,
not proof that any candidate requests sleep.

### Live output (12 Dec 2026)

```
Steps — 2026-12-12: 78
  busiest hour: 14:00–15:00 (54 steps)

Heart rate — 2026-12-12: min 80 / avg 82.0 / max 84 bpm
  13:05  84 bpm
  15:00  80 bpm

Sleep — no 0x03 frame received
  (the watch was not worn overnight, so no sleep session was recorded;
   delivery/request behavior still needs a real overnight test.)

SpO2 — no readings
Stress — no readings

Active minutes (0x37): 0 across 1 day frame(s)
Device: battery 92%, firmware D25.3.8
Captured 13 AB frames via 00000002-0000-1000-8000-00805f9b34fb
```

### Gotchas

- **Phone Bluetooth must be OFF** and the watch must not be paired in macOS
  System Settings; NoiseFit holds the single BLE link.
- Run from `/Users/xlr-01/Desktop/mfw` with `.venv/bin/python` and grant the
  terminal Bluetooth permission.
- Watch must be awake; the dump starts within ~1 s of the `0x01` frame.
- `0x0D` is 305 B and spans multiple notifications at MTU 247 — always
  reassemble by the header length, never per-notification.
- Phone → watch frames carry `hdr4..7 = 00 00 00 00`; do not compute a CRC.
- `0x27`/`0x38` send `00 00 00` when there are no readings; that is a valid
  empty list, not an error.
- No sleep frame appeared in the captures because the watch was not worn
  overnight. The SDK has a sleep parser, but sleep request/delivery behavior
  remains unverified until we capture a real overnight session.
- Battery % lives in `0x08` payload byte 0, **not** in `0x31`.

### Files

- `read_health.py` — full reader: scan/connect, AB transport, reassembler,
  all parsers, summary printer, `--self-test`.
- `probe_ab.py` — candidate-trigger probe for new/unmapped keys.
- `health_raw.txt` / `health_probe*.log` — captured frames and live runs.

---

## 25. Watchface Code Walkthrough — build, blink, upload (12 Dec 2026)

This section is a code-oriented companion to §22 and §23: focused Python
examples explaining the pixel format, binary records, blink sprites and BLE
upload. They are excerpts rather than one standalone builder; the full upload
implementation is `upload_watchface.py` and the blink implementation is
`make_blink_watchface.py`. Current workspace status matters: the built
`blink_watchface.bin` is present, but `1.gif` and `make_watchface.py` are
missing. Therefore the blink binary can be uploaded, while rebuilding the
image/blink face currently requires restoring those source inputs. The uploader
now loads `make_watchface.py` only for image inputs, so `.bin` uploads and its
protocol self-test do not depend on that missing module.

### 1. RGB565 little-endian pixel packing

The watch stores every pixel as 16-bit RGB565, **little-endian**, row-major,
top-to-bottom. `0x0000` is transparent in sprites.

```python
from PIL import Image

def image_to_rgb565_le(img: Image.Image) -> bytes:
    out = bytearray(img.width * img.height * 2)
    i = 0
    for r, g, b in img.convert("RGB").getdata():
        v = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
        out[i] = v & 0xFF          # little-endian
        out[i + 1] = (v >> 8) & 0xFF
        i += 2
    return bytes(out)

# 360x400 background -> 288,000 bytes
# 252x280 thumbnail   -> 141,120 bytes
```

### 2. The `0x0470` ZJW header

The DIY (unwrapped) file is exactly:

```
[0x0000..0x0470)  1,136-byte header
[0x0470..0x22BB0) 141,120-byte thumbnail (252x280 RGB565-LE)
[0x22BB0..0x690B0) 288,000-byte background (360x400 RGB565-LE)
[...optional sprite frames...]
```

Header fields used by a clockless face:

```python
import struct

HEADER_SIZE       = 0x0470          # 1136
WF_WIDTH, WF_HEIGHT = 360, 400
THUMB_WIDTH, THUMB_HEIGHT = 252, 280
DIAL_ID           = b"00100202020010000000"

def build_header(bg_offset: int) -> bytearray:
    hdr = bytearray(HEADER_SIZE)
    hdr[0x00:0x14] = DIAL_ID                    # 20-byte slot id
    # thumbnail metadata copied from the cloud face (fixed 26 bytes)
    hdr[0x64:0x64 + 26] = bytes.fromhex(
        "0100808040404040000000047060d8e0"
        "00c0ffecf0ec00000000")
    # background record: x, y, w, h, frame_count, pixel_offset
    struct.pack_into(">HHHHBI", hdr, 0x7E,
                     0, 0, WF_WIDTH, WF_HEIGHT, 1, bg_offset)
    return hdr
```

### 3. Widget record format

Each widget (including `sec_ones`) is a 13-byte big-endian record:

```
struct >HHHHBI : x, y, w, h, frame_count, pixel_offset
```

- `frame_count` frames are stored **contiguously** at `pixel_offset`.
- Each frame is `w * h * 2` bytes of RGB565-LE.
- `pixel_offset` is an absolute file offset in the unwrapped DIY binary.
- `0x0000` pixels are transparent (the blink build uses `0x0008` for opaque
  lids so it also works if the firmware treats `0x0000` as black).

```python
def pack_widget(hdr: bytearray, slot: int, x: int, y: int,
                w: int, h: int, count: int, offset: int) -> None:
    struct.pack_into(">HHHHBI", hdr, slot, x, y, w, h, count, offset)
```

### 4. Building the blink face

Layout from §23: both eyes are the union rectangle `(32, 74, 296, 107)`;
`sec_ones` lives at header offset `0x01E8`; the background keeps the open eyes
so the face is never eyeless.

```python
SEC_ONES_OFFSET = 0x01E8
SPRITE_X, SPRITE_Y = 32, 74
SPRITE_W, SPRITE_H = 296, 107
SPRITE_COUNT = 10

# digit 0..9 -> source frame (0 open, 3 three-quarter, 4 closed)
FRAME_PLAN = [0, 0, 0, 3, 4, 0, 0, 0, 3, 4]

# frames is a map of processed source-frame indices to 360×400 canvases;
# make_face_layer extracts both eyes into a transparent full-size layer.
blink_frames = [make_face_layer(frames[i]) for i in FRAME_PLAN]
thumb_img = background.copy()
thumb_img.paste(blink_frames[0].convert("RGB"), (0, 0), blink_frames[0])


def sprite_to_rgb565_le(layer: Image.Image) -> bytes:
    """Crop a transparent eye layer and add opaque near-black eye covers."""
    strip = layer.crop((SPRITE_X, SPRITE_Y,
                        SPRITE_X + SPRITE_W, SPRITE_Y + SPRITE_H))
    base = Image.new("RGB", strip.size, (0, 0, 0))
    # Eye rectangle coordinates relative to the sprite union rectangle.
    for x, y, w, h in ((0, 0, 71, 106), (224, 0, 71, 106)):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                base.putpixel((xx, yy), (0, 0, 8))
    merged = Image.alpha_composite(base.convert("RGBA"), strip.convert("RGBA"))
    return image_to_rgb565_le(merged.convert("RGB"))


# thumb_img is the background with the open-eye layer, resized to 252×280.
thumb_img = thumb_img.resize((THUMB_WIDTH, THUMB_HEIGHT), Image.Resampling.LANCZOS)
thumb_raw  = image_to_rgb565_le(thumb_img)       # 141,120 B
bg_raw     = image_to_rgb565_le(background)      # 288,000 B
bg_offset  = HEADER_SIZE + len(thumb_raw)        # 0x22BB0
sprite_off = bg_offset + len(bg_raw)             # 0x690B0

hdr = build_header(bg_offset)
pack_widget(hdr, SEC_ONES_OFFSET,
            SPRITE_X, SPRITE_Y, SPRITE_W, SPRITE_H,
            SPRITE_COUNT, sprite_off)

# 10 frames, each 296*107*2 = 63,344 B
sprites = b"".join(sprite_to_rgb565_le(frame) for frame in blink_frames)
wf_bytes = bytes(hdr) + thumb_raw + bg_raw + sprites
# -> 1,136 + 141,120 + 288,000 + 633,440 = 1,063,696 B
```

### 5. `PREPARE_INSTALL_WATCH_FACE` protobuf

The envelope is `WearPacket { field 1 = 4 (WatchFace),
field 2 = 4 (PREPARE_INSTALL_WATCH_FACE), field 6 = WatchFace }`;
`WatchFace { field 6 = PrepareInfo }`;
`PrepareInfo { field 1 = "170", field 2 = size, field 3 = 1 }`.

```python
def encode_varint(value: int) -> bytes:
    out = bytearray()
    while True:
        b = value & 0x7F
        value >>= 7
        out.append(b | (0x80 if value else 0))
        if not value:
            return bytes(out)

def build_prepare_watchface_pb(theme_id: str, size: int,
                               version_code: int = 1) -> bytes:
    id_bytes = theme_id.encode()
    prepare_info = (b"\x0a" + encode_varint(len(id_bytes)) + id_bytes
                    + b"\x10" + encode_varint(size)
                    + b"\x18" + encode_varint(version_code))
    watch_face = b"\x32" + encode_varint(len(prepare_info)) + prepare_info
    return b"\x08\x04\x10\x04\x32" + encode_varint(len(watch_face)) + watch_face
```

A `PrepareStatus` of `0` in the reply means the watch is ready.

### 6. PB transport handshake (`16186f02` / `16186f01`)

```
write 16186f02: 00 00 00 00 01 00      -> notify 16186f02: 00 00 01 01 00 00
write 16186f02: 01 00 + <pb_payload>   -> notify 16186f02: 00 00 01 00 00 00
```

Responses arrive on `16186f01` as
`00 00 00 00 <nchunks: u16 LE>` followed by `<idx: u16 LE> + data` chunks.
ACK the stream by writing `00 00 01 01 00 00` to `16186f01`, then
`00 00 01 00 00 00` when the last chunk is seen.

### 7. BigData stream framing and chunking (`16186f04`)

```
[0x00, 0x10] + 16 × 0x00 + <payload_len: u32 LE> + payload
+ <zlib.crc32(header + payload): u32 LE>
```

For the blink face: `22 + 1,063,696 + 4 = 1,063,722` stream bytes.

At MTU 247 (`mtu_payload = 244`):

- `chunks_per_block = 4000 // 244 = 16`
- first chunk capacity `244 - 6 = 238`, later chunks `244 - 2 = 242`
- block capacity `15 * 242 + 238 = 3,868` B
- `ceil(1,063,722 / 3,868) = 276` blocks

Per block, write `<0, 0, len(chunks): 3 × u16 LE>` to `16186f04`, then wait
for the ready notification; send the chunks; handle the optional reissue
index; then advance.

```python
import zlib

def build_bigdata_stream(kind: str, payload: bytes) -> bytes:
    kind_byte = {"watch": 0x10, "lto": 0x01, "ota": 0x20}[kind]
    header = bytes([0x00, kind_byte]) + bytes(16) + len(payload).to_bytes(4, "little")
    return header + payload + (zlib.crc32(header + payload) & 0xFFFFFFFF).to_bytes(4, "little")
```

### 8. Upload sequence (end to end)

```
find/connect watch
subscribe 16186f01, 16186f04, 00000003
PB ping 16186f02
write PREPARE_INSTALL_WATCH_FACE (theme "170", size)
read PrepareStatus (must be 0)
build BigData stream ("watch", wf_bytes)
for each block:
    announce block on 16186f04
    on ready -> write chunks with --chunk-delay 0.004
    on reissue -> resend requested chunk
query GET_INSTALLED_LIST   (080410003200)
if our dial id is present and current == 0 -> SET_WATCH_FACE (0804100132...)
```

Verified live: `1,063,696` B accepted, `276/276` blocks, installed and
activated as `id='00100202020010000000' removable=1 current=1`.

### 9. Commands

```bash
cd /Users/xlr-01/Desktop/mfw

# check the BLE/protobuf uploader without connecting to the watch
.venv/bin/python upload_watchface.py --self-test

# upload the existing prebuilt binary (no image-builder import is needed)
.venv/bin/python -u upload_watchface.py blink_watchface.bin --chunk-delay 0.004

# rebuilding the face is currently blocked because make_watchface.py and
# the original 1.gif are absent; restore them before running this:
.venv/bin/python make_blink_watchface.py --self-test
```

### 10. Remaining watchface unknowns

- **Does the X-Fit 1 render non-zero widget records on a DIY unwrapped
  face?** Transport + install are confirmed; the blink itself still needs
  eyes-on confirmation. If the face shows open eyes forever, the firmware
  ignores the widget table for DIY faces and the next path is the cloud
  `afafaf01` format (blocked by the unknown `0x08..0x0B` checksum).
- **Blink rate is 1 frame/second** because `sec_ones` updates once per
  second; a 100–200 ms blink is impossible with this slot.
- **Size budget:** 1,063,696 B was accepted (`PrepareStatus=0`). If a unit
  rejects it, a five-frame, two-eye version is about 746,976 B; a ten-frame
  single-eye version is about 580,776 B. These are size estimates, not tested
  alternatives.

---

## 26. "New face.gif" animated blink face — built & uploaded (25 Dec 2026) — CONFIRMED (install)

The old `Desktop/mfw` folder was gone, so the builder and uploader were
rebuilt from the §22/§25 spec in `/Users/xlr-01/Downloads/Thursday/watchface/`:

- `make_face.py` — builds `animated_face.bin` from `../New face.gif`, plus
  `preview_states.png` / `preview_cycle.png` and offline `--self-test`.
- `upload_watchface.py` — BLE uploader (`--self-test`, `--dry-run`, real
  upload). Validated its PB/bigdata framing against the documented
  549,884-byte PREPARE example and 112-block example.

**Source quirk:** `New face.gif` is a **single static frame** 280×456, stored
90° clockwise like the earlier `1.gif` (eyes stacked vertically, smile arc on
the left). It was rotated 90° CCW, flattened on black and fit-contained to
360×400 (360×221, y offset 89), so the face occupies the same geometry as §23.

**Face geometry in 360×400:** left eye `(59,146)-(117,243)` and right eye
`(246,146)-(304,243)`, mouth `(143,236)-(218,250)`. Sprite union with 1 px
margin: `sec_ones` record at `0x01E8` = `(x=58, y=145, w=248, h=100, count=10,
offset=0x690B0)`; `sec_tens` and all other widgets remain zero.

**Frames:** synthesized from the static open eyes (upper lid descends →
bottom half visible → bottom slit); mouth and background stay open-eyed as
fallback. Frame plan (second digit 0..9):
`open, half, closed, half, open | open, half, closed, half, open` → two blinks
per 10 s (one every 5 s), 1 s per state (hardware `sec_ones` 1 fps limit).
Binary = **926,256 B** (thumb 141,120 + background 288,000 + 10 × 49,600
sprites + 1,136 header).

**Live upload (25 Dec 2026, 11:10–11:12 IST):** `PrepareStatus=0`; 240/240
BigData blocks / 3,832 chunks with `--chunk-delay 0.004`, **0 reissues**;
`GET_INSTALLED_LIST` showed `00100202020010000000` present with
`removable=1 current=1`. Uploader log: `watchface/upload_run2.log`.

**Caveats:** the `trd` full-screen app was running and holding the
single BLE link; it was closed to free the watch (reopen with `trd`, which
auto-reconnects the watch). On-screen blink rendering on this DIY face is
still the §23 unknown (background fallback = static open eyes); needs
eyes-on confirmation. Same 1 fps limit applies.

---

## 27. "New face.gif" full-screen 3-frame ping-pong blink — built & uploaded (25 Dec 2026) — CONFIRMED (install) — SUPERSEDED by §28 → §29

> **Superseded by §28 (revision 6) and then §29 (revision 7, layout_F.png).** Revision 5
> (this section, 1,836,336 B, 338×208 opaque sprite) showed the 3 pictures on
> the watch but made the watch laggy / "almost look bricked" after the first
> few pictures. The rev5 binary is kept as `watchface/animated_face_rev5.bin`;
> `watchface/animated_face.bin` is now the revision 6 build described in §28.

Final revision of §26. Same source (`New face.gif`, single static 280×456
frame stored 90° clockwise) and the same two scripts in
`/Users/xlr-01/Downloads/Thursday/watchface/` (`make_face.py`,
`upload_watchface.py`), but the face now fills the screen and the blink is a
true 3-frame ping-pong.

**Layout (revision 5, the uploaded build):** eyes scaled 2.1× from the
source components to **124×206** at `(12,14)` and `(224,14)`; mouth scaled
2.2× to **167×33** at `(96,350)`. Face spans x 12..347, y 14..382 =
**336×369 px = 93% of the screen width, 92% of the height**, with 12 px
side margins, 14 px top and 17 px bottom so the rounded corners never clip
the art. Eyes end at y=219, mouth starts at y=350 (clear 130 px gap).

**Binary (`animated_face.bin`, 1,836,336 B = `0x1C03B0`):**
- Header `0x0000..0x0470` (1,136 B) unchanged from §22: dial_id
  `00100202020010000000`, thumbnail meta at `0x64`, background record at
  `0x7E` = `(0, 0, 360, 400, 1, 0x22BB0)`; every other widget slot is 0.
- Thumbnail 141,120 B at `0x0470` (252×280 RGB565-LE); background
  288,000 B at `0x22BB0` (360×400 RGB565-LE).
- `sec_ones` at `0x01E8` = `(x=11, y=13, w=338, h=208, count=10,
  offset=0x690B0)`; `sec_tens` stays zeroed. Frame = 338×208×2 =
  140,608 B; 10 contiguous frames = 1,406,080 B. Total = 430,256 +
  1,406,080 = 1,836,336 B.

**Animation — 3 distinct frames, 10 slots, ping-pong.** Only 3 distinct
images exist (`full`, `half` = lower ~50%, `closed` = bottom ~6% slit), but
the slot keeps `count=10` because digits 4..9 read past the sprite data if
fewer are stored. Seconds digit 0..9 → state:
`full, half, closed, half, full, half, closed, half, full, half`
(closes at digits **2 and 6**; half at 1, 3, 5, 7, 9; full at 0, 4, 8) →
2 smooth blinks per 10 s, 1 s per state (hardware `sec_ones` 1 fps limit).
The 10 slots are byte-identical copies of just those 3 pictures (full ×3,
half ×5, closed ×2; sha256 `5abd42f1…` / `76049a03…` / `fca6c079…`) — the
watch can never show more than 3 faces. The old 10-tile `preview_cycle.png`
contact sheet was removed from `make_face.py` because it made the 3
pictures look like 10 different faces; previews now contain only
`preview_full.png`, `preview_half.png`, `preview_closed.png` and the 3-face
`preview_states.png`.
`make_face.py --self-test` asserts this plan, the 10-slot layout, 3 distinct
frames, white-pixel ordering full > half > closed > 0, and ≥93% width /
≥92% height coverage. White pixels per slot: `[44579, 22066, 1251, 22066,
44579, 22066, 1251, 22066, 44579, 22066]`.

**Uploader changes:** `upload_blocks()` now logs `upload starts at block
1/475 (0.0%), one block at a time`, then one line per block
`block N/475 acknowledged (P%)` written when the watch sends the
`000001000000` advance control on `16186f04`. Strict request/ack per block
is unchanged and matches §22: announce `<0,0,len(chunks)>` → watch
`000001010000` → stream chunks → watch `000001000000` → next block.

**Live upload (25 Dec 2026, 15:10:58–15:15:05 IST) — SUCCESS:**
`uv run --with pillow --with bleak python -u upload_watchface.py
animated_face.bin --chunk-delay 0.004 --log upload_run8.log` in
`watchface/` (saved address `7001D74E-7805-BBCC-C0C7-8FBBED9A7DB2`,
`XFit 1_384B`). MTU 247; `PREPARE_INSTALL_WATCH_FACE` pb
`08041004320d320b0a0331373010b08a701801`, `PrepareStatus=0`; stream
1,836,362 B (payload + 26 B framing) = **475 blocks / 7,597 chunks**;
**0 reissues**; each block acknowledged once, from `block 1/475 (0.0%)`
to `block 475/475 (100.0%)`; `all 475 blocks acknowledged by the watch` at
15:15:02; no install report (normal); `GET_INSTALLED_LIST` at 15:15:05
shows 5 slots: 4 built-ins (`9999…`, removable=0) + slot 5
`00100202020010000000` **removable=1, current=1**. Log:
`watchface/upload_run8.log`.

**On-watch progress UI quirk (25 Dec 2026):** the watch's own on-screen
progress percentage froze at **49%** during this upload while the host log
kept advancing (it showed 49.1% host-side at the same moment, then
continued to 100% and passed 49% within ~15 s). The watch's progress
percentage is not part of the §22 protocol and is not a reliable transfer
indicator; the host-side per-block acknowledgements and
`GET_INSTALLED_LIST` are authoritative. The installed face was confirmed
active after the upload (slot 5, current=1); if the watch screen still
shows the stale progress page, press a button / wake or reboot the watch
to refresh it. A follow-up `SET_WATCH_FACE` for `00100202020010000000` at
15:17 IST returned status field 4 = `0` (accepted) and `GET_INSTALLED_LIST`
still showed slot 5 `removable=1, current=1`.

**Second upload (run 9, 25 Dec 2026, 15:19:43–15:23:45 IST):** re-uploaded the
same `animated_face.bin` with `--activate --log upload_run9.log` after the
watch screen had appeared stuck on 49%. `PrepareStatus=0`; 475/475 blocks /
7,597 chunks acknowledged block-by-block from `block 1/475 (0.0%)` to
`block 475/475 (100.0%)`, 0 reissues; `all 475 blocks acknowledged` at
15:23:41; `GET_INSTALLED_LIST` again showed `00100202020010000000` with
`removable=1, current=1`; explicit `SET_WATCH_FACE` pb
`0804100132022000` → response `0804100132022000` (field 4 = 0, accepted).
Log: `watchface/upload_run9.log`.

**Third upload (run 10, 25 Dec 2026, 15:29:28–15:33:22 IST):** same
byte-identical `animated_face.bin` (sha256 `ca1167ae…`, 3 distinct frames),
uploaded after removing the misleading 10-tile `preview_cycle.png` so
previews show only the 3 faces. `PrepareStatus=0`; 475/475 blocks / 7,597
chunks acknowledged block-by-block from `block 1/475 (0.0%)` to
`block 475/475 (100.0%)`, 0 reissues; `all 475 blocks acknowledged` at
15:33:18; `GET_INSTALLED_LIST` again showed `00100202020010000000`
`removable=1, current=1`; `SET_WATCH_FACE` → `0804100132022000` (field 4 =
0, accepted). Log: `watchface/upload_run10.log`.

**Caveats:** on-screen blink rendering on this DIY face is still the §23
unknown (needs eyes-on confirmation); same 1 fps `sec_ones` limit applies.
The 1.84 MB size was accepted (`PrepareStatus=0`, installed, current=1),
the largest DIY face tested on this unit so far (previous max 1,063,696 B
planned, 926,256 B uploaded in §26).

---

## 28. Revision 6 — compact transparent-sprite 3-frame blink (25 Dec 2026) — built & uploaded — SUPERSEDED by §29

> **Superseded by §29 (revision 7, user's `layout_F.png` layout).** Revision 6
> uploaded and ran cleanly, but the user rejected the small compact face as
> "very bad" compared with `watchface/layout_F.png` and asked for that
> reference's eye/mouth positions with the same half ↔ full ↔ closed blink.
> The rev6 binary is kept as `watchface/animated_face_rev6.bin`;
> `watchface/animated_face.bin` is now the revision 7 build described in §29.

Revision 6 replaces the §27 full-screen build. **Why:** rev5 showed the three
pictures on the watch, but the watch became laggy and "almost looked
bricked" after the first few pictures, and the faces did not seem to work
properly. Rev5's `sec_ones` sprite was an opaque 338×208 rectangle =
**70,304 px = 140,608 B per frame**, stored 10× = 1,406,080 B (total binary
1,836,336 B); every seconds tick forced the watch to fetch a 140 KB frame
and blit 70k opaque pixels (+ background restore under the same rectangle).
Read-only BLE diagnostics (`watchface/watch_diag.py`) showed the watch's
BLE/PB stack stayed healthy while rev5 was active (30+ consecutive
`GET_INSTALLED_LIST` cycles, RTT 136–166 ms, median ~138 ms, no disconnect
or reset), so the problem is on the display/UI side, not transport.

**Revision 6 design (`make_face.py`, same source `New face.gif`):**
- **Layout:** eyes scaled 1.34× → **79×131** at `(75,58)` and `(206,58)`
  (52 px gap); mouth scaled 1.40× → **106×21** at `(127,320)`. The face
  spans x 75..284, y 58..340 = **210×283 px = 58% of screen width, 71% of
  height**, centred with 75 px side margins and 58 px top/bottom margins
  (v5 filled 93%×92% and was presumably too heavy per tick).
- **Background** at `0x22BB0` = the **half-open** picture (mouth + half-open
  eyes). Thumbnail = full-open face. `sec_ones` record at `0x01E8` =
  `(x=75, y=58, w=210, h=131, count=10, offset=0x690B0)`; frame =
  210×131×2 = **55,020 B**; 10 frames = 550,200 B; total binary =
  430,256 + 550,200 = **980,456 B** (`446b7c08…`, first build < 1 MB).
- **Sprites = native `0x0000` transparency, only changed pixels opaque**
  (the stock digit fonts rely on `0x0000` being transparent over the
  background; the firmware restores the background under a widget rect on
  every digit change, otherwise clock digits would ghost):
  - `full` (seconds digits 0, 4, 8): opaque top halves of both eyes =
    9,351 opaque px (9,044 white), everything else `0x0000`.
  - `half` (digits 1, 3, 5, 7, 9): **all `0x0000`** (0 opaque px) — the
    half-open background itself shows through.
  - `closed` (digits 2, 6): opaque lower-eye **NEAR_BLACK `(0,0,8)` →
    RGB565 `0x0001`** cover from the half-lid line down (rows 65..130 of
    each 131-row eye box), with the bottom slit rows left transparent so
    the **white slit already present in the half-open background** shows
    through = 9,768 opaque px, 0 white px in the raw sprite. Visible white
    in the composite = 731 (mouth) + 543 (slit) = 1,274.
  - Average opaque pixels drawn per tick = `(3×9351 + 2×9768)/10` =
    **4,759 px/s** vs 70,304 px/s in rev5 (**~15× fewer**), and the sprite
    rect is 27,510 px vs 70,304 px (2.6× less to scan).
- **Still exactly 3 distinct pictures**, 10 slots, same ping-pong plan
  `full, half, closed, half, full, half, closed, half, full, half` (closed
  at seconds digits 2 and 6, half at 1/3/5/7/9, full at 0/4/8 → 4 s then
  6 s between blinks). The new `--self-test` decodes the built binary,
  composites background + each slot sprite (`0x0000` transparent), and
  asserts exactly 3 distinct visible composites, each equal to its
  expected full/half/closed canvas; visible white pixels per state are
  **18,794 / 9,750 / 1,274** (full > half > closed > 0). Previews are only
  the 3 faces (`preview_full.png`, `preview_half.png`, `preview_closed.png`,
  `preview_states.png`). The rev5 binary is kept as
  `watchface/animated_face_rev5.bin`; `watchface/animated_face.bin` is rev6.
- **Slow-start upload (`upload_watchface.py`):** blocks 1–3 are paced at
  0.15 / 0.10 / 0.05 s per chunk (max with `--chunk-delay`), adding ~4.6 s,
  so the watch's own progress screen appears and shows **0%** for the
  first ~5 s before the first percent completes. Previously the first
  progress refresh landed around 2% ("Z%" on the watch), which read as if
  the upload did not start at 0. `--no-warmup` disables. The host protocol
  still has no progress field; the watch computes its own percentage.
- **Side probes (25 Dec 2026):** `probe_prepare.py` sent `PREPARE` for
  1.84 MB up to 134,217,728 B (128 MiB) with no data and got
  `PrepareStatus=0` every time, so `PREPARE` does not check storage
  headroom on this firmware and is not a usable free-space probe.

**Live upload run 11 (25 Dec 2026, 18:18:48–18:21:17 IST) — SUCCESS
(installed, current=1, activated):**
`uv run --with pillow --with bleak python -u upload_watchface.py
animated_face.bin --chunk-delay 0.004 --activate --log upload_run11.log`
in `watchface/`:
- Connected 18:18:55 to saved address `7001D74E-7805-BBCC-C0C7-8FBBED9A7DB2`
  (`XFit 1_384B`), MTU 247.
- `PREPARE_INSTALL_WATCH_FACE` pb `08041004320d320b0a0331373010e8eb3b1801`
  → `PrepareStatus=0`.
- Stream **980,482 B** (payload 980,456 B + 26 B framing) = **254 blocks /
  4,056 chunks**; slow start active (0.15/0.10/0.05 s per chunk on blocks
  1–3); block 1 acked 18:18:58 (0.4%), block 2 18:19:00 (0.8%), block 3
  18:19:01 (1.2%) — host-side floor percent stayed **0% through block 2**
  (~5 s after PREPARE), then normal pace (~0.45–0.55 s/block).
- **254/254 blocks acknowledged** block-by-block, **0 reissues, 0 warnings**;
  `all 254 blocks acknowledged by the watch` at **18:21:14 (100.0%)**; no
  install report (normal); `GET_INSTALLED_LIST` at 18:21:17 again showed 5
  slots with slot 5 `00100202020010000000` **removable=1 (field 3),
  current=1 (field 4)**; explicit `SET_WATCH_FACE` (pb
  `0804100132160a143030313030323032303230303130303030303030`) →
  `0804100132022000` (field 4 = 0, accepted); disconnected 18:21:17.
  Log: `watchface/upload_run11.log`.
- Post-install read-only probe (`watch_diag.py --duration 15 --interval 1.0
  --query`, after 18:21:17 IST): 12/12 consecutive `GET_INSTALLED_LIST`
  cycles succeeded with rev6 active, RTT 136–167 ms (median 137 ms),
  `contains_ours=True`, no reset/disconnect.

**On-watch confirmation still needed (user):** (a) does the upload progress
start at 0% (and is the old "Z" gone; if not, a photo of the watch screen
during upload would identify the glyph); (b) does the face now blink
smoothly through only full/half/closed with no lag/bricking; (c) whether
the compact face (58% width) is visually acceptable or a middle size
between rev5 and rev6 is wanted (sprite budget trade-off).

---

## 29. Revision 7 — user's `layout_F.png` layout + 3-frame blink (25 Dec 2026) — superseded by §30 (sparse sprites failed on-watch)

> **Outcome (25 Dec 2026, ~18:36 IST):** rev7 uploaded cleanly (run 12,
> 369/369 blocks, `current=1`, `SET_WATCH_FACE` accepted) but **the sparse
> `0x0000` diff sprites did not render on the watch**: the user reported
> only half-eyes blinking — no full-open, no closed. That is exactly what
> the rev7 digits paint if the sprite rectangle replaces the background
> and `0x0000` shows as black rather than revealing the background: digit
> 0/4/8 (`full` = upper-half whites only) shows just the upper halves of
> the eyes, and every other digit is black. The rev7 binary was
> overwritten when rev8 was built; the README §30 design replaces it.

**User feedback that triggered rev7 (25 Dec 2026, ~18:22 IST):** the rev6
compact face was "very bad"; the user attached a reference picture
(`[Image 1]`) saying "use this watch as watch face ... I like these position
of eyes and mouths, and animate these eyes, like from half open to full
open to closed ... I want this good one". Note: the chat attachment itself
was only a Finder PNG-file-icon placeholder (the user had copied the file,
not its pixels); the macOS clipboard text was `layout_F.png`, which
identified the real file `/Users/xlr-01/Downloads/Thursday/watchface/layout_F.png`
(360×400, 11:30) as the reference. That file is now the rev7 source.

**Reference geometry (`layout_F.png`, 360×400 native, black background,
no rotation / no scaling):**
- left eye: x 27..123, y 46..207 → **97×162 px** (blob area 14,014 px)
- right eye: x 237..333, y 46..207 → **97×162 px** (blob area 14,030 px),
  113 px gap between the eyes, 27 px left / 26 px right margins (as drawn)
- mouth: x 142..217, y 286..300 → **76×15 px** smile arc, centred 0.5 px
  off canvas centre as drawn (blob area 457 px); 78 px gap below the eyes
- Blobs found with `r+g+b > 60`: exactly 3 components (two eyes + mouth).

**Revision 7 build (`watchface/make_face.py` rewritten for rev7):** the
background is the **half-open** face and the thumbnail is the **full-open**
face (`layout_F.png` resized 252×280). The three visible pictures are:
- `full` — `layout_F.png` untouched (preview_full.png is pixel-identical
  to `layout_F.png`).
- `half` — upper 81 of 162 rows of each eye blacked out (lid line
  y = 127); the lower 81 rows and the mouth stay as in `layout_F.png`.
- `closed` — upper lid rows black; rows 127..197 covered with opaque
  near-black `(0,0,8)` → RGB565 `0x0001` wherever the half-open
  background is non-black; the bottom 10 rows (y 198..207, 6% slit) keep
  the `layout_F.png` art and show through transparent sprite pixels.

**Binary layout:** `sec_ones` record at `0x01E8` =
`(x=27, y=46, w=307, h=162, count=10, offset=0x690B0)`; frame =
307×162×2 = **99,468 B**; 10 frames = 994,680 B; total =
430,256 + 994,680 = **1,424,936 B**, sha256
`e97f7d89272b9910e0dcf19166bd74f29a2ccd9bbd7bbcb00828cea495b78b07`
(22% smaller than rev5's 1,836,336 B, 45% larger than rev6's 980,456 B —
the price of the full layout_F positions). Independent decode of the
final binary: bg record `(0,0,360,400,1,0x22BB0)`; `sec_ones`
`(27,46,307,162,10,0x690B0)`; slot opaque counts
`[14325, 0, 13088, 0, 14325, 0, 13088, 0, 14325, 0]`; **3 distinct
visible composites**; `preview_full.png == layout_F.png` exactly.

**Rendering cost (diff-based `0x0000`-transparent sprites, as in rev6):**
- `full` (digits 0, 4, 8): opaque upper eye halves = **14,325** px
- `half` (digits 1, 3, 5, 7, 9): all `0x0000` = **0** px
- `closed` (digits 2, 6): opaque lower-eye near-black cover = **13,088** px
- average opaque pixels drawn per tick = `(3×14325 + 2×13088)/10` =
  **6,915.1 px/s** vs 70,304 in rev5 (**~10.2× fewer**) and 4,759 in rev6
  (1.45× more). Frame bytes fetched per tick 99,468 B vs 140,608 B in rev5
  (-29%) and 55,020 B in rev6 (+81%).
- Still exactly **3 distinct pictures**, 10 slots, same ping-pong plan
  `full, half, closed, half, full, half, closed, half, full, half`
  (closed at seconds digits 2 and 6, full at 0/4/8, half at 1/3/5/7/9).
  Visible white (`>0x7000`) pixels per state: **full 27,793 / half
  13,939 / closed 1,210** (closed = mouth 370 + slit 840; half = eyes
  13,569 + mouth 370). Previews are only the 3 faces (`preview_full.png`,
  `preview_half.png`, `preview_closed.png`,
  `preview_states.png`). Rev6 binary kept as `animated_face_rev6.bin`,
  rev5 as `animated_face_rev5.bin`; `animated_face.bin` is now rev7.

**Upload command / dry run:** `upload_watchface.py animated_face.bin
--chunk-delay 0.004 --activate --log upload_run12.log`; dry run showed
payload 1,424,936 B, stream 1,424,962 B, **369 blocks / 5,895 chunks**,
estimated 23.6 s chunk delay + 4.6 s slow-start + block handshakes.

**Live upload run 12 — PENDING RESULT.**

**On-watch confirmation still needed (user):** (a) do the eye/mouth
positions now match `layout_F.png` (big white rounded eyes high left/right
+ small smile arc); (b) does the blink go full → half → closed → half →
full smoothly with no lag/bricking (keep an eye on it for ~30 s); (c) did
the upload progress start at 0%.

---

## 30. Revision 8 — same `layout_F.png` face, complete opaque eye frames (25 Dec 2026) — built; upload run 13 pending

**Why rev8:** the rev7 upload was clean but the face on the watch showed
only the upper halves of the eyes blinking (user, 25 Dec ~18:36 IST). The
rev7 frames relied on `0x0000` transparency to let the half-open
background show through; on the watch the sprite rectangle effectively
replaces what is under it and `0x0000` shows black. The one earlier face
that did display all states correctly (rev5) used complete opaque frames
covering the whole sprite rectangle; rev6 used the same sparse/diff
scheme as rev7. Rev8 therefore keeps rev7's exact layout, states, frame
plan and background, but every sprite frame now paints the **complete
eye silhouette** (art + opaque near-black `0x0001` cover).

**Source & layout (unchanged from rev7):** `watchface/layout_F.png`
(360×400 native, no rotation/scaling): eyes `(27,46)-(123,207)` and
`(237,46)-(333,207)` (97×162 each, 113 px gap), mouth `(142,286)-(217,300)`.
States: `full` = reference art; `half` = upper 81 rows covered, lid line
y=127; `closed` = covered to y=197 with the bottom 10 rows (y=198..207,
6% slit) kept from the reference art. Background and thumbnail are the
full-open face; the bottom 10 rows of both eyes are identical in all
three states so they stay in the background outside the sprite rectangle.

**Binary layout:** background record `(0,0,360,400,1,0x22BB0)`; `sec_ones`
at `0x01E8` = `(x=27, y=46, w=307, h=152, count=10, offset=0x690B0)`;
frame = 307×152×2 = **93,328 B**; 10 frames = 933,280 B; total =
430,256 + 933,280 = **1,363,536 B**, sha256
`70877f1c828bc0581b3470cd5db4e88a893a8960cf2b0b75f0af0a79ef8d6197`
(26% smaller than rev5's 1,836,336 B; 39% larger than rev6's 980,456 B;
43 KB smaller than rev7's 1,424,936 B). `sec_ones` is still the 10-digit
seconds table, and its 10 slots still hold exactly **3 distinct
pictures** in the ping-pong order
`full, half, closed, half, full, half, closed, half, full, half`
(closed at digits 2 and 6; full at 0/4/8; half at 1/3/5/7/9).

**How each frame renders (`make_face.py` rev8):**
- Every frame stores **27,413 opaque pixels** — the entire eye
  silhouette (left eye 14,014 px + right eye 14,030 px incl. anti-aliased
  edges − overlaps as measured on the RGB565 background), identical count
  in every state; only the values differ:
  - `full`: `layout_F.png` art for rows 46..197; covered-area count 0.
  - `half`: near-black `0x0001` on silhouette rows 46..126 + art rows
    127..197.
  - `closed`: near-black `0x0001` on all silhouette rows 46..197; the
    bottom slit rows 198..207 come from the background.
- The 19,251 px outside the eye silhouettes (113 px gap, rounded
  corners) stay `0x0000`, where the background is black too.
- `--self-test` verifies all three possible firmware behaviours give the
  identical state picture for every digit and every starting digit:
  (1) frame rect replaces background (`0x0000` = black), (2) `0x0000`
  transparent over the background, (3) frame rect replaces previous
  framebuffer without background restore. The earlier rev7 frames failed
  models (1) and (3) for `half`/`closed`; rev8 passes all three.
- Visible white (`>0x7000`) pixels full/half/closed = **27,793 / 13,939 /
  1,210** (same as rev7; closed = mouth 370 + slit 840). Previews:
  `preview_full.png` (identical to `layout_F.png`), `preview_half.png`,
  `preview_closed.png`, `preview_states.png`.

**Rendering cost vs earlier revisions:**

| | rev5 (worked, laggy) | rev6 (compact) | rev7 (broken) | **rev8** |
|---|---|---|---|---|
| sprite rect | 338×208 | 210×131 | 307×162 | **307×152** |
| frame bytes | 140,608 | 55,020 | 99,468 | **93,328** |
| opaque px/tick | 70,304 | 4,759 avg (sparse) | 6,915 avg (sparse) | **27,413** |
| binary bytes | 1,836,336 | 980,456 | 1,424,936 | **1,363,536** |

Rev8 repaints 61% fewer pixels per tick than rev5 and fetches a 34%
smaller frame. Like rev5 (the only earlier revision confirmed to display
all three states), its frames are complete opaque eye-silhouette
pictures, just smaller.

**Backups:** rev5 `animated_face_rev5.bin`, rev6 `animated_face_rev6.bin`.
The broken rev7 binary was overwritten when rev8 was built (not kept).

**Upload command / dry run:** `upload_watchface.py animated_face.bin
--chunk-delay 0.004 --activate --log upload_run13.log`; dry run showed
payload 1,363,536 B, stream 1,363,562 B, **353 blocks / 5,641 chunks**,
PREPARE PB `08041004320d320b0a0331373010d09c531801`, estimated 22.6 s
chunk delay (+ 4.6 s slow-start on blocks 1–3 + block handshakes).

**Live upload run 13 — CONFIRMED clean transport & install (25 Dec 2026,
18:37:08–18:41:03 IST; log `watchface/upload_run13.log`):**
- Connected to saved address in 3 s; MTU=247; PREPARE PB
  `010008041004320d320b0a0331373010d09c531801` → `PrepareStatus=0`.
- Stream **1,363,562 B** (payload 1,363,536 B + 26 B framing), **353
  blocks / 5,641 chunks**, `--chunk-delay 0.004`.
- Slow start logged: block 1 `0.150s/chunk`, block 2 `0.100s/chunk`,
  block 3 `0.050s/chunk`; host progress printed `0.0%` at block 1 and the
  integer floor percent stayed 0% through block 3 (block 3 acked
  18:37:17, block 4 → 1%). First ack (block 1) at 18:37:14 after the 2 s
  warm-up block.
- **353/353 blocks acknowledged**, 0 reissues, 0 warnings/errors; block
  cadence avg 0.60–0.67 s, max 2 s (block 1 only); all blocks acked by
  **18:41:00** (~3 min 48 s upload; total session 3 min 55 s incl. 3 s
  install-report wait).
- `GET_INSTALLED_LIST`: `00100202020010000000` present with
  `removable=1 current=1`; `SET_WATCH_FACE` sent → response
  `0804100132022000` (field 4 = 0, accepted); disconnected cleanly.
- Post-install read-only `watch_diag.py --duration 10 --interval 1.0
  --query`: connected MTU=247, **8/8 GET_INSTALLED_LIST probes OK**
  (180 B, `contains_ours=True` each time), RTT **136–167 ms** (median
  138 ms), clean disconnect.
- **User-confirmed on-watch (25 Dec 2026, ~18:49 IST):** the user reported
  "everything is okay in there" — rev8 at the `layout_F.png` positions is
  accepted as working. Upload-progress-starts-at-0% was not separately
  called out by the user; the slow-start mitigation remains in place.
