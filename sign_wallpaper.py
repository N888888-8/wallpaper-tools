#!/usr/bin/env python3
"""Composite a signature onto wallpaper images.

Bottom-center placement, width as % of image width, opacity control,
auto light/dark variant by background luminance. Requires Pillow.
"""
import argparse
from pathlib import Path
from PIL import Image

def luminance(img, box):
    region = img.crop(box).convert("L").resize((1, 1))
    return region.getpixel((0, 0))

def sign(image_path, sig_light, sig_dark, out, width_pct=10, margin_pct=3, opacity=0.85):
    img = Image.open(image_path).convert("RGBA")
    w, h = img.size
    target_w = int(w * width_pct / 100)
    # pick variant by bottom-center background brightness
    box = (w//3, int(h*0.85), 2*w//3, h)
    sig_path = sig_dark if luminance(img, box) > 140 else sig_light
    sig = Image.open(sig_path).convert("RGBA")
    scale = target_w / sig.size[0]
    sig = sig.resize((target_w, int(sig.size[1]*scale)), Image.LANCZOS)
    alpha = sig.split()[3].point(lambda a: int(a * opacity))
    sig.putalpha(alpha)
    x = (w - target_w)//2
    y = h - sig.size[1] - int(h * margin_pct / 100)
    img.alpha_composite(sig, (x, y))
    img.convert("RGB").save(out, quality=95)

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("images", nargs="+")
    p.add_argument("--sig-light", required=True)
    p.add_argument("--sig-dark", required=True)
    p.add_argument("--width-pct", type=float, default=10)
    p.add_argument("--margin-pct", type=float, default=3)
    p.add_argument("--opacity", type=float, default=0.85)
    p.add_argument("-o", "--out-dir", default="signed")
    a = p.parse_args()
    Path(a.out_dir).mkdir(exist_ok=True)
    for im in a.images:
        sign(im, a.sig_light, a.sig_dark, Path(a.out_dir)/Path(im).name,
             a.width_pct, a.margin_pct, a.opacity)
        print("signed", im)
