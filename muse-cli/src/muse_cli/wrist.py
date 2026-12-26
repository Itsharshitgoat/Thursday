"""Wrist trigger: tap "find my phone" on the Noise X-Fit 1 to talk to Thursday.

The watch is a dumb BLE terminal: no microphone, no speaker. This daemon uses it
as a remote control and status screen:

  tap find-my-phone (key 0x07)
    -> show an incoming call "Thursday" on the watch (0x7F 01 00)
    -> record the Mac microphone (Voyager dictation)
  cut the call on the watch (key 0x0C, or 0x40 / 0x7F 21 00)
    -> stop recording, transcribe, send the transcript to the "Watch chat" side chat
    -> push the reply back as a notification (0x7F 1D 06)

The side chat is primed once with WATCH_PRIMER (the two-line reply format), so
each transcript goes to Thursday on its own. The AB frames, keys and debounce
rule come from the X-Fit 1 knowledge base; the gateway side reuses
`send --thread`'s history polling.
"""
import asyncio
import json
import os
import queue
import re
import shutil
import sys
import threading
import time

from . import audio, devices, dictation
from .audio import AudioError
from .gateway import AuthError, GatewayError, fetch_voyager_token, load_cookies

WATCH_NAME = "XFit 1_384B"
WRITE_UUID = "00000002-0000-1000-8000-00805f9b34fb"
NOTIFY_UUID = "00000003-0000-1000-8000-00805f9b34fb"

CAT_HOST = 0x01
KEY_FIND_PHONE = 0x07
KEY_CUT = 0x0C        # the watch's end-call button while the call screen is up
KEY_QUICK_REPLY = 0x40
KEY_NOTIFY = 0x7F

WRITE_CHUNK = 20  # NoiseFit splits long AB frames into 20-byte ATT writes

WATCH_CHAT_TITLE = "Watch chat"
PRIMER_VERSION = 1
PRIMER_MARKER = "[Watch chat setup v1]"
PRIMER_WAIT = 90
WATCH_PRIMER = """[Watch chat setup v1]

This side chat is the voice bridge to my Noise X-Fit 1 smartwatch. I tap "find my phone" on the watch; my Mac records what I say, transcribes it, and sends the transcript here as my message. The watch has no microphone or speaker and cannot show normal chat replies: your reply is pushed to it as a tiny notification. This setup note is not a task.

Treat every message in this chat as a direct spoken request to you. Act on it right away with your normal tools, access and judgement, the same as a request in my main chat. Do the work instead of saying you can; only ask a question when you truly cannot proceed without an answer.

For every reply in this chat, without exception, output only two short plain-ASCII lines: no markdown, no bullets, no emoji, no preamble, no signature, no extra text.
Line 1: what you did, one line, 45 characters or fewer. Example: Checked your latest Gmail email.
Line 2: where it is, what happens next, or how it happened, 110 characters or fewer. Example: Dec 21 from Thursday: You are connected by email.

If you started a task rather than finishing it, line 1 says what you started and line 2 says what happens next or where to look. If an action needs my approval, line 1 says what needs approval and line 2 says where to approve it. If the transcript is unclear, make your best guess and report what you did; ask a one-line question only when you cannot act.
Follow-ups arrive in this same chat, so keep using earlier messages as context. Keep the two-line format even for questions, small talk, or follow-ups."""

TITLE_MAX = 48
BODY_MAX = 120
TAP_GAP = 3.5        # seconds; 0x07 auto-repeats every 3.00 s after one tap
MAX_RECORD = 30
REPLY_WAIT = 300
TRANSCRIPT_TIMEOUT = 45
SEND_TIMEOUT = 6
WRITE_GAP = 0.01     # pause between the 20-byte ATT chunks of one frame

IDLE, RECORDING, PROCESSING = "idle", "recording", "processing"
_UNSET = object()


# -- AB protocol --------------------------------------------------------------

def ab_frame(key, data=b"", category=CAT_HOST):
    """One host -> watch AB frame. Header bytes 4..7 are zero on host frames."""
    payload = bytes([category, 0x00, key]) + len(data).to_bytes(2, "big") + bytes(data)
    return b"\xab\x00" + len(payload).to_bytes(2, "big") + b"\x00\x00\x00\x00" + payload


def incoming_call_frame(name="Thursday", number=""):
    """0x7F 01 00 <name_len> <name> <number_len> <number>: the call screen."""
    name, number = name.encode("utf-8"), number.encode("utf-8")
    return ab_frame(KEY_NOTIFY, bytes([0x01, 0x00, len(name)]) + name + bytes([len(number)]) + number)


def notification_frame(title, body):
    """0x7F 1D 06 <title_len> <title> <body_len> <body>: a notification banner."""
    title, body = title.encode("utf-8"), body.encode("utf-8")
    if len(title) > 255 or len(body) > 255:
        raise ValueError("notification title and body must each fit in 255 UTF-8 bytes")
    return ab_frame(KEY_NOTIFY, bytes([0x1D, 0x06, len(title)]) + title + bytes([len(body)]) + body)


def dismiss_frame():
    """0x7F 21 00: clear the call screen or notification banner."""
    return ab_frame(KEY_NOTIFY, bytes([0x21, 0x00]))


class AbReader:
    """Reassemble watch -> host AB frames spread over several notifications."""

    def __init__(self):
        self.buf = bytearray()

    def feed(self, chunk):
        self.buf.extend(chunk)
        found = []
        while True:
            start = self.buf.find(b"\xab\x00")
            if start < 0:
                del self.buf[:-1]  # a split marker may start in the last byte
                break
            if start:
                del self.buf[:start]
            if len(self.buf) < 8:
                break
            length = int.from_bytes(self.buf[2:4], "big")
            if length < 5 or length > 4088:
                del self.buf[:2]  # not a frame header: resync on the next marker
                continue
            total = 8 + length
            if len(self.buf) < total:
                break
            frame = bytes(self.buf[:total])
            del self.buf[:total]
            dlen = int.from_bytes(frame[11:13], "big")
            found.append((frame[10], frame[13:13 + dlen]))
        return found


def is_cut_packet(key, data):
    """Watch ended the incoming-call screen: end button, quick reply or dismiss echo."""
    if key in (KEY_CUT, KEY_QUICK_REPLY):
        return True
    return key == KEY_NOTIFY and bytes(data[:2]) == b"\x21\x00"


# -- reply -> notification text -----------------------------------------------

def clamp_bytes(text, limit):
    raw = text.encode("utf-8")
    if len(raw) <= limit:
        return text
    if limit <= 3:
        return raw[:limit].decode("utf-8", "ignore")
    return raw[:limit - 3].decode("utf-8", "ignore").rstrip() + "..."


# The watch has no font for these: they showed as boxes in the live emoji test.
# Plain ASCII is what it renders reliably, so fold the common ones.
_GLYPHS = str.maketrans({
    "✓": "OK ", "✔": "OK ", "✅": "OK ", "✗": "X ", "✘": "X ", "❌": "X ",
    "→": "-> ", "←": "<- ", "⤷": " ", "•": "- ", "●": "- ",
    "—": "-", "–": "-", "’": "'", "‘": "'", "“": '"', "”": '"', "…": "...",
    "\ufe0e": "", "\ufe0f": "", "\u2068": "", "\u2069": "",
})
_BOXES = str.maketrans("", "", "🔔⏰📅📝💬📞👎★☆♥▲▼")


def _clean_line(line):
    line = line.translate(_GLYPHS).translate(_BOXES)
    line = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", line)
    line = re.sub(r"^[#>*\-\s]+", "", line)
    for mark in ("**", "__", "`", "*"):
        line = line.replace(mark, "")
    return " ".join(line.split())


def format_notification(text, title_max=TITLE_MAX, body_max=BODY_MAX):
    """Split Thursday's reply into the two lines a wrist notification shows."""
    lines = [_clean_line(line) for line in (text or "").splitlines()]
    lines = [line for line in lines if line]
    if not lines:
        return "Thursday", "Done."
    title, body = lines[0], " ".join(lines[1:])
    if not body:
        # A one-line reply: split at the first sentence break when there is one.
        match = re.match(r"(.{12,}?[.!?])\s+(.+)$", title)
        if match:
            title, body = match.group(1), match.group(2)
        elif len(title.encode("utf-8")) > title_max:
            # Still one long sentence: wrap at a word boundary after the title.
            head = title.encode("utf-8")[:title_max].decode("utf-8", "ignore")
            cut = head.rfind(" ")
            if cut >= 8:
                head = head[:cut]
            head = head.rstrip(" ,;:-")
            body = title[len(head):].lstrip(" ,;:-")
            title = head + "..."
    return clamp_bytes(title, title_max), clamp_bytes(body, body_max)


# -- microphone and transcription ---------------------------------------------

class SoundDeviceRecorder:
    """16 kHz mono s16le PCM from the default input through PortAudio."""

    BLOCK = 1600  # 100 ms

    def __init__(self, sd):
        self._blocks = queue.Queue()
        self._left = b""
        self._closed = False
        stream = sd.RawInputStream(samplerate=audio.RATE, channels=1, dtype="int16",
                                   blocksize=self.BLOCK, callback=self._callback)
        try:
            stream.start()
        except Exception:
            try:
                stream.close()
            except Exception:
                pass
            raise
        self._stream = stream

    def _callback(self, indata, frames, time_info, status):
        self._blocks.put(bytes(indata))

    def read(self, size):
        buf = bytearray(self._left)
        self._left = b""
        while len(buf) < size:
            try:
                chunk = self._blocks.get(timeout=0.1)
            except queue.Empty:
                if self._closed:
                    break
                continue
            buf.extend(chunk)
        self._left = bytes(buf[size:])
        return bytes(buf[:size])

    def close(self):
        if self._closed:
            return
        self._closed = True
        for close in (self._stream.stop, self._stream.close):
            try:
                close()
            except Exception:
                pass


def default_recorder():
    """A 16 kHz recorder: arecord on Linux, else PortAudio, else ffmpeg/arecord."""
    if sys.platform == "linux" and shutil.which("arecord"):
        return dictation.process_recorder()
    sd = devices.portaudio()
    if sd is not None:
        try:
            return SoundDeviceRecorder(sd)
        except Exception as e:
            raise AudioError(f"Could not open the microphone: {e}") from None
    if audio.recorder_command(audio.RATE):
        return dictation.process_recorder()
    raise AudioError("No microphone recorder found. Install the watch extra: "
                     "pip install 'muse-cli[wrist]'")


def microphone_ready():
    return devices.portaudio() is not None or bool(audio.recorder_command(audio.RATE))


class TranscriptError(RuntimeError):
    pass


class Recording:
    """One dictation session: started on the tap, stopped on the cut."""

    def __init__(self, recording_id, token_fetch, recorder=default_recorder):
        self._done = threading.Event()
        self._text = None
        self._error = None
        self._dictation = dictation.Dictation(recording_id, self._emit, token_fetch, recorder=recorder)

    def _emit(self, kind, data):
        if kind != "dictation":
            return
        state = data.get("state")
        if state == "done":
            self._text = data.get("text") or ""
            self._done.set()
        elif state == "error":
            self._error = data.get("message") or "Dictation failed."
            self._done.set()

    def start(self):
        self._dictation.start()

    def stop(self):
        self._dictation.stop()

    def cancel(self):
        self._dictation.close()

    def result(self, timeout=TRANSCRIPT_TIMEOUT):
        if not self._done.wait(timeout):
            self.cancel()
            raise TranscriptError("Timed out waiting for the transcript.")
        if self._error:
            raise TranscriptError(self._error)
        return self._text or ""


# -- the watch side chat ------------------------------------------------------

def normalize_title(title):
    return " ".join(re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).split())


def find_side_chat(gw, title=WATCH_CHAT_TITLE):
    """session_id of the active side chat matching `title`, or None.

    Never picks the main chat: wrist prompts belong in a side chat. An exact
    title (ignoring emoji like the watch in "Watch chat ⌚") beats a prefix.
    """
    want = normalize_title(title)
    if not want:
        return None
    rows = gw.call_json("sessions.list").get("sessions", [])
    best = None
    for row in rows:
        sid = row.get("session_id")
        if not sid or row.get("archived") or not row.get("is_thread"):
            continue
        got = normalize_title(row.get("title"))
        if got == want:
            rank = 2
        elif got.startswith(want + " "):
            rank = 1
        else:
            continue
        key = (rank, row.get("updated_at_ms") or 0)
        if best is None or key > best[0]:
            best = (key, sid)
    return best[1] if best else None


def resolve_side_chat(gw, title=WATCH_CHAT_TITLE):
    from . import cli

    sid = find_side_chat(gw, title)
    if sid:
        return sid
    res = cli.start_session(gw, title)
    sid = res.get("session_id") or res.get("id")
    if not sid:
        raise RuntimeError(f"could not create the side chat {title!r}")
    return sid


def resolve_watch_chat(gw, title=WATCH_CHAT_TITLE, thread=None):
    """The watch side chat for this prompt, re-resolved every time.

    `thread` is only a preference: if that side chat was deleted or archived,
    fall back to the active side chat titled `title` (created if missing).
    """
    if thread:
        try:
            rows = gw.call_json("sessions.list").get("sessions", [])
        except Exception:
            rows = []
        for row in rows:
            if row.get("session_id") == thread and row.get("is_thread") and not row.get("archived"):
                return thread
    return resolve_side_chat(gw, title)


# -- one-time setup brief for the watch side chat -----------------------------

_STATE_LOCK = threading.Lock()


def wrist_state_file():
    from . import cli

    return os.path.join(cli.CONFIG_DIR, "wrist.json")


def load_wrist_state():
    try:
        with open(wrist_state_file(), encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_wrist_state(state):
    from . import cli

    os.makedirs(cli.CONFIG_DIR, exist_ok=True)
    path = wrist_state_file()
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=2, sort_keys=True)
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, path)


def load_primed():
    rows = load_wrist_state().get("primed")
    if not isinstance(rows, dict):
        return {}
    return {sid: v for sid, v in rows.items() if isinstance(sid, str) and isinstance(v, int)}


def is_primed(session_id):
    return load_primed().get(session_id, 0) >= PRIMER_VERSION


def mark_primed(session_id, version=PRIMER_VERSION):
    with _STATE_LOCK:
        state = load_wrist_state()
        rows = load_primed()
        rows[session_id] = version
        state["primed"] = rows
        save_wrist_state(state)
    return rows


def load_watch_address():
    value = load_wrist_state().get("address")
    return value if isinstance(value, str) and value else None


def connect_target(explicit=None):
    """The BLE address to try first, and whether scanning by name is the fallback."""
    if explicit:
        return explicit, False
    saved = load_watch_address()
    return saved, bool(saved)


def save_watch_address(address):
    if not isinstance(address, str) or not address:
        return
    with _STATE_LOCK:
        state = load_wrist_state()
        if state.get("address") == address:
            return
        state["address"] = address
        try:
            save_wrist_state(state)
        except OSError:
            pass


def history_has_primer(gw, session_id, limit=20):
    """True when this chat already contains the setup brief (state file lost)."""
    try:
        d = gw.call_json("chat.history", body={"session_id": session_id, "limit": limit})
    except Exception:
        return False
    for ev in d.get("chat_events", []):
        if ev.get("event_name") != "message.user":
            continue
        p = ev.get("payload") if isinstance(ev.get("payload"), dict) else {}
        text = p.get("display_text") or p.get("content") or ""
        if isinstance(text, str) and PRIMER_MARKER in text:
            return True
    return False


class SendTimeout(RuntimeError):
    pass


def ask_watch_chat(prompt, chat_title=WATCH_CHAT_TITLE, session_id=None, wait=REPLY_WAIT,
                   poll=None, log=None):
    """Send `prompt` to the watch side chat and wait for Thursday's reply.

    Returns (reply_text, session_id). Polls chat.history like `send --thread`
    instead of watching the live stream, which never carries side-chat replies.
    """
    from . import cli

    cfg = cli.load_config()
    gw = cli.connect(cfg)
    poll = cli.POLL if poll is None else poll
    try:
        sid = session_id or resolve_watch_chat(gw, chat_title)
        scope = {"session_id": sid}
        params = {"items": [{"type": "text", "text": prompt}],
                  "node_id": cfg["node_id"], "capabilities": {}, "session_id": sid}
        history = gw.call_json("chat.history", body={"limit": 1, **scope})
        baseline = max((e.get("seq") or 0 for e in history.get("chat_events", [])), default=0)
        gw._open("chat.stream", body=params)
        deadline = None if wait in (None, 0) else time.time() + wait
        while deadline is None or time.time() < deadline:
            try:
                history = gw.call_json("chat.history", body={"limit": 10, **scope})
            except AuthError:
                raise
            except GatewayError:
                time.sleep(poll)
                continue
            except Exception:
                # The prompt landed before the connection dropped; do not resend it.
                time.sleep(poll)
                if log:
                    log("connection dropped while waiting; reconnecting")
                gw = cli.reconnect(gw, cfg)
                continue
            events = sorted(history.get("chat_events", []), key=lambda e: e.get("seq") or 0)
            for event in events:
                if cli.is_reply(event, baseline):
                    return cli.fmt_event(event)["text"], sid
            time.sleep(poll)
        raise SendTimeout(f"No reply within {wait} s.")
    finally:
        gw.close()


def deliver_watch_transcript(transcript, chat_title=WATCH_CHAT_TITLE, thread=None,
                             wait=REPLY_WAIT, primer_wait=PRIMER_WAIT, log=None,
                             force_prime=False, ask=None):
    """Send one raw transcript to the watch side chat and return Thursday's reply.

    The side chat is resolved again for every prompt, so deleting or recreating
    "Watch chat" while the daemon runs picks up the new chat. If that chat has
    not seen WATCH_PRIMER (or PRIMER_VERSION changed), the setup brief goes out
    first, once; after that only the transcript is sent.
    """
    from . import cli

    ask = ask or ask_watch_chat
    gw = cli.connect(cli.load_config())
    try:
        sid = resolve_watch_chat(gw, chat_title, thread)
        need_primer = force_prime or not is_primed(sid)
        if need_primer and not force_prime and history_has_primer(gw, sid):
            mark_primed(sid)
            need_primer = False
            if log:
                log("watch chat already has the setup brief")
    finally:
        gw.close()
    if need_primer:
        if log:
            log("priming the watch chat (one-time setup brief)")
        reply, sid = ask(WATCH_PRIMER, chat_title=chat_title, session_id=sid,
                         wait=primer_wait, log=log)
        mark_primed(sid)
        if log:
            log(f'watch chat primed: "{reply}"')
    reply, sid = ask(transcript, chat_title=chat_title, session_id=sid, wait=wait, log=log)
    return reply


# -- daemon state machine -----------------------------------------------------

def short_error(exc):
    message = " ".join(str(exc).split())
    if isinstance(exc, AuthError) or "login" in message.lower() or "cookie" in message.lower():
        return "Login expired - run: muse-cli auth export"
    return clamp_bytes(message or exc.__class__.__name__, 120)


class WristDaemon:
    """Tap -> call UI + record -> cut -> prompt -> notification.

    `send(frame)` writes one AB frame to the watch and returns True on success.
    `deliver(prompt)` sends the prompt to Thursday and returns the reply text.
    Both are injected so the state machine can be tested without BLE or a network.
    """

    def __init__(self, send=None, deliver=None, name="Thursday",
                 max_record=MAX_RECORD, gap=TAP_GAP, transcript_timeout=TRANSCRIPT_TIMEOUT,
                 recording_factory=None, log=None, now=time.monotonic, on_state=None):
        self.send = send
        self.deliver = deliver
        self.name = name
        self.max_record = max_record
        self.gap = gap
        self.transcript_timeout = transcript_timeout
        self.recording_factory = recording_factory
        self.log = log
        self.now = now
        self.on_state = on_state

        self.lock = threading.RLock()
        self._idle = threading.Condition(self.lock)
        self.state = IDLE
        self.last_tap = float("-inf")
        self.recording = None
        self.timer = None
        self.session = 0
        self.pending = []
        self.events = queue.Queue()
        self._stop = threading.Event()
        self._thread = None

    def _log(self, message):
        if self.log:
            self.log(message)

    def _set_state(self, state):
        self.state = state
        if self.on_state:
            try:
                self.on_state(state)
            except Exception:
                pass

    # BLE callbacks feed the control thread so they never block Bleak's loop.
    def feed_packet(self, key, data):
        self.events.put(("packet", key, bytes(data)))

    def feed_connected(self):
        self.events.put(("connected",))

    def feed_disconnected(self):
        self.events.put(("disconnected",))

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True, name="wrist-control")
        self._thread.start()

    def _run(self):
        while not self._stop.is_set():
            try:
                event = self.events.get(timeout=0.2)
            except queue.Empty:
                continue
            if event[0] == "packet":
                self.handle_packet(event[1], event[2])
            elif event[0] == "connected":
                self.on_connected()
            elif event[0] == "disconnected":
                self.on_disconnected()

    def stop(self):
        self._stop.set()
        with self.lock:
            timer, self.timer = self.timer, None
            if timer is not None:
                timer.cancel()
            recording, self.recording = self.recording, None
            if recording is not None:
                try:
                    recording.cancel()
                except Exception:
                    pass
            self._set_state(IDLE)
            self._idle.notify_all()

    def wait_idle(self, timeout=5):
        deadline = time.monotonic() + timeout
        with self.lock:
            while self.state != IDLE:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return False
                self._idle.wait(remaining)
            return True

    # -- BLE events -----------------------------------------------------------

    def on_connected(self):
        with self.lock:
            pending, self.pending = self.pending, []
        if pending:
            self._log(f"watch reconnected; sending {len(pending)} queued notification(s)")
        for i, frame in enumerate(pending):
            if self._write(frame, queue_on_fail=False):
                continue
            with self.lock:
                self.pending = (pending[i:] + self.pending)[-5:]
            break

    def on_disconnected(self):
        with self.lock:
            self._log("watch disconnected")
            if self.state == RECORDING:
                self._cut("watch disconnected")

    def handle_packet(self, key, data):
        now = self.now()
        with self.lock:
            if key == KEY_FIND_PHONE:
                gap = now - self.last_tap
                self.last_tap = now
                if self.state != IDLE:
                    self._log("ignored find-my-phone while busy")
                elif gap <= self.gap:
                    self._log("ignored find-my-phone repeat")
                else:
                    self._start()
                return
            if self.state == RECORDING and is_cut_packet(key, data):
                self._cut("cut on watch")
                return
            if key == KEY_NOTIFY and bytes(data[:2]) == b"\x21\x00":
                return  # dismiss echo of our own 0x7F 21 00
            if self.state == RECORDING:
                self._log(f"ignored while recording (end the call on the watch to stop): "
                          f"key=0x{key:02x} data={bytes(data).hex()}")
            else:
                self._log(f"watch packet key=0x{key:02x} data={bytes(data).hex()}")

    # -- recording ------------------------------------------------------------

    def _start(self):
        if self.recording_factory is None:
            self._log("no recorder configured")
            return
        limit = f"limit {self.max_record}s" if self.max_record > 0 else "no time limit"
        self._log(f"find-my-phone: recording ({limit}); end the call on the watch to send")
        try:
            recording = self.recording_factory()
            recording.start()
        except Exception as e:
            self._log(f"could not start recording: {e}")
            self._notify("Thursday", short_error(e))
            return
        self.session += 1
        self.recording = recording
        self._set_state(RECORDING)
        if self.max_record > 0:
            self.timer = threading.Timer(self.max_record, self._timeout, args=(self.session,))
            self.timer.daemon = True
            self.timer.start()
        if not self._write(incoming_call_frame(self.name), queue_on_fail=False):
            self._log("could not show the incoming call on the watch")

    def _timeout(self, session):
        with self.lock:
            if self.state == RECORDING and self.session == session:
                self._cut(f"recording limit {self.max_record}s reached")

    def _cut(self, reason):
        if self.state != RECORDING:
            return
        self._set_state(PROCESSING)
        timer, self.timer = self.timer, None
        if timer is not None:
            timer.cancel()
        recording, self.recording = self.recording, None
        self._log(f"recording stopped ({reason})")
        self._write(dismiss_frame(), queue_on_fail=False)
        try:
            recording.stop()
        except Exception as e:
            self._log(f"could not stop recording: {e}")
        threading.Thread(target=self._finish, args=(recording,), daemon=True,
                         name="wrist-answer").start()

    def _finish(self, recording):
        try:
            try:
                text = recording.result(self.transcript_timeout)
            except Exception as e:
                self._log(f"transcript failed: {e}")
                self._notify("Thursday", short_error(e))
                return
            text = " ".join((text or "").split())
            if not text:
                self._notify("Thursday", "I didn't catch that.")
                return
            self._log(f'heard: "{text}"')
            if self.deliver is None:
                return
            try:
                reply = self.deliver(text)
            except SendTimeout:
                self._notify("Thursday", "Still working - check Watch chat.")
                return
            except Exception as e:
                self._log(f"Thursday failed: {e}")
                self._notify("Thursday", short_error(e))
                return
            title, body = format_notification(reply)
            self._notify(title, body)
            self._log(f'notified: "{title}" / "{body}"')
        finally:
            with self.lock:
                self._set_state(IDLE)
                self._idle.notify_all()

    # -- watch writes ---------------------------------------------------------

    def _write(self, frame, queue_on_fail=True):
        try:
            ok = bool(self.send and self.send(frame))
        except Exception as e:
            self._log(f"watch write failed: {e}")
            ok = False
        if not ok and queue_on_fail:
            self._queue(frame)
            self._log("watch offline; notification queued")
        return ok

    def _queue(self, frame):
        with self.lock:
            self.pending.append(frame)
            del self.pending[:-5]

    def _notify(self, title, body):
        self._write(notification_frame(title, body))


# -- BLE link -----------------------------------------------------------------

class WatchLink:
    """Keeps one BLE connection to the watch, reconnecting on its own."""

    def __init__(self, daemon, name=WATCH_NAME, address=None, scan_timeout=6, log=None,
                 on_state=None, on_address=None, scan_fallback=False):
        self.daemon = daemon
        self.name = name
        self.address = address
        self.scan_timeout = scan_timeout
        self._log_fn = log
        self._on_state = on_state
        self._on_address = on_address
        self._scan_fallback = scan_fallback
        self._address_failures = 0
        self._reader = AbReader()
        self._stopping = threading.Event()
        self._loop = None
        self._client = None
        self._stop_async = None
        self._disconnected = None
        self._thread = threading.Thread(target=self._thread_main, daemon=True, name="wrist-ble")

    def _log(self, message):
        if self._log_fn:
            self._log_fn(message)

    def _state(self, state, detail=None):
        if self._on_state:
            try:
                self._on_state(state, detail)
            except Exception:
                pass

    def start(self):
        self._thread.start()

    def stop(self):
        self._stopping.set()
        loop, stop = self._loop, self._stop_async
        if loop is not None and stop is not None:
            try:
                loop.call_soon_threadsafe(stop.set)
            except RuntimeError:
                pass
        self._thread.join(timeout=SEND_TIMEOUT + 1)

    def _thread_main(self):
        try:
            asyncio.run(self._run())
        except Exception as e:
            self._log(f"BLE stopped: {e}")
            self._state("off", str(e))

    async def _run(self):
        from bleak import BleakClient, BleakScanner

        self._loop = asyncio.get_running_loop()
        self._stop_async = asyncio.Event()
        last_error = None
        not_found_at = 0.0
        while not self._stopping.is_set():
            if self.address:
                # Direct connect needs no scan (a macOS UUID or a Linux MAC).
                device = self.address
                self._state("connecting", self.address)
            else:
                self._state("scanning", self.name)
                try:
                    device = await BleakScanner.find_device_by_filter(self._matches, timeout=self.scan_timeout)
                    last_error = None
                except Exception as e:
                    # Bluetooth off is a steady state: say it once, not every retry.
                    message = f"BLE scan failed: {e}"
                    if message != last_error:
                        self._log(message)
                        last_error = message
                    await self._pause(5)
                    continue
                if device is None:
                    now = time.monotonic()
                    if now - not_found_at >= 60:
                        self._log(f"watch {self.name} not found (awake? phone Bluetooth off?)")
                        not_found_at = now
                    await self._pause()
                    continue
                not_found_at = 0.0
            label = getattr(device, "name", None) or getattr(device, "address", None) or device
            client = None
            try:
                self._state("connecting", label)
                self._log(f"connecting to {label}")
                self._disconnected = asyncio.Event()
                client = BleakClient(device, disconnected_callback=self._on_disconnect, timeout=20)
                await client.connect()
                await client.start_notify(NOTIFY_UUID, self._on_notify)
                self._client = client
                last_error = None
                self._address_failures = 0
                self._log(f"connected to {label}")
                self._state("connected", label)
                address = getattr(device, "address", None) or (device if self.address else None)
                if address and self._on_address:
                    try:
                        self._on_address(address)
                    except Exception:
                        pass
                self.daemon.feed_connected()
            except Exception as e:
                message = f"BLE connect failed: {e}"
                if message != last_error:
                    self._log(message)
                    last_error = message
                if client is not None:
                    try:
                        await client.disconnect()
                    except Exception:
                        pass
                if self.address and self._scan_fallback:
                    self._address_failures += 1
                    if self._address_failures >= 2:
                        self._log(f"could not reach {self.address}; scanning by name")
                        self.address = None
                        self._address_failures = 0
                await self._pause(3)
                continue
            try:
                await self._wait_disconnect()
            finally:
                self._client = None
                try:
                    await client.disconnect()
                except Exception:
                    pass
                self.daemon.feed_disconnected()
            if not self._stopping.is_set():
                self._state("connecting" if self.address else "scanning", label)
            await self._pause()

    def _matches(self, device, advertisement):
        if self.address:
            return (device.address or "").upper() == self.address.upper()
        local_name = getattr(advertisement, "local_name", None)
        return device.name == self.name or local_name == self.name

    async def _pause(self, seconds=2):
        try:
            await asyncio.wait_for(self._stop_async.wait(), seconds)
        except asyncio.TimeoutError:
            pass

    async def _wait_disconnect(self):
        gone = asyncio.create_task(self._disconnected.wait())
        stop = asyncio.create_task(self._stop_async.wait())
        try:
            await asyncio.wait({gone, stop}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in (gone, stop):
                if not task.done():
                    task.cancel()

    def _on_disconnect(self, _client):
        if self._disconnected is not None:
            self._disconnected.set()

    def _on_notify(self, _sender, data):
        try:
            frames = self._reader.feed(bytes(data))
        except Exception as e:
            self._log(f"could not parse watch packet: {e}")
            return
        for key, payload in frames:
            self.daemon.feed_packet(key, payload)

    def write(self, frame, timeout=SEND_TIMEOUT):
        """Write one AB frame, split into 20-byte ATT writes. Safe off the BLE loop."""
        loop, client = self._loop, self._client
        if loop is None or client is None:
            return False

        async def _write():
            if not client.is_connected:
                return False
            for start in range(0, len(frame), WRITE_CHUNK):
                if start:
                    await asyncio.sleep(WRITE_GAP)
                await client.write_gatt_char(WRITE_UUID, frame[start:start + WRITE_CHUNK],
                                             response=False)
            return True

        try:
            return bool(asyncio.run_coroutine_threadsafe(_write(), loop).result(timeout))
        except Exception as e:
            self._log(f"BLE write failed: {e}")
            return False


# -- service ------------------------------------------------------------------

class WatchService:
    """The watch daemon plus its BLE link, with state callbacks for the app.

    `emit(payload)` receives {"state", "detail", "activity"} whenever the BLE
    link or the tap -> record -> ask state machine changes.
    """

    def __init__(self, chat_title=WATCH_CHAT_TITLE, thread=None, wait=REPLY_WAIT,
                 max_record=MAX_RECORD, name=WATCH_NAME, address=None, force_prime=False,
                 scan_fallback=False, log=None, emit=None, ask=None, link_factory=None):
        self.chat_title = chat_title
        self.thread = thread
        self.wait = wait
        self.max_record = max_record
        self.name = name
        self.address = address
        self.force_prime = force_prime
        self.scan_fallback = scan_fallback
        self.log = log
        self.emit = emit
        self.ask = ask
        self._link_factory = link_factory or WatchLink
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._published = None
        self.state = "off"
        self.detail = None
        self.activity = IDLE
        self.warning = None
        self.daemon = None
        self.link = None
        self._count = 0

    def _log(self, message):
        if self.log:
            self.log(message)

    def status(self):
        with self._lock:
            return {"state": self.state, "detail": self.detail, "activity": self.activity}

    @property
    def running(self):
        return self.daemon is not None and not self._stop.is_set()

    def _publish(self, state=None, detail=_UNSET, activity=None):
        with self._lock:
            if state is not None:
                self.state = state
            if detail is not _UNSET:
                self.detail = detail
            if activity is not None:
                self.activity = activity
            payload = {"state": self.state, "detail": self.detail, "activity": self.activity}
            changed = payload != self._published
            self._published = payload
        if changed and self.emit:
            try:
                self.emit(payload)
            except Exception:
                pass

    def _on_link_state(self, state, detail):
        self._publish(state, detail)

    def _on_daemon_state(self, state):
        self._publish(activity=state if state in (RECORDING, PROCESSING) else IDLE)

    def _on_address(self, address):
        save_watch_address(address)

    def start(self):
        if self.running:
            return
        self._stop.clear()
        if not microphone_ready():
            self.warning = "no microphone recorder found (install sounddevice, or ffmpeg on macOS)"
            self._log("warning: " + self.warning)
        self._publish("connecting" if self.address else "scanning", self.address or self.name)
        self.launch()

    def launch(self):
        """Create and start the daemon and link threads (no microphone check)."""
        from . import cli

        def token_fetch():
            cfg = cli.load_config()
            return fetch_voyager_token(load_cookies(cfg["cookies_file"]))

        def make_recording():
            self._count += 1
            return Recording(f"watch-{self._count}", token_fetch, default_recorder)

        def deliver(text):
            force, self.force_prime = self.force_prime, False
            return deliver_watch_transcript(text, chat_title=self.chat_title, thread=self.thread,
                                            wait=self.wait, log=self.log, force_prime=force,
                                            ask=self.ask)

        daemon = WristDaemon(deliver=deliver, name="Thursday", max_record=self.max_record,
                             recording_factory=make_recording, log=self.log,
                             on_state=self._on_daemon_state)
        link = self._link_factory(daemon, name=self.name, address=self.address,
                                  log=self.log, on_state=self._on_link_state,
                                  on_address=self._on_address, scan_fallback=self.scan_fallback)
        daemon.send = link.write
        self.daemon = daemon
        self.link = link
        daemon.start()
        link.start()

    def stop(self):
        self._stop.set()
        link, self.link = self.link, None
        daemon, self.daemon = self.daemon, None
        if link is not None:
            link.stop()
        if daemon is not None:
            daemon.stop()
        self._publish("off", None, IDLE)


# -- CLI entry point ----------------------------------------------------------

WRIST_INSTALL_HINT = (
    "muse-cli wrist needs bleak for Bluetooth. Install the wrist extra:\n"
    "  pip install 'muse-cli[wrist]'\n"
    "or in a checkout:  uv pip install bleak sounddevice"
)


def have_bleak():
    try:
        import bleak  # noqa: F401
        return True
    except ImportError:
        return False


def run(args):
    def log(message):
        print(f"[wrist {time.strftime('%H:%M:%S')}] {message}", file=sys.stderr, flush=True)

    if not have_bleak():
        print(WRIST_INSTALL_HINT, file=sys.stderr)
        raise SystemExit(1)

    from . import cli

    cfg = cli.load_config()
    gw = cli.connect(cfg)
    try:
        sid = resolve_watch_chat(gw, args.chat, args.thread)
    finally:
        gw.close()
    log(f"side chat: {args.chat!r} ({sid})")

    address, scan_fallback = connect_target(args.address)
    service = WatchService(chat_title=args.chat, thread=args.thread, wait=args.wait,
                           max_record=args.max_record, name=args.name, address=address,
                           scan_fallback=scan_fallback, force_prime=args.re_prime, log=log)
    service.start()
    log(f'listening on {args.name}; tap "find my phone" on the watch')
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        log("stopping")
        raise
    finally:
        service.stop()
