#!/usr/bin/env bash
# For fastfetch: current Theme-Sync theme or wallpaper title
st=$HOME/.config/theme-sync/state.json
case $1 in
  theme)
    m=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("mode","catppuccin"))' "$st" 2>/dev/null)
    case $m in
      sakura) echo "Sakura Red";; purple) echo "Cherry Blossom Purple";; neon) echo "Neon Blue";;
      wallpaper) echo "From wallpaper (auto)";; *) echo "Catppuccin Mocha";;
    esac ;;
  wall)
    w=$(sed -n 's#^wallpaper = DP-1,##p' "$HOME/.config/hypr/hyprpaper.conf" | tail -n1)
    b=$(basename "${w%.*}")
    t=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get(sys.argv[2],""))' "$HOME/.config/theme-sync/titles.json" "$b" 2>/dev/null)
    [[ $w == *.mp4 ]] && icon="▶ " || icon=""
    echo "${icon}${t:-$b}" ;;
esac
