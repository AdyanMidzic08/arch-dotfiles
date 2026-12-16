#!/usr/bin/env bash
# Adapts the SDDM login (Sugar Candy) to the current wallpaper of the main monitor:
#   - copies the image to /var/lib/sddm-anime (SDDM may not read ~)
#   - computes an accent color from the image (pastel, Catppuccin style)
#   - puts the login panel on the calmer side of the image (left/right)
# Usage: sddm-sync.sh [image]   (no argument: wallpaper of DP-1 from hyprpaper.conf)
DEST=/var/lib/sddm-anime
CONF="$HOME/.config/hypr/hyprpaper.conf"
MAIN_MON=DP-1

[[ -w $DEST ]] || { echo "Missing: $DEST (run the setup once with sudo)" >&2; exit 1; }

img=${1:-$(sed -n "s#^wallpaper = $MAIN_MON,##p" "$CONF" | tail -n1)}
[[ -f $img ]] || { echo "No image found: $img" >&2; exit 1; }

# Scale the image to 1920x1080 (faster greeter start)
magick "$img[0]" -resize '1920x1080^' -gravity center -extent 1920x1080 -quality 92 "$DEST/background.jpg.tmp" &&
    mv "$DEST/background.jpg.tmp" "$DEST/background.jpg"

# Accent color: dominant colors → the strongest one, then turned pastel
accent=$(magick "$DEST/background.jpg" -resize 200x200 -colors 10 -format '%c' histogram:info:- | python3 -c '
import sys, re, colorsys
best = None
for line in sys.stdin:
    m = re.search(r"^\s*(\d+):.*#([0-9A-Fa-f]{6})", line)
    if not m: continue
    n, hx = int(m.group(1)), m.group(2)
    r, g, b = (int(hx[i:i+2], 16) / 255 for i in (0, 2, 4))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    score = n * (s ** 2) * (1 - abs(l - 0.5))   # colorful + not too light/dark
    if best is None or score > best[0]: best = (score, h, s)
h, s = (best[1], best[2]) if best and best[2] > 0.15 else (0.77, 0.8)  # Fallback: mauve
r, g, b = colorsys.hls_to_rgb(h, 0.78, max(0.65, min(s, 0.9)))
print("#%02x%02x%02x" % tuple(round(c * 255) for c in (r, g, b)))')

# Panel on the side with less detail (edge energy of the left vs. right third)
energy() { magick "$DEST/background.jpg" -resize 480x270 -colorspace gray -edge 1 -gravity "$1" -crop 33%x100%+0+0 -format '%[fx:mean]' info:; }
side=$(python3 -c "print('left' if $(energy west) <= $(energy east) else 'right')")

# Take colors from Theme-Sync (fallback: accent from the image, rest Catppuccin)
eval "$(python3 - "$HOME/.config/theme-sync/state.json" <<'PY'
import json, sys
try:
    p = json.load(open(sys.argv[1]))["palette"]
except Exception:
    p = {}
for var, role in [("C_BASE","base"),("C_MANTLE","mantle"),("C_SURF0","surface0"),("C_SURF1","surface1"),
                  ("C_OVL0","overlay0"),("C_TEXT","text"),("C_SUB","subtext0"),("C_RED","red"),("C_ACC","mauve")]:
    if role in p:
        print('%s="#%s"' % (var, p[role]))
PY
)"
accent=${C_ACC:-$accent}

cat > "$DEST/theme.conf.user" <<EOF
[General]
Background="$DEST/background.jpg"
DimBackgroundImage="0.15"
ScaleImageCropped="true"
ScreenWidth="1920"
ScreenHeight="1080"

FullBlur="false"
PartialBlur="true"
BlurRadius="60"
HaveFormBackground="true"
FormPosition="$side"

MainColor="${C_TEXT:-#cdd6f4}"
AccentColor="$accent"
BackgroundColor="${C_BASE:-#1e1e2e}"
OverrideLoginButtonTextColor="${C_BASE:-#1e1e2e}"
Base="${C_BASE:-#1e1e2e}"
Mantle="${C_MANTLE:-#181825}"
Surface0="${C_SURF0:-#313244}"
Surface1="${C_SURF1:-#45475a}"
Overlay0="${C_OVL0:-#6c7086}"
Text="${C_TEXT:-#cdd6f4}"
Subtext="${C_SUB:-#a6adc8}"
Red="${C_RED:-#f38ba8}"
InterfaceShadowSize="6"
InterfaceShadowOpacity="0.6"
RoundCorners="14"
ScreenPadding="0"
Font="JetBrainsMono Nerd Font"

ForceLastUser="true"
ForcePasswordFocus="true"
Locale="de_DE"
HourFormat="HH:mm"
DateFormat="dddd, MMMM d"
HeaderText="Welcome back"
TranslatePlaceholderUsername="User"
TranslatePlaceholderPassword="Password"
TranslateLogin="Log in"
TranslateShowPassword="Show password"
TranslateLoginFailedWarning="Wrong password!"
TranslateCapslockWarning="Caps Lock is on"
EOF
echo "SDDM: $(basename "$img") · accent $accent · Panel $side"
