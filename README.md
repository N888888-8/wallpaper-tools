# wallpaper-tools

Open-source utilities for wallpaper creators, maintained by the Solv Lee / N.HYU wallpaper studio. Small, dependency-light scripts we use in daily production, shared as-is.

## Tools

### live_photo_batch.py
Batch-convert videos to Apple Live Photo pairs (JPG + MOV) for iPhone lock-screen wallpapers.
- Original dimensions, no crop / no resize
- H.264 / HEVC streams copied without re-encoding (zero quality loss)
- Writes Apple pairing ContentIdentifier into both files
- Each video becomes one zip (IMG_xxxx.JPG + IMG_xxxx.MOV) plus manifest.csv
- Requires Python 3.9+ and ffmpeg/ffprobe. No third-party packages.

```bash
python live_photo_batch.py ./videos -o out --recursive --max-seconds 5
```

### sign_wallpaper.py
Composite a creator signature onto wallpapers: bottom-center, width/margin as % of image, opacity control, auto light/dark variant by background luminance. Requires Pillow.

```bash
python sign_wallpaper.py *.jpg --sig-light sig-light.png --sig-dark sig-dark.png
```

### resize_wallpaper.py
Batch center-crop resize to device sizes (iPhone models, 4K/2K desktop) without stretching. Requires Pillow.

```bash
python resize_wallpaper.py *.jpg --preset iphone-17-pro-max
```

### preview_strip.py
Side-by-side contact sheet from wallpaper variants for one-image previews.

### color_palette.py
Extract dominant colors (hex + coverage %) to match UI/accent colors to a wallpaper.

### phone_mockup.py
Minimal rounded-rect phone frame mockup, no brand assets.

### blur_background.py
Blurred + darkened background version for lock-screen depth pairs.

### watermark_preview.py
Faint diagonal tiled watermark for sharing previews without clean originals.

### batch_rename.py
Consistent batch renaming (dry-run by default).

## License
MIT
