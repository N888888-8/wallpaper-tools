#!/usr/bin/env python3
"""Batch-rename wallpaper files to a consistent scheme (name-01, name-02, ...).

Dry-run by default; pass --apply to actually rename.
"""
import argparse
from pathlib import Path

EXTS={".jpg",".jpeg",".png",".webp"}

def plan(folder,prefix):
    files=sorted(f for f in Path(folder).iterdir() if f.suffix.lower() in EXTS)
    return [(f,f.with_name(f"{prefix}-{i+1:02d}{f.suffix.lower()}")) for i,f in enumerate(files)]

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("folder"); p.add_argument("--prefix",required=True)
    p.add_argument("--apply",action="store_true")
    a=p.parse_args()
    for src,dst in plan(a.folder,a.prefix):
        print(src.name,"->",dst.name)
        if a.apply: src.rename(dst)
