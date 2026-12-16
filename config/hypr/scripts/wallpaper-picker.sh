#!/usr/bin/env bash
# Anime wallpaper picker per monitor.  Usage:
#   wallpaper-picker.sh            → pick an anime first, then an image (for the focused monitor)
#   wallpaper-picker.sh random     → "anime combo": one random anime on ALL monitors
#   wallpaper-picker.sh random naruto → combo from a specific anime
# File names:  <anime>-NN.ext   (e.g. naruto-03.jpg, attack-on-titan-01.png)
# Landscape: ~/Pictures/Wallpapers   Portrait: ~/Pictures/Wallpapers/vertical
BASE="$HOME/Pictures/Wallpapers"
THEME="$HOME/.config/rofi/wallpaper-gallery.rasi"
CONF="$HOME/.config/hypr/hyprpaper.conf"
THUMBS="$HOME/.cache/wallpaper-thumbs"
mkdir -p "$THUMBS"

pretty() {  # file name/slug → pretty anime name
    case $1 in
        black-clover)    echo "Black Clover" ;;
        dr-stone)        echo "Dr. Stone" ;;
        one-piece)       echo "One Piece" ;;
        naruto)          echo "Naruto" ;;
        attack-on-titan) echo "Attack on Titan" ;;
        jjk)             echo "Jujutsu Kaisen" ;;
        solo-leveling)   echo "Solo Leveling" ;;
        demon-slayer)    echo "Demon Slayer" ;;
        pixel)           echo "Pixel Art" ;;
        anime)           echo "Anime Mix" ;;
        *)               echo "Other" ;;
    esac
}
slug_of() { local b; b=$(basename "${1%.*}"); [[ $b =~ ^(.+)-[0-9]+$ ]] && echo "${BASH_REMATCH[1]}" || echo "other"; }

monitors() {  # Output: NAME vertical|horizontal focused(0/1)
    hyprctl monitors -j | python3 -c '
import json,sys
for m in json.load(sys.stdin):
    v = m["transform"] in (1,3,5,7)
    print(m["name"], "vertical" if v else "horizontal", int(m["focused"]))'
}

list_for() {  # $1=orientation [$2=anime slug]
    local dir="$BASE"; [[ $1 == vertical && -d "$BASE/vertical" ]] && dir="$BASE/vertical"
    find "$dir" -maxdepth 1 -type f \( -iname '*.png' -o -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.webp' -o -iname '*.gif' -o -iname '*.mp4' -o -iname '*.webm' \) | sort |
        while read -r f; do [[ -z $2 || $(slug_of "$f") == "$2" ]] && echo "$f"; done
}

LIVE="$HOME/.cache/theme-sync/live"   # Still frames + small previews of the live wallpapers

islive() { [[ ${1,,} == *.mp4 || ${1,,} == *.webm || ${1,,} == *.gif ]]; }

frame() {  # Video/GIF → still frame (color detection, login screen, transition)
    local f="$LIVE/$(basename "${1%.*}").jpg"
    [[ $1 == */vertical/* ]] && f="$LIVE/vertical-$(basename "${1%.*}").jpg"   # separate cache, otherwise portrait overwrites landscape (= zoom)
    mkdir -p "$LIVE"
    [[ -f $f && $f -nt $1 ]] || ffmpeg -loglevel error -y -ss 1 -i "$1" -frames:v 1 -q:v 3 "$f" 2>/dev/null ||
        magick "$1[0]" -quality 92 "$f" 2>/dev/null
    echo "$f"
}

thumb() {  # cache a small thumbnail → rofi loads instantly instead of 4K images
    local src=$1; islive "$1" && src=$(frame "$1")
    local t="$THUMBS/$(echo "$1" | md5sum | cut -c1-16).jpg"
    [[ -f $t && $t -nt $src ]] || magick "$src[0]" -thumbnail '500x500>' -quality 85 "$t" 2>/dev/null
    echo "$t"
}

stop_live() {  # stop the running video wallpaper on monitor $1
    local pf="$HOME/.cache/mpvpaper-$1.pid"
    [[ -f $pf && $(ps -p "$(cat "$pf")" -o comm= 2>/dev/null) == mpvpaper ]] && kill "$(cat "$pf")" 2>/dev/null
    rm -f "$pf"
}

transition() {  # random transition → array TRANS (awww only knows these types)
    local opts=("grow --transition-pos 0.$((RANDOM % 8 + 1)),0.$((RANDOM % 8 + 1))" "outer --transition-pos center"
                "wipe --transition-angle $((RANDOM % 360))" "wave --transition-angle $((RANDOM % 360)) --transition-wave 60,40")
    read -ra TRANS <<<"--transition-type ${opts[RANDOM % ${#opts[@]}]}"
}

set_wall() {  # $1=monitor $2=file → videos: mpvpaper (GPU), images: awww (transition) / hyprpaper
    local f=$2; transition
    # in work mode (work-mode.sh) still frames only
    if islive "$f" && command -v mpvpaper >/dev/null && [[ ! -e $XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE/work-mode ]]; then
        # old video away → transition to the still frame; mpvpaper starts in parallel (needs ~0.6 s) and takes over when ready
        stop_live "$1"
        local still; still=$(frame "$f")
        if command -v awww >/dev/null && awww query >/dev/null 2>&1; then
            awww img -o "$1" "${TRANS[@]}" --transition-duration 0.8 \
                --transition-fps 120 "$still" >/dev/null 2>&1
        fi
        (
            sleep 0.25   # let the transition (0.8 s) finish, mpvpaper itself needs ~0.6 s
            setsid -f mpvpaper -o "no-audio loop-file=inf hwdec=nvdec panscan=1.0 really-quiet input-ipc-server=$XDG_RUNTIME_DIR/mpvpaper-$1.sock" "$1" "$f" >/dev/null 2>&1
            for _ in 1 2 3 4 5 6 7 8 9 10; do
                pid=$(pgrep -nf "^mpvpaper .* $1 $f\$") && { echo "$pid" > "$HOME/.cache/mpvpaper-$1.pid"; break; }
                sleep 0.1
            done
        ) &
        return
    fi
    stop_live "$1"
    islive "$f" && f=$(frame "$f")   # without mpvpaper: still frame instead of a stuttering animation
    if command -v awww >/dev/null && awww query >/dev/null 2>&1; then
        awww img -o "$1" "${TRANS[@]}" \
            --transition-duration 1.2 --transition-fps 120 "$f" >/dev/null 2>&1
    else
        hyprctl hyprpaper wallpaper "$1,$f" >/dev/null
    fi
}

apply() {  # $1=monitor  $2=file  → set + remember for the next start
    set_wall "$1" "$2"
    touch "$CONF"
    sed -i "\#^wallpaper = $1,#d; \#^preload = .*#d" "$CONF"
    echo "wallpaper = $1,$2" >> "$CONF"
    local still=$2; islive "$2" && still=$(frame "$2")
    [[ $1 == DP-1 ]] && setsid -f "$HOME/.config/hypr/scripts/sddm-sync.sh" "$still" >/dev/null 2>&1   # update the login screen too
    [[ $1 == DP-1 ]] && setsid -f python3 "$HOME/.config/theme-sync/themesync.py" auto >/dev/null 2>&1   # colors from the wallpaper (if auto-sync is on)
}

isgif() { islive "$1"; }

# ---------- Start (autostart): awww daemon or hyprpaper, then set the last wallpapers ----------
if [[ $1 == daemon ]]; then
    if command -v awww-daemon >/dev/null; then
        awww query >/dev/null 2>&1 || { setsid -f awww-daemon >/dev/null 2>&1; for _ in $(seq 50); do awww query >/dev/null 2>&1 && break; sleep 0.1; done; }
    else
        pgrep -x hyprpaper >/dev/null || { setsid -f hyprpaper >/dev/null 2>&1; sleep 1; }
    fi
    sed -n 's/^wallpaper = //p' "$CONF" | while IFS=, read -r mon file; do [[ -f $file ]] && set_wall "$mon" "$file"; done
    exit 0
fi

# ---------- Set directly (for Theme-Sync): wallpaper-picker.sh set <monitor> <file> ----------
if [[ $1 == set ]]; then
    apply "$2" "$3"; exit 0
fi

# ---------- Anime combo: same anime on all monitors ----------
if [[ $1 == random ]]; then
    slug=$2
    if [[ -z $slug ]]; then  # only anime available in every required orientation
        mapfile -t orients < <(monitors | awk '{print $2}' | sort -u)
        slug=$(for o in "${orients[@]}"; do list_for "$o" | while read -r f; do slug_of "$f"; done | sort -u; done |
               sort | uniq -c | awk -v n=${#orients[@]} '$1==n && $2!="other"{print $2}' | shuf -n1)
    fi
    first=""
    while read -r mon orient _; do
        file=$(list_for "$orient" "$slug" | shuf -n1)
        [[ -z $file ]] && file=$(list_for "$orient" | shuf -n1)   # Fallback
        [[ -n $file ]] && { apply "$mon" "$file"; first=${first:-$file}; }
    done < <(monitors)
    notify-send -a Wallpaper -i "$(thumb "$first")" "🎲 Anime combo" "$(pretty "$slug")"
    exit 0
fi

# ---------- Step 1: pick an anime ----------
read -r mon orient _ < <(monitors | awk '$3==1')
mapfile -t all < <(list_for "$orient")
(( ${#all[@]} )) || { notify-send "Wallpaper" "No images found."; exit 1; }

declare -A count cover
for f in "${all[@]}"; do s=$(slug_of "$f"); count[$s]=$(( ${count[$s]:-0} + 1 )); cover[$s]=${cover[$s]:-$f}; done
mapfile -t slugs < <(printf '%s\n' "${!count[@]}" | sort)

choice=$( {
    printf '🎲 Random (all monitors)\0icon\x1f%s\n' "$(thumb "${all[RANDOM % ${#all[@]}]}")"
    printf '✦ Show all\0icon\x1f%s\n' "$(thumb "${all[0]}")"
    for f in "${all[@]}"; do isgif "$f" && { printf '▶ Live wallpapers\0icon\x1f%s\n' "$(thumb "$f")"; break; }; done
    for s in "${slugs[@]}"; do
        printf '%s  (%d)\0icon\x1f%s\n' "$(pretty "$s")" "${count[$s]}" "$(thumb "${cover[$s]}")"
    done
} | rofi -dmenu -i -show-icons -format i -p "  $mon · Anime" -theme "$THEME")
[[ -n $choice ]] || exit 0

hasgif=0; for f in "${all[@]}"; do isgif "$f" && { hasgif=1; break; }; done
onlygif=0
case $choice in
    0) exec "$0" random ;;
    1) filter="" ;;
    2) if (( hasgif )); then filter=""; onlygif=1; else filter=${slugs[0]}; fi ;;
    *) filter=${slugs[choice-2-hasgif]} ;;
esac

# ---------- Step 2: pick an image (+ random from this anime) ----------
mapfile -t files < <(list_for "$orient" "$filter")
(( onlygif )) && mapfile -t files < <(printf '%s\n' "${files[@]}" | grep -iE '\.(gif|mp4|webm)$')
sel=$( {
    [[ -n $filter ]] && printf '🎲 Random: %s\0icon\x1f%s\n' "$(pretty "$filter")" "$(thumb "${files[RANDOM % ${#files[@]}]}")"
    for f in "${files[@]}"; do
        b=$(basename "${f%.*}"); n=${b##*-}
        printf '%s%s %s\0icon\x1f%s\n' "$(isgif "$f" && echo '▶ ')" "$(pretty "$(slug_of "$f")")" "$n" "$(thumb "$f")"
    done
} | rofi -dmenu -i -show-icons -format i -p "  $mon · ${filter:+$(pretty "$filter")}${filter:-$( (( onlygif )) && echo Live || echo All)}" -theme "$THEME")
[[ -n $sel ]] || exit 0

if [[ -n $filter ]]; then
    (( sel == 0 )) && exec "$0" random "$filter"
    sel=$((sel - 1))
fi
apply "$mon" "${files[sel]}"
