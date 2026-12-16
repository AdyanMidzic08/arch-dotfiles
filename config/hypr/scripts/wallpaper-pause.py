#!/usr/bin/env python3
"""Pauses live wallpapers (mpvpaper) as soon as a window is open on the visible workspace
of a monitor – on an empty desktop the video keeps playing.
Controlled through mpv's IPC socket ($XDG_RUNTIME_DIR/mpvpaper-<MON>.sock, set in
wallpaper-picker.sh). PID: ~/.cache/wallpaper-pause.pid"""
import json, os, socket, subprocess, threading, time

RUN = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
SOCK2 = os.path.join(RUN, "hypr", os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", ""), ".socket2.sock")
EVENTS = ("workspace", "focusedmon", "openwindow", "closewindow", "movewindow",
          "activespecial", "monitoradded", "monitorremoved")

state = {}          # monitor → last pause value sent (True/False)
sock_ids = {}       # monitor → (inode, mtime) of the socket, detects restarted mpvpaper
lock = threading.Lock()
pending = threading.Event()


def hj(*args):
    try:
        return json.loads(subprocess.run(["hyprctl", "-j", *args], capture_output=True,
                                         text=True, timeout=3).stdout or "[]")
    except Exception:
        return []


def mpv(mon, paused):
    path = os.path.join(RUN, f"mpvpaper-{mon}.sock")
    try:
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(1)
            s.connect(path)
            s.sendall(json.dumps({"command": ["set_property", "pause", paused]}).encode() + b"\n")
        return True
    except OSError:
        return False


def apply(force=False):
    with lock:
        busy = {}
        clients = hj("clients")
        for m in hj("monitors"):
            ws = {m.get("activeWorkspace", {}).get("name")}
            sp = m.get("specialWorkspace", {}).get("name")
            if sp and sp != "special:minimized":
                ws.add(sp)
            ws.discard(None)
            busy[m["name"]] = any(c.get("workspace", {}).get("name") in ws and c.get("mapped", True)
                                  for c in clients)
        for mon, paused in busy.items():
            path = os.path.join(RUN, f"mpvpaper-{mon}.sock")
            try:
                st = os.stat(path)
                sid = (st.st_ino, st.st_mtime)
            except OSError:
                sock_ids.pop(mon, None); state.pop(mon, None)
                continue
            if force or state.get(mon) != paused or sock_ids.get(mon) != sid:
                if mpv(mon, paused):
                    state[mon], sock_ids[mon] = paused, sid


def worker():
    while True:
        pending.wait()
        time.sleep(0.15)  # bundle events (e.g. a workspace switch = several events)
        pending.clear()
        apply()
        time.sleep(0.35)  # Hyprland sometimes reports the new state shortly after the event
        apply()


def poll():  # new video (different wallpaper) → set the state again; costs almost nothing
    while True:
        time.sleep(2)
        for mon in list(state) or ["DP-1", "HDMI-A-1"]:
            try:
                st = os.stat(os.path.join(RUN, f"mpvpaper-{mon}.sock"))
                if sock_ids.get(mon) != (st.st_ino, st.st_mtime):
                    pending.set()
            except OSError:
                pass


def main():
    with open(os.path.expanduser("~/.cache/wallpaper-pause.pid"), "w") as f:
        f.write(str(os.getpid()))
    threading.Thread(target=worker, daemon=True).start()
    threading.Thread(target=poll, daemon=True).start()
    apply(force=True)
    while True:
        try:
            with socket.socket(socket.AF_UNIX) as s:
                s.connect(SOCK2)
                buf = b""
                while True:
                    data = s.recv(4096)
                    if not data:
                        break
                    buf += data
                    *lines, buf = buf.split(b"\n")
                    if any(l.split(b">>")[0].decode(errors="ignore").startswith(EVENTS) for l in lines):
                        pending.set()
        except OSError:
            pass
        time.sleep(2)


if __name__ == "__main__":
    main()
