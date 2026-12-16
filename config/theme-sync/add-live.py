#!/usr/bin/env python3
"""Add new live wallpapers from motionbgs: add-live.py <slug>:<id> ...
→ ~/Pictures/Wallpapers/<slug>-NN.mp4 + still frame/preview (gallery) + portrait version + live-ids.txt"""
import os, subprocess, sys
HOME = os.path.expanduser("~")
W = os.path.join(HOME, "Pictures/Wallpapers")
LIVE = os.path.join(HOME, ".cache/theme-sync/live")
IDS = os.path.join(HOME, ".config/theme-sync/live-ids.txt")
UA = "Mozilla/5.0 (X11; Linux x86_64) Gecko/20100101 Firefox/130.0"
os.makedirs(LIVE, exist_ok=True)
known = {l.split()[1]: l.split()[0] for l in open(IDS) if l.strip()}
names = []
for arg in sys.argv[1:]:
    slug, vid = arg.split(":")
    if vid in known:
        print("already there:", known[vid], flush=True); continue
    n = 1
    while any(f.startswith(f"{slug}-{n:02d}.") for f in os.listdir(W)):
        n += 1
    name = f"{slug}-{n:02d}"
    dst = os.path.join(W, name + ".mp4")
    subprocess.run(["curl", "-sL", "-A", UA, "-e", "https://motionbgs.com/", "-o", dst + ".part",
                    f"https://motionbgs.com/dl/hd/{vid}"])
    if not os.path.exists(dst + ".part") or os.path.getsize(dst + ".part") < 100000:
        print("FAIL", vid, flush=True); continue
    os.replace(dst + ".part", dst)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", "1", "-i", dst, "-frames:v", "1", "-q:v", "3",
                    os.path.join(LIVE, name + ".jpg")])
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-t", "6", "-i", dst, "-vf",
                    "fps=12,scale=320:180:force_original_aspect_ratio=increase,crop=320:180,split[a][b];"
                    "[a]palettegen=max_colors=200:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=3",
                    os.path.join(LIVE, name + ".gif")])
    open(IDS, "a").write(f"{name} {vid}\n")
    known[vid] = name
    names.append(name)
    print("OK", name, vid, flush=True)
if names:
    subprocess.run(["python3", os.path.join(HOME, ".config/theme-sync/make-vertical.py")] + names)
print("ALL DONE")
