#!/usr/bin/env python3
"""ASTRAL AGE — pilot episode generator.

Builds a 30-second vertical (720x1280) MP4, "One Minute of Star Magic":
an 80s New Age space-magic fantasy pilot. Every pixel and every sound is
generated procedurally in this file (numpy + PIL + ffmpeg): seeded nebula
skies, chrome geometry, glowing sigils, crystal spires, a hooded traveller
who opens the film and returns at the end, and a slow synth-pad score.

Usage:
    python3 make_video.py [output_dir]
    MAKEFUN_OUTPUT_DIR=/path/to/dir python3 make_video.py

Writes video.mp4 into the output dir and prints its path.
Deterministic: fixed seed everywhere; same inputs give the same frames.
"""

import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

SEED = 11
W, H = 720, 1280
FPS_IN = 12          # unique frames per second rendered
FPS_OUT = 24         # encoded frame rate (ffmpeg duplicates frames)
DURATION = 30        # seconds
N_SHOTS = 8
FRAMES_PER_SHOT = FPS_IN * DURATION // N_SHOTS   # 45
N_FRAMES = FPS_IN * DURATION                      # 360

FONT_SERIF_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
FONT_SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


# ---------------------------------------------------------------- helpers

def _rng(seed):
    return np.random.default_rng(seed)


def hexcol(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def nebula(palette, seed, n_blobs=16):
    """Soft airbrushed nebula sky: blurred colour blobs on a small canvas."""
    rng = _rng(seed)
    sw, sh = W // 4, H // 4
    base = Image.new("RGB", (sw, sh), hexcol(palette[0]))
    d = ImageDraw.Draw(base, "RGBA")
    for _ in range(n_blobs):
        x = rng.uniform(-sw * 0.1, sw * 1.1)
        y = rng.uniform(-sh * 0.1, sh * 1.1)
        rx = rng.uniform(sw * 0.18, sw * 0.55)
        ry = rng.uniform(sh * 0.08, sh * 0.32)
        col = hexcol(palette[int(rng.integers(1, len(palette)))])
        d.ellipse([x - rx, y - ry, x + rx, y + ry],
                  fill=col + (int(rng.integers(36, 110)),))
    base = base.filter(ImageFilter.GaussianBlur(16))
    base = base.resize((W, H), Image.BICUBIC)
    # deepen the top, warm the bottom
    grad = np.zeros((H, W, 3), dtype=np.float32)
    top = np.array([8, 8, 26], dtype=np.float32)
    bot = np.array([26, 10, 34], dtype=np.float32)
    t = np.linspace(0, 1, H)[:, None, None]
    grad = top * (1 - t) + bot * t
    arr = np.asarray(base).astype(np.float32)
    arr = np.clip(arr * 0.82 + grad * 0.35, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def add_stars(img, seed, count=240, bright=14):
    """Scatter stars (some with a soft glow) over an RGB image."""
    rng = _rng(seed)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cols = [(255, 255, 255), (200, 220, 255), (255, 230, 180), (255, 200, 220)]
    for _ in range(count):
        x = rng.uniform(0, W)
        y = rng.uniform(0, H)
        r = float(rng.uniform(0.6, 2.0))
        c = cols[int(rng.integers(0, len(cols)))]
        a = int(rng.integers(120, 255))
        d.ellipse([x - r, y - r, x + r, y + r], fill=c + (a,))
    for _ in range(bright):
        x = rng.uniform(0, W)
        y = rng.uniform(0, H)
        r = float(rng.uniform(2.2, 3.6))
        c = cols[int(rng.integers(0, len(cols)))]
        d.ellipse([x - r, y - r, x + r, y + r], fill=c + (235,))
        d.line([x - r * 3, y, x + r * 3, y], fill=c + (90,), width=1)
        d.line([x, y - r * 3, x, y + r * 3], fill=c + (90,), width=1)
    glow = layer.filter(ImageFilter.GaussianBlur(1.2))
    out = img.convert("RGBA")
    out.alpha_composite(glow)
    return out.convert("RGB")


def chrome_gradient(w, h, seed):
    """A brushed-metal vertical gradient with diagonal highlight bands."""
    rng = _rng(seed)
    yy = np.linspace(0, 1, h)[:, None]
    xx = np.linspace(0, 1, w)[None, :]
    top = np.array([238., 242., 252.])
    mid = np.array([168., 182., 214.])
    bot = np.array([74., 86., 130.])
    g = np.where(yy < 0.5,
                 top + (mid - top) * (yy * 2),
                 mid + (bot - mid) * ((yy - 0.5) * 2))
    g = np.repeat(g[:, None, :], w, axis=1)
    band = np.exp(-((xx * 0.6 + yy * 0.8 - 0.55) ** 2) / 0.008) * 95
    band2 = np.exp(-((xx * 0.6 + yy * 0.8 - 0.78) ** 2) / 0.02) * 45
    arr = np.clip(g + band[..., None] + band2[..., None], 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def chrome_polygon(points, size, seed, glow_color=(150, 200, 255)):
    """A chrome-filled polygon (triangle/tetrahedron face) as an RGBA layer."""
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    grad = chrome_gradient(size[0], size[1], seed)
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).polygon(points, fill=255)
    layer.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(layer)
    d.line(points + [points[0]], fill=(245, 250, 255, 230), width=4)
    # soft glow underneath
    glow = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).polygon(points, fill=glow_color + (70,))
    glow = glow.filter(ImageFilter.GaussianBlur(18))
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    out.alpha_composite(glow)
    out.alpha_composite(layer)
    return out


def sigil_layer(size, seed, color=(140, 240, 255), accent=(255, 220, 140)):
    """A glowing mandala sigil: rings, ticks, triangles, arcs, runes."""
    rng = _rng(seed)
    S = size
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = cy = S // 2
    R = S * 0.46
    rings = [(R, 6), (R * 0.80, 3), (R * 0.62, 2)]
    for r, wdt in rings:
        d.ellipse([cx - r, cy - r, cx + r, cy + r],
                  outline=color + (230,), width=wdt)
    for k in range(12):
        a = 2 * math.pi * k / 12
        x1 = cx + R * 0.84 * math.cos(a)
        y1 = cy + R * 0.84 * math.sin(a)
        x2 = cx + R * 0.97 * math.cos(a)
        y2 = cy + R * 0.97 * math.sin(a)
        d.line([x1, y1, x2, y2], fill=color + (220,), width=4)
    for k in range(8):
        a = 2 * math.pi * k / 8 + math.pi / 8
        px = cx + R * 0.71 * math.cos(a)
        py = cy + R * 0.71 * math.sin(a)
        s = S * 0.035
        d.polygon([(px, py - s), (px - s * 0.8, py + s * 0.7),
                   (px + s * 0.8, py + s * 0.7)],
                  fill=accent + (235,))
    for start in (10, 130, 250):
        d.arc([cx - R, cy - R, cx + R, cy + R], start, start + 42,
              fill=accent + (255,), width=10)
    for k in range(12):
        a = 2 * math.pi * k / 12 + 0.26
        x = cx + R * 0.62 * math.cos(a)
        y = cy + R * 0.62 * math.sin(a)
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=color + (220,))
    # rune-like glyphs on the inner ring
    for k in range(6):
        a = 2 * math.pi * k / 6 + 0.5
        gx = cx + R * 0.45 * math.cos(a)
        gy = cy + R * 0.45 * math.sin(a)
        ln = S * 0.05
        for _ in range(3):
            ang = rng.uniform(0, 2 * math.pi)
            d.line([gx, gy, gx + ln * math.cos(ang), gy + ln * math.sin(ang)],
                   fill=color + (200,), width=3)
            gx += ln * 0.4 * math.cos(ang)
            gy += ln * 0.4 * math.sin(ang)
    # centre four-point star
    s = S * 0.10
    d.polygon([(cx, cy - s), (cx + s * 0.22, cy - s * 0.22), (cx + s, cy),
               (cx + s * 0.22, cy + s * 0.22), (cx, cy + s),
               (cx - s * 0.22, cy + s * 0.22), (cx - s, cy),
               (cx - s * 0.22, cy - s * 0.22)], fill=accent + (255,))
    d.ellipse([cx - s * 0.28, cy - s * 0.28, cx + s * 0.28, cy + s * 0.28],
              fill=(255, 255, 255, 255))
    glow = layer.filter(ImageFilter.GaussianBlur(10))
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.alpha_composite(glow)
    out.alpha_composite(layer)
    return out


def planet_layer(d, seed):
    """A banded ringed planet, as an RGBA layer (square, planet centred)."""
    rng = _rng(seed)
    S = int(d * 2.0)
    cx = cy = S // 2
    r = d // 2
    yy = np.linspace(0, 1, S)[:, None]
    xx = np.linspace(0, 1, S)[None, :]
    # warm banded gradient: peach -> rose -> violet
    bands = (np.sin(yy * 22 + 0.6) * 0.5 + 0.5)
    top = np.array([255., 196., 140.])
    mid = np.array([226., 107., 140.])
    bot = np.array([122., 62., 150.])
    g = np.where(yy < 0.5, top + (mid - top) * (yy * 2),
                 mid + (bot - mid) * ((yy - 0.5) * 2))
    g = np.repeat(g[:, None, :], S, axis=1)
    g += (bands[..., None] - 0.5) * 36
    # terminator shadow on the right side
    shade = np.clip((xx - 0.42) * 2.4, 0, 1)[..., None]
    g = g * (1 - shade * 0.55)
    planet = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8), "RGB")
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    layer.paste(planet, (0, 0), mask)
    # ring: full ellipse, planet pasted over its top half, front arc redrawn
    ring = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rx, ry = int(r * 1.55), int(r * 0.42)
    rd.ellipse([cx - rx, cy - ry, cx + rx, cy + ry],
               outline=(255, 226, 170, 235), width=9)
    rd.ellipse([cx - rx, cy - ry, cx + rx, cy + ry],
               outline=(255, 255, 255, 90), width=3)
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.alpha_composite(ring)
    out.alpha_composite(layer)
    front = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    fd = ImageDraw.Draw(front)
    fd.arc([cx - rx, cy - ry, cx + rx, cy + ry], 0, 180,
           fill=(255, 226, 170, 255), width=9)
    out.alpha_composite(front)
    return out


def crystal_layer(w, h, seed, palette):
    """A row of glowing crystal spires."""
    rng = _rng(seed)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    n = 5
    for i in range(n):
        bx = w * (0.06 + 0.19 * i + rng.uniform(-0.03, 0.03))
        bw = rng.uniform(w * 0.07, w * 0.13)
        bh = rng.uniform(h * 0.55, h * 0.98)
        lean = rng.uniform(-w * 0.04, w * 0.04)
        top = (bx + lean, h - bh)
        left = (bx - bw / 2, h)
        right = (bx + bw / 2, h)
        col = hexcol(palette[int(rng.integers(0, len(palette)))])
        grad = chrome_gradient(int(bw) + 4, int(bh) + 4, seed + i * 7)
        shard = Image.new("RGBA", (int(bw) + 4, int(bh) + 4), (0, 0, 0, 0))
        m = Image.new("L", (int(bw) + 4, int(bh) + 4), 0)
        ImageDraw.Draw(m).polygon(
            [(2 + bw / 2 + lean, 2), (2, bh + 2), (bw + 2, bh + 2)], fill=255)
        shard.paste(grad, (0, 0), m)
        # tint the chrome toward crystal colour
        tint = Image.new("RGBA", shard.size, col + (110,))
        shard = Image.alpha_composite(shard, tint)
        layer.alpha_composite(shard, (int(bx - bw / 2 - 2), int(h - bh - 2)))
        d.line([top, left], fill=(255, 255, 255, 220), width=3)
        d.line([top, right], fill=(255, 255, 255, 120), width=2)
    glow = layer.filter(ImageFilter.GaussianBlur(6))
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.alpha_composite(glow)
    out.alpha_composite(layer)
    return out


def traveller_layer(scale=1.0, orb_glow=1.0):
    """The hooded traveller: dark cloak, pointed hood, glowing eyes,
    staff topped with a glowing orb. Same figure in shot 1 and shot 8.
    The canvas has generous padding so the orb glow never clips at an
    edge; the figure's top sits PAD px below the layer's top."""
    s = int(560 * scale)
    pad = int(100 * scale)
    wdt = int(360 * scale) + 2 * pad
    hgt = s + 2 * pad
    layer = Image.new("RGBA", (wdt, hgt), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = wdt // 2
    oy = pad
    ink = (10, 10, 22, 255)
    # cloak with a wavy hem
    hem_y = oy + s * 0.97
    pts = [(cx - s * 0.13, oy + s * 0.30), (cx + s * 0.13, oy + s * 0.30),
           (cx + s * 0.17, oy + s * 0.55), (cx + s * 0.24, hem_y - s * 0.02),
           (cx + s * 0.12, hem_y), (cx, hem_y - s * 0.025),
           (cx - s * 0.12, hem_y), (cx - s * 0.24, hem_y - s * 0.02),
           (cx - s * 0.17, oy + s * 0.55)]
    d.polygon(pts, fill=ink)
    # hood: pointed tip + rounded head
    d.polygon([(cx - s * 0.115, oy + s * 0.20), (cx + s * 0.115, oy + s * 0.20),
               (cx, oy + s * 0.015)], fill=ink)
    d.ellipse([cx - s * 0.115, oy + s * 0.10, cx + s * 0.115, oy + s * 0.30],
              fill=ink)
    # face shadow, slightly deeper, with two glowing eyes
    d.ellipse([cx - s * 0.075, oy + s * 0.155, cx + s * 0.075, oy + s * 0.27],
              fill=(4, 4, 12, 255))
    eye_y = oy + s * 0.205
    for dx in (-s * 0.032, s * 0.032):
        d.ellipse([cx + dx - 3, eye_y - 3, cx + dx + 3, eye_y + 3],
                  fill=(170, 240, 255, 255))
    # staff in the right hand, orb on top
    hx, hy = cx + s * 0.17, oy + s * 0.56
    tx, ty = cx + s * 0.24, oy + s * 0.10
    d.line([hx, hy, tx, ty], fill=ink, width=max(4, int(6 * scale)))
    d.line([hx, hy, tx, ty], fill=(120, 140, 190, 160), width=2)
    orb_r = int(s * 0.045 * orb_glow)
    glow = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([tx - orb_r * 3, ty - orb_r * 3, tx + orb_r * 3, ty + orb_r * 3],
               fill=(255, 214, 130, 110))
    glow = glow.filter(ImageFilter.GaussianBlur(10))
    layer = Image.alpha_composite(glow, layer)
    d = ImageDraw.Draw(layer)
    d.ellipse([tx - orb_r, ty - orb_r, tx + orb_r, ty + orb_r],
              fill=(255, 226, 150, 255))
    d.ellipse([tx - orb_r * 0.45, ty - orb_r * 0.45,
               tx + orb_r * 0.45, ty + orb_r * 0.45],
              fill=(255, 255, 255, 255))
    # cyan rim light down the left edge of the cloak
    d.line([(cx - s * 0.13, oy + s * 0.30), (cx - s * 0.17, oy + s * 0.55),
            (cx - s * 0.24, hem_y - s * 0.02)],
           fill=(140, 210, 255, 150), width=3)
    return layer


def traveller_pad(scale):
    """Top padding inside a traveller layer of the given scale."""
    return int(100 * scale)


def ridge_layer(seed, palette):
    """A dark chrome ridge / horizon for the traveller to stand on."""
    rng = _rng(seed)
    layer = Image.new("RGBA", (W, 320), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    pts = [(0, 320)]
    x = 0
    while x < W:
        pts.append((x, int(rng.uniform(60, 170))))
        x += int(rng.uniform(90, 200))
    pts += [(W, 320)]
    d.polygon(pts, fill=(16, 14, 34, 255))
    # chrome edge along the ridge line
    edge = pts[1:-1]
    d.line(edge, fill=(190, 210, 255, 170), width=3)
    d.line(edge, fill=(255, 180, 220, 90), width=1)
    return layer


def starburst_layer(size, seed):
    """A bright 12-ray starburst."""
    S = size
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = cy = S // 2
    for k in range(12):
        a = 2 * math.pi * k / 12
        ln = S * (0.48 if k % 3 == 0 else 0.34)
        wd = S * (0.018 if k % 3 == 0 else 0.010)
        ex = cx + ln * math.cos(a)
        ey = cy + ln * math.sin(a)
        px = -math.sin(a) * wd
        py = math.cos(a) * wd
        d.polygon([(cx + px, cy + py), (ex, ey), (cx - px, cy - py)],
                  fill=(255, 240, 200, 200))
    d.ellipse([cx - S * 0.09, cy - S * 0.09, cx + S * 0.09, cy + S * 0.09],
              fill=(255, 255, 255, 255))
    glow = layer.filter(ImageFilter.GaussianBlur(14))
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.alpha_composite(glow)
    out.alpha_composite(layer)
    return out


def vignette():
    yy, xx = np.mgrid[0:H, 0:W]
    dx = (xx - W / 2) / (W / 2)
    dy = (yy - H / 2) / (H / 2)
    r = np.sqrt(dx ** 2 + dy ** 2)
    a = np.clip((r - 0.62) * 1.15, 0, 0.42) * 255
    arr = np.zeros((H, W, 4), dtype=np.uint8)
    arr[..., 3] = a.astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def zoom_crop(img, scale, cx_frac=0.5, cy_frac=0.5):
    cw, ch = int(W / scale), int(H / scale)
    cx, cy = int(W * cx_frac), int(H * cy_frac)
    x0 = max(0, min(W - cw, cx - cw // 2))
    y0 = max(0, min(H - ch, cy - ch // 2))
    return img.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BICUBIC)


def paste_center(frame, layer, cx, cy, angle=0.0, scale=1.0):
    if scale != 1.0:
        nw = max(2, int(layer.width * scale))
        nh = max(2, int(layer.height * scale))
        layer = layer.resize((nw, nh), Image.BICUBIC)
    if angle:
        layer = layer.rotate(angle, resample=Image.BICUBIC, expand=False)
    frame.paste(layer, (int(cx - layer.width / 2), int(cy - layer.height / 2)),
                layer)

# ---------------------------------------------------------------- shots

def aurora_overlay(frame_idx, seed):
    """Three slow wavy aurora bands; phase drifts with the frame index."""
    rng = _rng(seed)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cols = [(80, 255, 210, 56), (200, 120, 255, 48), (255, 120, 200, 42)]
    for b, col in enumerate(cols):
        y0 = 260 + b * 190 + rng.uniform(-30, 30)
        amp = rng.uniform(40, 90)
        lam = rng.uniform(420, 700)
        phase = frame_idx * 0.045 + b * 1.4
        pts = []
        for x in range(0, W + 24, 24):
            y = y0 + amp * math.sin(2 * math.pi * x / lam + phase)
            pts.append((x, y))
        d.line(pts, fill=col, width=90, joint="curve")
    return layer.filter(ImageFilter.GaussianBlur(10))


def sparkles(frame, frame_idx, seed, count=10):
    rng = _rng(seed + frame_idx * 131)
    d = ImageDraw.Draw(frame, "RGBA")
    for _ in range(count):
        x = rng.uniform(20, W - 20)
        y = rng.uniform(20, H - 20)
        r = rng.uniform(2.0, 5.0)
        tw = 0.5 + 0.5 * math.sin(frame_idx * 0.35 + rng.uniform(0, 6.28))
        a = int(90 + 150 * tw)
        c = (255, 255, 255, a)
        d.line([x - r * 2.4, y, x + r * 2.4, y], fill=c, width=1)
        d.line([x, y - r * 2.4, x, y + r * 2.4], fill=c, width=1)
        d.ellipse([x - r * 0.5, y - r * 0.5, x + r * 0.5, y + r * 0.5],
                  fill=c)


def build_shots():
    """Return a list of 8 shot dicts: base image + animated overlays."""
    trav = traveller_layer(1.0)
    trav_small = traveller_layer(0.55)
    trav_big = traveller_layer(1.05)
    sig = sigil_layer(640, SEED + 5)
    sig_small = sigil_layer(300, SEED + 6, color=(255, 220, 140),
                            accent=(140, 240, 255))
    planet = planet_layer(560, SEED + 9)
    planet_small = planet_layer(460, SEED + 10)
    ridge = ridge_layer(SEED + 12, ["#141233"])
    tetra = chrome_polygon([(210, 40), (40, 380), (380, 380)], (420, 420),
                           SEED + 15)
    octa = chrome_polygon([(80, 10), (150, 80), (80, 150), (10, 80)],
                          (160, 160), SEED + 16)
    shards = [chrome_polygon([(60, 10), (15, 130), (105, 130)], (120, 140),
                             SEED + 20 + i) for i in range(3)]
    burst = starburst_layer(520, SEED + 25)
    crystals = crystal_layer(W, 460, SEED + 30,
                             ["#7fffd4", "#b28cff", "#ff9ecf"])

    def base(palette, seed, stars=240):
        img = nebula(palette, seed)
        img = add_stars(img, seed + 1, count=stars)
        return img

    p1 = ["#141233", "#4b2a85", "#a83d7a", "#e56b8c"]
    p2 = ["#0a1030", "#1b2a6b", "#3a6ea5", "#7fd4ff"]
    p3 = ["#06202a", "#0e4a4a", "#1a8a7a", "#7fffd4"]
    p4 = ["#1a0b2e", "#5b1a6e", "#b03a8c", "#ff9ecf"]
    p5 = ["#0a142e", "#123a5c", "#2a6a8c", "#7fd4c8"]
    p6 = ["#0d0a24", "#2a1a5e", "#6a2a8c", "#ff7a5c"]

    shots = []

    # Shot 1 — THE TRAVELLER: ridge, ringed planet, traveller, small sigil.
    b = base(p1, SEED + 101)
    b.paste(planet, (-120, 620), planet)
    b.paste(ridge, (0, H - 320), ridge)
    b.paste(trav, (360 - trav.width // 2, 640 - traveller_pad(1.0)), trav)
    shots.append({"base": b, "zoom": (1.00, 1.07), "cy": 0.52,
                  "overlays": [(sig_small, 360, 250, -6, 0.35, 1.0)]})

    # Shot 2 — CHROME GEOMETRY: floating tetrahedron + octahedron.
    b = base(p2, SEED + 102, stars=300)
    shots.append({"base": b, "zoom": (1.00, 1.05), "cy": 0.5,
                  "overlays": [(tetra, 360, 620, -10, 0.45, 1.0),
                               (octa, 560, 300, 20, -0.9, 1.0),
                               (sig_small, 150, 1080, 0, 0.2, 0.8)]})

    # Shot 3 — THE SIGIL: giant rotating mandala over crystal spires.
    b = base(p3, SEED + 103)
    b.paste(crystals, (0, H - 460), crystals)
    shots.append({"base": b, "zoom": (1.06, 1.00), "cy": 0.48,
                  "overlays": [(sig, 360, 560, 0, 0.4, 1.0)]})

    # Shot 4 — THE PORTAL: glowing arch, traveller walking toward it.
    b = base(p4, SEED + 104)
    d = ImageDraw.Draw(b, "RGBA")
    d.ellipse([240, 330, 480, 930], fill=(255, 150, 220, 32))
    d.ellipse([262, 380, 458, 880], fill=(255, 220, 245, 70))
    for wdt, alpha in ((16, 255), (5, 200)):
        d.arc([240, 330, 480, 930], 180, 360, fill=(255, 230, 170, alpha),
              width=wdt)
    d.line([240, 630, 240, 930], fill=(255, 230, 170, 255), width=16)
    d.line([480, 630, 480, 930], fill=(255, 230, 170, 255), width=16)
    b = b.filter(ImageFilter.GaussianBlur(0.4))
    b.paste(ridge, (0, H - 320), ridge)
    trav_mid = traveller_layer(0.65)
    b.paste(trav_mid, (360 - trav_mid.width // 2, 860 - traveller_pad(0.65)),
            trav_mid)
    shots.append({"base": b, "zoom": (1.00, 1.06), "cy": 0.55,
                  "overlays": [(shards[0], 170, 420, 10, 0.8, 1.0),
                               (shards[1], 560, 380, -15, -0.7, 0.9),
                               (shards[2], 520, 900, 30, 0.6, 0.8)]})

    # Shot 5 — CRYSTAL SPIRES under aurora bands.
    b = base(p5, SEED + 105)
    b.paste(crystals, (0, H - 460), crystals)
    b.paste(ridge, (0, H - 320), ridge)
    b.paste(trav_small, (500 - trav_small.width // 2,
                         860 - traveller_pad(0.55)), trav_small)
    shots.append({"base": b, "zoom": (1.00, 1.04), "cy": 0.5,
                  "aurora": True,
                  "overlays": []})

    # Shot 6 — ECLIPSE SIGIL: ringed planet, orbiting glyph lights.
    b = base(p6, SEED + 106, stars=280)
    burst_small = starburst_layer(300, SEED + 26)
    b.paste(burst_small, (360 - 150, 180), burst_small)
    shots.append({"base": b, "zoom": (1.00, 1.05), "cy": 0.46,
                  "overlays": [(planet_small, 360, 640, 0, 0, 1.0),
                               (sig_small, 360, 640, 0, -0.5, 1.15)]})

    # Shot 7 — THE REACH: traveller reaching for a starburst.
    b = base(p1, SEED + 107)
    b.paste(ridge, (0, H - 320), ridge)
    b.paste(trav_big, (360 - trav_big.width // 2, 600 - traveller_pad(1.05)),
            trav_big)
    shots.append({"base": b, "zoom": (1.00, 1.07), "cy": 0.5,
                  "overlays": [(burst, 360, 300, 0, 0.25, 1.0),
                               (sig_small, 130, 1060, 0, 0.3, 0.7)]})

    # Shot 8 — REMEMBERED: the traveller again, orb aloft, title card.
    b = base(p1, SEED + 108)
    b.paste(planet, (-120, 620), planet)
    b.paste(ridge, (0, H - 320), ridge)
    b.paste(trav, (360 - trav.width // 2, 640 - traveller_pad(1.0)), trav)
    title = Image.new("RGBA", (W, 260), (0, 0, 0, 0))
    td = ImageDraw.Draw(title)
    word = "ASTRAL AGE"
    # letterspaced title, centred; shrink until it fits with margin
    size = 62
    while size > 28:
        f_title = ImageFont.truetype(FONT_SERIF_BOLD, size)
        widths = [td.textlength(ch, font=f_title) for ch in word]
        total = sum(widths) + 10 * (len(word) - 1)
        if total <= W - 70:
            break
        size -= 4
    f_sub = ImageFont.truetype(FONT_SANS, 27)
    x = (W - total) / 2
    y = 8
    glow_t = Image.new("RGBA", title.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow_t)
    gx = x
    for ch, wd in zip(word, widths):
        gd.text((gx, y), ch, font=f_title, fill=(255, 200, 110, 255))
        gx += wd + 10
    glow_t = glow_t.filter(ImageFilter.GaussianBlur(7))
    title.alpha_composite(glow_t)
    x = (W - total) / 2
    for ch, wd in zip(word, widths):
        td.text((x, y), ch, font=f_title, fill=(255, 233, 168, 255))
        x += wd + 10
    sub = "A NEW AGE OF STAR MAGIC"
    sw = td.textlength(sub, font=f_sub)
    td.text(((W - sw) / 2, 128), sub, font=f_sub, fill=(210, 225, 255, 235))
    b.paste(title, (0, 1010), title)
    shots.append({"base": b, "zoom": (1.05, 1.00), "cy": 0.52,
                  "overlays": [(sig_small, 360, 250, 6, -0.35, 1.1)]})

    return shots


# ---------------------------------------------------------------- audio

def synth_audio(path):
    """Slow synth pads: four chords, detuned sines, sparkle arpeggio."""
    sr = 44100
    t = np.arange(DURATION * sr, dtype=np.float64) / sr
    chords = [
        [110.00, 130.81, 164.81, 196.00, 246.94],   # Am9
        [87.31, 110.00, 130.81, 164.81],           # Fmaj7
        [130.81, 164.81, 196.00, 246.94],          # Cmaj7
        [98.00, 123.47, 146.83, 164.81],           # Em7 / G6
    ]
    mix = np.zeros_like(t)
    slot = DURATION / len(chords)
    for i, freqs in enumerate(chords):
        start = i * slot
        seg_len = int((slot + 1.6) * sr)
        st = np.arange(seg_len, dtype=np.float64) / sr
        seg = np.zeros(seg_len)
        for f in freqs:
            seg += np.sin(2 * np.pi * f * st)
            seg += 0.6 * np.sin(2 * np.pi * f * 1.003 * st)
            seg += 0.25 * np.sin(2 * np.pi * f * 3.0 * st)
        seg /= len(freqs)
        # slow attack, slow release over the overlap
        att = np.clip(st / 1.6, 0, 1)
        rel = np.clip((seg_len / sr - st) / 1.6, 0, 1)
        env = np.minimum(att, rel) ** 1.5
        seg *= env
        # low drone on the chord root
        seg += 0.35 * np.sin(2 * np.pi * freqs[0] / 2 * st) * env
        off = int(start * sr)
        end = min(len(t), off + seg_len)
        mix[off:end] += seg[:end - off]
    # slow tremolo, 0.08 Hz
    mix *= 1.0 - 0.10 + 0.10 * np.sin(2 * np.pi * 0.08 * t)
    # sparkle arpeggio: quiet high pentatonic notes, alternating pan
    rng = _rng(SEED + 77)
    scale = [440.00, 523.25, 587.33, 659.25, 783.99, 880.00]
    left = np.zeros_like(t)
    right = np.zeros_like(t)
    step = 0.45
    k = 0
    while k * step < DURATION - 0.4:
        f = scale[int(rng.integers(0, len(scale)))]
        s0 = int(k * step * sr)
        ln = int(0.38 * sr)
        tt = np.arange(ln, dtype=np.float64) / sr
        note = 0.05 * np.sin(2 * np.pi * f * tt) * np.exp(-tt * 7)
        if k % 2 == 0:
            left[s0:s0 + ln] += note
        else:
            right[s0:s0 + ln] += note
        k += 1
    peak = max(np.max(np.abs(mix)), 1e-6)
    mix = mix / peak * 0.55
    stereo = np.stack([mix + left, mix + right], axis=1)
    pcm = np.clip(stereo * 32767, -32768, 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


# ---------------------------------------------------------------- render

def render_frames(shots, vig, proc):
    """Stream raw RGB frames into ffmpeg's stdin."""
    for s_idx, shot in enumerate(shots):
        base = shot["base"]
        z0, z1 = shot["zoom"]
        cy_frac = shot.get("cy", 0.5)
        for f in range(FRAMES_PER_SHOT):
            u = f / max(1, FRAMES_PER_SHOT - 1)
            scale = z0 + (z1 - z0) * u
            frame = zoom_crop(base, scale, 0.5, cy_frac).convert("RGBA")
            if shot.get("aurora"):
                frame.alpha_composite(
                    aurora_overlay(s_idx * FRAMES_PER_SHOT + f, SEED + 40))
            for layer, cx, cy, a0, speed, sc in shot["overlays"]:
                paste_center(frame, layer, cx, cy,
                             angle=a0 + speed * f, scale=sc)
            sparkles(frame, s_idx * FRAMES_PER_SHOT + f, SEED + 50)
            frame.alpha_composite(vig)
            proc.stdin.write(frame.convert("RGB").tobytes())
    proc.stdin.close()


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if len(sys.argv) > 1:
        out_dir = sys.argv[1]
    if not out_dir:
        out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "video.mp4")
    audio_path = os.path.join(out_dir, "audio.wav")

    shots = build_shots()
    vig = vignette()
    synth_audio(audio_path)

    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS_IN), "-i", "pipe:0",
        "-i", audio_path,
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p", "-r", str(FPS_OUT), "-threads", "1",
        "-c:a", "aac", "-b:a", "128k",
        "-shortest", "-movflags", "+faststart",
        "-metadata", "creation_time=2026-01-01T00:00:00Z",
        "-metadata", "title=Astral Age - One Minute of Star Magic",
        out_path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    try:
        render_frames(shots, vig, proc)
    except BrokenPipeError:
        pass
    rc = proc.wait()
    if rc != 0:
        sys.stderr.write("ffmpeg failed with exit code %d\n" % rc)
        sys.exit(1)
    os.remove(audio_path)
    print(out_path)


if __name__ == "__main__":
    main()
