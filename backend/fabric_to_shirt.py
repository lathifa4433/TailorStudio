"""
Fabric -> Shirt garment image generator (v2, long-sleeve dress shirt)
======================================================================
Takes a fabric texture and produces a flat-lay LONG-SLEEVE shirt image
made of that fabric, in the same style as the garment photos try-on
models are trained on (front view, plain background, sleeves angled
down along the body -- NOT a T-shape).

v2 changes (fixes the "poncho" result seen with CatVTON):
  * sleeves hang down at an angle instead of sticking out sideways
  * fabric pattern rotates to follow the sleeve direction
  * collar flaps, armhole seams, cuffs and a button placket are drawn
  * fold shading applied across body and sleeves

Same function name and signature as v1, so it is a drop-in replacement:
    fabric_to_shirt(fabric_path, out_path, size=(768, 1024))
"""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

LINE = (55, 55, 55)


def _pts(w, h):
    cx = w / 2
    P = lambda fx, fy: (cx + fx * w, fy * h)
    g = {
        "collar_l": P(-0.075, 0.075), "collar_r": P(0.075, 0.075),
        "notch": P(0.0, 0.135),
        "tip_l": P(-0.055, 0.195), "tip_r": P(0.055, 0.195),
        "sh_l": P(-0.235, 0.125), "sh_r": P(0.235, 0.125),
        "ua_l": P(-0.215, 0.315), "ua_r": P(0.215, 0.315),
        "hem_l": P(-0.225, 0.90), "hem_r": P(0.225, 0.90),
        "hem_ml": P(-0.11, 0.915), "hem_mr": P(0.11, 0.915),
        "hem_m": P(0.0, 0.92),
        "co_l": P(-0.435, 0.665), "co_r": P(0.435, 0.665),
        "ci_l": P(-0.345, 0.675), "ci_r": P(0.345, 0.675),
    }
    return g


def _lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def _tile(fabric, w, h):
    fabric = fabric.convert("RGB")
    fw, fh = fabric.size
    nx, ny = w // fw + 2, h // fh + 2
    big = Image.new("RGB", (fw * nx, fh * ny))
    for ty in range(ny):
        for tx in range(nx):
            big.paste(fabric, (tx * fw, ty * fh))
    return big.crop((0, 0, w, h))


def _rotated_tile(fabric, w, h, angle):
    big = _tile(fabric, int(w * 1.7), int(h * 1.7))
    rot = big.rotate(angle, resample=Image.BICUBIC)
    left = (rot.width - w) // 2
    top = (rot.height - h) // 2
    return rot.crop((left, top, left + w, top + h))


def _mask(w, h, polys, blur=0.0):
    m = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(m)
    for p in polys:
        d.polygon(p, fill=255)
    if blur:
        m = m.filter(ImageFilter.GaussianBlur(blur))
    return np.array(m).astype(np.float32) / 255.0


def _fold_shading(w, h, seed=3):
    rng = np.random.default_rng(seed)
    x = np.linspace(-1, 1, w)
    y = np.linspace(0, 1, h)
    xx, yy = np.meshgrid(x, y)
    shade = np.ones((h, w), dtype=np.float32)
    for _ in range(7):
        cx = rng.uniform(-0.8, 0.8)
        width = rng.uniform(0.05, 0.12)
        depth = rng.uniform(0.04, 0.10)
        shade -= depth * np.exp(-((xx - cx) ** 2) / (2 * width ** 2))
    shade += 0.06 * np.exp(-(xx ** 2) / (2 * 0.35 ** 2)) * np.exp(-((yy - 0.35) ** 2) / (2 * 0.3 ** 2))
    shade -= 0.05 * yy
    return np.clip(shade, 0.7, 1.1)


def fabric_to_shirt(fabric_path, out_path, size=(768, 1024)):
    w, h = size
    fabric = Image.open(fabric_path)
    g = _pts(w, h)

    body_poly = [g["collar_l"], g["notch"], g["collar_r"], g["sh_r"], g["ua_r"],
                 g["hem_r"], g["hem_mr"], g["hem_m"], g["hem_ml"], g["hem_l"],
                 g["ua_l"], g["sh_l"]]
    sleeve_r = [g["sh_r"], g["co_r"], g["ci_r"], g["ua_r"]]
    sleeve_l = [g["sh_l"], g["co_l"], g["ci_l"], g["ua_l"]]

    m_body = _mask(w, h, [body_poly])
    m_sr = _mask(w, h, [sleeve_r])
    m_sl = _mask(w, h, [sleeve_l])
    m_all = _mask(w, h, [body_poly, sleeve_r, sleeve_l], blur=0.8)

    # Fabric layers: body keeps the pattern upright, sleeves follow their axis
    dx = g["co_r"][0] - g["sh_r"][0]
    dy = g["co_r"][1] - g["sh_r"][1]
    theta = math.degrees(math.atan2(dx, dy))
    body_f = np.array(_tile(fabric, w, h)).astype(np.float32)
    sr_f = np.array(_rotated_tile(fabric, w, h, +theta)).astype(np.float32)
    sl_f = np.array(_rotated_tile(fabric, w, h, -theta)).astype(np.float32)

    fab = body_f.copy()
    fab = np.where((m_sr > 0.5)[..., None], sr_f * 0.93, fab)
    fab = np.where((m_sl > 0.5)[..., None], sl_f * 0.93, fab)

    fab = np.clip(fab * _fold_shading(w, h)[..., None], 0, 255)

    bg = np.full((h, w, 3), 255.0, dtype=np.float32)
    comp = fab * m_all[..., None] + bg * (1 - m_all[..., None])
    img = Image.fromarray(comp.astype(np.uint8))

    # ---- collar flaps (slightly darker so they read as a separate piece) ----
    flap_r = [g["notch"], g["collar_r"], g["tip_r"]]
    flap_l = [g["notch"], g["collar_l"], g["tip_l"]]
    m_flaps = _mask(w, h, [flap_r, flap_l], blur=0.6)
    arr = np.array(img).astype(np.float32)
    arr = arr * (1 - m_flaps[..., None] * 0.10)
    img = Image.fromarray(arr.astype(np.uint8))

    d = ImageDraw.Draw(img)
    for flap in (flap_r, flap_l):
        d.line(flap + [flap[0]], fill=LINE, width=2, joint="curve")

    # ---- outlines: body + sleeves ----
    for poly in (body_poly, sleeve_r, sleeve_l):
        d.line(poly + [poly[0]], fill=LINE, width=2, joint="curve")

    # ---- armhole seams ----
    d.line([g["sh_r"], g["ua_r"]], fill=LINE, width=2)
    d.line([g["sh_l"], g["ua_l"]], fill=LINE, width=2)

    # ---- cuffs ----
    t = 0.90
    for side in ("r", "l"):
        outer = _lerp(g["sh_" + side], g["co_" + side], t)
        inner = _lerp(g["ua_" + side], g["ci_" + side], t)
        band = [outer, g["co_" + side], g["ci_" + side], inner]
        mb = _mask(w, h, [band], blur=0.5)
        a = np.array(img).astype(np.float32)
        a = a * (1 - mb[..., None] * 0.10)
        img = Image.fromarray(a.astype(np.uint8))
        d = ImageDraw.Draw(img)
        d.line([outer, inner], fill=LINE, width=2)
        mid = _lerp(_lerp(outer, g["co_" + side], 0.5), _lerp(inner, g["ci_" + side], 0.5), 0.5)
        d.ellipse([mid[0] - 4, mid[1] - 4, mid[0] + 4, mid[1] + 4], fill=(235, 235, 235), outline=LINE)

    # ---- button placket ----
    cx = w / 2
    d.line([(cx, g["notch"][1]), (cx, g["hem_m"][1])], fill=LINE, width=1)
    d.line([(cx + 9, g["tip_r"][1]), (cx + 9, g["hem_mr"][1])], fill=(120, 120, 120), width=1)
    n_btn = 7
    for i in range(n_btn):
        by = 0.225 * h + i * ((0.86 - 0.225) * h / (n_btn - 1))
        d.ellipse([cx - 5, by - 5, cx + 5, by + 5], fill=(235, 235, 235), outline=LINE, width=1)

    img.save(out_path, quality=95)


if __name__ == "__main__":
    import sys
    f = sys.argv[1] if len(sys.argv) > 1 else "fabric_04_blue_check.jpg"
    o = sys.argv[2] if len(sys.argv) > 2 else "shirt_output.jpg"
    fabric_to_shirt(f, o)
    print(f"Saved shirt garment image to {o}")
