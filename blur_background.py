#!/usr/bin/env python3
"""Generate a blurred-background version of a wallpaper (for lock-screen depth pairs).

Scales image to fill canvas, gaussian-blurs, darkens slightly. Requires Pillow.
"""
import argparse
from PIL import Image, ImageFilter, ImageEnhance

def blurred(path, out, radius=40, darken=0.85):
    im=Image.open(path).convert("RGB")
    bg=im.filter(ImageFilter.GaussianBlur(radius))
    bg=ImageEnhance.Brightness(bg).enhance(darken)
    bg.save(out,quality=92)

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("image"); p.add_argument("-o","--out",default="blurred.jpg")
    p.add_argument("--radius",type=int,default=40)
    a=p.parse_args(); blurred(a.image,a.out,a.radius); print(a.out)
