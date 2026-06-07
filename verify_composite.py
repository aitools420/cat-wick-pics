#!/usr/bin/env python3
"""Replicate the canvas composition from index.html to verify cat placement,
the downward drag limit, and the 'hanging from the top' look as ground truth."""
from PIL import Image, ImageDraw
import os
HERE = os.path.dirname(__file__)
CATS = [Image.open(os.path.join(HERE, "cats", f"cat{i}.png")).convert("RGBA") for i in range(1, 7)]

MAX_W, MAX_H = 460, 540
S = 2  # render scale for clarity

def make_photo(w, h, label):
    im = Image.new("RGB", (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            px[x, y] = (int(40 + 120 * x / w), int(90 + 110 * y / h), int(170 - 90 * x / w))
    d = ImageDraw.Draw(im)
    d.rectangle([0, int(h * 0.62), w, h], fill=(60, 120, 60))      # "ground"
    d.ellipse([int(w * 0.7), int(h * 0.08), int(w * 0.86), int(h * 0.24)], fill=(255, 235, 120))  # sun
    d.text((12, 12), label, fill=(255, 255, 255))
    return im

def fit_view(ar):
    if ar >= 1:
        vw, vh = MAX_W, round(MAX_W / ar)
    else:
        vh, vw = MAX_H, round(MAX_H * ar)
    if vh > MAX_H: vh, vw = MAX_H, round(MAX_H * ar)
    if vw > MAX_W: vw, vh = MAX_W, round(MAX_W / ar)
    return vw, vh

def compose(photo, cat, cat_zoom=100, cat_y_frac=-0.18, img_zoom=100):
    ar = photo.width / photo.height
    vw, vh = fit_view(ar)
    W, H = vw * S, vh * S
    canvas = Image.new("RGBA", (W, H), (14, 15, 20, 255))
    # photo cover-fit
    z = img_zoom / 100
    dw, dh = int(vw * z * S), int(vh * z * S)
    canvas.alpha_composite(photo.convert("RGBA").resize((dw, dh)), ((W - dw) // 2, (H - dh) // 2))
    # cat
    cw = vw * 0.55 * (cat_zoom / 100)
    car = cat.width / cat.height
    ch = cw / car
    catX = (vw - cw) / 2
    catY = cat_y_frac * ch
    cat_r = cat.resize((max(1, int(cw * S)), max(1, int(ch * S)))).rotate(180)
    canvas.alpha_composite(cat_r, (int(catX * S), int(catY * S)))
    return canvas

def label_strip(imgs, titles, pad=10):
    h = max(i.height for i in imgs)
    w = sum(i.width for i in imgs) + pad * (len(imgs) + 1)
    sheet = Image.new("RGBA", (w, h + 26 + pad), (28, 30, 38, 255))
    d = ImageDraw.Draw(sheet)
    x = pad
    for im, t in zip(imgs, titles):
        sheet.alpha_composite(im, (x, 26))
        d.text((x, 6), t, fill=(180, 230, 180))
        x += im.width + pad
    return sheet

land = make_photo(1200, 800, "LANDSCAPE 1200x800")
port = make_photo(720, 1100, "PORTRAIT 720x1100")

# Row 1: all 6 cats at default placement over the landscape photo
row1 = label_strip([compose(land, c) for c in CATS], [f"cat{i+1} default" for i in range(6)])
# Row 2: cat1 across the vertical range (retracted -> default -> DOWN LIMIT) + zoom + portrait
row2 = label_strip(
    [compose(land, CATS[0], cat_y_frac=-0.7),
     compose(land, CATS[0], cat_y_frac=-0.18),
     compose(land, CATS[0], cat_y_frac=0.0),
     compose(land, CATS[2], cat_zoom=200, cat_y_frac=0.0),
     compose(port, CATS[3], cat_y_frac=-0.18)],
    ["retracted up", "default", "DOWN LIMIT (y=0)", "cat zoom 200%", "portrait photo"])

W = max(row1.width, row2.width)
out = Image.new("RGBA", (W, row1.height + row2.height + 8), (18, 19, 24, 255))
out.alpha_composite(row1, (0, 0))
out.alpha_composite(row2, (0, row1.height + 8))
out.convert("RGB").save(os.path.join(HERE, "_verify.png"))
print("wrote _verify.png", out.size)
