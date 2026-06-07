#!/usr/bin/env python3
"""
generate_cats.py — draw 6 funny cartoon cats as transparent PNGs for cat.wick.pics.

Cats are drawn UPRIGHT (head at top). The web app rotates each 180deg so it hangs
head-down, "dropped from the top" of the user's image. Background is transparent.

Technique: everything is drawn at SS x supersample then LANCZOS-downscaled for
clean anti-aliased edges. The body silhouette is built by drawing every body part
INFLATED in the outline color first, then again at normal size in the fill color —
this yields one continuous cartoon outline with no internal seams.
"""
from PIL import Image, ImageDraw
import math, os

OUT = os.path.join(os.path.dirname(__file__), "cats")
os.makedirs(OUT, exist_ok=True)

W, H = 560, 660          # logical canvas (portrait — a dangling cat is tall)
SS = 4                   # supersample factor

def lerp(a, b, t): return a + (b - a) * t

def centroid(pts):
    n = len(pts)
    return (sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n)

class C:
    """Scaled drawing surface. All coords are in logical (W,H) space."""
    def __init__(self):
        self.img = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def _e(self, b, grow=0.0):
        x0, y0, x1, y1 = b
        return [(x0 - grow) * SS, (y0 - grow) * SS, (x1 + grow) * SS, (y1 + grow) * SS]

    def ellipse(self, b, fill, grow=0.0):
        self.d.ellipse(self._e(b, grow), fill=fill)

    def poly(self, pts, fill, grow=0.0):
        if grow:
            cx, cy = centroid(pts)
            out = []
            for x, y in pts:
                dx, dy = x - cx, y - cy
                m = math.hypot(dx, dy) or 1
                out.append((x + dx / m * grow, y + dy / m * grow))
            pts = out
        self.d.polygon([(x * SS, y * SS) for x, y in pts], fill=fill)

    def line(self, pts, fill, width):
        self.d.line([(x * SS, y * SS) for x, y in pts], fill=fill, width=int(width * SS),
                    joint="curve")

    def arc(self, b, a0, a1, fill, width):
        self.d.arc(self._e(b), a0, a1, fill=fill, width=int(width * SS))

    def chord(self, b, a0, a1, fill):
        self.d.chord(self._e(b), a0, a1, fill=fill)

    def pieslice(self, b, a0, a1, fill):
        self.d.pieslice(self._e(b), a0, a1, fill=fill)

    def finish(self, path):
        # save at 1.6x logical for crisp exports when the cat is scaled up
        self.img.resize((int(W * 1.6), int(H * 1.6)), Image.LANCZOS).save(path)


# ----- shared geometry -----
CX = W / 2
HEAD_CY = 238
HR = 145                 # head radius
BODY = (CX - 150, 368, CX + 150, 628)   # body ellipse bbox
LW = 11                  # dark outline width
STICKER = (250, 250, 248, 255)
STICKER_W = 13           # extra white rim beyond the dark outline


def ear_tris(spread=90, h=106, tip_out=18):
    """Return (left_tri, right_tri) point lists for the two ears."""
    base_y = HEAD_CY - HR * 0.72
    left = [(CX - spread - 46, base_y + 30), (CX - spread + 40, base_y - 6),
            (CX - spread - 60 - tip_out, base_y - h)]
    right = [(CX + spread + 46, base_y + 30), (CX + spread - 40, base_y - 6),
             (CX + spread + 60 + tip_out, base_y - h)]
    return left, right


def draw_body(c, pal, paws="down", tail="right"):
    fur, out = pal["fur"], pal["out"]
    le, re = ear_tris()
    # tail as a chain of circles curving off one side, behind the body
    tail_circles = []
    if tail:
        sign = 1 if tail == "right" else -1
        tx, ty = CX + sign * 138, 540
        for i in range(7):
            t = i / 6
            cxp = tx + sign * lerp(0, 110, t) * math.sin(t * 1.4)
            cyp = ty - lerp(0, 215, t)
            r = lerp(44, 28, t)
            tail_circles.append((cxp - r, cyp - r, cxp + r, cyp + r))
    paw_boxes = []
    if paws == "down":
        paw_boxes = [(CX - 112, 594, CX - 34, 646), (CX + 34, 594, CX + 112, 646)]

    silhouette = ([("ell", BODY), ("ell", (CX - HR, HEAD_CY - HR, CX + HR, HEAD_CY + HR))]
                  + [("tri", le), ("tri", re)]
                  + [("ell", b) for b in tail_circles]
                  + [("ell", b) for b in paw_boxes])

    # sticker rim (most inflated) — makes the cat pop on ANY uploaded photo
    for kind, geo in silhouette:
        if kind == "ell": c.ellipse(geo, STICKER, grow=LW + STICKER_W)
        else: c.poly(geo, STICKER, grow=LW + STICKER_W)
    # dark outline pass
    for kind, geo in silhouette:
        if kind == "ell": c.ellipse(geo, out, grow=LW)
        else: c.poly(geo, out, grow=LW)
    # fill pass
    for kind, geo in silhouette:
        if kind == "ell": c.ellipse(geo, fur)
        else: c.poly(geo, fur)

    # inner ears
    for tri in (le, re):
        cx, cy = centroid(tri)
        inner = [(lerp(p[0], cx, 0.42), lerp(p[1], cy, 0.42)) for p in tri]
        c.poly(inner, pal["inner"])
    return paw_boxes


def belly(c, pal):
    c.ellipse((CX - 92, 444, CX + 92, 624), pal["belly"])


def tabby_stripes(c, pal):
    st = pal.get("stripe", pal["out"])
    # head stripes
    for dx in (-1, 0, 1):
        x = CX + dx * 46
        c.line([(x, HEAD_CY - HR + 30), (x, HEAD_CY - HR + 92)], st, 9)
    # body stripes
    for y in (456, 506, 556):
        c.arc((CX - 145, y - 40, CX + 145, y + 40), 200, 340, st, 9)


def patches(c, pal):
    # calico patches over a pale base
    c.pieslice((CX - HR, HEAD_CY - HR, CX + HR, HEAD_CY + HR), 180, 300, pal["p1"])
    c.ellipse((CX + 24, HEAD_CY - 64, CX + 138, HEAD_CY + 52), pal["p2"])
    c.ellipse((CX - 140, 452, CX - 16, 596), pal["p1"])
    c.ellipse((CX + 30, 480, CX + 146, 612), pal["p2"])


def siamese_points(c, pal):
    # dark mask on muzzle + dark ear fill already via inner; add face mask
    c.ellipse((CX - 70, HEAD_CY - 10, CX + 70, HEAD_CY + 110), pal["point"])


def nose(c, pal, y=None):
    y = y or HEAD_CY + 30
    c.poly([(CX - 16, y), (CX + 16, y), (CX, y + 16)], pal["nose"])
    c.line([(CX, y + 16), (CX, y + 30)], pal["out"], 5)


def whiskers(c, pal, y=None):
    y = y or HEAD_CY + 40
    col = pal["whisk"]
    for i, dy in enumerate((-14, 4, 22)):
        c.line([(CX - 30, y + dy * 0.4), (CX - 175, y + dy)], col, 4)
        c.line([(CX + 30, y + dy * 0.4), (CX + 175, y + dy)], col, 4)


# ----- eye / mouth expression primitives -----
def eyes_shocked(c, pal):
    for ex in (CX - 62, CX + 62):
        c.ellipse((ex - 40, HEAD_CY - 58, ex + 40, HEAD_CY + 22), (255, 255, 255, 255), grow=4)
        c.ellipse((ex - 40, HEAD_CY - 58, ex + 40, HEAD_CY + 22), (255, 255, 255, 255))
        c.ellipse((ex - 14, HEAD_CY - 30, ex + 14, HEAD_CY + 2), (20, 20, 24, 255))
        c.ellipse((ex - 4, HEAD_CY - 26, ex + 6, HEAD_CY - 16), (255, 255, 255, 255))

def mouth_O(c, pal):
    c.ellipse((CX - 26, HEAD_CY + 54, CX + 26, HEAD_CY + 104), pal["out"])
    c.ellipse((CX - 17, HEAD_CY + 62, CX + 17, HEAD_CY + 96), pal.get("mouthin", (120, 50, 60, 255)))

def eyes_grumpy(c, pal):
    for ex in (CX - 62, CX + 62):
        c.ellipse((ex - 34, HEAD_CY - 40, ex + 34, HEAD_CY + 28), (255, 255, 255, 255))
        c.ellipse((ex - 16, HEAD_CY - 18, ex + 16, HEAD_CY + 14), pal["eye"])
        c.ellipse((ex - 7, HEAD_CY - 12, ex + 7, HEAD_CY + 6), (20, 20, 24, 255))
        # heavy upper lid
        c.chord((ex - 40, HEAD_CY - 60, ex + 40, HEAD_CY + 18), 180, 360, pal["fur"])
    # angry brows: left "\" , right "/" sloping toward the center
    c.line([(CX - 100, HEAD_CY - 50), (CX - 30, HEAD_CY - 28)], pal["out"], 8)
    c.line([(CX + 100, HEAD_CY - 50), (CX + 30, HEAD_CY - 28)], pal["out"], 8)


def eyes_glow(c, pal):
    # big filled luminous eyes with a vertical slit pupil — reads great on a black cat
    for ex in (CX - 62, CX + 62):
        c.ellipse((ex - 36, HEAD_CY - 48, ex + 36, HEAD_CY + 22), (255, 255, 255, 255), grow=3)
        c.ellipse((ex - 36, HEAD_CY - 48, ex + 36, HEAD_CY + 22), pal["eye"])
        c.ellipse((ex - 7, HEAD_CY - 44, ex + 7, HEAD_CY + 18), (18, 18, 22, 255))
        c.ellipse((ex + 8, HEAD_CY - 40, ex + 20, HEAD_CY - 26), (255, 255, 255, 235))

def mouth_frown(c, pal):
    c.arc((CX - 46, HEAD_CY + 86, CX + 46, HEAD_CY + 140), 200, 340, pal["out"], 7)

def eyes_blep(c, pal):
    # one wide derp eye, one squiggle, crossed
    ex = CX - 62
    c.ellipse((ex - 36, HEAD_CY - 50, ex + 36, HEAD_CY + 22), (255, 255, 255, 255))
    c.ellipse((ex - 6, HEAD_CY - 6, ex + 18, HEAD_CY + 18), (20, 20, 24, 255))
    ex2 = CX + 62
    c.ellipse((ex2 - 36, HEAD_CY - 50, ex2 + 36, HEAD_CY + 22), (255, 255, 255, 255))
    c.ellipse((ex2 - 18, HEAD_CY - 6, ex2 + 6, HEAD_CY + 18), (20, 20, 24, 255))

def mouth_tongue(c, pal):
    c.arc((CX - 30, HEAD_CY + 44, CX + 30, HEAD_CY + 84), 20, 160, pal["out"], 6)
    c.ellipse((CX - 16, HEAD_CY + 70, CX + 16, HEAD_CY + 120), (240, 120, 140, 255), grow=3)
    c.ellipse((CX - 16, HEAD_CY + 70, CX + 16, HEAD_CY + 120), (240, 120, 140, 255))
    c.line([(CX, HEAD_CY + 80), (CX, HEAD_CY + 112)], (200, 80, 105, 255), 4)

def eyes_happy(c, pal):
    # upward-arc closed-content eyes ^ ^
    for ex in (CX - 62, CX + 62):
        c.arc((ex - 32, HEAD_CY - 30, ex + 32, HEAD_CY + 34), 200, 340, pal["eye"], 9)

def mouth_smile(c, pal):
    c.arc((CX - 30, HEAD_CY + 40, CX + 30, HEAD_CY + 96), 20, 160, pal["out"], 7)

def eyes_scared(c, pal):
    for ex in (CX - 60, CX + 60):
        c.ellipse((ex - 42, HEAD_CY - 60, ex + 42, HEAD_CY + 30), (255, 255, 255, 255), grow=4)
        c.ellipse((ex - 42, HEAD_CY - 60, ex + 42, HEAD_CY + 30), (255, 255, 255, 255))
        c.ellipse((ex - 11, HEAD_CY - 22, ex + 11, HEAD_CY + 4), (20, 20, 24, 255))
    # sweat drop
    c.ellipse((CX + 118, HEAD_CY - 70, CX + 150, HEAD_CY - 24), (120, 200, 240, 235))

def mouth_wavy(c, pal):
    pts = [(CX - 40, HEAD_CY + 96), (CX - 20, HEAD_CY + 80), (CX, HEAD_CY + 96),
           (CX + 20, HEAD_CY + 80), (CX + 40, HEAD_CY + 96)]
    c.line(pts, pal["out"], 6)

def eyes_sleepy(c, pal):
    for ex in (CX - 62, CX + 62):
        c.arc((ex - 32, HEAD_CY - 16, ex + 32, HEAD_CY + 40), 20, 160, pal["out"], 8)
    # zzz
    for i, (zx, zy, s) in enumerate([(CX + 120, HEAD_CY - 90, 26), (CX + 150, HEAD_CY - 130, 20),
                                     (CX + 172, HEAD_CY - 162, 15)]):
        c.line([(zx, zy), (zx + s, zy), (zx, zy + s), (zx + s, zy + s)], pal["out"], 4)

def mouth_smile2(c, pal):
    c.arc((CX - 22, HEAD_CY + 44, CX + 22, HEAD_CY + 84), 20, 160, pal["out"], 6)

def blush(c, pal):
    for bx in (CX - 96, CX + 96):
        c.ellipse((bx - 24, HEAD_CY + 30, bx + 24, HEAD_CY + 54), (255, 150, 160, 110))


# ----- the six cats -----
def cat_orange(c):
    pal = dict(fur=(243,162,74,255), belly=(255,222,176,255), out=(92,48,16,255),
               inner=(245,170,180,255), nose=(214,120,120,255), whisk=(120,70,30,255),
               stripe=(196,110,40,255), mouthin=(150,60,70,255))
    draw_body(c, pal, paws="none", tail="right"); belly(c, pal); tabby_stripes(c, pal)
    eyes_shocked(c, pal); nose(c, pal); whiskers(c, pal); mouth_O(c, pal)

def cat_grey(c):
    pal = dict(fur=(154,160,168,255), belly=(217,221,226,255), out=(58,63,71,255),
               inner=(220,180,185,255), nose=(120,120,130,255), whisk=(230,232,236,255),
               eye=(120,180,90,255), stripe=(110,116,126,255))
    draw_body(c, pal, paws="down", tail="left"); belly(c, pal); tabby_stripes(c, pal)
    eyes_grumpy(c, pal); nose(c, pal); whiskers(c, pal); mouth_frown(c, pal)

def cat_white(c):
    pal = dict(fur=(248,245,240,255), belly=(255,255,255,255), out=(120,110,98,255),
               inner=(250,180,190,255), nose=(235,150,160,255), whisk=(180,170,158,255))
    draw_body(c, pal, paws="none", tail="right"); belly(c, pal)
    eyes_blep(c, pal); nose(c, pal); whiskers(c, pal); mouth_tongue(c, pal); blush(c, pal)

def cat_black(c):
    pal = dict(fur=(43,43,53,255), belly=(58,58,72,255), out=(14,14,20,255),
               inner=(120,80,90,255), nose=(180,150,160,255), whisk=(210,210,220,255),
               eye=(245,205,70,255))
    draw_body(c, pal, paws="down", tail="right")
    eyes_glow(c, pal); nose(c, pal); whiskers(c, pal); mouth_smile(c, pal)

def cat_calico(c):
    pal = dict(fur=(251,246,238,255), belly=(255,255,255,255), out=(92,70,50,255),
               inner=(250,180,190,255), nose=(214,120,120,255), whisk=(170,160,150,255),
               p1=(238,150,70,255), p2=(70,62,66,255))
    draw_body(c, pal, paws="none", tail="left"); belly(c, pal); patches(c, pal)
    eyes_scared(c, pal); nose(c, pal); whiskers(c, pal); mouth_wavy(c, pal)

def cat_siamese(c):
    pal = dict(fur=(225,205,176,255), belly=(244,232,214,255), out=(110,79,51,255),
               inner=(150,110,80,255), nose=(150,110,90,255), whisk=(120,90,64,255),
               point=(122,86,58,255))
    draw_body(c, pal, paws="down", tail="right"); belly(c, pal); siamese_points(c, pal)
    eyes_sleepy(c, pal); nose(c, pal, y=HEAD_CY + 36); whiskers(c, pal, y=HEAD_CY + 44)
    mouth_smile2(c, pal)


CATS = [("cat1", cat_orange, "Shocked Orange"),
        ("cat2", cat_grey,   "Grumpy Grey"),
        ("cat3", cat_white,  "Blep White"),
        ("cat4", cat_black,  "Smug Black"),
        ("cat5", cat_calico, "Panic Calico"),
        ("cat6", cat_siamese,"Sleepy Siamese")]

def main():
    rendered = []
    for fname, fn, label in CATS:
        c = C(); fn(c)
        p = os.path.join(OUT, fname + ".png"); c.finish(p)
        rendered.append((p, label)); print("wrote", p)

    # contact sheet: top row upright (on dark/light split to test the sticker rim),
    # bottom row flipped 180 on a colorful gradient (how they appear in-app).
    cols = len(rendered)
    cw, ch = int(W * 0.62), int(H * 0.62)
    sheet = Image.new("RGBA", (cols * cw, ch * 2 + 24), (255, 255, 255, 255))
    px = sheet.load()
    for x in range(sheet.width):
        for y in range(sheet.height):
            if y < ch:
                px[x, y] = (30, 32, 40, 255) if (x // cw) % 2 == 0 else (225, 228, 235, 255)
            elif y > ch + 24:
                px[x, y] = (int(60 + 150 * x / sheet.width), int(120 + 90 * y / sheet.height),
                            int(200 - 120 * x / sheet.width), 255)
    for i, (p, label) in enumerate(rendered):
        im = Image.open(p).resize((cw, ch), Image.LANCZOS)
        sheet.alpha_composite(im, (i * cw, 0))
        sheet.alpha_composite(im.rotate(180), (i * cw, ch + 24))
    sheet.convert("RGB").save(os.path.join(OUT, "_preview.png"))
    print("wrote contact sheet cats/_preview.png")

if __name__ == "__main__":
    main()
