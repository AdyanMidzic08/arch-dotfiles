#!/usr/bin/env bash
# Screen recording (button in the notification center, ALT + O).
#   record.sh          → start (drag an area OR click a monitor) or stop the running recording
#   record.sh status   → JSON for the waybar module custom/recording
# Videos go to ~/Videos/Recordings, sound = whatever comes out of the speakers.
DIR="$HOME/Videos/Recordings"
PIDFILE="$HOME/.cache/record.pid"
STARTFILE="$HOME/.cache/record.start"
FILEFILE="$HOME/.cache/record.file"

running() { [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; }
bar() { pkill -RTMIN+8 -x waybar; }

if [ "$1" = status ]; then
  if running; then
    s=$(( $(date +%s) - $(cat "$STARTFILE") ))
    printf '{"text":"● REC %02d:%02d","class":"rec","tooltip":"Recording – click to stop"}\n' $((s/60)) $((s%60))
  else
    echo '{"text":"","class":"idle"}'
  fi
  exit 0
fi

# ---------- Stop ----------
if running; then
  pid=$(cat "$PIDFILE")
  kill -INT "$pid"
  while kill -0 "$pid" 2>/dev/null; do sleep 0.1; done
  FILE=$(cat "$FILEFILE")
  rm -f "$PIDFILE" "$STARTFILE" "$FILEFILE"
  bar
  if [ -s "$FILE" ]; then
    wl-copy --type text/uri-list "file://$FILE"
    ACTION=$(notify-send -i video-x-generic -A play=Play -A folder="Open folder" \
             "Recording saved" "$(basename "$FILE")  (file in clipboard)")
    case "$ACTION" in
      play)   setsid -f mpv "$FILE" >/dev/null 2>&1 ;;
      folder) setsid -f nemo "$FILE" >/dev/null 2>&1 ;;
    esac
  else
    notify-send -u critical "Recording failed" "See ~/.cache/record.log"
  fi
  exit 0
fi

# ---------- Start ----------
if ! command -v wf-recorder >/dev/null; then
  notify-send -u critical "wf-recorder is missing" "Install with: sudo pacman -S wf-recorder"
  exit 1
fi
# Drag = area, click on a monitor = whole monitor, Esc = cancel
GEO=$(slurp -o -b 1e1e2e88 -c f38ba8ff -w 2) || exit 0
# x264 needs an even width/height
read -r XY WH <<<"$GEO"
W=${WH%x*}; H=${WH#*x}
GEO="$XY $((W/2*2))x$((H/2*2))"

mkdir -p "$DIR"
FILE="$DIR/recording-$(date +%Y-%m-%d_%H-%M-%S).mp4"
MON="$(pactl get-default-sink).monitor"

setsid wf-recorder -g "$GEO" --audio="$MON" -f "$FILE" \
  -c libx264 -p preset=veryfast -p crf=20 -x yuv420p >"$HOME/.cache/record.log" 2>&1 &
echo $! >"$PIDFILE"
date +%s >"$STARTFILE"
echo "$FILE" >"$FILEFILE"
sleep 0.5
if running; then
  notify-send -t 1500 -i media-record "Recording" "To stop, click ● REC in the bar"
else
  rm -f "$PIDFILE" "$STARTFILE" "$FILEFILE"
  notify-send -u critical "Recording could not start" "$(tail -n 3 "$HOME/.cache/record.log")"
fi
bar
