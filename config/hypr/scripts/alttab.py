#!/usr/bin/env python3
"""Alt+Tab window switcher for Hyprland (Lua config) using rofi.

Alt+Tab opens it with the previously used window preselected. While Alt is
held, Tab / Shift+Tab or the arrow keys move the selection; releasing Alt
(or Enter / click) switches. Escape cancels. Typing filters by name.
Hyprland is in submap "alttab" while this runs (keys reach rofi); reset on exit.
A minimized window is moved to the current workspace instead of opening
special:minimized (which would show every minimized window).
"""
import glob
import html
import json
import os
import subprocess
import sys

THEME = os.path.expanduser("~/.config/rofi/alttab.rasi")
HIDE_TITLES = {"DASHBOARD-CYBERPUNK"}  # background dashboard on ws10
MAX_COLS = 6

import atexit


def hl(code):
    subprocess.run(["hyprctl", "eval", code], capture_output=True)


# Don't open a second switcher if one is already showing (that one resets the submap).
if subprocess.run(["pgrep", "-f", "rofi.*alttab.rasi"], capture_output=True).returncode == 0:
    sys.exit(0)
atexit.register(hl, "hl.dispatch(hl.dsp.submap('reset'))")


def icon_map():
    """class (lowercase) -> icon name, from .desktop files."""
    m = {}
    dirs = [os.path.expanduser("~/.local/share/applications"), "/usr/share/applications",
            "/var/lib/flatpak/exports/share/applications"]
    for d in dirs:
        for f in glob.glob(os.path.join(d, "*.desktop")):
            icon = wmclass = None
            try:
                with open(f, errors="ignore") as fh:
                    in_main = False
                    for line in fh:
                        line = line.strip()
                        if line.startswith("["):
                            in_main = line == "[Desktop Entry]"
                        elif in_main and line.startswith("Icon=") and icon is None:
                            icon = line[5:]
                        elif in_main and line.startswith("StartupWMClass="):
                            wmclass = line[15:]
            except OSError:
                continue
            if not icon:
                continue
            base = os.path.basename(f)[:-8].lower()
            m.setdefault(base, icon)
            if wmclass:
                m.setdefault(wmclass.lower(), icon)
    return m


clients = json.loads(subprocess.check_output(["hyprctl", "clients", "-j"]))
clients = [c for c in clients
           if c.get("mapped") and not c.get("hidden") and c["title"] not in HIDE_TITLES
           and c["class"]]
clients.sort(key=lambda c: c["focusHistoryID"])
if not clients:
    sys.exit(0)

icons = icon_map()
rows = []
for c in clients:
    cls = c["class"]
    icon = icons.get(cls.lower()) or icons.get(cls.lower().split(".")[-1]) or cls.lower()
    title = c["title"] or cls
    if len(title) > 22:
        title = title[:21] + "…"
    ws = c["workspace"]["name"]
    ws = "󰐃" if ws.startswith("special") else ws
    label = (f"<b>{html.escape(cls.split('.')[-1].capitalize())}</b>\n"
             f"<span size='small' alpha='70%'>{html.escape(title)} · {html.escape(ws)}</span>")
    rows.append(f"{label}\0icon\x1f{icon}")

cols = min(len(rows), MAX_COLS)
width = cols * 150 + (cols - 1) * 10 + 36 + 4
selected = 1 if len(rows) > 1 else 0

cmd = [
    "rofi", "-dmenu", "-i", "-markup-rows", "-sep", "\x1e", "-eh", "2", "-format", "i", "-no-custom",
    "-theme", THEME, "-selected-row", str(selected),
    "-theme-str", f"window {{ width: {width}px; }} listview {{ columns: {cols}; }}",
    "-kb-cancel", "Escape,Alt+Escape",
    "-kb-accept-entry", "!Alt+Alt_L,!Alt_L,Return,KP_Enter",
    "-kb-element-next", "Tab,Alt+Tab,Right,Alt+Right,Down,Alt+Down",
    "-kb-element-prev", "ISO_Left_Tab,Alt+ISO_Left_Tab,Alt+Shift+ISO_Left_Tab,Left,Alt+Left,Up,Alt+Up",
    "-kb-row-left", "", "-kb-row-right", "", "-kb-row-tab", "",
    "-kb-row-up", "", "-kb-row-down", "", "-kb-row-first", "", "-kb-row-last", "",
    "-kb-move-char-back", "", "-kb-move-char-forward", "",
    "-kb-mode-next", "", "-kb-mode-previous", "",
]
res = subprocess.run(cmd, input="\x1e".join(rows), capture_output=True, text=True)
out = res.stdout.strip()
if res.returncode != 0 or not out.isdigit():
    sys.exit(0)

hl("hl.dispatch(hl.dsp.submap('reset'))")
c = clients[int(out)]
addr = c["address"]
if c["workspace"]["name"] == "special:minimized":
    hl(f"RestoreMinimized('{addr}')")  # back to the monitor it was minimized from
else:
    hl(f"hl.dispatch(hl.dsp.focus({{window='address:{addr}'}}))")
