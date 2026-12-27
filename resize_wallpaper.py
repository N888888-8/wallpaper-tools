#!/usr/bin/env python3
"""Batch resize/crop wallpaper images to device sizes (center crop, no stretch).

Built-in presets for common phones; custom WxH supported. Requires Pillow.
"""
import argparse
from pathlib import Path
from PIL import Image

PRESETS = {
    "iphone-17-pro-max": (1320, 2868),
    "iphone-16-pro": (1206, 2622),
    "duo-outer": (2796, 4068),
    "duo-inner-landscape": (4096, 2882),
    "duo-inner-portrait": (2881, 4096),
    "desktop-4k": (3840, 2160),
}

def fit(img, size):
    tw, th = size
    scale = max(tw/img.size[0], th/img.size[1])
    img = img.resize((int(img.size[0]*scale), int(img.size[1]*scale)), Image.LANCZOS)
    x = (img.size[0]-tw)//2; y = (img.size[1]-th)//2
    return img.crop((x, y, x+tw, y+th))

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("images", nargs="+")
    p.add_argument("--preset", choices=PRESETS, default="iphone-17-pro-max")
    p.add_argument("--size", help="custom WxH, overrides preset")
    p.add_argument("-o", "--out-dir", default="resized")
    a = p.parse_args()
    size = tuple(map(int, a.size.split("x"))) if a.size else PRESETS[a.preset]
    Path(a.out_dir).mkdir(exist_ok=True)
    for im in a.images:
        fit(Image.open(im).convert("RGB"), size).save(
            Path(a.out_dir)/Path(im).name, quality=95)
        print("resized", im, size)
