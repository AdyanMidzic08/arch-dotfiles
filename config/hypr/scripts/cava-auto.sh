#!/usr/bin/env bash
# Starts cava on the current audio output and restarts it
# when the output changes or cava crashes.
CONFIG="$HOME/.config/cava/config"   # Catppuccin gradient
TMP_CONFIG="$(mktemp)"
TTY="$(tty)"   # real kitty terminal (/dev/pts/N)
CAVA_PID=""; LAST_MONITOR=""

cleanup() { [[ -n "$CAVA_PID" ]] && kill "$CAVA_PID" 2>/dev/null; rm -f "$TMP_CONFIG"; }
trap cleanup EXIT

while true; do
    SINK="$(pactl get-default-sink 2>/dev/null)"
    if [[ -n "$SINK" ]]; then
        MONITOR="${SINK}.monitor"
        if [[ "$MONITOR" != "$LAST_MONITOR" ]] || ! kill -0 "$CAVA_PID" 2>/dev/null; then
            [[ -n "$CAVA_PID" ]] && { kill "$CAVA_PID" 2>/dev/null; wait "$CAVA_PID" 2>/dev/null; }
            sed -E -e 's/^method = .*/method = pipewire/' -e "s|^source = .*|source = $MONITOR|" \
                "$CONFIG" > "$TMP_CONFIG"
            # In the background cava would get /dev/null as input → no terminal size → empty window.
            # Deliberately $TTY (/dev/pts/N) and not /dev/tty: with /dev/tty cava thinks it is on the
            # Linux console and draws letters instead of bars.
            cava -p "$TMP_CONFIG" <"$TTY" &
            CAVA_PID=$!
            LAST_MONITOR="$MONITOR"
            LAST_MTIME="$(stat -c %Y "$CONFIG")"
        elif [[ "$(stat -c %Y "$CONFIG")" != "$LAST_MTIME" ]]; then
            # Theme-Sync changed the colors → rebuild the copy, cava reloads colors on USR2
            sed -E -e 's/^method = .*/method = pipewire/' -e "s|^source = .*|source = $MONITOR|" \
                "$CONFIG" > "$TMP_CONFIG"
            kill -USR2 "$CAVA_PID" 2>/dev/null
            LAST_MTIME="$(stat -c %Y "$CONFIG")"
        fi
    fi
    sleep 1
done
