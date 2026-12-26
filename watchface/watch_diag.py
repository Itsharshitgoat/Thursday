#!/usr/bin/env python3
"""Read-only wellness check for the watch over BLE.

Connects, subscribes to the PB/BigData/AB notify characteristics, optionally
queries GET_INSTALLED_LIST once, then probes the PB channel once per interval:
  - PING -> f02 ack round-trip latency
  - every `--full-every` probes: full GET_INSTALLED_LIST request/response
Logs every notification and any disconnect.  No state-changing writes.
"""
from __future__ import annotations

import argparse
import asyncio
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from upload_watchface import (  # noqa: E402
    AB03, F01, F02, F04, PING, ACK_OK, ACK_END,
    dump_pb,
)

GET_INSTALLED_LIST = bytes.fromhex("080410003200")
ADDR = "7001D74E-7805-BBCC-C0C7-8FBBED9A7DB2"


async def main(duration: float, interval: float, query: bool, full_every: int):
    from bleak import BleakClient

    t0 = time.monotonic()

    def stamp(msg):
        print(f"[{time.monotonic() - t0:7.3f}] {msg}", flush=True)

    disconnected = asyncio.Event()

    def on_disc(_client):
        stamp("DISCONNECTED callback")
        disconnected.set()

    client = BleakClient(ADDR, disconnected_callback=on_disc, timeout=20)
    await client.connect()
    stamp(f"connected mtu={client.mtu_size}")
    q: dict[str, asyncio.Queue] = {k: asyncio.Queue() for k in ("f01", "f02", "f04", "f03", "ab03")}

    def cb(sender, data):
        raw = bytes(data)
        uuid = str(getattr(sender, "uuid", sender))
        short = "f01" if uuid.startswith("16186f01") else \
                "f02" if uuid.startswith("16186f02") else \
                "f03" if uuid.startswith("16186f03") else \
                "f04" if uuid.startswith("16186f04") else \
                "ab03" if uuid.startswith("00000003") else uuid[:8]
        q[short].put_nowait((time.monotonic(), raw))
        stamp(f"RX {short} {len(raw)}B {raw[:44].hex()}")

    for uuid in (F01, F02, F04):
        await client.start_notify(uuid, cb)
    try:
        await client.start_notify(AB03, cb)
    except Exception as e:
        stamp(f"ab03 notify skipped: {e}")

    async def wait_q(short: str, pred, timeout: float):
        deadline = time.monotonic() + timeout
        while True:
            rem = deadline - time.monotonic()
            if rem <= 0:
                raise TimeoutError(short)
            ts, raw = await asyncio.wait_for(q[short].get(), rem)
            if pred(raw):
                return ts, raw

    async def ping():
        # flush pending
        while not q["f02"].empty():
            q["f02"].get_nowait()
        t = time.monotonic()
        await client.write_gatt_char(F02, PING, response=False)
        ts, _ = await wait_q("f02", lambda d: d[:4] == b"\x00\x00\x01\x01", 3.0)
        return ts - t

    async def get_installed():
        t = time.monotonic()
        # flush f01/f02 stale
        for k in ("f02", "f01"):
            while not q[k].empty():
                q[k].get_nowait()
        await client.write_gatt_char(F02, PING, response=False)
        await wait_q("f02", lambda d: d[:4] == b"\x00\x00\x01\x01", 3.0)
        while not q["f02"].empty():
            q["f02"].get_nowait()
        await client.write_gatt_char(F02, b"\x01\x00" + GET_INSTALLED_LIST, response=False)
        await wait_q("f02", lambda d: d[:4] == b"\x00\x00\x01\x00", 3.0)
        ts, first = await wait_q("f01", lambda d: len(d) >= 6 and d[:4] == b"\x00\x00\x00\x00", 5.0)
        exp = struct.unpack_from("<H", first, 4)[0]
        await client.write_gatt_char(F01, ACK_OK, response=False)
        chunks = {}
        while True:
            ts2, pkt = await wait_q("f01", lambda d: True, 5.0)
            idx = struct.unpack_from("<H", pkt, 0)[0]
            chunks[idx] = pkt[2:]
            if idx >= exp:
                break
        await client.write_gatt_char(F01, ACK_END, response=False)
        data = b"".join(chunks[i] for i in sorted(chunks))
        return ts - t, data

    lat = []
    end = time.monotonic() + duration
    n = 0
    try:
        if query:
            dt, data = await get_installed()
            stamp(f"GET_INSTALLED_LIST initial RTT={dt * 1000:.0f} ms, {len(data)}B")
            print("\n".join(dump_pb(data)), flush=True)
        while time.monotonic() < end and not disconnected.is_set():
            n += 1
            dt2, data = await get_installed()
            lat.append(dt2)
            stamp(f"probe {n}: GET_INSTALLED_LIST RTT={dt2 * 1000:.0f} ms len={len(data)} "
                  f"contains_ours={b'00100202020010000000' in data}")
            await asyncio.sleep(max(0.0, min(interval, end - time.monotonic())))
    finally:
        if lat:
            import statistics
            stamp(f"PING RTT ms: min={min(lat)*1000:.0f} median={statistics.median(lat)*1000:.0f} "
                  f"max={max(lat)*1000:.0f} n={len(lat)}")
        try:
            await client.disconnect()
        except Exception:
            pass
        stamp("done")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--duration", type=float, default=45.0)
    ap.add_argument("--interval", type=float, default=1.0)
    ap.add_argument("--query", action="store_true")
    ap.add_argument("--full-every", type=int, default=5)
    args = ap.parse_args()
    asyncio.run(main(args.duration, args.interval, args.query, args.full_every))
