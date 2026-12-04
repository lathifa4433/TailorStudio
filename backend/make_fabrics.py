"""Generate a small default fabric library (8 swatches) as texture images.
Run once to populate /fabrics. Replace these with real shop photos later —
see README for how to swap in real fabric photography.
"""
import os
import random
import math
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(__file__), "..", "fabrics")
os.makedirs(OUT, exist_ok=True)
random.seed(7)

SIZE = 600

def add_weave_noise(img, strength=10):
    px = img.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            n = random.randint(-strength, strength)
            r, g, b = px[x, y][:3]
            px[x, y] = (max(0, min(255, r + n)),
                        max(0, min(255, g + n)),
                        max(0, min(255, b + n)))
    return img

def plain(color, name):
    img = Image.new("RGB", (SIZE, SIZE), color)
    img = add_weave_noise(img, 8)
    img = img.filter(ImageFilter.GaussianBlur(0.4))
    img.save(os.path.join(OUT, name))

def checked(bg, line, spacing, name):
    img = Image.new("RGB", (SIZE, SIZE), bg)
    d = ImageDraw.Draw(img)
    for x in range(0, SIZE, spacing):
        d.line([(x, 0), (x, SIZE)], fill=line, width=3)
    for y in range(0, SIZE, spacing):
        d.line([(0, y), (SIZE, y)], fill=line, width=3)
    img = add_weave_noise(img, 6)
    img.save(os.path.join(OUT, name))

def striped(bg, line, spacing, width, name, diagonal=False):
    img = Image.new("RGB", (SIZE, SIZE), bg)
    d = ImageDraw.Draw(img)
    if diagonal:
        for off in range(-SIZE, SIZE * 2, spacing):
            d.line([(off, 0), (off + SIZE, SIZE)], fill=line, width=width)
    else:
        for x in range(0, SIZE, spacing):
            d.rectangle([x, 0, x + width, SIZE], fill=line)
    img = add_weave_noise(img, 6)
    img.save(os.path.join(OUT, name))

def herringbone(bg, line, name):
    img = Image.new("RGB", (SIZE, SIZE), bg)
    d = ImageDraw.Draw(img)
    step = 14
    for y in range(0, SIZE, step * 2):
        for x in range(-step, SIZE, step * 2):
            d.line([(x, y), (x + step, y + step)], fill=line, width=3)
            d.line([(x + step, y), (x, y + step)], fill=line, width=3)
    img = add_weave_noise(img, 5)
    img = img.filter(ImageFilter.GaussianBlur(0.3))
    img.save(os.path.join(OUT, name))

# 8 defaults spanning solids, checks, stripes — typical starter shirt fabrics
plain((235, 235, 232), "fabric_01_white_cotton.jpg")
plain((32, 61, 92), "fabric_02_navy_cotton.jpg")
plain((122, 32, 38), "fabric_03_brick_red.jpg")
checked((240, 240, 236), (60, 90, 120), 40, "fabric_04_blue_check.jpg")
checked((246, 240, 225), (90, 40, 40), 34, "fabric_05_gingham.jpg")
striped((245, 245, 240), (40, 55, 90), 26, 4, "fabric_06_pinstripe.jpg")
striped((225, 232, 225), (60, 100, 80), 50, 10, "fabric_07_broad_stripe.jpg")
herringbone((210, 205, 190), (90, 82, 60), "fabric_08_herringbone_tweed.jpg")

print("Generated", len(os.listdir(OUT)), "fabric swatches in", OUT)
