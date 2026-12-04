"""
Fabric -> Shirt garment image generator
=========================================
Takes a fabric texture (a flat swatch photo, like the ones in /fabrics)
and produces a flat-lay shirt image made of that fabric — collar,
sleeves, body, button placket, with basic shading so it doesn't look
like a flat sticker.

This is Step 4 in the roadmap: CatVTON needs a *garment image* (a photo-
like image of an actual shirt) as input, not a fabric swatch. This
script is the "missing piece" that bridges fabric -> garment image,
which then feeds into CatVTON as its "cloth" input.

Output style matches standard flat-lay garment photography (plain
background, symmetric front view) — the same format used by VITON-HD /
DressCode garment images, which is what CatVTON expects.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def _shirt_polygon(w, h):
    """Front-view flat-lay shirt outline, as fractions of canvas size.
    Collar notch at top, shoulders, sleeves out to the sides, tapered
    body down to a straight hem. Symmetric left/right.
    """
    cx = w / 2
    pts = [
        (cx - 0.06 * w, 0.12 * h),   # left collar point
        (cx, 0.17 * h),               # collar notch (center, dips down)
        (cx + 0.06 * w, 0.12 * h),   # right collar point
        (cx + 0.20 * w, 0.16 * h),   # right shoulder
        (cx + 0.46 * w, 0.20 * h),   # right sleeve top
        (cx + 0.49 * w, 0.38 * h),   # right sleeve cuff outer
        (cx + 0.40 * w, 0.40 * h),   # right sleeve cuff inner
        (cx + 0.30 * w, 0.30 * h),   # right underarm
        (cx + 0.30 * w, 0.86 * h),   # right hem
        (cx - 0.30 * w, 0.86 * h),   # left hem
        (cx - 0.30 * w, 0.30 * h),   # left underarm
        (cx - 0.40 * w, 0.40 * h),   # left sleeve cuff inner
        (cx - 0.49 * w, 0.38 * h),   # left sleeve cuff outer
        (cx - 0.46 * w, 0.20 * h),   # left sleeve top
        (cx - 0.20 * w, 0.16 * h),   # left shoulder
    ]
    return pts


def _tileable(fabric: Image.Image, w, h) -> np.ndarray:
    fabric = fabric.convert("RGB")
    fw, fh = fabric.size
    tiles_x = w // fw + 2
    tiles_y = h // fh + 2
    tiled = Image.new("RGB", (fw * tiles_x, fh * tiles_y))
    for ty in range(tiles_y):
        for tx in range(tiles_x):
            tiled.paste(fabric, (tx * fw, ty * fh))
    return np.array(tiled.crop((0, 0, w, h)))


def _fold_shading(w, h, seed=0) -> np.ndarray:
    """Soft vertical folds + a center highlight, so the shirt reads as
    3D fabric rather than a flat-printed cutout. Pure numpy, no model.
    """
    rng = np.random.default_rng(seed)
    x = np.linspace(-1, 1, w)
    y = np.linspace(0, 1, h)
    xx, yy = np.meshgrid(x, y)

    # a few soft vertical fold bands
    shade = np.ones((h, w), dtype=np.float32)
    for _ in range(6):
        cx = rng.uniform(-0.9, 0.9)
        width = rng.uniform(0.06, 0.14)
        depth = rng.uniform(0.06, 0.14)
        shade -= depth * np.exp(-((xx - cx) ** 2) / (2 * width ** 2))

    # gentle center highlight (chest catches more light)
    shade += 0.08 * np.exp(-((xx) ** 2) / (2 * 0.35 ** 2)) * np.exp(-((yy - 0.35) ** 2) / (2 * 0.3 ** 2))

    # subtle overall top-to-bottom falloff
    shade -= 0.05 * yy

    return np.clip(shade, 0.6, 1.15)


def fabric_to_shirt(fabric_path: str, out_path: str, size=(768, 1024)):
    w, h = size
    fabric = Image.open(fabric_path)

    # 1. Build the shirt silhouette mask
    mask_img = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask_img)
    poly = _shirt_polygon(w, h)
    draw.polygon(poly, fill=255)
    mask = np.array(mask_img).astype(np.float32) / 255.0
    mask_soft = np.array(mask_img.filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32) / 255.0

    # 2. Tile the fabric texture across the canvas
    tiled = _tileable(fabric, w, h).astype(np.float32)

    # 3. Apply fold/lighting shading so it isn't flat
    shade = _fold_shading(w, h)[..., None]
    shaded_fabric = np.clip(tiled * shade, 0, 255)

    # 4. Composite onto a plain background using the shirt mask
    bg = np.full((h, w, 3), 255.0, dtype=np.float32)  # plain white, like flat-lay product photos
    m = mask_soft[..., None]
    result = shaded_fabric * m + bg * (1 - m)

    # 5. Draw simple construction lines: collar edge, placket, side seams
    out_img = Image.fromarray(result.astype(np.uint8))
    line_draw = ImageDraw.Draw(out_img)
    cx = w / 2
    # button placket (center vertical line)
    line_draw.line([(cx, 0.19 * h), (cx, 0.84 * h)], fill=(0, 0, 0), width=1)
    # a few buttons
    for i in range(6):
        by = 0.24 * h + i * (0.55 * h / 5)
        line_draw.ellipse([cx - 3, by - 3, cx + 3, by + 3], outline=(40, 40, 40), width=1)
    # collar outline (darker edge so it reads as a collar, not just a mask edge)
    collar_pts = [poly[0], poly[1], poly[2], poly[3], poly[13], poly[14]]
    line_draw.line(collar_pts + [collar_pts[0]], fill=(30, 30, 30), width=2)

    # 6. Outline the whole silhouette softly (garment edge definition)
    edge = mask_img.filter(ImageFilter.FIND_EDGES)
    edge_arr = np.array(edge).astype(np.float32) / 255.0
    out_arr = np.array(out_img).astype(np.float32)
    out_arr -= (edge_arr[..., None] * 40)
    out_arr = np.clip(out_arr, 0, 255)

    Image.fromarray(out_arr.astype(np.uint8)).save(out_path, quality=95)


if __name__ == "__main__":
    import sys
    fabric_path = sys.argv[1] if len(sys.argv) > 1 else "fabric_04_blue_check.jpg"
    out_path = sys.argv[2] if len(sys.argv) > 2 else "shirt_output.jpg"
    fabric_to_shirt(fabric_path, out_path)
    print(f"Saved shirt garment image to {out_path}")
