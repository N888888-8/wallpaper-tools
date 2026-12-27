#!/usr/bin/env python3
"""Make a 3-panel preview strip from wallpaper variants (side-by-side contact sheet).

Useful for showing lock/home variants of one artwork in a single image.
Requires Pillow.
"""
import argparse
from PIL import Image

def strip(paths, height=1200, gap=12, bg=(0,0,0)):
    imgs=[]
    for p in paths:
        im=Image.open(p).convert("RGB")
        scale=height/im.size[1]
        imgs.append(im.resize((int(im.size[0]*scale),height),Image.LANCZOS))
    w=sum(i.size[0] for i in imgs)+gap*(len(imgs)+1)
    canvas=Image.new("RGB",(w,height+gap*2),bg)
    x=gap
    for im in imgs:
        canvas.paste(im,(x,gap)); x+=im.size[0]+gap
    return canvas

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("images",nargs="+")
    p.add_argument("--height",type=int,default=1200); p.add_argument("-o","--out",default="preview-strip.jpg")
    a=p.parse_args(); strip(a.images,a.height).save(a.out,quality=92); print(a.out)
