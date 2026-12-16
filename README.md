# Arch + Hyprland dotfiles

A Hyprland desktop whose colors follow the wallpaper: bar, dock, widgets, terminal, launcher, VS Code and more change together.

![Demo (double speed)](assets/preview.webp)

The preview runs at double speed. [Download the full video](assets/demo.mp4?raw=true) (80 s, 4.5 MB).

![Desktop](assets/desktop.jpg)

> This is my personal setup, made for my own PC. Take the parts you like. There is no installer.

## What's inside

- **Two looks**, switch with `ALT+SHIFT+D`: a Caelestia-style shell (bar on the left, screen frame, pull-down drawer, big clock) or a classic one (bar on top, "Dynamic Island")
- **Drawer**: move the mouse to the top edge for dashboard, media, performance and weather
- **Theme sync**: pick a wallpaper, and every app gets its colors (`theme-sync/themesync.py`)
- **Live wallpapers** that pause as soon as a window is open
- **Dock** with minimized windows, labelled with the workspace they came from
- **Workspace names**, set with `ALT+SHIFT+E`
- **Work mode** (`ALT+SHIFT+P`): turns off animations, widgets and live wallpapers to save RAM

## Keys

| Key | Action |
|---|---|
| `ALT+Space` | App launcher (press again to close) |
| `ALT+T` / `ALT+B` / `ALT+C` | Terminal / browser / VS Code |
| `ALT+1`…`ALT+0` | Workspace (`ALT+0` = terminal dashboard) |
| `ALT+Tab` | Window switcher |
| `ALT+H` | Minimize to the dock |
| `ALT+D` / `ALT+U` / `ALT+I` | Dashboard / performance / media |
| `ALT+SHIFT+Space` | Wallpaper and theme picker |
| `ALT+F1` | All shortcuts |

## Use it

1. Install the packages (the last line is from the AUR):
   ```sh
   sudo pacman -S hyprland hypridle hyprlock hyprsunset hyprpolkitagent waybar rofi swaync kitty awww \
     gtk-layer-shell python-gobject python-cairo python-psutil python-pillow playerctl imagemagick ffmpeg \
     cava btop fastfetch yazi starship cmatrix grim slurp wf-recorder wl-clipboard cliphist brightnessctl \
     pavucontrol network-manager-applet papirus-icon-theme ttf-jetbrains-mono-nerd \
     zsh zsh-autosuggestions zsh-syntax-highlighting fzf zoxide atuin eza bat
   yay -S mpvpaper peaclock
   ```
   Also install the [Rubik](https://fonts.google.com/specimen/Rubik) font.
2. **Back up your own `~/.config` first**, then copy the folders you want from `config/` into it. `home/.zshrc` goes to `~`.
3. Adjust `config/hypr/hyprland.lua` to your PC:
   - the two `hl.monitor` blocks at the top (the widgets expect the main monitor at position `0x0`)
   - the NVIDIA variables: remove them on AMD or Intel
4. Put wallpapers named `<name>-01.jpg` or `.mp4` into `~/Pictures/Wallpapers`, and portrait versions into `vertical/`.

Needs Hyprland 0.57 or newer, because the config is written in Lua.

## Not included

- Wallpapers. The live ones come from [motionbgs.com](https://motionbgs.com) and [moewalls.com](https://moewalls.com).
- The two GIFs the Dynamic Island shows (`hypr/widgets/assets/pikachu-{small,big}.gif`). Use your own.
- The login screen theme.

## Credits

- Look of the new shell: [Caelestia](https://github.com/caelestia-dots/shell), rebuilt from scratch in GTK
- Popup panels: inspired by [ilyamiro](https://github.com/ilyamiro)'s shell
- Colors: [Catppuccin](https://github.com/catppuccin) (the VS Code and yazi themes are theirs, MIT)
- Built with help from Claude Code
