#!/usr/bin/env bash
# Work mode on/off (ALT+SHIFT+P): no animations, still frame instead of video, no widgets, no ALT+0 dashboard.
# Waybar, notifications and all programs are left alone.
# The flag lives in the folder of the Hyprland session → after a reboot/logout everything is back to normal.
FLAG="$XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE/work-mode"
HYPR="$HOME/.config/hypr"
WIDGETS=(desktop dock island panels caelestia)

effects() {  # true|false
    hyprctl eval "hl.config({ animations = { enabled = $1 }, decoration = { blur = { enabled = $1 }, shadow = { enabled = $1 } } })" >/dev/null
}

if [[ -e $FLAG ]]; then
    rm -f "$FLAG"
    effects true
    bash "$HYPR/scripts/look.sh" start
    bash "$HYPR/scripts/wallpaper-picker.sh" daemon
    setsid -f python3 "$HYPR/scripts/wallpaper-pause.py" >/dev/null 2>&1
    bash "$HYPR/scripts/dashboard.sh"
    notify-send -a 'Work mode' "Work mode off" "Animations, live wallpaper and widgets are back."
else
    touch "$FLAG"   # first: from now on picker and Theme-Sync do not restart anything
    effects false
    pkill -f "^python3 .*/hypr/scripts/wallpaper-pause\.py$"
    for w in "${WIDGETS[@]}"; do
        pkill -f "^python3 .*/hypr/widgets/$w\.py$"
        rm -f "$HOME/.cache/$w.pid"   # otherwise ALT+I/A would signal an unrelated PID
    done
    pkill -x mpvpaper   # the still frame from awww is already underneath
    rm -f "$HOME"/.cache/mpvpaper-*.pid
    for pid in $(pgrep -f "^kitty .*cyberpunk-dashboard\.conf"); do
        pkill -P "$pid"; kill "$pid" 2>/dev/null
    done
    notify-send -a 'Work mode' "Work mode on" "$(free -h | awk '/^Mem/{print $7}') RAM available. ALT+SHIFT+P switches back."
fi
