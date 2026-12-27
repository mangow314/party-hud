"""Build raw/portrait-thief.png (the cloth thief on a plain background) for decor.py.

The Gemini picture shows the thief inside the big gold frame. This takes the drawing out of that frame, takes the tip
of the hood from raw/portrait-thief-armor.png and continues the cloth past the frame edge, because the small portrait
shows a little more of the picture than the big one.
"""

import os

import numpy as np
from decor import RAW, crop89, cutout
from PIL import Image, ImageDraw, ImageFilter

W, H = 768, 864
FRAME_BOX = (128, 80, 128 + W, 80 + H)  # where the portrait sits in the 1024 px Gemini picture
INSET, CORNER = 80, 255  # the part free of frame and gems: distance to the sides, x + y from each corner
HOOD_TIP = 92
BACKGROUND = (72, 36, 124)


def inside_frame():
    """For every pixel, the coordinates of the pixel to copy: itself inside the frame, else the nearest one inside."""
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    x = np.clip(xx, INSET, W - 1 - INSET)
    # the shoulders slope down towards the sides, so rows are shifted to continue their outline
    y = np.clip(yy - 0.7 * np.abs(xx - x), INSET, H - 1 - INSET)
    cx, cy = np.minimum(x, W - 1 - x), np.minimum(y, H - 1 - y)
    push = np.clip(CORNER - cx - cy, 0, None) / 2
    x += np.where(x < W / 2, push, -push)
    y += np.where(y < H / 2, push, -push)
    return y.round().astype(int), x.round().astype(int)


def character(im):
    """Character mask (L, 255 = character): the largest shape on the purple background, holes in it filled."""
    a = np.asarray(im).astype(int)
    purple = (a[..., 2] - a[..., 1] > 22) & (a[..., 0] - a[..., 1] > 4)
    mask = Image.fromarray(np.where(purple, 0, 255).astype(np.uint8), "L")
    mask = mask.filter(ImageFilter.MinFilter(7)).filter(ImageFilter.MaxFilter(7))  # drops sparkles that touch the hood
    ImageDraw.floodfill(mask, (W // 2, H // 2), 128)
    # copy: an image made from a numpy array is read-only and floodfill does nothing
    mask = Image.fromarray(np.where(np.asarray(mask) == 128, 255, 0).astype(np.uint8), "L").copy()
    for x in (0, W - 1):
        ImageDraw.floodfill(mask, (x, 0), 128)
    return Image.fromarray(np.where(np.asarray(mask) == 128, 0, 255).astype(np.uint8), "L")


if __name__ == "__main__":
    gemini = Image.open(os.path.join(RAW, "thief-cloth-gemini.jpeg")).convert("RGB")
    gemini = gemini.resize((1024, 1024), Image.Resampling.LANCZOS).crop(FRAME_BOX)
    armor = crop89(Image.open(os.path.join(RAW, "portrait-thief-armor.png")).convert("RGB"))
    armor = armor.resize((W, H), Image.Resampling.LANCZOS)

    cloth = Image.fromarray(np.asarray(gemini)[inside_frame()])
    mask = character(cloth)
    above = Image.new("L", (W, H), 0)
    ImageDraw.Draw(above).rectangle((0, 0, W, HOOD_TIP), fill=255)
    above = above.filter(ImageFilter.GaussianBlur(2))
    cloth = Image.composite(armor, cloth, above)
    mask = Image.composite(cutout(armor), mask, above)
    out = Image.new("RGB", (H, H), BACKGROUND)  # square like the other raw pictures; decor.py crops it back to W x H
    out.paste(cloth, ((H - W) // 2, 0), mask.filter(ImageFilter.MinFilter(3)))
    out.save(os.path.join(RAW, "portrait-thief.png"))
