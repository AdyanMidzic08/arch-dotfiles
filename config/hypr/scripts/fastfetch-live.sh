#!/bin/bash
# Dashboard fastfetch (ALT+0): redraws as soon as the wallpaper or Theme-Sync colors change
files=("$HOME/.config/theme-sync/state.json" "$HOME/.config/hypr/hyprpaper.conf" "$HOME/.config/fastfetch/config.jsonc")
last=""
while :; do
    cur=$(stat -c %Y "${files[@]}" 2>/dev/null | tr '\n' ' ')
    if [[ $cur != "$last" ]]; then
        [[ -n $last ]] && sleep 1   # Theme-Sync is still writing – wait a moment
        last=$(stat -c %Y "${files[@]}" 2>/dev/null | tr '\n' ' ')
        clear; fastfetch
    fi
    sleep 2
done
