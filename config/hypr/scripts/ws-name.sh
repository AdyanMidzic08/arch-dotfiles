#!/usr/bin/env bash
# Name the current workspace (ALT+SHIFT+E), max. 5 characters, empty = remove the name.
# Only labels the left bar (waybar/workspace-names.json), Hyprland itself is left alone.
id=$(hyprctl -j activeworkspace | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])') || exit 1
name=$(rofi -dmenu -p "Name for workspace $id" -theme-str 'listview { lines: 0; } entry { placeholder: "max. 5 characters, empty = delete"; }' </dev/null) || exit 0
python3 - "$id" "$name" <<'P' && pkill -USR2 -x waybar
import html, json, os, sys
p = os.path.expanduser("~/.config/waybar/workspace-names.json")
icons = json.load(open(p))["hyprland/workspaces#named"]["format-icons"]
ws, name = sys.argv[1], sys.argv[2].strip()[:5]
icons.pop(ws, None)
if name:
    icons[ws] = html.escape(name)   # waybar reads Pango markup
with open(p + ".tmp", "w") as f:
    json.dump({"hyprland/workspaces#named": {"format-icons": icons}}, f, ensure_ascii=False, indent=1)
os.replace(p + ".tmp", p)
P
