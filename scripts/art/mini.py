"""Shrink art/portrait-<class>.png to art/portrait-mini-<class>.png for the one-row items of the party select screen."""

import os

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(HERE, "..", "..", "art")
CLASSES = ("swordsman", "merchant", "thief", "cleric", "scholar", "hunter", "apothecary", "dancer")
MINI_W, MINI_H = 48, 54

if __name__ == "__main__":
    for cls in CLASSES:
        im = Image.open(os.path.join(ART, f"portrait-{cls}.png")).convert("RGBA")
        mini = im.resize((MINI_W, MINI_H), Image.Resampling.LANCZOS)
        mini = mini.quantize(256, method=Image.Quantize.FASTOCTREE).convert("RGBA")
        mini.save(os.path.join(ART, f"portrait-mini-{cls}.png"), optimize=True)
        print(f"portrait-mini-{cls}.png")
