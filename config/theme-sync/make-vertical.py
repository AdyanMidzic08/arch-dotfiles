#!/usr/bin/env python3
"""Builds sharp portrait versions for HDMI-A-1 from the live wallpapers (motionbgs ID).
Load 4K → 9:16 crop where most is happening in the image → 1080x1920 h264.
Usage: make-vertical.py [name ...]   (no arguments: all from live-ids.txt that are still missing)"""
import os, subprocess, sys, tempfile
from PIL import Image, ImageFilter
HOME = os.path.expanduser("~")
OUT = os.path.join(HOME, "Pictures/Wallpapers/vertical")
IDS = os.path.join(HOME, ".config/theme-sync/live-ids.txt")
UA = "Mozilla/5.0 (X11; Linux x86_64) Gecko/20100101 Firefox/130.0"
tmp = tempfile.mkdtemp(prefix="vert-")

def best_x(still, w, h):
    cw = h * 9 / 16
    im = Image.open(still).convert("L")
    im = im.resize((480, round(480 * im.height / im.width)))
    e = im.filter(ImageFilter.FIND_EDGES)
    cols = [0.0] * e.width
    px = e.load()
    for x in range(e.width):
        cols[x] = sum(px[x, y] for y in range(0, e.height, 2))
    win = round(e.width * cw / w)
    best, bx = -1, 0
    for x in range(0, e.width - win + 1):
        mid = (x + win / 2) / e.width - 0.5
        score = sum(cols[x:x + win]) * (1 - 0.8 * mid * mid)   # slight preference for the center
        if score > best:
            best, bx = score, x
    return int(bx / e.width * w) & ~1, int(cw) & ~1

entries = [l.split() for l in open(IDS) if l.strip()]
want = set(sys.argv[1:])
os.makedirs(OUT, exist_ok=True)
for name, vid in entries:
    dst = os.path.join(OUT, name + ".mp4")
    if (want and name not in want) or (not want and os.path.exists(dst)):
        continue
    src = os.path.join(tmp, vid + ".mp4")
    for q in ("4k", "hd"):
        subprocess.run(["curl", "-sL", "-A", UA, "-e", "https://motionbgs.com/", "-o", src,
                        f"https://motionbgs.com/dl/{q}/{vid}"])
        if os.path.getsize(src) > 100000:
            break
    w, h = map(int, subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                    "stream=width,height", "-of", "csv=p=0", src],
                                   capture_output=True, text=True).stdout.strip().split(",")[:2])
    still = os.path.join(tmp, vid + ".jpg")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", "1", "-i", src, "-frames:v", "1", still])
    x, cw = best_x(still, w, h)
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-threads", "4", "-i", src, "-an",
                        "-vf", f"crop={cw}:{h}:{x}:0,scale=1080:1920:flags=lanczos,fps=30",
                        "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
                        "-movflags", "+faststart", dst + ".part.mp4"])
    if r.returncode == 0:
        os.replace(dst + ".part.mp4", dst)
        print(f"OK {name} ({w}x{h}, x={x}) {os.path.getsize(dst)//1048576} MB", flush=True)
    else:
        print("FAIL", name, flush=True)
    os.remove(src)
print("DONE")
