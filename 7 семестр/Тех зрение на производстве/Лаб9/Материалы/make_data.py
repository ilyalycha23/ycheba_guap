"""Generate a reproducible, explicitly synthetic training lab dataset."""
import argparse
import csv
import os
from pathlib import Path

import barcode
import cv2
import numpy as np
import qrcode
from barcode.writer import ImageWriter
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent / "data"
ROOT.mkdir(exist_ok=True)
(ROOT/"images").mkdir(exist_ok=True)
parser = argparse.ArgumentParser()
parser.add_argument("--font", help="Path to a TrueType font, for example Arial")
args = parser.parse_args()
candidates = [args.font,
              str(Path(os.environ.get("WINDIR", "C:/Windows"))/"Fonts/arial.ttf")]
font_path = next((f for f in candidates if f and Path(f).is_file()), None)
if font_path is None:
    parser.error("No font found; specify --font PATH_TO_TTF")
font = ImageFont.truetype(font_path, 36)
small = ImageFont.truetype(font_path, 18)


def label(n, negative=False):
    image = Image.new("RGB", (800, 450), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((8, 8, 791, 441), outline=(150, 150, 150), width=2)
    draw.text((30, 416), "SUAI TEACHING LABEL", fill="gray", font=small)
    ref = "" if negative else f"PART-{n:04d} LOT-{n % 10:02d}"
    payload = "" if negative else f"P{n:04d}-L{n % 10:02d}"
    group = "negative" if negative else ("QR" if n % 2 else "Code128")
    if negative:
        for x in range(100, 700, 80):
            draw.ellipse((x, 90, x+35, 125), outline="gray", width=3)
        draw.line((100, 200, 700, 200), fill="gray", width=3)
    else:
        if group == "QR":
            qr = qrcode.QRCode(box_size=8, border=4)
            qr.add_data(payload); qr.make(fit=True)
            symbol = qr.make_image(fill_color="black", back_color="white").convert("RGB")
            symbol = symbol.resize((240, 240), Image.Resampling.NEAREST)
        else:
            symbol = barcode.get("code128", payload, writer=ImageWriter()).render(
                {"module_width": 0.32, "module_height": 15,
                 "quiet_zone": 6.5, "write_text": False, "dpi": 200}).convert("RGB")
        image.paste(symbol, ((800-symbol.width)//2, (300-symbol.height)//2+10))
        draw.text((45, 340), ref, fill="black", font=font)
    return image, {"group": group, "code_expected": payload, "text_expected": ref,
                   "ocr_x": 30, "ocr_y": 330, "ocr_w": 740, "ocr_h": 70,
                   "code_x": 30, "code_y": 20, "code_w": 740, "code_h": 290}


def write_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)


rows = []
for split, start, count in [("val", 101, 10), ("test", 201, 20)]:
    for j in range(count+5):
        negative = j >= count
        image, info = label(start+j, negative)
        name = f"{split}_{j:02d}"
        image.save(ROOT/"images"/(name+".png"))
        rows.append({"id": name, "file": "images/"+name+".png",
                     "split": split, **info})
write_csv(ROOT/"ground_truth.csv", rows)
writer = cv2.VideoWriter(str(ROOT/"demo.avi"),
                         cv2.VideoWriter_fourcc(*"MJPG"), 10, (800, 450))
if not writer.isOpened():
    raise RuntimeError("MJPG video writer is unavailable")
video_rows = []
try:
    for index in range(100):
        scene = index//10
        image, info = label(301+scene, negative=scene >= 8)
        rgb = np.array(image)
        writer.write(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
        video_rows.append({"id": f"frame_{index}", "frame": index,
                           "file": "demo.avi", "split": "video", **info})
finally:
    writer.release()
write_csv(ROOT/"video_truth.csv", video_rows)
print("Synthetic data created: 40 images and 100 video frames")
