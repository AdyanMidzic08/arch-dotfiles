#!/usr/bin/env python3
"""Theme-Sync – colors from the wallpaper (or a TikTok preset) for the whole system.

  themesync.py menu                 rofi menu (ALT+SHIFT+Space)
  themesync.py apply <name>         wallpaper | catppuccin | sakura | purple | neon
  themesync.py auto                 after a wallpaper change: only active if auto-sync is on

Templates (Catppuccin originals) live in ~/.config/theme-sync/templates/.
Every Catppuccin color in them is replaced by the same "role" of the new palette.
If a live file is edited by hand, the script notices (hash) and carries
the change over into the template on the next switch.
"""
import colorsys, glob, hashlib, json, os, re, signal, subprocess, sys, time

HOME = os.path.expanduser("~")
CFG = os.path.join(HOME, ".config")
ROOT = os.path.join(CFG, "theme-sync")
TPL = os.path.join(ROOT, "templates")
STATE = os.path.join(ROOT, "state.json")
CACHE = os.path.join(HOME, ".cache", "theme-sync")
THEME_GIFS = os.path.join(ROOT, "theme-gifs.json")  # theme → matching anime GIFs
WALLS = os.path.join(HOME, "Pictures", "Wallpapers")

# Files (relative to ~/.config) that get colored.  Target → template
TARGETS = {
    "hypr/hyprlock.conf": "hypr/hyprlock.conf",
    "waybar/style.css": "waybar/style.css",
    "swaync/style.css": "swaync/style.css",
    "rofi/config.rasi": "rofi/config.rasi",
    "rofi/alttab.rasi": "rofi/alttab.rasi",
    "rofi/wallpaper-gallery.rasi": "rofi/wallpaper-gallery.rasi",
    "kitty/kitty.conf": "kitty/kitty.conf",
    "cava/config": "cava/config",
    "starship.toml": "starship.toml",
    "btop/themes/theme-sync.theme": "btop/themes/catppuccin_mocha.theme",
    "hypr/widgets/dock.py": "hypr/widgets/dock.py",
    "hypr/widgets/island.py": "hypr/widgets/island.py",
    "hypr/widgets/panels.py": "hypr/widgets/panels.py",
    "hypr/widgets/desktop.py": "hypr/widgets/desktop.py",
    "hypr/widgets/audio_box.py": "hypr/widgets/audio_box.py",
    "fastfetch/config.jsonc": "fastfetch/config.jsonc",
    "yazi/flavors/theme-sync.yazi/flavor.toml": "yazi/flavors/catppuccin-mocha.yazi/flavor.toml",
    "yazi/flavors/theme-sync.yazi/tmtheme.xml": "yazi/flavors/catppuccin-mocha.yazi/tmtheme.xml",
}

MOCHA = {
    "rosewater": "f5e0dc", "flamingo": "f2cdcd", "pink": "f5c2e7", "mauve": "cba6f7",
    "red": "f38ba8", "maroon": "eba0ac", "peach": "fab387", "yellow": "f9e2af",
    "green": "a6e3a1", "teal": "94e2d5", "sky": "89dceb", "sapphire": "74c7ec",
    "blue": "89b4fa", "lavender": "b4befe", "text": "cdd6f4", "subtext1": "bac2de",
    "subtext0": "a6adc8", "overlay2": "9399b2", "overlay1": "7f849c", "overlay0": "6c7086",
    "surface2": "585b70", "surface1": "45475a", "surface0": "313244", "base": "1e1e2e",
    "mantle": "181825", "crust": "11111b",
}

# The cyberpunk dashboard (ALT+0) has its own neon colors → own mapping neon hex → palette role.
# With "catppuccin" the original neon stays.
CYBER_FILE = "kitty/cyberpunk-dashboard.conf"
CYBER_MAP = [
    ("080b12", "crust"), ("e0f7ff", "text"), ("26394b", "surface1"), ("00f5ff", "mauve"),
    ("303040", "surface0"), ("c4c7ce", "sky"),  # url_color + color6 (Arch logo) share the value
    ("171421", "mantle"), ("51465f", "overlay0"),
    ("ff2b6d", "red"), ("ff5c8a", "maroon"), ("39ff14", "green"), ("70ff70", "green"),
    ("ffd166", "yellow"), ("ffe08a", "peach"),
    ("00bfff", "mauve2"), ("52d5ff", "lavender"),      # blue  → main accent
    ("aeb2bb", "blue"), ("ff70e8", "pink"),             # magenta → second accent / pink
    ("70f0ff", "teal"), ("d4d5d8", "subtext0"), ("ffffff", "text2"),
]

# Presets = the three looks from the TikTok (hue 1 = main accent, hue 2 = second accent)
PRESETS = {
    "sakura": dict(label="Sakura Red", h1=346, h2=328, sat=0.88, light=0.66, nsat=0.16),
    "purple":   dict(label="Cherry Blossom Purple", h1=278, h2=305, sat=0.62, light=0.78, nsat=0.14),
    "neon":   dict(label="Neon Blue", h1=222, h2=196, sat=0.95, light=0.63, nsat=0.30),
}


# ---------------------------------------------------------------- Colors
def hsl(h, s, l):
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360, max(0, min(1, l)), max(0, min(1, s)))
    return "%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def hue_mid(a, b):
    d = ((b - a + 540) % 360) - 180
    return (a + d / 2) % 360


def make_palette(h1, h2, sat=0.75, light=0.72, nsat=0.18, **_):
    p = dict(MOCHA)  # red/green/yellow/orange stay recognizable (warnings, battery, …)
    p.update(
        mauve=hsl(h1, sat, light),
        blue=hsl(h2, sat, light),
        lavender=hsl(hue_mid(h1, h2), sat * 0.8, light + 0.07),
        pink=hsl(h1 + 10, sat * 0.85, light + 0.1),
        rosewater=hsl(h1, 0.55, 0.91),
        flamingo=hsl(h1, 0.55, 0.86),
        sapphire=hsl(h2 - 8, sat, light - 0.05),
        sky=hsl(h2 + 8, sat * 0.9, light + 0.05),
        teal=hsl(h2 + 22, sat * 0.7, light + 0.03),
        crust=hsl(h1, nsat, 0.055),
        mantle=hsl(h1, nsat, 0.075),
        base=hsl(h1, nsat, 0.10),
        surface0=hsl(h1, nsat * 0.85, 0.17),
        surface1=hsl(h1, nsat * 0.8, 0.245),
        surface2=hsl(h1, nsat * 0.75, 0.315),
        overlay0=hsl(h1, nsat * 0.6, 0.42),
        overlay1=hsl(h1, nsat * 0.6, 0.50),
        overlay2=hsl(h1, nsat * 0.6, 0.58),
        subtext0=hsl(h1, nsat, 0.69),
        subtext1=hsl(h1, nsat, 0.77),
        text=hsl(h1, max(nsat, 0.3), 0.89),
    )
    # uniqueness (for translating hand edits back)
    seen = set()
    for k in sorted(p):
        v = p[k]
        while v in seen:
            v = "%06x" % (int(v, 16) ^ 1)
        seen.add(v)
        p[k] = v
    return p


def wallpaper_path():
    try:
        for line in open(os.path.join(CFG, "hypr/hyprpaper.conf")):
            m = re.match(r"\s*wallpaper\s*=\s*DP-1\s*,\s*(.+)", line)
            if m:
                return m.group(1).strip()
    except OSError:
        pass
    return None


def wallpaper_hues(path):
    """The two most dominant strong hues of the image."""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    im.thumbnail((160, 160))
    bins = [0.0] * 72  # 5° steps
    hsum = [0.0] * 72
    total = 0.0
    for r, g, b in (im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata()):
        h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        if l < 0.12 or l > 0.93 or s < 0.22:
            continue
        w = s * s * (1 - abs(l - 0.5) * 1.4)
        if w <= 0:
            continue
        i = int(h * 72) % 72
        bins[i] += w
        hsum[i] += w * h * 360
        total += w
    if total < 1:  # almost black and white → calm, desaturated theme
        return 230, 260, 0.35
    # smoothed histogram
    sm = [bins[i - 1] * 0.5 + bins[i] + bins[(i + 1) % 72] * 0.5 for i in range(72)]
    i1 = max(range(72), key=sm.__getitem__)
    h1 = hsum[i1] / bins[i1] if bins[i1] else i1 * 5

    def dist(i):
        return min(abs(i - i1), 72 - abs(i - i1)) * 5

    cand = [i for i in range(72) if dist(i) >= 35 and sm[i] >= sm[i1] * 0.18]
    if cand:
        i2 = max(cand, key=sm.__getitem__)
        h2 = hsum[i2] / bins[i2] if bins[i2] else i2 * 5
    else:
        h2 = h1 + 35
    strength = min(1.0, total / (im.width * im.height) * 6)
    return h1, h2, strength


def palette_for(name):
    if name == "catppuccin":
        return dict(MOCHA), "Catppuccin Mocha"
    if name in PRESETS:
        return make_palette(**PRESETS[name]), PRESETS[name]["label"]
    wp = wallpaper_path()
    if not wp or not os.path.exists(wp):
        return dict(MOCHA), "Catppuccin Mocha"
    if wp.lower().endswith((".mp4", ".webm", ".gif")):  # live wallpaper → still frame
        still = os.path.join(CACHE, "live", os.path.splitext(os.path.basename(wp))[0] + ".jpg")
        if not os.path.exists(still):
            os.makedirs(os.path.dirname(still), exist_ok=True)
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", "1", "-i", wp, "-frames:v", "1", still])
        if os.path.exists(still):
            wp = still
    h1, h2, strength = wallpaper_hues(wp)
    sat = 0.45 + 0.45 * strength
    return make_palette(h1, h2, sat=sat, light=0.72, nsat=0.12 + 0.08 * strength), "Wallpaper"


# ---------------------------------------------------------------- Replacing
HEX6 = r"(?<![0-9a-fA-F])({})(?=(?:[0-9a-fA-F]{{2}})?(?![0-9a-fA-F]))"


def translate(text, src, dst):
    """Replaces every color from src (role → hex) with dst[role]. Hex + rgb(r, g, b)."""
    m = {src[k].lower(): dst[k] for k in src if src[k].lower() != dst[k].lower()}
    if not m:
        return text
    rx = re.compile(HEX6.format("|".join(map(re.escape, m))), re.I)

    def rep(mo):
        old = mo.group(1)
        new = m[old.lower()]
        return new.upper() if old.isupper() else new
    text = rx.sub(rep, text)
    dec = {tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)): v for h, v in m.items()}

    def rep_dec(mo):
        key = tuple(int(x) for x in mo.group(2, 3, 4))
        if key not in dec:
            return mo.group(0)
        n = dec[key]
        return "%s%d, %d, %d" % (mo.group(1), int(n[0:2], 16), int(n[2:4], 16), int(n[4:6], 16))
    return re.sub(r"(rgba?\(\s*)(\d{1,3}),\s*(\d{1,3}),\s*(\d{1,3})", rep_dec, text)


def sha(s):
    return hashlib.sha1(s.encode()).hexdigest()


def load_state():
    try:
        return json.load(open(STATE))
    except (OSError, ValueError):
        return {"mode": "catppuccin", "palette": MOCHA, "hashes": {}}


def save_state(st):
    tmp = STATE + ".tmp"
    json.dump(st, open(tmp, "w"), indent=1)
    os.replace(tmp, STATE)


def write_files(pal, st):
    changed = []
    for target, tpl_rel in TARGETS.items():
        live = os.path.join(CFG, target)
        tpl = os.path.join(TPL, tpl_rel)
        src_live = os.path.join(CFG, tpl_rel)
        if not os.path.exists(tpl):  # first run: keep the original as template
            if not os.path.exists(src_live):
                continue
            os.makedirs(os.path.dirname(tpl), exist_ok=True)
            open(tpl, "w").write(open(src_live).read())
        elif tpl_rel == target and os.path.exists(live):
            cur = open(live).read()
            if st["hashes"].get(target) and sha(cur) != st["hashes"][target]:
                # file was edited by hand → translate it back into the template
                open(tpl, "w").write(translate(cur, st.get("palette", MOCHA), MOCHA))
        out = translate(open(tpl).read(), MOCHA, pal)
        old = open(live).read() if os.path.exists(live) else None
        if out != old:
            tmp = live + ".themesync-tmp"
            open(tmp, "w").write(out)
            if os.path.exists(live):
                os.chmod(tmp, os.stat(live).st_mode)
            os.replace(tmp, live)
            changed.append(target)
        st["hashes"][target] = sha(out)
    return changed


def write_cyberpunk(pal, name, st):
    live = os.path.join(CFG, CYBER_FILE)
    tpl = os.path.join(TPL, CYBER_FILE)
    if not os.path.exists(tpl):
        if not os.path.exists(live):
            return False
        os.makedirs(os.path.dirname(tpl), exist_ok=True)
        open(tpl, "w").write(open(live).read())
    elif os.path.exists(live):
        cur = open(live).read()
        old = st["hashes"].get(CYBER_FILE)
        if old and sha(cur) != old:  # edited by hand
            if st.get("mode") == "catppuccin":
                open(tpl, "w").write(cur)  # = original → use it directly as template
            else:  # translating back is not safe here → back up the change instead of losing it
                bak = live + ".handedit-" + time.strftime("%Y%m%d-%H%M%S")
                open(bak, "w").write(cur)
                notify("Theme-Sync", "Dashboard config was edited by hand → backed up as\n" + bak)
    text = open(tpl).read()
    if name != "catppuccin":
        roles = dict(pal, mauve2=pal["mauve"], text2=pal["text"])
        src = {str(i): h for i, (h, _) in enumerate(CYBER_MAP)}
        dst = {str(i): roles[r] for i, (_, r) in enumerate(CYBER_MAP)}
        text = translate(text, src, dst)
    old = open(live).read() if os.path.exists(live) else None
    st["hashes"][CYBER_FILE] = sha(text)
    if text != old:
        open(live, "w").write(text)
        return True
    return False


def write_hypr(pal):
    lua = os.path.join(CFG, "hypr/theme-colors.lua")
    open(lua, "w").write(
        "-- generated by ~/.config/theme-sync/themesync.py – do not edit by hand\n"
        "return {\n  accent = \"rgba(%sFF)\",\n  accent2 = \"rgba(%sFF)\",\n  inactive = \"rgba(%sAA)\",\n}\n"
        % (pal["mauve"].upper(), pal["blue"].upper(), pal["surface0"].upper()))
    cmd = ('hl.config({general={col={active_border={colors={"rgba(%sFF)","rgba(%sFF)"},angle=45},'
           'inactive_border="rgba(%sAA)"}}})' % (pal["mauve"].upper(), pal["blue"].upper(), pal["surface0"].upper()))
    subprocess.run(["hyprctl", "eval", cmd], capture_output=True)


def ensure_btop():
    conf = os.path.join(CFG, "btop/btop.conf")
    try:
        s = open(conf).read()
    except OSError:
        return
    n = re.sub(r'^color_theme\s*=.*$', 'color_theme = "theme-sync"', s, flags=re.M)
    if n != s:
        open(conf, "w").write(n)


# ---------------------------------------------------------------- Extras (fastfetch, VS Code, IntelliJ, SDDM)
def wallpaper_still():
    """Still frame of the current main monitor wallpaper (from the cache for videos)."""
    wp = wallpaper_path()
    if not wp or not os.path.exists(wp):
        return None
    if wp.lower().endswith((".mp4", ".webm", ".gif")):
        still = os.path.join(CACHE, "live", os.path.splitext(os.path.basename(wp))[0] + ".jpg")
        if not os.path.exists(still):
            os.makedirs(os.path.dirname(still), exist_ok=True)
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", "1", "-i", wp, "-frames:v", "1", still])
        return still if os.path.exists(still) else None
    return wp


def write_fastfetch_logo(pal):
    """Square crop of the wallpaper (the 'most interesting' spot) with round corners + accent border."""
    from PIL import Image, ImageDraw, ImageFilter, ImageStat
    src = wallpaper_still()
    out = os.path.join(CACHE, "fastfetch-logo.png")
    os.makedirs(CACHE, exist_ok=True)
    if not src:
        return
    im = Image.open(src).convert("RGB")
    w, h = im.size
    side = int(min(w, h) * 0.72)  # zoom in a little → character instead of wide shot
    # 2D search: contrast + edges + saturation per window, slightly favoring top/center (faces)
    sc = 160 / max(w, h)
    small = im.resize((max(1, int(w * sc)), max(1, int(h * sc))))
    gray = small.convert("L")
    edges = gray.filter(ImageFilter.FIND_EDGES)
    sat = small.convert("HSV").split()[1]
    sw, sh = small.size
    win = max(1, int(side * sc))
    best, bx, by = -1, 0, 0
    for y in range(0, sh - win + 1, max(1, (sh - win) // 16 or 1)):
        for x in range(0, sw - win + 1, max(1, (sw - win) // 16 or 1)):
            box = (x, y, x + win, y + win)
            cx, cy = (x + win / 2) / sw, (y + win / 2) / sh
            weight = (1 - abs(cx - 0.5) * 0.5) * (1.15 - cy * 0.45)
            score = (ImageStat.Stat(gray.crop(box)).stddev[0] * 1.2 + ImageStat.Stat(edges.crop(box)).mean[0]
                     + ImageStat.Stat(sat.crop(box)).mean[0] * 0.3) * weight
            if score > best:
                best, bx, by = score, x, y
    x0 = max(0, min(w - side, int(bx / sc)))
    y0 = max(0, min(h - side, int(by / sc)))
    crop = im.crop((x0, y0, x0 + side, y0 + side)).resize((600, 600), Image.LANCZOS)
    size, rad, bw = 600, 56, 7
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size - 1, size - 1), rad, fill=255)
    # border as gradient accent → second accent
    a = tuple(int(pal["mauve"][i:i + 2], 16) for i in (0, 2, 4))
    b = tuple(int(pal["blue"][i:i + 2], 16) for i in (0, 2, 4))
    grad = Image.new("RGB", (size, size))
    gd = ImageDraw.Draw(grad)
    for i in range(size * 2):
        t = i / (size * 2)
        c = tuple(round(a[k] + (b[k] - a[k]) * t) for k in range(3))
        gd.line([(i, 0), (0, i)], fill=c, width=2)
    inner = Image.new("L", (size, size), 0)
    ImageDraw.Draw(inner).rounded_rectangle((bw, bw, size - 1 - bw, size - 1 - bw), rad - bw, fill=255)
    res = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    res.paste(grad, (0, 0), mask)
    res.paste(crop, (0, 0), inner)
    tmp = out + ".tmp.png"
    res.save(tmp)
    os.replace(tmp, out)


VSCODE_SETTINGS = os.path.join(CFG, "Code - OSS/User/settings.json")


def write_vscode(pal, name):
    """Theme file (syntax colors, apply from the next start) + colorCustomizations (UI, picked up by
    an open VS Code instantly). Not through catppuccin.colorOverrides: that needs a reload every time."""
    theme = translate(open(os.path.join(TPL, "vscode/mocha.json")).read(), MOCHA, pal)
    for p in glob.glob(os.path.join(HOME, ".vscode-oss/extensions/catppuccin.catppuccin-vsc-*/themes/mocha.json")):
        with open(p, "w") as f:
            f.write(theme)
    try:
        s = open(VSCODE_SETTINGS).read()
    except OSError:
        return False
    colors = {} if name == "catppuccin" else {"[Catppuccin Mocha]": json.loads(theme)["colors"]}
    line = '  "workbench.colorCustomizations": %s, // Theme-Sync\n' % json.dumps(colors)
    rx = re.compile(r'^\s*"(catppuccin\.colorOverrides|workbench\.colorCustomizations)":.*// Theme-Sync\n', re.M)
    if rx.search(s):
        n = rx.sub(lambda m: line, s, count=1)
    else:
        n = s.replace("{", "{\n" + line, 1)
    if n != s:
        tmp = VSCODE_SETTINGS + ".themesync-tmp"
        open(tmp, "w").write(n)
        os.replace(tmp, VSCODE_SETTINGS)
        return True
    return False


IDEA_VER = "IntelliJIdea2026.2"
IDEA_PLUGINS = os.path.join(HOME, ".local/share/JetBrains", IDEA_VER)
IDEA_OPTS = os.path.join(CFG, "JetBrains", IDEA_VER, "options")
IDEA_THEME_ID = "theme-sync.islands"
IDEA_SCHEME = "Theme-Sync"
CATP_THEME_ID = "com.github.catppuccin.mocha.islands.jetbrains"
CATP_SCHEME = "Catppuccin Mocha"


def idea_running():
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                if b"com.intellij.idea.Main" in open("/proc/%s/cmdline" % d, "rb").read():
                    return True
            except OSError:
                pass
    return False


def write_idea(pal, name):
    """Own mini plugin 'Theme-Sync Colors' (recolored copy of Catppuccin Mocha Islands).
    Only write while the IDE is closed – otherwise a background process waits for it to close."""
    import glob, zipfile
    jars = glob.glob(os.path.join(IDEA_PLUGINS, "Catppuccin Theme/lib/Catppuccin Theme-*.jar"))
    if not jars or not os.path.isdir(IDEA_OPTS):
        return
    if idea_running():
        pidf = os.path.join(HOME, ".cache", "themesync-idea-wait.pid")
        try:
            os.kill(int(open(pidf).read()), 0)
            return  # already waiting
        except (OSError, ValueError):
            pass
        p = subprocess.Popen(["python3", os.path.abspath(__file__), "idea-wait"], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        open(pidf, "w").write(str(p.pid))
        notify("Theme-Sync", "IntelliJ gets the new colors once you close and restart it.")
        return
    plug = os.path.join(IDEA_PLUGINS, "theme-sync-colors", "lib")
    os.makedirs(plug, exist_ok=True)
    jar = os.path.join(plug, "theme-sync-colors.jar")
    use_sync = name != "catppuccin"
    if use_sync:
        with zipfile.ZipFile(jars[0]) as z:
            theme = json.loads(translate(z.read("themes/mocha-islands.theme.json").decode(), MOCHA, pal))
            scheme = translate(z.read("themes/mocha.xml").decode(), MOCHA, pal)
        theme["name"] = "Islands Theme-Sync"
        theme["editorScheme"] = "/themes/theme-sync.xml"
        scheme = re.sub(r'<scheme name="[^"]*"', '<scheme name="%s"' % IDEA_SCHEME, scheme, count=1)
        plugin_xml = (
            '<idea-plugin>\n  <id>local.theme-sync.colors</id>\n  <name>Theme-Sync Colors</name>\n'
            '  <version>1.0.%d</version>\n  <vendor>theme-sync</vendor>\n'
            '  <description>Generated by ~/.config/theme-sync/themesync.py</description>\n'
            '  <idea-version since-build="231"/>\n  <depends>com.intellij.modules.platform</depends>\n'
            '  <extensions defaultExtensionNs="com.intellij">\n'
            '    <themeProvider id="%s" path="/themes/theme-sync.theme.json" targetUi="islands"/>\n'
            '    <bundledColorScheme id="theme-sync.scheme" path="/themes/theme-sync"/>\n'
            '  </extensions>\n</idea-plugin>\n') % (int(time.time()), IDEA_THEME_ID)
        tmp = jar + ".tmp"
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("META-INF/plugin.xml", plugin_xml)
            z.writestr("themes/theme-sync.theme.json", json.dumps(theme, indent=1))
            z.writestr("themes/theme-sync.xml", scheme)
        os.replace(tmp, jar)
    tid, sch = (IDEA_THEME_ID, IDEA_SCHEME) if use_sync else (CATP_THEME_ID, CATP_SCHEME)
    laf = os.path.join(IDEA_OPTS, "laf.xml")
    try:
        s = open(laf).read()
        n = re.sub(r'(<(?:laf|preferred-dark-laf) themeId=")[^"]*(")', r"\g<1>%s\g<2>" % tid, s)
        if n != s:
            open(laf, "w").write(n)
    except OSError:
        pass
    cs = os.path.join(IDEA_OPTS, "colors.scheme.xml")
    try:
        s = open(cs).read()
        n = re.sub(r'(<global_color_scheme name=")[^"]*(")', r"\g<1>%s\g<2>" % sch, s)
        if n != s:
            open(cs, "w").write(n)
    except OSError:
        pass


def idea_wait():
    """Waits until IntelliJ is closed, then writes the current palette into the IDE theme."""
    while idea_running():
        time.sleep(5)
    time.sleep(2)
    st = load_state()
    write_idea(st.get("palette", MOCHA), st.get("mode", "catppuccin"))


def write_sddm():
    script = os.path.join(CFG, "hypr/scripts/sddm-sync.sh")
    still = wallpaper_still()
    if os.path.exists(script) and os.access("/var/lib/sddm-anime", os.W_OK):
        subprocess.Popen(["bash", script] + ([still] if still else []), stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def write_extras(pal, name):
    for f in (lambda: write_fastfetch_logo(pal), lambda: write_vscode(pal, name),
              lambda: write_idea(pal, name), write_sddm):
        try:
            f()
        except Exception as e:  # a broken extra must never block the theme switch
            print("Theme-Sync extra error:", e, file=sys.stderr)


# ---------------------------------------------------------------- Reload
def run(*a):
    subprocess.run(a, capture_output=True)


def restart_widget(name):
    pidf = os.path.join(HOME, ".cache", name + ".pid")
    try:
        pid = int(open(pidf).read().strip())
        os.kill(pid, signal.SIGTERM)
        for _ in range(30):
            time.sleep(0.05)
            os.kill(pid, 0)
    except (OSError, ValueError):
        pass
    subprocess.Popen(["python3", os.path.join(CFG, "hypr/widgets", name + ".py")],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


def reload_all(changed):
    run("pkill", "-USR2", "-x", "waybar")
    run("swaync-client", "-rs")
    run("pkill", "-USR1", "-x", "kitty")
    run("pkill", "-USR2", "-x", "cava")
    if os.path.exists(os.path.join(os.environ.get("XDG_RUNTIME_DIR", ""), "hypr",
                                   os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", ""), "work-mode")):
        return  # Work mode: widgets are off on purpose, colors apply on the next start
    widgets = []
    try:
        classic = open(os.path.join(CFG, "hypr/look")).read().strip() == "classic"
    except OSError:
        classic = False
    if not classic and any(c.endswith(("/panels.py", "/audio_box.py")) for c in changed):
        widgets.append("caelestia")  # gets its colors from panels.py
    for w in ("desktop", "dock", "island", "panels") if classic else ("desktop", "dock", "panels"):
        if any(c.endswith("/" + w + ".py") for c in changed) or (
                w == "island" and "hypr/widgets/audio_box.py" in changed):
            widgets.append(w)
    for w in widgets:
        restart_widget(w)
        time.sleep(0.3)


# ---------------------------------------------------------------- Preview
def swatch(pal, name):
    from PIL import Image, ImageDraw
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, name + ".png")
    im = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((8, 8, 232, 232), 40, fill="#" + pal["base"])
    d.pieslice((28, 28, 212, 212), 90, 270, fill="#" + pal["mauve"])
    d.pieslice((28, 28, 212, 212), 270, 360, fill="#" + pal["blue"])
    d.pieslice((28, 28, 212, 212), 0, 90, fill="#" + pal["pink"])
    d.ellipse((78, 78, 162, 162), fill="#" + pal["base"])
    d.ellipse((100, 100, 140, 140), fill="#" + pal["text"])
    im.save(path)
    return path


def notify(title, body, icon=None):
    a = ["notify-send", "-a", "Theme-Sync", title, body]
    if icon:
        a[1:1] = ["-i", icon]
    run(*a)


# ---------------------------------------------------------------- Commands
def apply(name, quiet=False):
    st = load_state()
    pal, label = palette_for(name)
    changed = write_files(pal, st)
    write_cyberpunk(pal, name, st)
    write_hypr(pal)
    ensure_btop()
    st["mode"] = name
    st["palette"] = pal
    save_state(st)
    write_extras(pal, name)
    reload_all(changed)
    if not quiet:
        notify("🎨 " + label, "Colors applied" + (" · auto-sync on" if name == "wallpaper" else ""),
               swatch(pal, "current"))


def theme_gifs(name):
    try:
        names = json.load(open(THEME_GIFS)).get(name, [])
    except (OSError, ValueError):
        return []
    return [os.path.join(WALLS, n) for n in names if os.path.exists(os.path.join(WALLS, n))]


def set_both(wall):
    """Main monitor + portrait monitor (same video as 9:16 version, if available)."""
    picker = os.path.join(CFG, "hypr/scripts/wallpaper-picker.sh")
    subprocess.run(["bash", picker, "set", "DP-1", wall])
    vert = os.path.join(WALLS, "vertical", os.path.splitext(os.path.basename(wall))[0] + ".mp4")
    if os.path.exists(vert):
        subprocess.run(["bash", picker, "set", "HDMI-A-1", vert])


def theme_wall(name):
    """Random matching GIF of the theme on the main monitor (not the current one)."""
    import random
    files = theme_gifs(name)
    cur = wallpaper_path()
    pool = [f for f in files if f != cur] or files
    if not pool:
        return False
    subprocess.Popen(["python3", os.path.abspath(__file__), "setboth", random.choice(pool)],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)
    return True


def menu():
    st = load_state()
    mode = st.get("mode", "catppuccin")
    entries = []  # (key, text, palette)
    wpal, _ = palette_for("wallpaper")
    on = "  ✓ active" if mode == "wallpaper" else ""
    entries.append(("wallpaper", "󰸉  From wallpaper (auto-sync)" + on, wpal))
    for k, p in PRESETS.items():
        entries.append((k, "  %s  · TikTok%s" % (p["label"], "  ✓" if mode == k else ""), make_palette(**p)))
    entries.append(("catppuccin", "  Catppuccin Mocha (Original)" + ("  ✓" if mode == "catppuccin" else ""), dict(MOCHA)))
    if theme_gifs(mode):
        entries.append(("nextgif", "  Another GIF for this theme", palette_for(mode)[0]))
    entries.append(("pick", "  Pick a wallpaper + adapt colors", wpal))
    lines = "".join("%s\0icon\x1f%s\n" % (t, swatch(p, "sw-" + k)) for k, t, p in entries)
    theme = ('window {width: 560px;} listview {lines: %d; columns: 1;} '
             'element {padding: 10px 14px;} element-icon {size: 44px;}' % len(entries))
    r = subprocess.run(["rofi", "-dmenu", "-i", "-show-icons", "-format", "i", "-p", "󰏘  Colors",
                        "-theme-str", theme], input=lines, capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout.strip():
        return
    key = entries[int(r.stdout.strip())][0]
    if key == "pick":
        st["mode"] = "wallpaper"
        save_state(st)
        subprocess.run(["bash", os.path.join(CFG, "hypr/scripts/wallpaper-picker.sh")])
        return
    if key == "nextgif":
        theme_wall(mode)
        return
    apply(key)
    if key != "wallpaper":
        theme_wall(key)  # matching anime GIF


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "menu"
    if cmd == "menu":
        menu()
    elif cmd == "apply":  # apply <name> [--gif]
        name = sys.argv[2] if len(sys.argv) > 2 else "wallpaper"
        apply(name)
        if "--gif" in sys.argv:
            theme_wall(name)
    elif cmd == "pick":  # pick <theme|wallpaper> <file>  (from the gallery)
        name, wall = sys.argv[2], sys.argv[3]
        picker = os.path.join(CFG, "hypr/scripts/wallpaper-picker.sh")
        if name == "wallpaper":  # auto-sync: the picker calls "auto" afterwards → colors from the wallpaper
            st = load_state()
            st["mode"] = "wallpaper"
            save_state(st)
            set_both(wall)
        else:
            st = load_state()
            st["mode"] = name          # so that "auto" from the picker does not overwrite anything
            save_state(st)
            set_both(wall)
            apply(name)
    elif cmd == "idea-wait":
        idea_wait()
    elif cmd == "extras":  # only rewrite fastfetch/VS Code/IntelliJ/SDDM
        st = load_state()
        write_extras(st.get("palette", MOCHA), st.get("mode", "catppuccin"))
    elif cmd == "setboth":
        set_both(sys.argv[2])
    elif cmd == "auto":
        st = load_state()
        if st.get("mode") == "wallpaper":
            apply("wallpaper", quiet=True)
        else:  # fixed theme: only the fastfetch logo for the new wallpaper
            try:
                write_fastfetch_logo(st.get("palette", MOCHA))
            except Exception as e:
                print("fastfetch-Logo:", e, file=sys.stderr)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
