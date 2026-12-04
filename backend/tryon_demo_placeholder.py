"""
Demo-level "try-on" — CPU only, no downloads, no GPU.

What it actually does (be honest about this with anyone reviewing the code):
  1. Detects the face with OpenCV's bundled Haar cascade.
  2. Estimates a torso box below/around the shoulders from the face box
     (a geometric guess, not real body segmentation).
  3. Softly masks that region (blurred oval) and blends the fabric
     texture into it using a "multiply"-style blend, so the customer's
     own lighting/shading/folds show through the new fabric colour and
     pattern rather than pasting a flat sticker.

This is enough to demo the full product flow (upload -> pick fabric ->
see a shirt-coloured preview) without any AI model. It is deliberately
NOT the final quality bar — see README.md "Swapping in the real AI
model" for wiring in IDM-VTON / CatVTON for a properly fitted,
photorealistic result.
"""
import cv2
import numpy as np


def _estimate_torso_box(img, face_box):
    fx, fy, fw, fh = face_box
    h, w = img.shape[:2]

    # Shoulders start a bit below the chin, and the torso is noticeably
    # wider than the face. These multipliers are rough heuristics tuned
    # for a roughly front-facing, chest-up-or-more photo.
    top = int(fy + fh * 1.15)
    bottom = int(min(h, fy + fh * 5.0))
    cx = fx + fw / 2
    half_w = fw * 1.6
    left = int(max(0, cx - half_w))
    right = int(min(w, cx + half_w))

    if bottom <= top:
        bottom = min(h, top + 1)
    return left, top, right, bottom


def _tileable_fabric(fabric, box_w, box_h):
    fh, fw = fabric.shape[:2]
    tiles_x = max(1, box_w // fw + 1)
    tiles_y = max(1, box_h // fh + 1)
    tiled = np.tile(fabric, (tiles_y, tiles_x, 1))
    return tiled[:box_h, :box_w]


def run_demo_tryon(photo_path: str, fabric_path: str, out_path: str) -> None:
    img = cv2.imread(photo_path)
    if img is None:
        raise ValueError("Could not read uploaded photo")
    fabric = cv2.imread(fabric_path)
    if fabric is None:
        raise ValueError("Could not read fabric image")

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    detector = cv2.CascadeClassifier(cascade_path)
    faces = detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))

    h, w = img.shape[:2]
    if len(faces) == 0:
        # No face found — fall back to a centred lower-frame box so the
        # demo still produces *something* rather than failing outright.
        left, top, right, bottom = int(w * 0.22), int(h * 0.35), int(w * 0.78), h
    else:
        face_box = max(faces, key=lambda f: f[2] * f[3])
        left, top, right, bottom = _estimate_torso_box(img, face_box)

    box_w, box_h = right - left, bottom - top
    if box_w <= 0 or box_h <= 0:
        raise ValueError("Could not estimate a shirt region on this photo")

    tiled_fabric = _tileable_fabric(fabric, box_w, box_h)

    # Soft-edged mask so the new fabric blends at the boundary instead of
    # showing a hard rectangle.
    mask = np.zeros((h, w), dtype=np.float32)
    cv2.ellipse(mask, ((left + right) // 2, (top + bottom) // 2),
                (box_w // 2 + 10, box_h // 2 + 10), 0, 0, 360, 1.0, -1)
    mask = cv2.GaussianBlur(mask, (31, 31), 0)

    region_gray = cv2.cvtColor(img[top:bottom, left:right], cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    shading = cv2.merge([region_gray, region_gray, region_gray])
    lit_fabric = (tiled_fabric.astype(np.float32) * (0.55 + 0.45 * shading)).clip(0, 255)

    result = img.copy().astype(np.float32)
    region_mask = mask[top:bottom, left:right][..., None]
    result[top:bottom, left:right] = (
        lit_fabric * region_mask + result[top:bottom, left:right] * (1 - region_mask)
    )

    cv2.imwrite(out_path, result.clip(0, 255).astype(np.uint8))
