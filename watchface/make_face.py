#!/usr/bin/env python3
"""Build the animated Noise X-Fit 1 watchface from `layout_F.png`.

The X-Fit 1 cannot decode GIFs.  This writes the documented unwrapped DIY
ZJW watchface format (1,136-byte header + thumbnail + background + ten
eye-sprite slots) and hijacks the `sec_ones` widget so the firmware swaps
one frame per second according to the current seconds digit.  The watchface
has exactly THREE distinct pictures - full open, half open and closed; the
10 hardware slots only repeat those 3 pictures (see the Animation note).

Layout (25 Dec 2026, eighth revision - user's chosen `layout_F.png`):
the source is already a 360x400 watch canvas, used at native size with no
rotation and no scaling, so the face keeps the exact reference geometry:
    left eye:  x 27..123, y 46..207   (97x162)
    right eye: x 237..333, y 46..207  (97x162)
    mouth:     x 142..217, y 286..300 (76x15)
Big white rounded-rectangle eyes high on the left/right with a small smile
arc centred below, on a black background.

Rendering model (why revision 8 replaces the sparse sprites of rev 6/7):
on this watch the sparse `0x0000`-transparent diff sprites did not render:
with rev7 installed the watch showed only the half-open background with
(half) eyes blinking - no full-open and no closed picture.  The earlier
rev5 face, whose frames were fully opaque complete pictures, DID show all
three states.  Revision 8 therefore makes every frame a complete, opaque
picture of the eye region that varies between states, so it works whether
the firmware treats `0x0000` as transparent or as opaque black, and
whether or not it restores the background under the widget rectangle:

- Background + thumbnail = the FULL-OPEN `layout_F.png` face.
- Rows 198..207 (the bottom 10 rows of each eye) are identical in all three
  states (the closed slit is simply the bottom of the eye art), so they
  stay in the background and are outside the sprite rectangle.
- Sprite rectangle = eye union rows 46..197: `(x=27, y=46, w=307, h=152)`,
  frame = 307x152x2 = 93,328 B, 10 frames = 933,280 B, binary =
  430,256 + 933,280 = 1,363,536 B (26% smaller than rev5's 1,836,336 B).
- Every frame paints the complete eye silhouette inside the rectangle:
  `full` = layout_F art rows 46..197; `half` = near-black cover
  `(0,0,8)` -> RGB565 `0x0001` on rows 46..126 (hides the upper halves)
  plus layout_F art rows 127..197; `closed` = near-black cover on all
  eye-silhouette rows 46..197.  The slit (rows 198..207) shows from the
  background.  Pixels outside the eye silhouette (e.g. the 113 px gap
  between the eyes) are `0x0000`, which is black either way.
- Cost per tick: 27,413 opaque pixels inside the 46,664-pixel sprite rect
  (19,251 `0x0000` pixels in the gap/corners) and a 93,328 B frame, versus
  70,304 opaque pixels / 140,608 B per tick in rev5 (-61% / -34%) and
  6,915 opaque px / 99,468 B in the broken sparse rev7.
- The 10 stored slots still contain exactly the 3 pictures; the watch can
  never show more than 3 faces.

Animation (25 Dec 2026, eighth revision): the `sec_ones` slot is a 10-frame
digit table, and the firmware indexes seconds digit 0..9 directly into it.
An earlier attempt that stored only 4 frames (count=4) left digits 4..9
pointing past the sprite data, so the face froze/garbled ("bricked" look).
The slot must therefore keep `count=10` and all 10 frames present.  Only
3 distinct pictures exist (full, half, closed); the 10 digit slots hold a
ping-pong loop so the eyes open and close smoothly:
    full -> half -> closed -> half -> full -> ...
digit 0..9 = full, half, closed, half, full, half, closed, half, full, half
so the eyes close at seconds digits 2 and 6, and half-open at 1, 3, 5, 7
and 9 (2 full blinks per 10 s, 1 s per state - the slot's hardware rate
limit).
"""
from __future__ import annotations

import argparse
import struct
import sys
from collections import deque
from pathlib import Path

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    sys.exit("Pillow is needed: uv run --with pillow python make_face.py")

HEADER_SIZE = 0x0470  # 1136
WF_W, WF_H = 360, 400
THUMB_W, THUMB_H = 252, 280
DIAL_ID = b"00100202020010000000"

THUMB_META = bytes.fromhex(
    "0100808040404040000000047060d8e0"
    "00c0ffecf0ec00000000"
)
assert len(THUMB_META) == 26

SEC_ONES_OFFSET = 0x01E8
SPRITE_COUNT = 10  # the slot is the 10-digit seconds table; keep all 10 slots

# layout_F.png geometry (native 360x400 canvas, no rotation, no scaling).
BRIGHT_SUM = 60          # a pixel counts as art when r+g+b > 60
EYE_COMPONENT_MIN_AREA = 2000
EXPECTED_EYE_BOXES = [(27, 46, 123, 207), (237, 46, 333, 207)]  # inclusive
EXPECTED_MOUTH_BOX = (142, 286, 217, 300)                       # inclusive

# Seconds digit 0..9 -> eye state: 3 distinct states, ping-pong
# full -> half -> closed -> half -> full (2 blinks per 10 s).
DISTINCT_STATES = ["full", "half", "closed"]
FRAME_PLAN = ["full", "half", "closed", "half", "full", "half", "closed",
              "half", "full", "half"]
STATE_FRACTION = {
    "full": 1.0,
    "half": 0.5,
    "closed": None,  # thin bottom-anchored slit (stays in the background)
}
CLOSED_SLIT_FRACTION = 0.06
# Opaque near-black cover (0,0,8) -> RGB565 0x0001.  Pure black quantises to
# 0x0000, which must never be used where an eye has to be hidden (it may be
# transparent and would let the full-open background eye show through).
NEAR_BLACK = (0, 0, 8)


def rgb565(r: int, g: int, b: int) -> int:
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)


def image_to_rgb565_le(img: Image.Image) -> bytes:
    out = bytearray(img.width * img.height * 2)
    px = img.convert("RGB").load()
    i = 0
    for y in range(img.height):
        for x in range(img.width):
            v = rgb565(*px[x, y])
            out[i] = v & 0xFF
            out[i + 1] = (v >> 8) & 0xFF
            i += 2
    return bytes(out)


def decode_rgb565_le(raw: bytes) -> list[int]:
    return [raw[i] | (raw[i + 1] << 8) for i in range(0, len(raw), 2)]


def load_canvas(input_path: Path) -> Image.Image:
    """Load the reference canvas at native 360x400 (no rotate, no scale)."""
    src = Image.open(input_path)
    if getattr(src, "n_frames", 1) > 1:
        src.seek(0)
    if src.size != (WF_W, WF_H):
        raise SystemExit(
            f"{input_path} must be {WF_W}x{WF_H} (the layout_F.png reference "
            f"canvas), got {src.size}")
    return src.convert("RGB")


def find_components(canvas: Image.Image):
    """Return [(area, (x0, y0, x1, y1)), ...] of art blobs, largest first."""
    px = canvas.load()
    seen: set[tuple[int, int]] = set()
    comps: list[tuple[int, tuple[int, int, int, int]]] = []
    for y in range(WF_H):
        for x in range(WF_W):
            if (x, y) in seen:
                continue
            r, g, b = px[x, y]
            if r + g + b <= BRIGHT_SUM:
                continue
            q = deque([(x, y)])
            seen.add((x, y))
            minx = maxx = x
            miny = maxy = y
            count = 0
            while q:
                cx, cy = q.popleft()
                count += 1
                minx, maxx = min(minx, cx), max(maxx, cx)
                miny, maxy = min(miny, cy), max(maxy, cy)
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < WF_W and 0 <= ny < WF_H and (nx, ny) not in seen:
                        rr, gg, bb = px[nx, ny]
                        if rr + gg + bb > BRIGHT_SUM:
                            seen.add((nx, ny))
                            q.append((nx, ny))
            comps.append((count, (minx, miny, maxx, maxy)))
    comps.sort(key=lambda c: c[0], reverse=True)
    return comps


def extract_layout(canvas: Image.Image):
    """Locate the two eyes and the mouth in the reference canvas."""
    comps = find_components(canvas)
    eye_boxes = sorted((b for a, b in comps if a > EYE_COMPONENT_MIN_AREA),
                       key=lambda b: b[0])
    mouths = [b for a, b in comps if a <= EYE_COMPONENT_MIN_AREA]
    if len(eye_boxes) != 2 or not mouths:
        raise SystemExit(f"could not locate two eyes and a mouth: {comps}")
    mouth_box = max(mouths, key=lambda b: b[0])
    return eye_boxes, mouth_box


def lid_rows(eye_box):
    """Row boundaries for one eye box (x0, y0, x1, y1 inclusive)."""
    _, y0, _, y1 = eye_box
    h = y1 - y0 + 1
    keep = max(1, round(h * STATE_FRACTION["half"]))
    half_start = y1 - keep + 1        # first visible row of the half-open eye
    slit_keep = max(4, round(h * CLOSED_SLIT_FRACTION))
    slit_start = y1 - slit_keep + 1   # first row of the closed bottom slit
    return half_start, slit_start


def sprite_rect_for(eye_boxes):
    """Sprite rectangle (sx, sy, sw, sh) covering every row that differs
    between full, half and closed.  The bottom `slit` rows are identical in
    all three states (closed slit = bottom of the eye art), so they stay in
    the background and are left out of the rectangle."""
    x0 = min(b[0] for b in eye_boxes)
    x1 = max(b[2] for b in eye_boxes)
    y0 = min(b[1] for b in eye_boxes)
    last_row = max(lid_rows(b)[1] - 1 for b in eye_boxes)
    assert all(lid_rows(b)[1] - 1 == last_row for b in eye_boxes)
    assert all(lid_rows(b)[0] == lid_rows(eye_boxes[0])[0] for b in eye_boxes)
    return x0, y0, x1 - x0 + 1, last_row - y0 + 1


def state_canvas(source: Image.Image, eye_boxes, state: str) -> Image.Image:
    """Visible 360x400 face for one state (the exact final framebuffer).

    full:   the reference canvas untouched (layout_F.png).
    half:   rows 46..126 of each eye that belong to the eye silhouette are
            covered with opaque NEAR_BLACK (upper lid down); rows 127..207
            keep the reference art (lower half + bottom).
    closed: rows 46..197 of each eye silhouette are covered with opaque
            NEAR_BLACK; rows 198..207 keep the reference art (bottom slit).
    Pixels outside the eye silhouettes (gap, corners, mouth, background)
    are identical to layout_F.png in every state.
    """
    if state == "full":
        return source.copy()
    out = source.copy()
    px = out.load()
    src_px = source.load()
    for box in eye_boxes:
        x0, y0, x1, y1 = box
        half_start, slit_start = lid_rows(box)
        if state == "half":
            cover_to = half_start
        elif state == "closed":
            cover_to = slit_start
        else:
            raise SystemExit(f"unknown eye state {state!r}")
        for y in range(y0, cover_to):
            for x in range(x0, x1 + 1):
                px[x, y] = NEAR_BLACK if rgb565(*src_px[x, y]) != 0 else (0, 0, 0)
    return out


def make_sprite(canvases, state: str, sprite_rect) -> bytes:
    """Complete opaque eye-silhouette sprite frame (robust rev8 format).

    Every pixel of the eye silhouette inside the rectangle is stored opaque
    (art for the visible parts, NEAR_BLACK 0x0001 for the covered parts), so
    each frame fully repaints the eyes no matter what was on screen before
    or whether the firmware restores the background under the widget.
    Pixels outside the eye silhouette (gap between the eyes, corners) are
    0x0000 - black in every state and in the background either way.
    """
    sx, sy, sw, sh = sprite_rect
    box = (sx, sy, sx + sw, sy + sh)
    bg_px = canvases["full"].crop(box).load()
    fg_px = canvases[state].crop(box).load()
    out = bytearray(sw * sh * 2)
    for y in range(sh):
        row = y * sw * 2
        for x in range(sw):
            bv = rgb565(*bg_px[x, y])
            fv = rgb565(*fg_px[x, y])
            if fv == 0:
                # 0x0000 is only allowed where the full-open background is
                # black too (outside the eye silhouette).
                if bv != 0:
                    raise SystemExit(
                        f"sprite state {state} would expose the background "
                        f"eye at ({x},{y}); use opaque NEAR_BLACK")
                continue
            # Store even when fv == bv: the silhouette must be fully opaque
            # so every frame is a complete repaint.
            i = row + x * 2
            out[i] = fv & 0xFF
            out[i + 1] = (fv >> 8) & 0xFF
    return bytes(out)


def build_header(bg_offset: int, sprite_rect, sprite_off: int) -> bytearray:
    hdr = bytearray(HEADER_SIZE)
    hdr[0x00:0x14] = DIAL_ID
    hdr[0x64:0x64 + len(THUMB_META)] = THUMB_META
    struct.pack_into(">HHHHBI", hdr, 0x7E, 0, 0, WF_W, WF_H, 1, bg_offset)
    sx, sy, sw, sh = sprite_rect
    struct.pack_into(">HHHHBI", hdr, SEC_ONES_OFFSET,
                     sx, sy, sw, sh, SPRITE_COUNT, sprite_off)
    return hdr


def build_face(input_path: Path, preview_dir: Path | None = None,
               previews: bool = True):
    source = load_canvas(input_path)
    eye_boxes, mouth_box = extract_layout(source)
    sprite_rect = sprite_rect_for(eye_boxes)
    sx, sy, sw, sh = sprite_rect
    print(f"source eyes: {eye_boxes}; mouth: {mouth_box}")
    print(f"sprite union: x={sx} y={sy} w={sw} h={sh} ({sw * sh} px/frame)")

    canvases = {state: state_canvas(source, eye_boxes, state)
                for state in DISTINCT_STATES}

    # Background = full-open face (layout_F.png untouched): it supplies the
    # mouth and the bottom slit rows (identical in all 3 states, outside the
    # sprite rectangle).  Thumbnail = the same full-open face at 252x280.
    background = canvases["full"]
    thumb = canvases["full"].resize((THUMB_W, THUMB_H), Image.Resampling.LANCZOS)
    thumb_raw = image_to_rgb565_le(thumb)
    bg_raw = image_to_rgb565_le(background)
    bg_offset = HEADER_SIZE + len(thumb_raw)  # 0x022BB0
    sprite_off = bg_offset + len(bg_raw)      # 0x0690B0

    sprites = [make_sprite(canvases, state, sprite_rect) for state in FRAME_PLAN]
    frame_size = sw * sh * 2
    assert all(len(s) == frame_size for s in sprites)
    sprite_raw = b"".join(sprites)

    hdr = build_header(bg_offset, sprite_rect, sprite_off)
    wf_bytes = bytes(hdr) + thumb_raw + bg_raw + sprite_raw
    expected = HEADER_SIZE + THUMB_W * THUMB_H * 2 + WF_W * WF_H * 2 + SPRITE_COUNT * frame_size
    assert len(wf_bytes) == expected, (len(wf_bytes), expected)

    if preview_dir is not None and previews:
        preview_dir.mkdir(parents=True, exist_ok=True)
        # Visible faces: the three complete pictures (full, half, closed).
        for s, im in canvases.items():
            im.save(preview_dir / f"preview_{s}.png")
        # Exactly the three distinct faces; the 10 stored slots are copies of
        # these three and are not previewed as separate faces.
        sheet = Image.new("RGB", (WF_W * len(DISTINCT_STATES), WF_H), (0, 0, 0))
        for i, s in enumerate(DISTINCT_STATES):
            sheet.paste(canvases[s], (i * WF_W, 0))
        sheet.save(preview_dir / "preview_states.png")

    return {
        "wf": wf_bytes,
        "sprite_rect": sprite_rect,
        "bg_offset": bg_offset,
        "sprite_off": sprite_off,
        "eye_boxes": eye_boxes,
        "mouth_box": mouth_box,
        "canvases": canvases,
        "source": source,
    }


def self_test(input_path: Path):
    res = build_face(input_path, preview_dir=None, previews=False)
    wf = res["wf"]
    sx, sy, sw, sh = res["sprite_rect"]
    bg_offset, sprite_off = res["bg_offset"], res["sprite_off"]
    eye_boxes, mouth_box = res["eye_boxes"], res["mouth_box"]
    canvases, source = res["canvases"], res["source"]

    # Header / offsets / exact size.
    assert wf[0:20] == DIAL_ID
    assert wf[20:0x64] == bytes(0x64 - 20)
    assert struct.unpack_from(">HHHHBI", wf, 0x7E) == (0, 0, WF_W, WF_H, 1, bg_offset)
    assert struct.unpack_from(">HHHHBI", wf, SEC_ONES_OFFSET) == (
        sx, sy, sw, sh, SPRITE_COUNT, sprite_off)
    assert wf[0x8B:0x1DB] == bytes(0x1DB - 0x8B)
    assert wf[0x1F5:0x470] == bytes(0x470 - 0x1F5)
    assert bg_offset == 0x22BB0 and sprite_off == 0x690B0
    frame_size = sw * sh * 2
    assert frame_size == 93328, frame_size
    assert len(wf) == sprite_off + SPRITE_COUNT * frame_size == 1363536, len(wf)
    assert len(wf) < 1_500_000, "revision 8 must stay below 1.5 MB"
    assert len(wf) < 1836336, "revision 8 must be smaller than revision 5"

    # Layout is the user's layout_F.png reference at native size/positions.
    assert source.size == (WF_W, WF_H)
    assert eye_boxes == EXPECTED_EYE_BOXES, eye_boxes
    assert mouth_box == EXPECTED_MOUTH_BOX, mouth_box
    for (x0, y0, x1, y1) in eye_boxes:
        assert (x1 - x0 + 1, y1 - y0 + 1) == (97, 162), (x0, y0, x1, y1)
    left, right = eye_boxes
    assert left[0] == 27 and WF_W - 1 - right[2] == 26  # as drawn in layout_F
    assert right[0] - left[2] - 1 == 113                # gap between eyes
    assert left[1] == right[1] == 46 and left[3] == right[3] == 207
    assert (sx, sy, sw, sh) == (27, 46, 307, 152), res["sprite_rect"]
    assert mouth_box[1] - left[3] - 1 == 78             # clear gap eyes -> mouth
    assert sh == 152 and sy + sh - 1 == 197             # bottom 10 rows left out

    # State canvases: full is layout_F.png untouched; half keeps the lower
    # half (81 rows) of each eye; closed keeps only the bottom 10-row slit.
    # Covered silhouette pixels are opaque NEAR_BLACK; everything outside
    # the eye boxes (mouth, gap, background) is identical to layout_F.png.
    assert image_to_rgb565_le(canvases["full"]) == image_to_rgb565_le(source)
    src_px = source.load()
    for box in eye_boxes:
        x0, y0, x1, y1 = box
        half_start, slit_start = lid_rows(box)
        assert (half_start, slit_start) == (127, 198), (half_start, slit_start)
        for s in DISTINCT_STATES:
            px = canvases[s].load()
            if s != "full":
                cover_to = half_start if s == "half" else slit_start
                for y in range(y0, cover_to):
                    for x in range(x0, x1 + 1):
                        want = NEAR_BLACK if rgb565(*src_px[x, y]) != 0 else (0, 0, 0)
                        assert px[x, y] == want, (s, x, y)
                keep_from = half_start if s == "half" else slit_start
                for y in range(keep_from, y1 + 1):
                    for x in range(x0, x1 + 1):
                        assert px[x, y] == src_px[x, y], (s, x, y)
    for s in DISTINCT_STATES:
        px = canvases[s].load()
        for y in range(WF_H):
            for x in range(WF_W):
                if not any(b[0] <= x <= b[2] and b[1] <= y <= b[3]
                           for b in eye_boxes):
                    assert px[x, y] == src_px[x, y], (s, x, y)

    # Frame checks: 10 digit slots hold the same 3-frame ping-pong loop
    # full -> half -> closed -> half -> full ... (closed at digits 2, 6).
    def frame_bytes(frame_idx):
        off = sprite_off + frame_idx * frame_size
        return wf[off:off + frame_size]

    def opaque_count(raw):
        vals = decode_rgb565_le(raw)
        return sum(1 for v in vals if v != 0)

    def white_count(vals):
        return sum(1 for v in vals if v > 0x7000)

    frames = [frame_bytes(i) for i in range(SPRITE_COUNT)]
    assert SPRITE_COUNT == 10 and len(FRAME_PLAN) == 10
    assert FRAME_PLAN == ["full", "half", "closed", "half"] * 2 + ["full", "half"]
    assert set(FRAME_PLAN) == set(DISTINCT_STATES) == {"full", "half", "closed"}
    assert [d for d, s in enumerate(FRAME_PLAN) if s == "closed"] == [2, 6]
    assert [d for d, s in enumerate(FRAME_PLAN) if s == "full"] == [0, 4, 8]
    # Slot bytes are exact copies of the 3 distinct frames.
    for digit, state in enumerate(FRAME_PLAN):
        assert frames[digit] == frames[DISTINCT_STATES.index(state)], digit
    distinct = {f for f in frames}
    assert len(distinct) == 3, len(distinct)

    # Robust complete-picture frames: every pixel of the eye silhouette
    # inside the sprite rectangle is opaque in EVERY frame (so each frame
    # fully repaints the eyes); 0x0000 appears only outside the silhouette
    # (gap/corners), where the background is black too.
    bg_raw = wf[bg_offset:bg_offset + WF_W * WF_H * 2]
    bg_vals = decode_rgb565_le(bg_raw)
    sil = []
    for yy in range(sh):
        for xx in range(sw):
            if bg_vals[(sy + yy) * WF_W + sx + xx] != 0:
                sil.append(yy * sw + xx)
    assert len(sil) == 27413, len(sil)
    for digit, raw in enumerate(frames):
        vals = decode_rgb565_le(raw)
        for idx in sil:
            assert vals[idx] != 0, (digit, idx)
        assert sum(1 for v in vals if v != 0) == len(sil), digit
    op = {s: opaque_count(frames[DISTINCT_STATES.index(s)]) for s in DISTINCT_STATES}
    assert op == {"full": 27413, "half": 27413, "closed": 27413}, op
    avg_opaque = sum(op[FRAME_PLAN[d]] for d in range(SPRITE_COUNT)) / SPRITE_COUNT
    assert avg_opaque == 27413, avg_opaque
    # Still much cheaper per tick than rev5 (70,304 opaque px, 140,608 B/frame).
    assert avg_opaque < 70304 and frame_size < 140608, (avg_opaque, frame_size)

    # Composite each slot over the background under BOTH firmware models:
    #   overwrite:  the sprite rectangle replaces the background (0x0000 =
    #               black), as if the firmware ignores transparency;
    #   transparent: 0x0000 leaves the background showing.
    # Both must produce the exact same visible picture, the matching state
    # canvas, and there must be exactly 3 distinct pictures.
    expected = {s: decode_rgb565_le(image_to_rgb565_le(canvases[s]))
                for s in DISTINCT_STATES}
    composites = []
    for digit in range(SPRITE_COUNT):
        fvals = decode_rgb565_le(frames[digit])
        comp_over = list(bg_vals)
        comp_trans = list(bg_vals)
        for yy in range(sh):
            dst = (sy + yy) * WF_W + sx
            src = yy * sw
            for xx in range(sw):
                v = fvals[src + xx]
                comp_over[dst + xx] = v
                if v != 0:
                    comp_trans[dst + xx] = v
        state = FRAME_PLAN[digit]
        assert comp_over == comp_trans, f"slot {digit} ({state}) differs by model"
        assert comp_over == expected[state], f"slot {digit} ({state}) composite mismatch"
        composites.append(tuple(comp_over))
    assert len(set(composites)) == 3, "visible faces must be exactly 3"
    visible_white = [white_count(composites[digit]) for digit in (0, 1, 2)]
    assert visible_white == [27793, 13939, 1210], visible_white
    for digit, state in enumerate(FRAME_PLAN):
        assert composites[digit] == composites[DISTINCT_STATES.index(state)]

    # Background itself must be the full-open face (layout_F.png).
    assert decode_rgb565_le(bg_raw) == expected["full"]

    # Third model - what rev7 showed on the watch: the sprite rectangle
    # replaces the previous picture and 0x0000 pixels are simply black
    # (no background redraw, 0x0000 not transparent).  Because every frame
    # paints its complete eye silhouette, even this model must produce the
    # right picture for every digit, including "half" right after "full".
    for start in range(SPRITE_COUNT):
        fb = list(bg_vals)
        order = [(start + step) % SPRITE_COUNT for step in range(SPRITE_COUNT)]
        for digit in order:
            fvals = decode_rgb565_le(frames[digit])
            for yy in range(sh):
                dst = (sy + yy) * WF_W + sx
                src = yy * sw
                fb[dst:dst + sw] = fvals[src:src + sw]
            assert fb == expected[FRAME_PLAN[digit]], (start, digit)

    print("self-test OK:")
    print(f"  size={len(wf)} B, bg=0x{bg_offset:X}, sprites=0x{sprite_off:X}, "
          f"frame={sw}x{sh} ({frame_size} B), {SPRITE_COUNT} slots / "
          f"{len(distinct)} distinct frames")
    print(f"  layout: eyes={eye_boxes}, mouth={mouth_box} (layout_F.png native)")
    print(f"  opaque pixels per distinct frame (of {sw * sh}): {op}")
    print(f"  average opaque pixels drawn per tick: {avg_opaque:.0f} "
          f"(revision 7: 6915, revision 5: {338 * 208})")
    print(f"  visible white (>0x7000) pixels full/half/closed: {visible_white}")
    print(f"  frame plan: {FRAME_PLAN}")


def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", nargs="?", type=Path,
                    default=here / "layout_F.png")
    ap.add_argument("-o", "--output", type=Path, default=here / "animated_face.bin")
    ap.add_argument("--preview-dir", type=Path, default=here)
    ap.add_argument("--no-previews", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if not args.input.exists():
        sys.exit(f"image not found: {args.input}")
    if args.self_test:
        self_test(args.input)
        return
    res = build_face(args.input, preview_dir=args.preview_dir,
                     previews=not args.no_previews)
    wf = res["wf"]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(wf)
    print(f"wrote {args.output} ({len(wf)} B)")
    print(f"  eye_boxes={res['eye_boxes']} mouth={res['mouth_box']} "
          f"sprite_rect={res['sprite_rect']} "
          f"bg=0x{res['bg_offset']:X} sprites=0x{res['sprite_off']:X}")


if __name__ == "__main__":
    main()
