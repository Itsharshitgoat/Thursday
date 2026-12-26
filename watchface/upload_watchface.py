#!/usr/bin/env python3
"""Upload an unwrapped DIY watchface .bin to the Noise X-Fit 1 over BLE.

Reconstructed from the verified protocol notes in ../xfit 1 info/ReadME.md
(sections 22, 23 and 25):

  16186f01 (PB notify)  responses + flow ACKs written by the host
  16186f02 (PB write)   ping / `01 00 + WearPacket`; flow ACKs notified here
  16186f04 (BigData)    block request + chunk stream; ctrl notifications

Usage:
  python upload_watchface.py animated_face.bin --chunk-delay 0.004
  python upload_watchface.py --self-test
  python upload_watchface.py --dry-run animated_face.bin
"""
from __future__ import annotations

import argparse
import asyncio
import json
import struct
import sys
import time
import zlib
from pathlib import Path

SERVICE_UUID = "16186f00-0000-1000-8000-00807f9b34fb"
F01 = "16186f01-0000-1000-8000-00807f9b34fb"  # PB notify
F02 = "16186f02-0000-1000-8000-00807f9b34fb"  # PB write
F04 = "16186f04-0000-1000-8000-00807f9b34fb"  # BigData
AB03 = "00000003-0000-1000-8000-00805f9b34fb"  # passive AB notify

WATCH_NAME = "XFit 1_384B"
DIAL_ID = b"00100202020010000000"

PING = bytes.fromhex("000000000100")
ACK_OK = bytes.fromhex("000001010000")
ACK_END = bytes.fromhex("000001000000")

PREPARE_CMD = 4
GET_INSTALLED_LIST = bytes.fromhex("080410003200")


# --------------------------------------------------------------------------
# Protocol encoding helpers
# --------------------------------------------------------------------------

def encode_varint(value: int) -> bytes:
    if value < 0:
        raise ValueError("negative varint")
    out = bytearray()
    while True:
        b = value & 0x7F
        value >>= 7
        out.append(b | (0x80 if value else 0))
        if not value:
            return bytes(out)


def decode_varint(data: bytes, pos: int = 0):
    value = 0
    shift = 0
    while True:
        if pos >= len(data):
            raise ValueError("truncated varint")
        b = data[pos]
        pos += 1
        value |= (b & 0x7F) << shift
        if not (b & 0x80):
            return value, pos
        shift += 7
        if shift > 70:
            raise ValueError("varint too long")


def build_prepare_watchface_pb(theme_id: str, size: int, version_code: int = 1) -> bytes:
    """WearPacket{1:4, 2:4, 6: WatchFace{6: PrepareInfo{1:id, 2:size, 3:ver}}}."""
    id_bytes = theme_id.encode()
    prepare_info = (b"\x0a" + encode_varint(len(id_bytes)) + id_bytes
                    + b"\x10" + encode_varint(size)
                    + b"\x18" + encode_varint(version_code))
    watch_face = b"\x32" + encode_varint(len(prepare_info)) + prepare_info
    return b"\x08\x04\x10\x04\x32" + encode_varint(len(watch_face)) + watch_face


def build_set_watchface_pb(dial_id: bytes = DIAL_ID) -> bytes:
    """Best-effort SET_WATCH_FACE (cmd=1): WatchFace field 1 = dial id."""
    inner = b"\x0a" + encode_varint(len(dial_id)) + dial_id
    return b"\x08\x04\x10\x01\x32" + encode_varint(len(inner)) + inner


def parse_pb_fields(data: bytes) -> list[tuple[int, int, object]]:
    """Generic protobuf field parser (varint / bytes / fixed32 / fixed64)."""
    fields = []
    pos = 0
    while pos < len(data):
        key, pos = decode_varint(data, pos)
        num, wire = key >> 3, key & 7
        if num == 0:
            raise ValueError(f"invalid field number at {pos}")
        if wire == 0:
            val, pos = decode_varint(data, pos)
        elif wire == 1:
            if pos + 8 > len(data):
                raise ValueError("truncated fixed64")
            val = int.from_bytes(data[pos:pos + 8], "little")
            pos += 8
        elif wire == 2:
            ln, pos = decode_varint(data, pos)
            if pos + ln > len(data):
                raise ValueError("truncated bytes field")
            val = data[pos:pos + ln]
            pos += ln
        elif wire == 5:
            if pos + 4 > len(data):
                raise ValueError("truncated fixed32")
            val = int.from_bytes(data[pos:pos + 4], "little")
            pos += 4
        else:
            raise ValueError(f"unsupported wire type {wire}")
        fields.append((num, wire, val))
    return fields


def dump_pb(data: bytes, indent: int = 0) -> list[str]:
    lines: list[str] = []
    pad = "  " * indent
    try:
        fields = parse_pb_fields(data)
    except ValueError as e:
        lines.append(f"{pad}<raw {len(data)}B: {data[:64].hex()}{'...' if len(data) > 64 else ''}> ({e})")
        return lines
    for num, wire, val in fields:
        if wire == 2:
            raw = bytes(val)
            printable = "".join(chr(c) if 32 <= c < 127 else "." for c in raw[:60])
            nested = None
            if len(raw) and _looks_like_message(raw):
                nested = dump_pb(raw, indent + 1)
            lines.append(f"{pad}field {num} (bytes, {len(raw)}B): {raw[:32].hex()}"
                         f"{'...' if len(raw) > 32 else ''}  |{printable}|")
            if nested is not None and not all(32 <= c < 127 for c in raw):
                lines.extend(nested)
        else:
            lines.append(f"{pad}field {num} (varint): {val}")
    return lines


def _looks_like_message(raw: bytes) -> bool:
    try:
        fields = parse_pb_fields(raw)
    except ValueError:
        return False
    # Avoid recursing into plain ASCII strings.
    if raw and all(32 <= c < 127 for c in raw):
        return False
    return len(fields) > 0


def extract_prepare_status(response: bytes) -> int | None:
    """PrepareStatus is field 5 inside WatchFace (outer field 6)."""
    try:
        top = parse_pb_fields(response)
    except ValueError:
        return None
    for num, wire, val in top:
        if num == 6 and wire == 2:
            try:
                inner = parse_pb_fields(val)
            except ValueError:
                continue
            for n2, w2, v2 in inner:
                if n2 == 5 and w2 == 0:
                    return int(v2)
            # Proto3 omits default 0; a well-formed empty/short WatchFace reply
            # with no field 5 means READY.
            return 0
    for num, wire, val in top:
        if num == 5 and wire == 0:
            return int(val)
    return None


def build_bigdata_stream(kind: str, payload: bytes) -> bytes:
    kind_byte = {"watch": 0x10, "lto": 0x01, "ota": 0x20}[kind]
    header = bytes([0x00, kind_byte]) + bytes(16) + len(payload).to_bytes(4, "little")
    crc = zlib.crc32(header + payload) & 0xFFFFFFFF
    return header + payload + crc.to_bytes(4, "little")


def mtu_payload_for(mtu: int | None) -> int:
    mtu = 247 if not mtu else int(mtu)
    return min(max(mtu - 3, 20), 244)


def split_blocks(stream: bytes, mtu_payload: int = 244):
    """Split stream into per-block chunk lists exactly like the SDK."""
    chunks_per_block = 4000 // mtu_payload
    first_cap = mtu_payload - 6
    next_cap = mtu_payload - 2
    block_cap = (chunks_per_block - 1) * next_cap + first_cap
    blocks = [stream[i:i + block_cap] for i in range(0, len(stream), block_cap)]
    total_blocks = len(blocks)
    out = []
    for bi, block in enumerate(blocks, 1):
        chunks = []
        chunks.append(struct.pack("<HHH", 1, total_blocks, bi) + block[:first_cap])
        rest = block[first_cap:]
        idx = 2
        while rest:
            part, rest = rest[:next_cap], rest[next_cap:]
            chunks.append(struct.pack("<H", idx) + part)
            idx += 1
        assert all(len(c) <= mtu_payload for c in chunks), (len(chunks), max(map(len, chunks)))
        out.append(chunks)
    return out, total_blocks


def extract_dial_id(wf: bytes) -> bytes:
    """Bytes 0x00..0x14 for unwrapped DIY binaries, 0x2C..0x40 wrapped."""
    if wf[:4] == b"\xaf\xaf\xaf\x01":
        return wf[0x2C:0x40]
    return wf[0x00:0x14]


# --------------------------------------------------------------------------
# BLE uploader
# --------------------------------------------------------------------------

# Slow start: the first blocks are paced slowly so the watch's own progress
# screen has time to appear and show 0% before the first percent completes.
# Without it the watch's periodic UI refresh first lands around 2% ("Z%"),
# which reads as if the upload does not start from 0.
WARMUP_BLOCK_DELAYS = {1: 0.15, 2: 0.10, 3: 0.05}


class Uploader:
    def __init__(self, chunk_delay: float = 0.004, report_wait: float = 3.0,
                 log_path: Path | None = None, verbose: bool = True,
                 warmup: bool = True):
        self.chunk_delay = chunk_delay
        self.report_wait = report_wait
        self.verbose = verbose
        self.warmup = warmup
        self.log_path = log_path
        self.client = None
        self.q: dict[str, asyncio.Queue] = {}
        self._log_file = open(log_path, "a", encoding="utf-8") if log_path else None

    def log(self, message: str):
        line = f"[{time.strftime('%H:%M:%S')}] {message}"
        if self.verbose:
            print(line, flush=True)
        if self._log_file:
            self._log_file.write(line + "\n")
            self._log_file.flush()

    def close_log(self):
        if self._log_file:
            self._log_file.close()
            self._log_file = None

    @staticmethod
    def _short(uuid) -> str:
        s = str(uuid)
        return s[4:8] if s.startswith("0000") else s[:8]

    def _on_notify(self, sender, data: bytearray):
        raw = bytes(data)
        uuid = str(getattr(sender, "uuid", sender))
        short = "f01" if uuid.startswith("16186f01") else \
                "f02" if uuid.startswith("16186f02") else \
                "f03" if uuid.startswith("16186f03") else \
                "f04" if uuid.startswith("16186f04") else \
                "ab03" if uuid.startswith("00000003") else uuid[:8]
        preview = raw[:40].hex() + ("..." if len(raw) > 40 else "")
        self.log(f"RX {short} {len(raw)}B {preview}")
        q = self.q.get(short)
        if q is not None:
            q.put_nowait(raw)

    async def write(self, short: str, data: bytes, quiet: bool = False):
        if not quiet:
            preview = data[:32].hex() + ("..." if len(data) > 32 else "")
            self.log(f"TX {short} {len(data)}B {preview}")
        uuid = {"f01": F01, "f02": F02, "f04": F04}[short]
        await self.client.write_gatt_char(uuid, data, response=False)

    def drain(self, short: str) -> list[bytes]:
        q = self.q[short]
        items = []
        while not q.empty():
            items.append(q.get_nowait())
        for it in items:
            self.log(f"discarded stale {short} {len(it)}B {it[:24].hex()}")
        return items

    async def wait_for(self, short: str, pred, timeout: float, what: str) -> bytes:
        q = self.q[short]
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(f"timed out waiting for {what} on {short}")
            try:
                data = await asyncio.wait_for(q.get(), remaining)
            except asyncio.TimeoutError:
                raise TimeoutError(f"timed out waiting for {what} on {short}") from None
            if pred(data):
                return data
            self.log(f"ignoring {short} packet while waiting for {what}: {data.hex()}")

    async def receive_pb(self, timeout: float = 10.0) -> bytes:
        """Receive one protobuf response stream from 16186f01 and ACK it."""
        q = self.q["f01"]
        deadline = time.monotonic() + timeout
        first = None
        # Skip unsolicited non-stream packets until a stream header arrives.
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("timed out waiting for PB response header on f01")
            try:
                pkt = await asyncio.wait_for(q.get(), remaining)
            except asyncio.TimeoutError:
                raise TimeoutError("timed out waiting for PB response header on f01") from None
            if len(pkt) >= 6 and pkt[:4] == b"\x00\x00\x00\x00":
                first = pkt
                break
            self.log(f"unsolicited f01 packet: {pkt.hex()}")

        expected = struct.unpack_from("<H", first, 4)[0]
        self.log(f"PB response stream: {expected} chunk(s) expected")
        await self.write("f01", ACK_OK, quiet=True)
        chunks: dict[int, bytes] = {}
        max_idx = 0
        got_end = False
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(f"timed out receiving PB response chunks "
                                   f"(got {sorted(chunks)} of {expected})")
            try:
                pkt = await asyncio.wait_for(q.get(), remaining)
            except asyncio.TimeoutError:
                raise TimeoutError(f"timed out receiving PB response chunks "
                                   f"(got {sorted(chunks)} of {expected})") from None
            if len(pkt) < 2:
                self.log(f"ignoring short f01 packet {pkt.hex()}")
                continue
            if len(pkt) >= 6 and pkt[:4] == b"\x00\x00\x00\x00":
                # A new stream header while reading: should not happen; log.
                self.log(f"unexpected extra stream header {pkt.hex()}")
                continue
            idx = struct.unpack_from("<H", pkt, 0)[0]
            chunks[idx] = pkt[2:]
            max_idx = max(max_idx, idx)
            if idx >= expected:
                got_end = True
                break
            if len(chunks) >= expected and len(set(range(1, expected + 1))) <= len(chunks):
                got_end = True
                break
        self.log(f"PB response chunks: {sorted(chunks)} (expected {expected})")
        await self.write("f01", ACK_END, quiet=True)
        # Order chunks 1..max_idx (usually exactly 1..expected).
        data = b"".join(chunks[i] for i in sorted(chunks))
        self.log(f"PB response {len(data)}B: {data[:64].hex()}{'...' if len(data) > 64 else ''}")
        return data

    async def pb_request(self, payload: bytes, timeout: float = 12.0,
                         label: str = "request") -> bytes:
        self.drain("f02")
        await self.write("f02", PING)
        await self.wait_for("f02", lambda d: len(d) >= 4 and d[:2] == b"\x00\x00"
                            and d[2] == 1 and d[3] == 1, 3.0, "PING ack")
        # Any extra late packet from the ping is harmless; drain it.
        self.drain("f02")
        await self.write("f02", b"\x01\x00" + payload)
        await self.wait_for("f02", lambda d: len(d) >= 4 and d[:2] == b"\x00\x00"
                            and d[2] == 1 and d[3] == 0, 3.0, "PB write ack")
        self.log(f"{label}: response follows")
        return await self.receive_pb(timeout)

    async def prepare(self, wf_size: int) -> int:
        payload = build_prepare_watchface_pb("170", wf_size, 1)
        self.drain("f01")
        response = await self.pb_request(payload, timeout=10.0, label="PREPARE_INSTALL_WATCH_FACE")
        status = extract_prepare_status(response)
        self.log(f"PREPARE response fields:\n" + "\n".join(dump_pb(response)))
        if status is None:
            raise RuntimeError(f"could not parse PrepareStatus from {response.hex()}")
        self.log(f"PrepareStatus={status}")
        return status

    def delay_for_block(self, block_idx: int) -> float:
        """Per-chunk delay for block `block_idx` (1-based)."""
        if self.warmup:
            return max(self.chunk_delay, WARMUP_BLOCK_DELAYS.get(block_idx, 0.0))
        return self.chunk_delay

    async def upload_blocks(self, chunks_by_block, total_blocks: int):
        # Strictly sequential per README section 22: block 1 first (0%), then
        # one block at a time; the next block is only announced after the
        # watch has acknowledged the current one.
        if self.warmup:
            plan = ", ".join(f"block {b}: {d:.2f}s/chunk"
                             for b, d in WARMUP_BLOCK_DELAYS.items()
                             if b <= total_blocks)
            self.log(f"slow start so the watch progress shows 0% first ({plan})")
        self.log(f"upload starts at block 1/{total_blocks} (0.0%), "
                 f"one block at a time")
        for bi, chunks in enumerate(chunks_by_block, 1):
            delay = self.delay_for_block(bi)
            if bi == 1 or bi == total_blocks:
                self.log(f"block {bi}/{total_blocks}: {len(chunks)} chunk(s), "
                         f"last chunk {len(chunks[-1])}B, {delay:.3f}s/chunk")
            await self.write("f04", struct.pack("<HHH", 0, 0, len(chunks)), quiet=True)
            sent = False
            reissues = 0
            while True:
                ctrl = await self.wait_for(
                    "f04",
                    lambda d: len(d) >= 4 and d[:2] == b"\x00\x00" and d[2] == 1,
                    20.0, f"block {bi} ctrl")
                if len(ctrl) < 6:
                    self.log(f"short ctrl {ctrl.hex()}")
                    continue
                if ctrl[3] == 1:
                    # Ready: stream all chunks.
                    for chunk in chunks:
                        await self.write("f04", chunk, quiet=True)
                        if delay > 0:
                            await asyncio.sleep(delay)
                    sent = True
                    continue
                if ctrl[3] == 0:
                    reissue = struct.unpack_from("<H", ctrl, 4)[0]
                    if reissue == 0:
                        if not sent:
                            self.log(f"warning: block {bi} completed before chunks were sent")
                        self.log(f"block {bi}/{total_blocks} acknowledged "
                                 f"({bi * 100.0 / total_blocks:.1f}%)")
                        break
                    reissues += 1
                    if reissues > 50:
                        raise RuntimeError(f"too many chunk reissues on block {bi}")
                    if not (1 <= reissue <= len(chunks)):
                        raise RuntimeError(f"block {bi}: watch requested chunk {reissue} "
                                           f"of {len(chunks)}")
                    self.log(f"block {bi}: reissue chunk {reissue}/{len(chunks)}")
                    await self.write("f04", chunks[reissue - 1], quiet=True)
                    if delay > 0:
                        await asyncio.sleep(delay)
                    continue
                self.log(f"unhandled f04 ctrl {ctrl.hex()}")
        self.log(f"all {total_blocks} blocks acknowledged by the watch")

    async def post_upload(self, wf_bytes: bytes):
        # Optional REPORT_INSTALL_RESULT; the X-Fit 1 often only shows "Uploaded"
        # on its screen and sends nothing here.
        if self.report_wait > 0:
            self.log(f"waiting up to {self.report_wait:.1f}s for an install report...")
            try:
                report = await self.receive_pb(timeout=self.report_wait)
                self.log("install report:\n" + "\n".join(dump_pb(report)))
            except TimeoutError:
                self.log("no install report (normal on this firmware)")
        # Query installed watchfaces and look for our DIAL_ID.
        self.drain("f01")
        response = await self.pb_request(GET_INSTALLED_LIST, timeout=10.0,
                                         label="GET_INSTALLED_LIST")
        self.log("GET_INSTALLED_LIST:\n" + "\n".join(dump_pb(response)))
        present = extract_dial_id(wf_bytes) in response
        self.log(f"installed list contains {DIAL_ID.decode()}: {present}")
        if not present:
            raise RuntimeError("uploaded watchface id not found in GET_INSTALLED_LIST")
        self.log('watchface installed; the watch should show "Uploaded" and switch to it')

    async def run(self, wf_bytes: bytes, address: str | None, name: str,
                  scan_timeout: float = 8.0, activate: bool = False):
        from bleak import BleakClient, BleakScanner

        wf_bytes = bytes(wf_bytes)
        if len(wf_bytes) < 0x0470:
            raise ValueError("watchface payload too small")
        dial_id = extract_dial_id(wf_bytes)
        self.log(f"watchface {len(wf_bytes)}B, dial id {dial_id.decode(errors='replace')}")

        # Optional saved address from muse-cli's wrist state for faster connect.
        candidates: list[object] = []
        if address:
            candidates.append(address)
        else:
            saved = _saved_watch_address()
            if saved:
                candidates.append(saved)

        async def find_by_name():
            local = name

            def matcher(device, adv):
                local_name = getattr(adv, "local_name", None)
                return device.name == local or local_name == local

            return await BleakScanner.find_device_by_filter(matcher, timeout=scan_timeout)

        client = None
        last_error = None
        for cand in candidates:
            try:
                self.log(f"connecting to saved address {cand} ...")
                c = BleakClient(str(cand), timeout=20)
                await c.connect()
                client = c
                break
            except Exception as e:
                last_error = e
                self.log(f"connect to {cand} failed: {e}")
        if client is None:
            self.log(f"scanning for {name} ({scan_timeout:.0f}s)...")
            device = await find_by_name()
            if device is None:
                raise RuntimeError(f"watch {name} not found"
                                   + (f" (last error: {last_error})" if last_error else ""))
            self.log(f"found {device.name or device.address} ({device.address}); connecting...")
            c = BleakClient(device, timeout=20)
            await c.connect()
            client = c

        self.client = client
        try:
            try:
                mtu = client.mtu_size
            except Exception:
                mtu = 247
            self.log(f"connected; negotiated MTU={mtu}")
            services = client.services
            have_f04 = False
            try:
                for uuid in (F01, F02, F04):
                    ch = services.get_characteristic(uuid)
                    if ch is not None:
                        self.log(f"characteristic {uuid[:8]} props={getattr(ch, 'properties', None)}")
                        if uuid == F04:
                            have_f04 = True
                    else:
                        self.log(f"warning: characteristic {uuid} not found")
            except Exception as e:
                self.log(f"service inspection warning: {e}")
            if not have_f04:
                raise RuntimeError("required BigData characteristic 16186f04 not found")

            for key in ("f01", "f02", "f04"):
                self.q[key] = asyncio.Queue()
            self.q["f03"] = asyncio.Queue()
            self.q["ab03"] = asyncio.Queue()

            def notify_cb(sender, data):
                self._on_notify(sender, data)

            for uuid in (F01, F02, F04):
                await client.start_notify(uuid, notify_cb)
            try:
                await client.start_notify(AB03, notify_cb)
            except Exception as e:
                self.log(f"AB03 passive notify skipped: {e}")

            # 1. PREPARE_INSTALL_WATCH_FACE
            status = await self.prepare(len(wf_bytes))
            if status != 0:
                meanings = {1: "error", 4: "busy", 5: "low space"}
                raise RuntimeError(f"watch refused PREPARE: PrepareStatus={status} "
                                   f"({meanings.get(status, 'unknown')})")

            # 2. BigData stream + block transfer
            stream = build_bigdata_stream("watch", wf_bytes)
            mtu_payload = mtu_payload_for(mtu)
            blocks, total_blocks = split_blocks(stream, mtu_payload)
            total_chunks = sum(len(b) for b in blocks)
            self.log(f"BigData stream {len(stream)}B (payload {len(wf_bytes)}B + "
                     f"26B framing), mtu_payload={mtu_payload}, "
                     f"{total_blocks} blocks / {total_chunks} chunks, "
                     f"chunk_delay={self.chunk_delay}s")
            await self.upload_blocks(blocks, total_blocks)

            # 3. Post-upload verification (+ optional activation)
            try:
                await self.post_upload(wf_bytes)
            except Exception as e:
                if not activate:
                    raise
                self.log(f"post-upload query/activation issue: {e}")

            if activate:
                self.drain("f01")
                self.log("sending SET_WATCH_FACE ...")
                resp = await self.pb_request(build_set_watchface_pb(dial_id),
                                             timeout=10.0, label="SET_WATCH_FACE")
                self.log("SET_WATCH_FACE response:\n" + "\n".join(dump_pb(resp)))
        finally:
            self.client = None
            try:
                await client.disconnect()
            except Exception:
                pass
            self.log("disconnected")


def _saved_watch_address() -> str | None:
    p = Path.home() / ".config" / "muse-cli" / "wrist.json"
    try:
        value = json.loads(p.read_text()).get("address")
        return value if isinstance(value, str) and value else None
    except Exception:
        return None


# --------------------------------------------------------------------------
# Offline tests / dry run
# --------------------------------------------------------------------------

def dry_run(wf_path: Path, chunk_delay: float):
    wf = wf_path.read_bytes()
    if len(wf) < 0x0470:
        raise SystemExit(f"not a watchface binary: {wf_path}")
    dial = extract_dial_id(wf)
    stream = build_bigdata_stream("watch", wf)
    blocks, total_blocks = split_blocks(stream, 244)
    chunks = sum(len(b) for b in blocks)
    print(f"payload: {len(wf)} B, dial id: {dial!r}")
    print(f"prepare pb: {build_prepare_watchface_pb('170', len(wf)).hex()}")
    print(f"stream: {len(stream)} B, blocks: {total_blocks}, chunks: {chunks}")
    print(f"block 1 chunks: {len(blocks[0])}, sizes: {[len(c) for c in blocks[0][:3]]}...")
    print(f"block 1 chunk1 prefix: {blocks[0][0][:6].hex()}  "
          f"chunk2 prefix: {blocks[0][1][:2].hex()}")
    warmup_extra = sum(max(0.0, d - chunk_delay) * len(blocks[b - 1])
                       for b, d in WARMUP_BLOCK_DELAYS.items() if b <= total_blocks)
    print(f"estimated time at {chunk_delay}s/chunk: {chunks * chunk_delay:.1f}s "
          f"(+ {warmup_extra:.1f}s slow-start on blocks 1-3 + block handshakes)")
    print("dial id present in extractor:", dial == DIAL_ID)


async def _fake_loop_test():
    """Simulate one reissue + complete using the real upload_blocks() code."""
    class FakeUploader(Uploader):
        def __init__(self):
            super().__init__(verbose=False, warmup=False)
            self.q = {"f04": asyncio.Queue()}
            self.sent_chunks = []

        async def write(self, short, data, quiet=False):
            if len(data) == 6 and data[:2] == b"\x00\x00":
                # announce block -> ready notification
                self.q["f04"].put_nowait(bytes.fromhex("000001010000"))
                return
            self.sent_chunks.append(data)
            # After the expected final chunk of the block, reissue then complete.
            if len(self.sent_chunks) == 2:
                self.q["f04"].put_nowait(struct.pack("<HHH", 0, 1, 2))  # reissue chunk 2
            elif len(self.sent_chunks) == 3:
                self.q["f04"].put_nowait(bytes.fromhex("000001000000"))

    stream = build_bigdata_stream("watch", bytes(5000))
    blocks, total = split_blocks(stream, 244)
    # shrink to one block with two chunks for the test
    f = FakeUploader()
    await f.upload_blocks([blocks[0][:2]], 1)
    assert len(f.sent_chunks) == 3, f.sent_chunks
    assert f.sent_chunks[2] == f.sent_chunks[1]


def self_test():
    # Exact documented example for size 549884.
    pb = build_prepare_watchface_pb("170", 549884, 1)
    want = bytes.fromhex("08041004320d320b0a0331373010fcc7211801")
    assert pb == want, (pb.hex(), want.hex())
    # BigData header and CRC.
    payload = bytes(range(256)) * 10
    stream = build_bigdata_stream("watch", payload)
    assert len(stream) == 22 + len(payload) + 4
    assert stream[:2] == b"\x00\x10"
    assert stream[2:18] == bytes(16)
    assert int.from_bytes(stream[18:22], "little") == len(payload)
    assert int.from_bytes(stream[-4:], "little") == (zlib.crc32(stream[:-4]) & 0xFFFFFFFF)
    assert build_bigdata_stream("lto", b"")[:2] == b"\x00\x01"
    assert build_bigdata_stream("ota", b"")[:2] == b"\x00\x20"
    # Block geometry documented: 430,256B payload -> 430,282B stream, 112 blocks.
    s2 = build_bigdata_stream("watch", bytes(430256))
    blocks, total = split_blocks(s2, 244)
    assert len(s2) == 430282 and total == 112 and len(blocks) == 112
    assert all(len(c) <= 244 for b in blocks for c in b)
    assert len(blocks[0]) == 16
    assert blocks[0][0][:6] == struct.pack("<HHH", 1, 112, 1)
    assert blocks[0][1][:2] == struct.pack("<H", 2)
    assert blocks[-1][0][:6] == struct.pack("<HHH", 1, 112, 112)
    # PB response parser: PrepareStatus 0 (explicit and proto3-empty).
    assert extract_prepare_status(bytes.fromhex("0804100432022800")) == 0
    assert extract_prepare_status(bytes.fromhex("080410043200")) == 0
    assert extract_prepare_status(bytes.fromhex("0804100432022805")) == 5
    # blocker/payload id extraction
    assert extract_dial_id(DIAL_ID + bytes(100)) == DIAL_ID
    assert extract_dial_id(b"\xaf\xaf\xaf\x01" + bytes(0x28) + DIAL_ID) == DIAL_ID
    # generic pb dump smoke test
    assert "field 1 (varint): 4" in "\n".join(dump_pb(bytes.fromhex("0804")))
    # slow start: first 3 blocks are paced slowly, then normal chunk_delay.
    up = Uploader(verbose=False)
    assert up.delay_for_block(1) == 0.15 and up.delay_for_block(2) == 0.10
    assert up.delay_for_block(3) == 0.05 and up.delay_for_block(4) == 0.004
    assert Uploader(verbose=False, warmup=False).delay_for_block(1) == 0.004
    asyncio.run(_fake_loop_test())
    print("self-test OK")


def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("bin", nargs="?", type=Path, default=here / "animated_face.bin",
                    help="unwrapped DIY watchface .bin (default: animated_face.bin)")
    ap.add_argument("--chunk-delay", type=float, default=0.004,
                    help="seconds between BigData chunks (default 0.004; do not set 0)")
    ap.add_argument("--address", help="BLE address/UUID (default: muse-cli wrist.json, else scan)")
    ap.add_argument("--name", default=WATCH_NAME, help=f"BLE advertised name (default: {WATCH_NAME})")
    ap.add_argument("--scan-timeout", type=float, default=8.0)
    ap.add_argument("--report-wait", type=float, default=3.0,
                    help="seconds to wait for optional REPORT_INSTALL_RESULT (default 3)")
    ap.add_argument("--activate", action="store_true",
                    help="send SET_WATCH_FACE after querying (normally auto-activates)")
    ap.add_argument("--no-warmup", action="store_true",
                    help="disable the slow start on blocks 1-3 (not recommended: "
                         "the watch progress UI may first show 2%% instead of 0%%)")
    ap.add_argument("--dry-run", action="store_true", help="show framing stats, no BLE")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--log", type=Path, default=here / "upload.log")
    args = ap.parse_args()

    if args.self_test:
        self_test()
        return
    if not args.bin.exists():
        sys.exit(f"watchface binary not found: {args.bin}")
    if args.dry_run:
        dry_run(args.bin, args.chunk_delay)
        return

    wf = args.bin.read_bytes()
    up = Uploader(chunk_delay=args.chunk_delay, report_wait=args.report_wait,
                  log_path=args.log if args.log and str(args.log) != "-" else None,
                  warmup=not args.no_warmup)
    try:
        asyncio.run(up.run(wf, args.address, args.name, args.scan_timeout, args.activate))
    except Exception as e:
        up.log(f"UPLOAD FAILED: {e}")
        sys.exit(1)
    finally:
        up.close_log()


if __name__ == "__main__":
    main()
