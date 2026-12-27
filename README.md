# wallpaper-tools

Open-source utilities for wallpaper creators, maintained by the Solv Lee / N.HYU wallpaper studio.

## live_photo_batch.py

Batch-convert videos to Apple Live Photo pairs (JPG + MOV) for iPhone lock-screen wallpapers.

- Original dimensions, no crop / no resize
- H.264 / HEVC streams copied without re-encoding (zero quality loss)
- Writes Apple pairing ContentIdentifier into both files
- Each video becomes one zip (IMG_xxxx.JPG + IMG_xxxx.MOV) plus manifest.csv

Requires Python 3.9+ and ffmpeg/ffprobe on PATH. No third-party packages.

```bash
python live_photo_batch.py ./videos -o out --recursive --max-seconds 5
```

## License

MIT
