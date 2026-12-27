#!/usr/bin/env python3
"""Extract dominant color palette from an image (median-cut quantization).

Outputs hex colors sorted by coverage; handy for matching UI/accent colors
to a wallpaper. Requires Pillow.
"""
import argparse, collections
from PIL import Image

def palette(path, colors=6):
    im=Image.open(path).convert("RGB").resize((200,200))
    q=im.quantize(colors=colors, method=Image.MEDIANCUT).convert("RGB")
    counts=collections.Counter(q.getdata())
    total=sum(counts.values())
    return [(f"#{r:02X}{g:02X}{b:02X}", round(c/total*100,1)) for (r,g,b),c in counts.most_common()]

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("image"); p.add_argument("--colors",type=int,default=6)
    a=p.parse_args()
    for hexv,pct in palette(a.image,a.colors): print(hexv,f"{pct}%")
