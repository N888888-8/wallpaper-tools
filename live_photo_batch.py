#!/usr/bin/env python3
"""Batch-convert videos to Apple Live Photo pairs (JPG + MOV) for iPhone lock-screen wallpapers.

- Original dimensions, no crop / no resize.
- H.264 / HEVC video streams are copied without re-encoding (zero quality loss).
  Other codecs are re-encoded once at high quality (HEVC if available, else H.264).
- Writes the Apple pairing ContentIdentifier into both files:
  JPG EXIF Apple MakerNote tag 0x0011, MOV moov/meta keys+ilst.
- Each video becomes one zip containing IMG_xxxx.JPG + IMG_xxxx.MOV,
  plus a manifest.csv describing every output.

Requires: Python 3.9+, ffmpeg + ffprobe on PATH. No third-party Python packages.

Examples:
  python live_photo_batch.py video1.mp4 video2.mp4 -o out
  python live_photo_batch.py ./videos -o out --recursive
  python live_photo_batch.py ./videos -o out --max-seconds 5 --cover-at 0.5
"""

import argparse
import csv
import json
import struct
import subprocess
import sys
import uuid
import zipfile
from datetime import datetime
from pathlib import Path

VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".hevc", ".h265"}


# ---------------------------------------------------------------- ffprobe/ffmpeg

def run(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"command failed: {' '.join(map(str, cmd))}\n{proc.stderr[-2000:]}")
    return proc


def probe(path: Path) -> dict:
    out = run([
        "ffprobe", "-v", "error", "-show_streams", "-show_format",
        "-of", "json", str(path),
    ]).stdout
    return json.loads(out)


def has_encoder(name: str) -> bool:
    proc = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"],
                          capture_output=True, text=True)
    return any(line.split()[1:2] == [name] for line in proc.stdout.splitlines()
               if len(line.split()) > 1)


# ---------------------------------------------------------------- MOV meta injection

def _box(typ: bytes, payload: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(payload), typ) + payload


def build_meta(uuid_str: str) -> bytes:
    """QuickTime moov/meta (no version/flags) with mdta keys + ilst, matching
    the structure iPhone-native Live Photos carry."""
    entries = [
        ("com.apple.quicktime.content.identifier", 1, uuid_str.encode("ascii")),
        ("com.apple.quicktime.live-photo.auto", 22, b"\x01"),
        ("com.apple.quicktime.full-frame-rate-playback-intent", 21,
         struct.pack(">q", 1)),
        ("com.apple.quicktime.live-photo.vitality-score", 23,
         struct.pack(">f", 1.0)),
        ("com.apple.quicktime.live-photo.vitality-scoring-version", 21,
         struct.pack(">q", 4)),
    ]
    hdlr = _box(b"hdlr", struct.pack(">I", 0) + struct.pack(">I", 0) + b"mdta"
                + b"\x00" * 12)
    keys_payload = struct.pack(">II", 0, len(entries))
    for name, _t, _v in entries:
        keys_payload += _box(b"mdta", name.encode("ascii"))
    keys = _box(b"keys", keys_payload)
    ilst_payload = b""
    for i, (_name, dtype, value) in enumerate(entries, start=1):
        data = _box(b"data", struct.pack(">II", dtype, 0) + value)
        ilst_payload += struct.pack(">II", 8 + len(data), i) + data
    ilst = _box(b"ilst", ilst_payload)
    return _box(b"meta", hdlr + keys + ilst)


def _top_boxes(data: bytes):
    boxes = []
    off = 0
    while off + 8 <= len(data):
        size, typ = struct.unpack(">I4s", data[off:off + 8])
        hdr = 8
        if size == 1:
            size = struct.unpack(">Q", data[off + 8:off + 16])[0]
            hdr = 16
        elif size == 0:
            size = len(data) - off
        if size < hdr or off + size > len(data):
            break
        boxes.append((typ, off, size, hdr))
        off += size
    return boxes


def _children(data: bytes, start: int, end: int):
    boxes = []
    off = start
    while off + 8 <= end:
        size, typ = struct.unpack(">I4s", data[off:off + 8])
        hdr = 8
        if size == 1:
            size = struct.unpack(">Q", data[off + 8:off + 16])[0]
            hdr = 16
        elif size == 0:
            size = end - off
        if size < hdr or off + size > end:
            break
        boxes.append((typ, off, size, hdr))
        off += size
    return boxes


def _patch_chunk_offsets(moov: bytearray, delta: int):
    """Shift stco/co64 entries by delta (needed when moov sits before mdat)."""
    if delta == 0:
        return

    def walk(start, end):
        for typ, off, size, hdr in _children(bytes(moov), start, end):
            body = off + hdr
            if typ in (b"moov", b"trak", b"mdia", b"minf", b"stbl"):
                walk(body, off + size)
            elif typ == b"stco":
                count = struct.unpack(">I", moov[body + 4:body + 8])[0]
                for i in range(count):
                    p = body + 8 + 4 * i
                    val = struct.unpack(">I", moov[p:p + 4])[0]
                    struct.pack_into(">I", moov, p, val + delta)
            elif typ == b"co64":
                count = struct.unpack(">I", moov[body + 4:body + 8])[0]
                for i in range(count):
                    p = body + 8 + 8 * i
                    val = struct.unpack(">Q", moov[p:p + 8])[0]
                    struct.pack_into(">Q", moov, p, val + delta)

    walk(0, len(moov))


def inject_mov_meta(path: Path, uuid_str: str):
    data = path.read_bytes()
    boxes = _top_boxes(data)
    moov = next((b for b in boxes if b[0] == b"moov"), None)
    mdat = next((b for b in boxes if b[0] == b"mdat"), None)
    if moov is None:
        raise RuntimeError(f"{path}: no moov box")
    _typ, m_off, m_size, m_hdr = moov
    moov_bytes = bytearray(data[m_off:m_off + m_size])
    # drop any existing top-level meta inside moov
    for typ, off, size, _hdr in _children(bytes(moov_bytes), m_hdr, len(moov_bytes)):
        if typ == b"meta":
            del moov_bytes[off:off + size]
            break
    meta = build_meta(uuid_str)
    moov_bytes += meta
    struct.pack_into(">I", moov_bytes, 0, len(moov_bytes))
    delta = len(moov_bytes) - m_size
    if mdat is not None and m_off < mdat[1]:
        _patch_chunk_offsets(moov_bytes, delta)
    new_data = data[:m_off] + bytes(moov_bytes) + data[m_off + m_size:]
    path.write_bytes(new_data)


def read_mov_uuid(path: Path):
    out = run(["ffprobe", "-v", "error", "-show_entries",
               "format_tags=com.apple.quicktime.content.identifier",
               "-of", "default=noprint_wrappers=1:nokey=1", str(path)]).stdout.strip()
    return out or None


# ---------------------------------------------------------------- JPG EXIF injection

def build_makernote(uuid_str: str) -> bytes:
    uuid_bytes = uuid_str.encode("ascii") + b"\x00"          # 37 bytes
    header = b"Apple iOS\x00" + struct.pack(">H", 1) + b"MM"
    # one entry: tag 0x0011, type ASCII(2), count 37, offset 32 (from makernote start)
    entry = struct.pack(">HHII", 0x0011, 2, len(uuid_bytes), 32)
    return header + struct.pack(">H", 1) + entry + struct.pack(">I", 0) + uuid_bytes


def build_exif_app1(width: int, height: int, uuid_str: str) -> bytes:
    makernote = build_makernote(uuid_str)
    make = b"Apple\x00"
    dt = datetime.now().strftime("%Y:%m:%d %H:%M:%S").encode("ascii") + b"\x00"

    # TIFF layout (big-endian), offsets relative to TIFF header start:
    # 0  header (8)
    # 8  IFD0: count(2) + 2 entries(24) + next(4) = 30  -> ends 38
    # 38 ExifIFD: count(2) + 4 entries(48) + next(4) = 54 -> ends 92
    # 92 data: make(6) + datetime(20) + makernote
    ifd0_off = 8
    exif_off = ifd0_off + 2 + 2 * 12 + 4
    data_off = exif_off + 2 + 4 * 12 + 4
    make_off = data_off
    dt_off = make_off + len(make)
    mn_off = dt_off + len(dt)

    def entry(tag, typ, count, value4):
        return struct.pack(">HHI", tag, typ, count) + value4

    def long_entry(tag, value):
        return entry(tag, 4, 1, struct.pack(">I", value))

    tiff = b"MM" + struct.pack(">HI", 42, ifd0_off)
    tiff += struct.pack(">H", 2)
    tiff += entry(0x010F, 2, len(make), struct.pack(">I", make_off))   # Make
    tiff += long_entry(0x8769, exif_off)                               # ExifIFD ptr
    tiff += struct.pack(">I", 0)
    tiff += struct.pack(">H", 4)
    tiff += long_entry(0xA002, width)                                  # PixelXDimension
    tiff += long_entry(0xA003, height)                                 # PixelYDimension
    tiff += entry(0x9003, 2, len(dt), struct.pack(">I", dt_off))       # DateTimeOriginal
    tiff += entry(0x927C, 7, len(makernote), struct.pack(">I", mn_off))  # MakerNote
    tiff += struct.pack(">I", 0)
    tiff += make + dt + makernote

    payload = b"Exif\x00\x00" + tiff
    return b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload


def inject_jpg_exif(path: Path, width: int, height: int, uuid_str: str):
    data = path.read_bytes()
    if data[:2] != b"\xff\xd8":
        raise RuntimeError(f"{path}: not a JPEG")
    # strip any existing APP1 Exif segment right after SOI
    rest = data[2:]
    if rest[:2] == b"\xff\xe1":
        seg_len = struct.unpack(">H", rest[2:4])[0]
        if rest[4:10] == b"Exif\x00\x00":
            rest = rest[2 + seg_len:]
    path.write_bytes(data[:2] + build_exif_app1(width, height, uuid_str) + rest)


def read_jpg_uuid(path: Path):
    data = path.read_bytes()
    marker = data.find(b"Apple iOS\x00")
    if marker < 0:
        return None
    # UUID sits at makernote offset 32
    raw = data[marker + 32:marker + 32 + 36]
    try:
        return raw.decode("ascii")
    except UnicodeDecodeError:
        return None


# ---------------------------------------------------------------- conversion

def convert_one(src: Path, out_dir: Path, index: int, cover_at: float,
                max_seconds: float | None) -> dict:
    info = probe(src)
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video is None:
        raise RuntimeError(f"{src}: no video stream")
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    width, height = int(video["width"]), int(video["height"])
    codec = video.get("codec_name", "")
    duration = float(info.get("format", {}).get("duration") or video.get("duration") or 0)

    stem = f"IMG_{index:04d}"
    pair_dir = out_dir / stem
    pair_dir.mkdir(parents=True, exist_ok=True)
    mov_path = pair_dir / f"{stem}.MOV"
    jpg_path = pair_dir / f"{stem}.JPG"
    pair_uuid = str(uuid.uuid4()).upper()

    trim = []
    eff_duration = duration
    if max_seconds and duration > max_seconds:
        trim = ["-t", f"{max_seconds:.3f}"]
        eff_duration = max_seconds

    # --- MOV ---
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(src)]
    if audio is None:
        cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-shortest"]
    cmd += trim
    if codec in ("h264", "hevc"):
        cmd += ["-map", "0:v:0", "-c:v", "copy"]
        video_mode = f"copy ({codec}, zero re-encode)"
    elif has_encoder("libx265"):
        cmd += ["-map", "0:v:0", "-c:v", "libx265", "-crf", "16",
                "-preset", "medium", "-tag:v", "hvc1", "-pix_fmt", "yuv420p"]
        video_mode = f"re-encode HEVC crf16 (source {codec})"
    else:
        cmd += ["-map", "0:v:0", "-c:v", "libx264", "-crf", "14",
                "-preset", "medium", "-pix_fmt", "yuv420p"]
        video_mode = f"re-encode H.264 crf14 (source {codec})"
    if audio is not None:
        cmd += ["-map", "0:a:0"]
        cmd += ["-c:a", "copy"] if audio.get("codec_name") == "aac" \
            else ["-c:a", "aac", "-b:a", "160k"]
    else:
        cmd += ["-map", "1:a:0", "-c:a", "aac", "-b:a", "32k"]
    cmd += ["-f", "mov", str(mov_path)]
    run(cmd)
    inject_mov_meta(mov_path, pair_uuid)

    # --- JPG cover frame (original size) ---
    cover_t = cover_at if cover_at > 1 else max(0.0, eff_duration * cover_at)
    cover_t = min(cover_t, max(0.0, eff_duration - 0.05))
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{cover_t:.3f}", "-i", str(src),
         "-frames:v", "1", "-q:v", "2", str(jpg_path)])
    inject_jpg_exif(jpg_path, width, height, pair_uuid)

    # --- verify pairing + decode ---
    mov_uuid = read_mov_uuid(mov_path)
    jpg_uuid = read_jpg_uuid(jpg_path)
    if mov_uuid != pair_uuid or jpg_uuid != pair_uuid:
        raise RuntimeError(f"{src}: pairing check failed "
                           f"(mov={mov_uuid}, jpg={jpg_uuid}, want={pair_uuid})")
    run(["ffmpeg", "-v", "error", "-i", str(mov_path), "-f", "null", "-"])

    # --- zip the pair ---
    zip_path = out_dir / f"{src.stem}-live-photo.zip"
    n = 2
    while zip_path.exists():
        zip_path = out_dir / f"{src.stem}-live-photo-{n}.zip"
        n += 1
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(jpg_path, jpg_path.name)
        zf.write(mov_path, mov_path.name)

    warning = ""
    if eff_duration > 5:
        warning = f"{eff_duration:.1f}s is long for a lock-screen Live Photo; consider --max-seconds 5"
    return {
        "source": str(src), "zip": zip_path.name, "pair": stem,
        "width": width, "height": height, "duration_s": round(eff_duration, 2),
        "video": video_mode, "uuid": pair_uuid, "warning": warning,
    }


def collect_inputs(paths, recursive):
    files = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            it = p.rglob("*") if recursive else p.glob("*")
            files += sorted(f for f in it if f.is_file()
                            and f.suffix.lower() in VIDEO_EXTS)
        elif p.is_file():
            files.append(p)
        else:
            print(f"skip (not found): {p}", file=sys.stderr)
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("inputs", nargs="+", help="video files and/or folders")
    ap.add_argument("-o", "--out", default="live-photo-out", help="output folder")
    ap.add_argument("--recursive", action="store_true", help="search folders recursively")
    ap.add_argument("--start-number", type=int, default=1,
                    help="first IMG_ number (default 1)")
    ap.add_argument("--cover-at", type=float, default=0.5,
                    help="cover frame position: fraction 0-1 of duration, or seconds if >1 (default 0.5)")
    ap.add_argument("--max-seconds", type=float, default=None,
                    help="trim videos longer than this (default: keep full length)")
    args = ap.parse_args(argv)

    files = collect_inputs(args.inputs, args.recursive)
    if not files:
        print("no video files found", file=sys.stderr)
        return 1
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    rows, failures = [], []
    for i, src in enumerate(files):
        try:
            row = convert_one(src, out_dir, args.start_number + i,
                              args.cover_at, args.max_seconds)
            rows.append(row)
            print(f"OK  {src.name} -> {row['zip']}  "
                  f"{row['width']}x{row['height']} {row['duration_s']}s  {row['video']}"
                  + (f"  WARN: {row['warning']}" if row["warning"] else ""))
        except Exception as exc:  # keep the batch going
            failures.append((str(src), str(exc)))
            print(f"FAIL {src}: {exc}", file=sys.stderr)

    if rows:
        with open(out_dir / "manifest.csv", "w", newline="", encoding="utf-8-sig") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
    print(f"\ndone: {len(rows)} ok, {len(failures)} failed -> {out_dir}")
    return 0 if rows and not failures else (0 if rows else 1)


if __name__ == "__main__":
    sys.exit(main())
