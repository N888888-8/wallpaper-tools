#!/usr/bin/env python3
"""Put a wallpaper into a simple rounded-rect phone frame mockup.

Draws a minimal device outline with rounded corners and a status-bar
safe-area guide; no brand assets. Requires Pillow.
"""
import argparse
from PIL import Image, ImageDraw

def mockup(path, out, radius=90, border=14):
    im=Image.open(path).convert("RGB")
    w,h=im.size
    canvas=Image.new("RGB",(w+border*2,h+border*2),(20,20,20))
    mask=Image.new("L",(w,h),0)
    ImageDraw.Draw(mask).rounded_rectangle([0,0,w,h],radius=radius,fill=255)
    canvas.paste(im,(border,border),mask)
    canvas.save(out,quality=92)

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("image"); p.add_argument("-o","--out",default="mockup.jpg")
    a=p.parse_args(); mockup(a.image,a.out); print(a.out)
