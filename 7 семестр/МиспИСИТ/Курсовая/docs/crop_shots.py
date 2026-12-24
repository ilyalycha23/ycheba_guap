# -*- coding: utf-8 -*-
from pathlib import Path
from PIL import Image

src = Path(r"D:\ycheba_guap\7 семестр\МиспИСИТ\Курсовая\evidence\screenshots")
for path in src.glob("*.png"):
    im = Image.open(path).convert("RGB")
    bg = im.getpixel((5, 5))
    w, h = im.size
    pixels = im.load()
    def is_bg(x, y):
        p = pixels[x, y]
        return all(abs(p[i] - bg[i]) < 12 for i in range(3))
    top = 0
    while top < h - 1 and all(is_bg(x, top) for x in range(0, w, 8)):
        top += 1
    bottom = h - 1
    while bottom > top and all(is_bg(x, bottom) for x in range(0, w, 8)):
        bottom -= 1
    left = 0
    while left < w - 1 and all(is_bg(left, y) for y in range(0, h, 8)):
        left += 1
    right = w - 1
    while right > left and all(is_bg(right, y) for y in range(0, h, 8)):
        right -= 1
    pad = 16
    box = (max(0, left - pad), max(0, top - pad), min(w, right + pad), min(h, bottom + pad))
    im.crop(box).save(path)
    print(path.name, box)
