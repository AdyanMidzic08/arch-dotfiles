#!/usr/bin/env bash
# Screenshot: region | window | screen  → clipboard + ~/Pictures/Screenshots, then edit with satty
DIR="$HOME/Pictures/Screenshots"; mkdir -p "$DIR"
FILE="$DIR/$(date +%Y-%m-%d_%H-%M-%S).png"
case "$1" in
  window) GEO=$(hyprctl activewindow -j | jq -r '"\(.at[0]),\(.at[1]) \(.size[0])x\(.size[1])"'); grim -g "$GEO" "$FILE" ;;
  screen) grim -o "$(hyprctl activeworkspace -j | jq -r .monitor)" "$FILE" ;;
  *)      GEO=$(slurp -b 1e1e2e88 -c cba6f7ff -w 2) || exit 0; grim -g "$GEO" "$FILE" ;;
esac
[ -f "$FILE" ] || exit 1
wl-copy < "$FILE"
ACTION=$(notify-send -i "$FILE" -A edit=Edit "Screenshot saved" "Copied to clipboard")
[ "$ACTION" = edit ] && command -v satty >/dev/null && satty -f "$FILE" --output-filename "$FILE" --copy-command wl-copy
