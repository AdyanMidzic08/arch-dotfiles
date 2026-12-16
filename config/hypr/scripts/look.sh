#!/usr/bin/env bash
# Two looks, switch with ALT+SHIFT+D:  caelestia (left bar, frame, drawer, dock) ↔ classic (waybar on top, dock, island)
#   look.sh toggle    switch to the other look
#   look.sh start     (re)start the remembered look (autostart, end of work mode)
#   look.sh launcher  app launcher in the matching design
HYPR="$HOME/.config/hypr"; STATE="$HYPR/look"
LOOK=$(cat "$STATE" 2>/dev/null); [[ $LOOK == classic ]] || LOOK=caelestia

running() { pgrep -f "^python3 .*/hypr/widgets/$1\.py$" >/dev/null; }
widget() { running "$1" || setsid -f python3 "$HYPR/widgets/$1.py" >/dev/null 2>&1; }
stop() { pkill -f "^python3 .*/hypr/widgets/$1\.py$"; rm -f "$HOME/.cache/$1.pid"; }

start() {
    pkill -x waybar
    for w in dock island caelestia; do stop "$w"; done
    for _ in {1..20}; do pgrep -x waybar >/dev/null || break; sleep 0.1; done
    if [[ $LOOK == caelestia ]]; then
        setsid -f waybar -c "$HOME/.config/waybar/caelestia.jsonc" -s "$HOME/.config/waybar/caelestia.css" >/dev/null 2>&1
    else
        setsid -f waybar >/dev/null 2>&1
    fi
    # in work mode (work-mode.sh) only the bar
    [[ -e $XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE/work-mode ]] && return
    widget desktop; widget panels; widget dock
    if [[ $LOOK == caelestia ]]; then widget caelestia; else widget island; fi
}

case $1 in
    toggle) [[ $LOOK == caelestia ]] && LOOK=classic || LOOK=caelestia; echo "$LOOK" > "$STATE"; start ;;
    start) start ;;
    launcher)
        pkill -x rofi && exit   # already open → close (hold ALT, Space = on/off)
        if [[ $LOOK == caelestia ]]; then exec rofi -show drun -show-icons -markup-rows -theme "$HOME/.config/rofi/caelestia.rasi"
        else exec rofi -show drun -show-icons; fi ;;
    *) echo "look.sh toggle|start|launcher"; exit 1 ;;
esac
