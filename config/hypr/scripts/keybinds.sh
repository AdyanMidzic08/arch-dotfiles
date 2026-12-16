#!/usr/bin/env bash
cat <<'L' | rofi -dmenu -i -p "Shortcuts" -theme-str 'window {width: 700px;} listview {lines: 21;}'
ALT + T                Terminal (kitty)
ALT + Space            App launcher
ALT + E / Y            File manager (nemo / yazi)
ALT + B / C / M        Browser / VS Code / Spotify
ALT + Tab              Switch windows (Tab/arrows, release Alt = open)
ALT + Q                Close window
ALT + Shift + Q        Log out
ALT + F                Maximize on/off (bar stays)
ALT + Shift + T / F    Pop out (center)↔tile / fullscreen
ALT + H                Minimize window (into the dock)
ALT + arrows / J K L   Move focus (Shift+HJKL = move window)
ALT + 1-0              Switch workspace (Shift = move window there)
ALT + S                Scratchpad
ALT + V                Clipboard history
ALT + W                Anime wallpapers, ▶ = live (Shift = combo)
ALT + Shift + Space    Wallpaper carousel (wallpaper + colors)
ALT + Shift + R        Run a command (rofi run)
ALT + I / A            Media + audio (drawer or Dynamic Island)
ALT + D                Dashboard (clock, calendar, weather)
ALT + U                System monitor (rings + processes)
ALT + SHIFT + N        Network overview
ALT + Z                Sketch pad
ALT + SHIFT + B        Night light (hyprsunset)
ALT + SHIFT + E        Name the workspace
ALT + SHIFT + D        Switch design (Caelestia ↔ classic)
ALT + SHIFT + P        Work mode on/off (saves RAM, no animations)
ALT + O                Notifications (󰑋 = screen recording)
ALT + R                btop
ALT + X                Power menu
ALT + L                Lock
Print                  Screenshot (area)
Shift + Print          Screenshot (screen)
ALT + Print            Screenshot (window)
ALT + Shift + C        Color picker
ALT + F1               This overview
L
