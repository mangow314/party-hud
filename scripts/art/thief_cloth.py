"""Dress the armored thief in cloth: raw/portrait-thief-armor.png -> raw/portrait-thief.png.

draft() paints rough clothes over the armor, the model redraws that picture (the thief-cloth-edit job in prompts.json,
only when its result is missing) and finish() puts the hood and face of the armored thief back, pixel for pixel.
"""

import json
import os

import numpy as np
from decor import RAW
from generate import HERE, run
from PIL import Image, ImageChops, ImageDraw, ImageFilter

SIZE, SCALE = 768, 4  # shapes are drawn at SCALE times the picture's size, then shrunk
INK, BACKGROUND = (12, 12, 15), (28, 39, 58)
RIGHT_SIDE = [(596, 462), (626, 474), (656, 502), (680, 550), (697, 620), (708, 700), (714, 768)]
LEFT_SIDE = [(208, 482), (180, 502), (156, 540), (138, 600), (124, 680), (116, 768)]
HILTS = (
    [(100, 400), (135, 405), (212, 482), (208, 500), (100, 768), (90, 768)],
    [(545, 245), (545, 255), (549.6, 281), (554.3, 300), (560, 318), (600, 332), (600, 245)],
    [(585, 456), (640, 330), (768, 330), (768, 768), (560, 768), (540, 520)],
)
KEPT = (  # the armored thief's own straps, buckles and scarf
    [(207, 480), (262, 462), (246, 540), (236, 566), (214, 588), (212, 612), (180, 610), (188, 580), (190, 548)],
    [(538, 440), (612, 462), (560, 510), (500, 560), (482, 590), (484, 628), (440, 640), (430, 604), (408, 572)]
    + [(424, 545), (452, 510)],
    [(262, 462), (350, 520), (538, 440), (452, 510), (424, 545), (406, 556), (300, 556), (238, 554), (246, 540)],
)
STRAP_ENDS = (
    [(183, 611), (212, 612), (170, 768), (136, 768)],
    [(449, 640), (485, 627), (566, 768), (526, 768)],
)
COLLAR = [(234, 546), (258, 580), (304, 606), (352, 611), (396, 594), (430, 548)]
SHADOWS = (  # soft folds: a line and how wide the shade around it is
    ([(596, 492), (572, 560), (558, 640), (562, 768)], 26),
    ([(660, 540), (628, 610), (612, 700)], 20),
    ([(180, 560), (186, 620), (160, 700)], 18),
    ([(222, 640), (270, 690), (350, 712)], 18),
    ([(440, 660), (400, 706), (330, 742)], 20),
    ([(250, 600), (330, 634), (410, 612)], 22),
)
FOLDS = (  # ink lines on them: the line and its greatest width
    ([(592, 500), (570, 560), (560, 640), (564, 768)], 5),
    ([(652, 524), (622, 576), (606, 640)], 2.5),
    ([(686, 610), (654, 660), (634, 730)], 2.5),
    ([(178, 556), (184, 610), (172, 680)], 4),
    ([(228, 652), (262, 684), (306, 698)], 2.5),
    ([(436, 676), (410, 706), (372, 724)], 2.5),
)


HOOD = [(150, 0), (150, 400), (196, 420), (225, 450), (256, 466), (300, 500), (334, 518), (380, 518), (396, 500)]
HOOD += [(440, 480), (490, 456), (528, 437), (536, 432), (532, 424), (590, 400), (590, 0)]
SCARF = [(256, 466), (252, 500), (243, 540), (262, 548), (330, 552), (408, 548), (424, 530), (446, 505), (482, 464)]
SCARF += [(528, 437), (400, 440)]
STRAPS = (
    [(205, 480), (262, 462), (246, 540), (200, 540)],
    [(538, 440), (612, 462), (500, 545), (440, 545), (452, 510)],
)


def curve(points, n=60):
    """A smooth line (Catmull-Rom) through the points."""
    p = np.array([points[0], *points, points[-1]], float)
    t = np.arange(n)[:, None] / n
    parts = [
        (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3) / 2
        for a, b, c, d in zip(p, p[1:], p[2:], p[3:])
    ]
    return [tuple(q) for q in np.concatenate([*parts, p[-1:]])]


def region(*polygons, grow=0):
    """Mask (L, 255 = inside) of the polygons, widened by grow pixels."""
    mask = Image.new("L", (SIZE * SCALE, SIZE * SCALE), 0)
    d = ImageDraw.Draw(mask)
    for polygon in polygons:
        p = [(x * SCALE, y * SCALE) for x, y in polygon]
        d.polygon(p, fill=255)
        if grow:
            d.line([*p, p[0]], fill=255, width=grow * 2 * SCALE, joint="curve")
    return mask.resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def strokes(lines, taper=False):
    """Mask of ink lines, each (points, width); taper thins both ends like a pen stroke."""
    mask = Image.new("L", (SIZE * SCALE, SIZE * SCALE), 0)
    d = ImageDraw.Draw(mask)
    for points, width in lines:
        for i, (x, y) in enumerate(points):
            f = i / len(points)
            r = width * SCALE / 2 * (min(1, 4 * f, 1.5 * (1 - f)) if taper else 1) + 1
            d.ellipse([x * SCALE - r, y * SCALE - r, x * SCALE + r, y * SCALE + r], fill=255)
    return mask.resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def draft(armor):
    """Rough cloth, collar and strap ends painted over the armor; the picture the model then draws properly."""
    rng = np.random.default_rng(1)
    wash = Image.fromarray((rng.random((13, 13)) * 255).astype(np.uint8)).resize((SIZE, SIZE), Image.Resampling.BICUBIC)
    tone = 64 + 30 * np.clip(np.asarray(wash) / 255 * 1.6 - 0.5, 0, 1)
    shade = np.zeros((SIZE, SIZE))
    for points, width in SHADOWS:
        soft = strokes([(curve(points), width)], taper=True).filter(ImageFilter.GaussianBlur(5))
        shade = np.maximum(shade, np.asarray(soft) / 255)
    tone = tone * (1 - 0.45 * shade) + rng.normal(0, 4, tone.shape)
    cloth = Image.fromarray(np.clip(np.stack([tone, tone, tone + 3], 2), 0, 255).astype(np.uint8))

    out = armor.copy()
    out.paste(BACKGROUND, mask=region(*HILTS))
    left, right, collar = curve(LEFT_SIDE), curve(RIGHT_SIDE), curve(COLLAR)
    out.paste(cloth, mask=region([*left[::-1], (262, 470), (350, 540), (520, 480), *right]))
    out.paste(INK, mask=strokes([(left, 4), (right, 4)]))
    out.paste(INK, mask=strokes([(curve(p), w) for p, w in FOLDS], taper=True))
    scarf = Image.fromarray((np.asarray(cloth) * 0.8).astype(np.uint8))
    out.paste(scarf, mask=region([*collar, (452, 510), (350, 520), (246, 530)]))
    drape = [
        (curve([(x * k + 334 * (1 - k), y - d) for x, y in COLLAR[1:-1]]), 2.5) for k, d in ((0.96, 17), (0.8, 33))
    ]
    out.paste(INK, mask=strokes([(collar, 4)]))
    out.paste(INK, mask=strokes(drape, taper=True))
    out.paste((92, 70, 64), mask=region(*STRAP_ENDS))
    sides = [([a, b], 3.5) for q in STRAP_ENDS for a, b in ((q[1], q[2]), (q[0], q[3]))]
    out.paste(INK, mask=strokes([(curve(p, 400), w) for p, w in sides]))
    out.paste(armor, mask=region(*KEPT[:2]))
    fade = region(KEPT[2]).filter(ImageFilter.MinFilter(9)).filter(ImageFilter.GaussianBlur(4))
    out.paste(
        armor, mask=ImageChops.lighter(fade, region([(262, 462), (350, 520), (538, 440), (452, 510), (300, 530)]))
    )
    return out


def finish(armor, edit):
    """The edit's clothes in the armored thief's colors, on a plain background, under its own hood, face and scarf."""
    a, b = np.asarray(armor).astype(float), np.asarray(edit).astype(float)
    warm_a, warm_b = a[..., 0] - a[..., 2], b[..., 0] - b[..., 2]

    def gain(where):
        return a[where].mean(0) / b[where].mean(0)

    cloth = b * gain((np.asarray(region(SCARF)) > 250) & (warm_b < 12))
    leather = b * gain((np.asarray(region(*STRAPS)) > 0) & (warm_a > 15) & (warm_b > 30))
    share = np.clip((warm_b - 12) / 18, 0, 1)[..., None]
    clothes = Image.fromarray(np.clip(cloth * (1 - share) + leather * share, 0, 255).astype(np.uint8))

    out = Image.new("RGB", armor.size, BACKGROUND)
    body = region([*curve(LEFT_SIDE)[::-1], (262, 462), (400, 420), (540, 436), *curve(RIGHT_SIDE)], grow=2)
    out.paste(clothes, mask=body)
    out.paste(armor, mask=region(SCARF).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(2.5)))
    where_strap_meets_hood = Image.new("L", armor.size, 0)
    ImageDraw.Draw(where_strap_meets_hood).ellipse((527, 421, 553, 447), fill=255)
    out.paste(armor, mask=where_strap_meets_hood.filter(ImageFilter.GaussianBlur(2)))
    out.paste(armor, mask=region(HOOD).point([0] * 128 + [255] * 128))
    out.paste(BACKGROUND, mask=region(HILTS[1]).point([0] * 128 + [255] * 128))
    return out


if __name__ == "__main__":
    armor = Image.open(os.path.join(RAW, "portrait-thief-armor.png")).convert("RGB")
    draft(armor).save(os.path.join(RAW, "thief-cloth-draft.png"))
    edit = os.path.join(RAW, "thief-cloth-edit.png")
    if not os.path.exists(edit):
        with open(os.path.join(HERE, "prompts.json")) as f:
            run(next(job for job in json.load(f) if job["name"] == "thief-cloth-edit"))
    finish(armor, Image.open(edit).convert("RGB")).save(os.path.join(RAW, "portrait-thief.png"))
