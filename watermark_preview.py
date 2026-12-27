#!/usr/bin/env python3
"""Tile a faint diagonal watermark text across preview images.

For sharing previews without giving away clean originals. Requires Pillow.
"""
import argparse
from PIL import Image, ImageDraw, ImageFont

def watermark(path, out, text, opacity=36, step=420):
    im=Image.open(path).convert("RGBA")
    layer=Image.new("RGBA",im.size,(0,0,0,0))
    d=ImageDraw.Draw(layer)
    try: font=ImageFont.truetype("DejaVuSans-Bold.ttf",64)
    except OSError: font=ImageFont.load_default()
    for y in range(-step,im.size[1]+step,step):
        for x in range(-step,im.size[0]+step,step):
            d.text((x,y),text,font=font,fill=(255,255,255,opacity))
    layer=layer.rotate(24,expand=False)
    Image.alpha_composite(im,layer).convert("RGB").save(out,quality=92)

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("image"); p.add_argument("--text",required=True)
    p.add_argument("-o","--out",default="watermarked.jpg")
    a=p.parse_args(); watermark(a.image,a.out,a.text); print(a.out)
