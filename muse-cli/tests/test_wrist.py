import os
import tempfile
import time
import unittest
from unittest.mock import patch

from muse_cli import cli, wrist
from muse_cli.gateway import AuthError


def decode_frames(frames):
    """Parse complete AB frames back into (key, data) pairs."""
    reader = wrist.AbReader()
    out = []
    for frame in frames:
        out.extend(reader.feed(frame))
    return out


def reply_event(seq, text):
    return {"seq": seq, "event_name": "message.assistant",
            "payload": {"display_text": text, "status": "completed", "message_id": f"m{seq}"}}


class AbProtocolTest(unittest.TestCase):
    def test_incoming_call_frame_matches_the_ab_layout(self):
        frame = wrist.incoming_call_frame("Thursday")
        self.assertEqual(frame.hex(),
                         "ab00" + "0011" + "00000000" + "0100" + "7f" + "000c"
                         + "0100" + "08" + b"Thursday".hex() + "00")

    def test_incoming_call_frame_with_number(self):
        frame = wrist.incoming_call_frame("Thursday", "123")
        payload = frame[8:]
        self.assertEqual(payload[5:], b"\x01\x00\x08Thursday\x03" + b"123")

    def test_notification_frame_layout(self):
        frame = wrist.notification_frame("Done", "At 10am")
        payload = frame[8:]
        self.assertEqual(payload[:5], b"\x01\x00\x7f\x00\x0f")
        data = payload[5:]
        self.assertEqual(data, b"\x1d\x06\x04Done\x07At 10am")

    def test_dismiss_frame(self):
        self.assertEqual(wrist.dismiss_frame()[8:], b"\x01\x00\x7f\x00\x02\x21\x00")

    def test_reader_parses_the_real_find_my_phone_packet(self):
        packet = bytes.fromhex("ab0000050000004e0300070000")
        self.assertEqual(wrist.AbReader().feed(packet), [(0x07, b"")])

    def test_reader_reassembles_chunks_and_multiple_frames(self):
        hello = bytes.fromhex("ab00000b3500004e030031000600f7003f01fc")
        tap = bytes.fromhex("ab0000050000004e0300070000")
        reader = wrist.AbReader()
        got = []
        stream = b"\x99\x88garbage" + hello + tap
        for i in range(0, len(stream), 3):
            got.extend(reader.feed(stream[i:i + 3]))
        self.assertEqual(got, [(0x31, bytes.fromhex("00f7003f01fc")), (0x07, b"")])

    def test_reader_waits_for_the_whole_long_frame(self):
        frame = wrist.ab_frame(0x7F, b"\x1d\x06\x04Done\x06At 10am")
        reader = wrist.AbReader()
        self.assertEqual(reader.feed(frame[:-1]), [])
        self.assertEqual(reader.feed(frame[-1:]), [(0x7F, b"\x1d\x06\x04Done\x06At 10am")])

    def test_reader_resyncs_past_a_bogus_length(self):
        tap = bytes.fromhex("ab0000050000004e0300070000")
        self.assertEqual(wrist.AbReader().feed(b"\xab\x00\xff\xff" + tap), [(0x07, b"")])

    def test_cut_packets(self):
        self.assertTrue(wrist.is_cut_packet(0x0C, b""))
        self.assertTrue(wrist.is_cut_packet(0x0C, b"\x00"))
        self.assertTrue(wrist.is_cut_packet(0x40, b"\x00\x08Thursday\x05Done."))
        self.assertTrue(wrist.is_cut_packet(0x7F, b"\x21\x00"))
        self.assertFalse(wrist.is_cut_packet(0x07, b""))
        self.assertFalse(wrist.is_cut_packet(0x42, b"\x7f\x00\x00"))
        self.assertFalse(wrist.is_cut_packet(0x7F, b"\x1d\x06\x01a\x00"))


class FormatNotificationTest(unittest.TestCase):
    def test_two_lines_become_title_and_body(self):
        title, body = wrist.format_notification(
            "Booked dentist.\nSmile Clinic, Friday 10am - confirmed by phone.")
        self.assertEqual(title, "Booked dentist.")
        self.assertEqual(body, "Smile Clinic, Friday 10am - confirmed by phone.")

    def test_markdown_and_extra_lines_are_flattened(self):
        title, body = wrist.format_notification("**Sent** the email.\n- To Priya\n- Subject: rent\n")
        self.assertEqual(title, "Sent the email.")
        self.assertEqual(body, "To Priya Subject: rent")

    def test_single_sentence_is_split(self):
        title, body = wrist.format_notification("Ordered the cable. Arrives Monday at the office.")
        self.assertEqual(title, "Ordered the cable.")
        self.assertEqual(body, "Arrives Monday at the office.")

    def test_short_single_line_keeps_empty_body(self):
        self.assertEqual(wrist.format_notification("Done."), ("Done.", ""))
        self.assertEqual(wrist.format_notification("   "), ("Thursday", "Done."))

    def test_title_and_body_are_clamped_as_utf8_bytes(self):
        title, body = wrist.format_notification("A" * 100 + "\n" + "B" * 500,
                                                title_max=20, body_max=30)
        self.assertEqual(len(title.encode()), 20)
        self.assertTrue(title.endswith("..."))
        self.assertEqual(len(body.encode()), 30)
        self.assertTrue(body.endswith("..."))
        _, body2 = wrist.format_notification("x\n" + "é" * 50, body_max=10)
        self.assertLessEqual(len(body2.encode()), 10)
        self.assertTrue(body2.endswith("..."))

    def test_a_single_long_sentence_wraps_into_body(self):
        title, body = wrist.format_notification(
            "Ordered the long cable that arrives Monday at the office", title_max=20)
        self.assertEqual(title, "Ordered the long...")
        self.assertEqual(body, "cable that arrives Monday at the office")

    def test_symbols_the_watch_cannot_render_become_ascii(self):
        title, body = wrist.format_notification(
            "Done \u2713 \u2192 sent\n\U0001f514 Reminder \u2014 6pm \u2013 ok \U0001f44d", body_max=200)
        self.assertEqual(title, "Done OK -> sent")
        self.assertEqual(body, "Reminder - 6pm - ok \U0001f44d")


class FakeGW:
    def __init__(self, sessions=None, history=None):
        self.sessions = sessions or []
        self.history = list(history or [])
        self.calls = []
        self.opened = []

    def call_json(self, method, path_params=None, body=None, query=None, timeout=30):
        self.calls.append((method, body))
        if method == "sessions.list":
            return {"sessions": self.sessions}
        if method == "chat.history":
            return {"chat_events": list(self.history)}
        raise AssertionError(f"unexpected call {method}")

    def _open(self, method, path_params=None, body=None, query=None):
        self.opened.append((method, body))
        return 1

    def close(self):
        pass


class WatchChatTest(unittest.TestCase):
    def test_finds_the_side_chat_by_title_ignoring_emoji(self):
        gw = FakeGW(sessions=[
            {"session_id": "archived", "title": "Watch chat", "archived": True,
             "is_thread": True, "updated_at_ms": 99},
            {"session_id": "old", "title": "Watch chat backup", "archived": False,
             "is_thread": True, "updated_at_ms": 50},
            {"session_id": "watch", "title": "Watch chat ⌚", "archived": False,
             "is_thread": True, "updated_at_ms": 10},
            {"session_id": "watcher", "title": "Watch chat", "archived": False,
             "is_thread": True, "updated_at_ms": 20},
            {"session_id": "main", "title": "Watch chat", "archived": False,
             "is_thread": False, "updated_at_ms": 100},
        ])
        # Exact side-chat title beats the prefix; the main chat is never picked.
        self.assertEqual(wrist.find_side_chat(gw, "Watch chat"), "watcher")

    def test_ignores_a_main_chat_with_the_same_title(self):
        gw = FakeGW(sessions=[
            {"session_id": "main", "title": "Watch chat", "archived": False,
             "is_thread": False, "updated_at_ms": 100},
        ])
        self.assertIsNone(wrist.find_side_chat(gw, "Watch chat"))

    def test_creates_the_side_chat_when_missing(self):
        gw = FakeGW(sessions=[])
        with patch.object(cli, "start_session", return_value={"session_id": "new"}) as start:
            self.assertEqual(wrist.resolve_side_chat(gw, "Watch chat"), "new")
        start.assert_called_once_with(gw, "Watch chat")

    def test_ask_sends_into_the_thread_and_polls_for_the_reply(self):
        gw = FakeGW(
            sessions=[{"session_id": "watch", "title": "Watch chat ⌚", "archived": False,
                       "is_thread": True, "updated_at_ms": 1}],
            history=[{"seq": 4, "event_name": "message.user"}],
        )

        def history(method, **kw):
            if method == "chat.history":
                gw.calls.append((method, kw["body"]))
                return {"chat_events": list(gw.history)}
            return FakeGW.call_json(gw, method, **kw)

        def open_stream(method, path_params=None, body=None, query=None):
            gw.opened.append((method, body))
            if method == "chat.stream":
                # The baseline was read before the prompt: seq 4. Reply lands after.
                gw.history = [{"seq": 4, "event_name": "message.user"},
                              reply_event(6, "Booked dentist.\nSmile Clinic, Fri 10am.")]
            return 1

        gw.call_json = history
        gw._open = open_stream
        with patch.object(cli, "load_config", return_value={"node_id": "n"}), \
                patch.object(cli, "connect", return_value=gw):
            text, sid = wrist.ask_watch_chat("prompt", poll=0.01, wait=5)
        self.assertEqual(sid, "watch")
        self.assertEqual(text, "Booked dentist.\nSmile Clinic, Fri 10am.")
        method, body = gw.opened[0]
        self.assertEqual(method, "chat.stream")
        self.assertEqual(body["session_id"], "watch")
        self.assertEqual(body["items"], [{"type": "text", "text": "prompt"}])
        self.assertEqual(gw.calls[0], ("sessions.list", None))
        self.assertEqual(gw.calls[1], ("chat.history", {"limit": 1, "session_id": "watch"}))
        self.assertEqual(gw.calls[2], ("chat.history", {"limit": 10, "session_id": "watch"}))

    def test_ask_times_out_without_a_reply(self):
        gw = FakeGW(
            sessions=[{"session_id": "watch", "title": "Watch chat", "archived": False}],
            history=[{"seq": 1}],
        )
        with patch.object(cli, "load_config", return_value={"node_id": "n"}), \
                patch.object(cli, "connect", return_value=gw):
            with self.assertRaises(wrist.SendTimeout):
                wrist.ask_watch_chat("prompt", session_id="watch", poll=0.01, wait=0.05)


class PrimerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.patch = patch.object(cli, "CONFIG_DIR", self.tmp.name)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def deliver(self, gw, text, ask, **kw):
        with patch.object(cli, "load_config", return_value={"node_id": "n"}), \
                patch.object(cli, "connect", return_value=gw):
            return wrist.deliver_watch_transcript(text, ask=ask, **kw)

    def test_primer_state_roundtrip_and_permissions(self):
        self.assertFalse(wrist.is_primed("s1"))
        wrist.mark_primed("s1")
        self.assertTrue(wrist.is_primed("s1"))
        self.assertEqual(wrist.load_primed(), {"s1": wrist.PRIMER_VERSION})
        mode = os.stat(wrist.wrist_state_file()).st_mode & 0o777
        self.assertEqual(mode, 0o600)
        wrist.save_watch_address("UUID-1")
        self.assertEqual(wrist.load_watch_address(), "UUID-1")
        wrist.mark_primed("s2")
        self.assertEqual(wrist.load_watch_address(), "UUID-1")

    def test_primes_once_then_sends_only_the_raw_transcript(self):
        gw = FakeGW(sessions=[{"session_id": "watch", "title": "Watch chat", "archived": False,
                               "is_thread": True}])
        asks = []

        def ask(prompt, chat_title=None, session_id=None, wait=None, log=None):
            asks.append((prompt, session_id))
            if prompt == wrist.WATCH_PRIMER:
                return "Watch chat ready.\nSend transcripts here.", session_id
            return "Checked Gmail.\nDec 21 from Thursday: You are connected.", session_id

        reply = self.deliver(gw, "check my email", ask)
        self.assertEqual(reply, "Checked Gmail.\nDec 21 from Thursday: You are connected.")
        self.assertEqual([a[0] for a in asks], [wrist.WATCH_PRIMER, "check my email"])
        self.assertEqual([a[1] for a in asks], ["watch", "watch"])
        self.assertTrue(wrist.is_primed("watch"))
        self.assertEqual(gw.calls.count(("sessions.list", None)), 1)

        reply = self.deliver(gw, "and the next one", ask)
        self.assertEqual(reply, "Checked Gmail.\nDec 21 from Thursday: You are connected.")
        self.assertEqual([a[0] for a in asks],
                         [wrist.WATCH_PRIMER, "check my email", "and the next one"])
        # The side chat is resolved again for every prompt, not cached.
        self.assertEqual(gw.calls.count(("sessions.list", None)), 2)

    def test_new_watch_chat_is_primed_again(self):
        asks = []

        def ask(prompt, chat_title=None, session_id=None, wait=None, log=None):
            asks.append((prompt, session_id))
            return "ok\nok", session_id

        gw = FakeGW(sessions=[{"session_id": "w1", "title": "Watch chat", "is_thread": True}])
        self.deliver(gw, "first", ask)
        self.assertEqual([a[0] for a in asks], [wrist.WATCH_PRIMER, "first"])

        # The user deleted Watch chat and made a new one; next prompt must re-prime it.
        gw2 = FakeGW(sessions=[{"session_id": "w2", "title": "Watch chat ⌚", "is_thread": True}])
        self.deliver(gw2, "second", ask)
        self.assertEqual([a[0] for a in asks],
                         [wrist.WATCH_PRIMER, "first", wrist.WATCH_PRIMER, "second"])
        self.assertEqual([a[1] for a in asks], ["w1", "w1", "w2", "w2"])

    def test_existing_brief_in_history_counts_as_primed(self):
        brief = {"seq": 1, "event_name": "message.user",
                 "payload": {"display_text": wrist.WATCH_PRIMER}}
        gw = FakeGW(
            sessions=[{"session_id": "watch", "title": "Watch chat", "is_thread": True}],
            history=[brief, {"seq": 2, "event_name": "message.assistant",
                             "payload": {"display_text": "ok\nok"}}],
        )
        asks = []

        def ask(prompt, chat_title=None, session_id=None, wait=None, log=None):
            asks.append(prompt)
            return "Done.\nHere.", session_id

        self.deliver(gw, "hello", ask)
        self.assertEqual(asks, ["hello"])
        self.assertTrue(wrist.is_primed("watch"))
        self.assertIn(("chat.history", {"limit": 20, "session_id": "watch"}), gw.calls)

    def test_force_prime_sends_the_brief_again(self):
        wrist.mark_primed("watch")
        gw = FakeGW(sessions=[{"session_id": "watch", "title": "Watch chat", "is_thread": True}])
        asks = []

        def ask(prompt, chat_title=None, session_id=None, wait=None, log=None):
            asks.append(prompt)
            return "ok\nok", session_id

        self.deliver(gw, "hello", ask, force_prime=True)
        self.assertEqual(asks, [wrist.WATCH_PRIMER, "hello"])

    def test_connect_target_prefers_explicit_then_saved_then_scan(self):
        self.assertEqual(wrist.connect_target("EXPLICIT"), ("EXPLICIT", False))
        self.assertEqual(wrist.connect_target(), (None, False))
        wrist.save_watch_address("SAVED")
        self.assertEqual(wrist.connect_target(), ("SAVED", True))
        self.assertEqual(wrist.connect_target("EXPLICIT"), ("EXPLICIT", False))

    def test_thread_preference_falls_back_when_deleted(self):
        gw = FakeGW(sessions=[
            {"session_id": "w1", "title": "Watch chat", "is_thread": True},
            {"session_id": "w2", "title": "Other chat", "is_thread": True},
        ])
        self.assertEqual(wrist.resolve_watch_chat(gw, "Watch chat", "w2"), "w2")
        self.assertEqual(wrist.resolve_watch_chat(gw, "Watch chat", "gone"), "w1")
        self.assertEqual(wrist.resolve_watch_chat(gw, "Watch chat", None), "w1")


class Clock:
    def __init__(self, t=0.0):
        self.t = t

    def __call__(self):
        return self.t


class FakeRecording:
    def __init__(self, text="remind me to call mom", error=None):
        self.text = text
        self.error = error
        self.started = self.stopped = self.cancelled = False

    def start(self):
        self.started = True

    def stop(self):
        self.stopped = True

    def cancel(self):
        self.cancelled = True

    def result(self, timeout=45):
        if self.error:
            raise self.error
        return self.text


class DaemonHarness:
    def __init__(self, text="remind me to call mom", reply="Reminder set.\nToday at 6pm, for mom.",
                 reply_error=None, send_ok=True, **kwargs):
        self.sent = []
        self.prompts = []
        self.recordings = []
        self.send_ok = send_ok
        self.clock = Clock()
        self.reply = reply
        self.reply_error = reply_error
        self.text = text
        self.daemon = wrist.WristDaemon(
            send=self.send, deliver=self.deliver, recording_factory=self.make_recording,
            now=self.clock, log=None, **kwargs)

    def send(self, frame):
        if not self.send_ok:
            return False
        self.sent.append(frame)
        return True

    def deliver(self, prompt):
        self.prompts.append(prompt)
        if self.reply_error:
            raise self.reply_error
        return self.reply

    def make_recording(self):
        rec = FakeRecording(self.text)
        self.recordings.append(rec)
        return rec

    def packets(self):
        return decode_frames(self.sent)

    def notifications(self):
        out = []
        for key, data in self.packets():
            if key == 0x7F and data[:2] == b"\x1d\x06":
                tlen = data[2]
                title = data[3:3 + tlen].decode()
                rest = data[3 + tlen:]
                out.append((title, rest[1:1 + rest[0]].decode()))
        return out


class WristDaemonTest(unittest.TestCase):
    def test_tap_shows_thursday_call_and_starts_recording(self):
        h = DaemonHarness()
        h.daemon.handle_packet(0x07, b"")
        self.assertEqual(h.daemon.state, wrist.RECORDING)
        self.assertEqual(len(h.recordings), 1)
        self.assertTrue(h.recordings[0].started)
        packets = h.packets()
        self.assertEqual(packets[0][0], 0x7F)
        self.assertEqual(packets[0][1], b"\x01\x00\x08Thursday\x00")
        h.daemon.stop()

    def test_repeated_find_my_phone_while_recording_is_ignored(self):
        h = DaemonHarness()
        h.daemon.handle_packet(0x07, b"")
        h.clock.t = 3.0
        h.daemon.handle_packet(0x07, b"")
        h.clock.t = 6.0
        h.daemon.handle_packet(0x07, b"")
        self.assertEqual(len(h.recordings), 1)
        self.assertEqual(len(h.sent), 1)
        h.daemon.stop()

    def test_cut_on_watch_transcribes_sends_and_notifies(self):
        h = DaemonHarness()
        h.daemon.handle_packet(0x07, b"")
        h.clock.t = 2.0
        h.daemon.handle_packet(0x40, b"\x00\x08Thursday\x05Done.")
        self.assertTrue(h.daemon.wait_idle(2))
        self.assertTrue(h.recordings[0].stopped)
        self.assertEqual(h.prompts, ["remind me to call mom"])
        packets = h.packets()
        self.assertEqual(packets[1], (0x7F, b"\x21\x00"))
        self.assertEqual(h.notifications(),
                         [("Reminder set.", "Today at 6pm, for mom.")])
        self.assertEqual(h.daemon.state, wrist.IDLE)

    def test_cut_key_0x0c_ends_recording_and_reports_state(self):
        states = []
        h = DaemonHarness(on_state=states.append)
        h.daemon.handle_packet(0x07, b"")
        h.clock.t = 2.0
        h.daemon.handle_packet(0x0C, b"\x00")
        self.assertTrue(h.daemon.wait_idle(2))
        self.assertTrue(h.recordings[0].stopped)
        self.assertEqual(h.prompts, ["remind me to call mom"])
        self.assertEqual(h.notifications(), [("Reminder set.", "Today at 6pm, for mom.")])
        self.assertEqual(states, [wrist.RECORDING, wrist.PROCESSING, wrist.IDLE])

    def test_dismiss_echo_also_cuts(self):
        h = DaemonHarness()
        h.daemon.handle_packet(0x07, b"")
        h.daemon.handle_packet(0x7F, b"\x21\x00")
        self.assertTrue(h.daemon.wait_idle(2))
        self.assertTrue(h.recordings[0].stopped)
        self.assertEqual(len(h.notifications()), 1)

    def test_other_packets_do_not_cut(self):
        h = DaemonHarness()
        h.daemon.handle_packet(0x07, b"")
        h.daemon.handle_packet(0x42, b"\x7f\x00\x00")
        h.daemon.handle_packet(0x31, b"\x00\xf7\x00\x3f\x01\xfc")
        self.assertEqual(h.daemon.state, wrist.RECORDING)
        self.assertFalse(h.recordings[0].stopped)
        h.daemon.stop()

    def test_tap_after_a_burst_triggers_again(self):
        h = DaemonHarness()
        h.daemon.handle_packet(0x07, b"")
        h.daemon.handle_packet(0x40, b"")
        self.assertTrue(h.daemon.wait_idle(2))
        h.clock.t = 3.0
        h.daemon.handle_packet(0x07, b"")            # still within the burst gap
        self.assertEqual(h.daemon.state, wrist.IDLE)
        h.clock.t = 6.6
        h.daemon.handle_packet(0x07, b"")            # gap > 3.5 s: a fresh tap
        self.assertEqual(h.daemon.state, wrist.RECORDING)
        self.assertEqual(len(h.recordings), 2)
        h.daemon.stop()

    def test_recording_limit_auto_sends(self):
        h = DaemonHarness(max_record=0.05)
        h.daemon.handle_packet(0x07, b"")
        self.assertTrue(h.daemon.wait_idle(2))
        self.assertTrue(h.recordings[0].stopped)
        self.assertEqual(len(h.notifications()), 1)

    def test_zero_recording_limit_waits_for_the_cut(self):
        h = DaemonHarness(max_record=0)
        h.daemon.handle_packet(0x07, b"")
        time.sleep(0.05)
        self.assertIsNone(h.daemon.timer)
        self.assertEqual(h.daemon.state, wrist.RECORDING)
        h.daemon.handle_packet(0x40, b"")
        self.assertTrue(h.daemon.wait_idle(2))
        self.assertEqual(len(h.notifications()), 1)

    def test_transcript_error_is_notified(self):
        h = DaemonHarness()
        h.daemon.recording_factory = lambda: FakeRecording(error=wrist.TranscriptError(
            "No audio from the default microphone."))
        h.daemon.handle_packet(0x07, b"")
        h.daemon.handle_packet(0x40, b"")
        self.assertTrue(h.daemon.wait_idle(2))
        self.assertEqual(h.notifications(), [("Thursday", "No audio from the default microphone.")])
        self.assertEqual(h.prompts, [])

    def test_empty_transcript_is_notified(self):
        h = DaemonHarness(text="   ")
        h.daemon.handle_packet(0x07, b"")
        h.daemon.handle_packet(0x40, b"")
        self.assertTrue(h.daemon.wait_idle(2))
        self.assertEqual(h.notifications(), [("Thursday", "I didn't catch that.")])

    def test_auth_error_becomes_a_short_notification(self):
        h = DaemonHarness(reply_error=AuthError("Your muse.ai login was refused. Sign in again."))
        h.daemon.handle_packet(0x07, b"")
        h.daemon.handle_packet(0x40, b"")
        self.assertTrue(h.daemon.wait_idle(2))
        self.assertEqual(h.notifications(),
                         [("Thursday", "Login expired - run: muse-cli auth export")])

    def test_slow_agent_notifies_still_working(self):
        h = DaemonHarness(reply_error=wrist.SendTimeout("No reply within 300 s."))
        h.daemon.handle_packet(0x07, b"")
        h.daemon.handle_packet(0x40, b"")
        self.assertTrue(h.daemon.wait_idle(2))
        self.assertEqual(h.notifications(), [("Thursday", "Still working - check Watch chat.")])

    def test_notification_is_queued_while_the_watch_is_offline(self):
        h = DaemonHarness()
        h.daemon.handle_packet(0x07, b"")
        h.send_ok = False
        h.daemon.handle_packet(0x40, b"")
        self.assertTrue(h.daemon.wait_idle(2))
        self.assertEqual(h.notifications(), [])
        self.assertEqual(len(h.daemon.pending), 1)
        h.send_ok = True
        h.daemon.on_connected()
        self.assertEqual(h.notifications(), [("Reminder set.", "Today at 6pm, for mom.")])
        self.assertEqual(h.daemon.pending, [])

    def test_queued_notifications_flush_in_order_on_reconnect(self):
        h = DaemonHarness()
        h.daemon.pending = [wrist.incoming_call_frame("Thursday"), wrist.dismiss_frame()]
        h.daemon.on_connected()
        self.assertEqual(h.packets(),
                         [(0x7F, b"\x01\x00\x08Thursday\x00"), (0x7F, b"\x21\x00")])
        self.assertEqual(h.daemon.pending, [])

    def test_disconnect_while_recording_stops_and_sends(self):
        h = DaemonHarness()
        h.daemon.handle_packet(0x07, b"")
        h.send_ok = False
        h.daemon.on_disconnected()
        self.assertTrue(h.daemon.wait_idle(2))
        self.assertTrue(h.recordings[0].stopped)
        self.assertEqual(len(h.daemon.pending), 1)
        h.daemon.stop()


class RecordingTest(unittest.TestCase):
    def test_result_returns_the_final_transcript(self):
        rec = wrist.Recording("r1", lambda: "tok", recorder=lambda: None)
        rec._emit("dictation", {"state": "recording"})
        rec._emit("dictation", {"state": "done", "text": "hello there"})
        self.assertEqual(rec.result(0.1), "hello there")

    def test_error_is_raised_as_transcript_error(self):
        rec = wrist.Recording("r1", lambda: "tok", recorder=lambda: None)
        rec._emit("dictation", {"state": "error", "message": "microphone died"})
        with self.assertRaisesRegex(wrist.TranscriptError, "microphone died"):
            rec.result(0.1)


class FakeSoundDevice:
    class RawInputStream:
        def __init__(self, samplerate, channels, dtype, blocksize, callback):
            self.callback = callback
            self.started = self.closed = False
            FakeSoundDevice.last = self

        def start(self):
            self.started = True

        def stop(self):
            pass

        def close(self):
            self.closed = True


class RecorderTest(unittest.TestCase):
    def test_sounddevice_recorder_concatenates_blocks_and_drains_on_close(self):
        rec = wrist.SoundDeviceRecorder(FakeSoundDevice)
        stream = FakeSoundDevice.last
        stream.callback(b"\x01\x02" * 4, 4, None, None)
        stream.callback(b"\x03\x04" * 4, 4, None, None)
        self.assertEqual(rec.read(10), b"\x01\x02" * 4 + b"\x03\x04")
        rec.close()
        self.assertTrue(stream.closed)
        self.assertEqual(rec.read(10), b"\x03\x04" * 3)
        self.assertEqual(rec.read(10), b"")


class FakeDevice:
    def __init__(self, name, address):
        self.name = name
        self.address = address


class FakeAdvertisement:
    def __init__(self, local_name):
        self.local_name = local_name


class WatchLinkTest(unittest.TestCase):
    def test_matches_by_advertised_name_or_override_address(self):
        link = wrist.WatchLink(None, name="XFit 1_384B")
        self.assertTrue(link._matches(FakeDevice("XFit 1_384B", "A"), FakeAdvertisement(None)))
        self.assertTrue(link._matches(FakeDevice(None, "A"), FakeAdvertisement("XFit 1_384B")))
        self.assertFalse(link._matches(FakeDevice("Other", "A"), FakeAdvertisement("Other")))
        by_address = wrist.WatchLink(None, address="d4:1b:04:30:38:4b")
        self.assertTrue(by_address._matches(FakeDevice("x", "D4:1B:04:30:38:4B"), FakeAdvertisement(None)))
        self.assertFalse(by_address._matches(FakeDevice("x", "11:22"), FakeAdvertisement(None)))

    def test_write_without_a_connection_reports_failure(self):
        self.assertFalse(wrist.WatchLink(None).write(wrist.dismiss_frame()))


class FakeLink:
    def __init__(self, daemon, name=None, address=None, log=None, on_state=None, on_address=None,
                 scan_fallback=False):
        self.daemon = daemon
        self.name = name
        self.address = address
        self.on_state = on_state
        self.on_address = on_address
        self.scan_fallback = scan_fallback
        self.started = False
        self.stopped = False

    def start(self):
        self.started = True
        self.on_address("BLE-UUID-1")
        self.on_state("connected", "XFit 1_384B")

    def stop(self):
        self.stopped = True

    def write(self, frame):
        return True


class WatchServiceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = patch.object(cli, "CONFIG_DIR", self.tmp.name)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_start_reports_states_and_stop_turns_it_off(self):
        events = []
        links = []

        def factory(daemon, **kw):
            link = FakeLink(daemon, **kw)
            links.append(link)
            return link

        with patch.object(wrist, "microphone_ready", return_value=True):
            svc = wrist.WatchService(emit=events.append, link_factory=factory)
            svc.start()
        self.assertTrue(svc.running)
        link = links[0]
        self.assertTrue(link.started)
        self.assertEqual([e["state"] for e in events], ["scanning", "connected"])
        self.assertEqual(svc.status(), {"state": "connected", "detail": "XFit 1_384B",
                                        "activity": "idle"})
        self.assertEqual(wrist.load_watch_address(), "BLE-UUID-1")

        link.daemon.on_state(wrist.RECORDING)
        link.daemon.on_state(wrist.IDLE)
        self.assertEqual([e["activity"] for e in events][-2:], ["recording", "idle"])

        svc.stop()
        self.assertFalse(svc.running)
        self.assertTrue(link.stopped)
        self.assertEqual(svc.status(), {"state": "off", "detail": None, "activity": "idle"})
        self.assertEqual(events[-1], {"state": "off", "detail": None, "activity": "idle"})

    def test_disconnect_publishes_reconnecting_state(self):
        events = []
        def emit(payload):
            events.append(dict(payload))

        svc = wrist.WatchService(emit=emit)
        svc._on_link_state("connected", "XFit 1_384B")
        svc._on_link_state("connecting", "XFit 1_384B")
        self.assertEqual(svc.status(), {"state": "connecting", "detail": "XFit 1_384B",
                                        "activity": "idle"})
        self.assertEqual(events[-1]["state"], "connecting")

    def test_thread_exit_publishes_off_with_detail(self):
        states = []
        link = FakeLink(wrist.WristDaemon(deliver=lambda text: ("ok", "watch")),
                        name="XFit 1", log=None,
                        on_state=lambda state, detail: states.append((state, detail)))
        link.on_state("off", "BLE stopped")
        self.assertEqual(states[-1], ("off", "BLE stopped"))

    def test_start_warns_without_a_microphone(self):
        logs = []
        with patch.object(wrist, "microphone_ready", return_value=False):
            svc = wrist.WatchService(log=logs.append, link_factory=FakeLink)
            svc.start()
            svc.stop()
        self.assertIn("no microphone", svc.warning)
        self.assertTrue(any("warning:" in line for line in logs))


class ParserTest(unittest.TestCase):
    def test_wrist_defaults(self):
        args = cli.build_parser().parse_args(["wrist"])
        self.assertIs(args.fn, cli.cmd_wrist)
        self.assertEqual(args.name, "XFit 1_384B")
        self.assertEqual(args.chat, "Watch chat")
        self.assertEqual(args.wait, 300)
        self.assertEqual(args.max_record, 30)
        self.assertFalse(args.re_prime)
        self.assertTrue(cli.build_parser().parse_args(["wrist", "--re-prime"]).re_prime)
