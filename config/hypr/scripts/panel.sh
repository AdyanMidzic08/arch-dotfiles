#!/usr/bin/env bash
# Opens/closes a popup panel: dashboard | network | system | sketch | night | media | weather
# In the Caelestia look, dashboard, system, media and weather open in the top drawer (widgets/caelestia.py).
name="${1:-dashboard}"
app=panels
case $name in
    dashboard|system|media|weather) [[ $(cat "$HOME/.config/hypr/look" 2>/dev/null) == classic ]] || app=caelestia ;;
esac
if [[ $name == media && $app == panels ]]; then   # classic look: Dynamic Island open/close
    [ -f "$HOME/.cache/island.pid" ] && kill -USR1 "$(cat "$HOME/.cache/island.pid")"
    exit
fi
pidfile="$HOME/.cache/$app.pid"
if ! { [ -f "$pidfile" ] && kill -0 "$(cat "$pidfile")" 2>/dev/null; }; then
    setsid -f python3 "$HOME/.config/hypr/widgets/$app.py" >/dev/null 2>&1
    for _ in $(seq 40); do sleep 0.1; [ -f "$pidfile" ] && kill -0 "$(cat "$pidfile")" 2>/dev/null && break; done
    sleep 0.8
fi
printf '%s' "$name" > "$HOME/.cache/$app.cmd"
kill -USR1 "$(cat "$pidfile")"
