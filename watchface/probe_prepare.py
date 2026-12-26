#!/usr/bin/env python3
"""Probe PREPARE_INSTALL_WATCH_FACE size acceptance (no data uploaded).

Sends PREPARE for a series of payload sizes and prints PrepareStatus for each.
Result on 25 Dec 2026: PrepareStatus=0 for every size tried, from 1.84 MB up to
134,217,728 B (128 MiB), so PREPARE does not validate storage headroom on this
firmware and cannot be used as a free-space probe.  Finishes with
GET_INSTALLED_LIST + SET_WATCH_FACE to restore the active face.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from upload_watchface import (  # noqa: E402
    Uploader, build_prepare_watchface_pb, build_set_watchface_pb,
    extract_prepare_status, GET_INSTALLED_LIST, DIAL_ID,
)

ADDR = "7001D74E-7805-BBCC-C0C7-8FBBED9A7DB2"
SIZES = [4194304, 8388608, 16777216, 33554432, 67108864, 134217728]


async def main():
    from bleak import BleakClient

    up = Uploader(verbose=True)
    client = BleakClient(ADDR, timeout=20)
    await client.connect()
    up.client = client
    print(f"connected mtu={client.mtu_size}")
    for key in ("f01", "f02", "f04", "f03", "ab03"):
        up.q[key] = asyncio.Queue()

    def cb(sender, data):
        up._on_notify(sender, data)

    for uuid in ("16186f01-0000-1000-8000-00807f9b34fb",
                 "16186f02-0000-1000-8000-00807f9b34fb",
                 "16186f04-0000-1000-8000-00807f9b34fb",
                 "00000003-0000-1000-8000-00805f9b34fb"):
        try:
            await client.start_notify(uuid, cb)
        except Exception as e:
            print("notify skip", uuid[:8], e)

    try:
        for size in SIZES:
            try:
                up.drain("f01")
                resp = await up.pb_request(build_prepare_watchface_pb("170", size, 1),
                                           timeout=10.0, label=f"PREPARE size={size}")
                status = extract_prepare_status(resp)
                print(f"==> PREPARE size={size}: status={status} raw={resp.hex()}")
                if status != 0:
                    print("    (non-zero status; stopping size scan)")
                    break
            except Exception as e:
                print(f"==> PREPARE size={size}: ERROR {type(e).__name__}: {e}")
                break
            await asyncio.sleep(0.5)

        # restore: query + set active face
        up.drain("f01")
        resp = await up.pb_request(GET_INSTALLED_LIST, timeout=10.0, label="GET_INSTALLED_LIST")
        print("installed list contains ours:", DIAL_ID in resp, "len", len(resp))
        up.drain("f01")
        resp = await up.pb_request(build_set_watchface_pb(DIAL_ID), timeout=10.0,
                                   label="SET_WATCH_FACE")
        print("SET_WATCH_FACE:", resp.hex())
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass
        print("disconnected")


if __name__ == "__main__":
    asyncio.run(main())
