#!/usr/bin/env python3
"""Wallpaper carousel (ALT+SHIFT+Space): slanted tiles, the center one is large.

Click = set wallpaper + colors and close · wheel/←→ = browse · Enter = set
↑↓ = filter · Esc / click outside = close · emojis in the bar = colors only, wallpaper stays
"""
import colorsys, json, os, signal, subprocess, sys, threading, warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)

HOME = os.path.expanduser("~")
ROOT = os.path.join(HOME, ".config", "theme-sync")
WALLS = os.path.join(HOME, "Pictures", "Wallpapers")
CACHE = os.path.join(HOME, ".cache", "theme-sync")
LIVE = os.path.join(CACHE, "live")
THUMBS = os.path.join(CACHE, "carousel")
COLORS = os.path.join(THUMBS, "colors.json")
PIDF = os.path.join(HOME, ".cache", "theme-gallery.pid")
STATE = os.path.join(ROOT, "state.json")
HYPRPAPER = os.path.join(HOME, ".config", "hypr", "hyprpaper.conf")

VIDEO = (".mp4", ".webm")
IMAGE = (".jpg", ".jpeg", ".png", ".webp")
IW, IH = 800, 450                 # thumbnail
BIG_W, BIG_H = 590, 438           # center tile
SMALL_W, SMALL_H = 185, 400       # direct neighbors
SKEW, GAP = 0.32, 8
PICK_GAP = 1300                   # ms: how long the picker needs until the new video is playing

HUES = [  # name, dot color, upper hue limit in degrees (red wraps around 360)
    ("red", "f03a2e", 14), ("orange", "f59e0b", 42), ("yellow", "fde047", 68), ("green", "4ade80", 165),
    ("blue", "3b9cf6", 250), ("purple", "8b2fe0", 288), ("pink", "f060b0", 342), ("red", "f03a2e", 361)]
DOTS = [(n, c) for n, c, _ in HUES[:-1]] + [("gray", "b0b0b0")]
THEMES = [("sakura", "🌸"), ("purple", "💜"), ("neon", "🔵"), ("catppuccin", "🐱")]
DEFAULT_PAL = {"crust": "11111b", "surface0": "313244", "surface1": "45475a", "text": "cdd6f4",
               "subtext0": "a6adc8", "mauve": "cba6f7"}


# ------------------------------------------------------------------ Data
def load_json(p, default):
    try:
        return json.load(open(p))
    except (OSError, ValueError):
        return default


def toggle_existing():
    try:
        pid = int(open(PIDF).read())
        if pid != os.getpid() and "gallery.py" in open(f"/proc/{pid}/cmdline").read():
            os.kill(pid, signal.SIGTERM)
            return True
    except (OSError, ValueError):
        pass
    return False


def current_wall():
    try:
        for line in open(HYPRPAPER):
            if line.startswith("wallpaper = DP-1,"):
                return line.split(",", 1)[1].strip()
    except OSError:
        pass
    return ""


def base(path):
    return os.path.splitext(os.path.basename(path))[0]


def thumb_for(path):
    """Small 16:9 thumbnail, created once and then served from the cache."""
    from PIL import Image, ImageOps
    out = os.path.join(THUMBS, os.path.basename(path) + ".jpg")
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(path):
        src = path
        if path.lower().endswith(VIDEO):
            src = os.path.join(LIVE, base(path) + ".jpg")
            if not os.path.exists(src):
                os.makedirs(LIVE, exist_ok=True)
                subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", "1", "-i", path,
                                "-frames:v", "1", "-q:v", "3", src])
        tmp = out + ".tmp"
        ImageOps.fit(Image.open(src).convert("RGB"), (IW, IH)).save(tmp, "JPEG", quality=90)
        os.replace(tmp, out)
    return Image.open(out).convert("RGB")


def color_tags(im):
    """Strong colors of the image (at least 25 % of its colorfulness); almost colorless → gray."""
    w = {}
    small = im.resize((48, 27))
    for r, g, b in small.get_flattened_data() if hasattr(small, "get_flattened_data") else small.getdata():
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        name = next(n for n, _, top in HUES if h * 360 < top)
        w[name] = w.get(name, 0) + s * v
    total = sum(w.values())
    if total / (48 * 27) < 0.07:
        return ["gray"]
    return [n for n, x in w.items() if x / total >= 0.25]


def layout(pos, n, cx, width):
    """Tiles as (index, center x, width, height); pos is the (fractional) position of the center."""
    def size(i):
        d = abs(i - pos)
        near = min(d, 1)
        return (BIG_W + (SMALL_W - BIG_W) * near,
                max(280, BIG_H + (SMALL_H - BIG_H) * near - 22 * max(0, d - 1)))
    if not n:
        return []
    k = min(max(int(pos), 0), n - 1)
    f = pos - k
    x = cx - f * ((size(k)[0] + size(k + 1)[0]) / 2 + GAP)
    out = [(k, x, *size(k))]
    for step in (1, -1):
        i, xi, w = k, x, size(k)[0]
        while 0 <= i + step < n and -200 < xi < width + 200:
            i += step
            nw, nh = size(i)
            xi += step * (w / 2 + GAP + nw / 2)
            w = nw
            out.append((i, xi, nw, nh))
    return out


def check():
    from PIL import Image
    assert color_tags(Image.new("RGB", (9, 9), (255, 0, 0))) == ["red"]
    assert color_tags(Image.new("RGB", (9, 9), (255, 0, 20))) == ["red"]
    assert color_tags(Image.new("RGB", (9, 9), (0, 80, 255))) == ["blue"]
    assert color_tags(Image.new("RGB", (9, 9), (90, 90, 90))) == ["gray"]
    assert layout(0, 0, 960, 1920) == []
    t = {i: x for i, x, *_ in layout(3, 10, 960, 1920)}
    assert t[3] == 960 and t[2] < 960 < t[4]
    a = {i: x for i, x, *_ in layout(3.9999, 10, 960, 1920)}
    assert abs(a[4] - 960) < 1          # no jump when the center changes
    print("ok")


# ------------------------------------------------------------------ Window
def main():
    import gi
    for mod, ver in (("Gtk", "3.0"), ("Gdk", "3.0"), ("GtkLayerShell", "0.1"), ("PangoCairo", "1.0")):
        gi.require_version(mod, ver)
    from gi.repository import Gtk, Gdk, GLib, GtkLayerShell, Pango, PangoCairo
    import cairo

    def rgb(h, a=1.0):
        return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (a,)

    def rounded(cr, x, y, w, h, r):
        cr.new_sub_path()
        for ax, ay, s in ((x + w - r, y + r, -1.5708), (x + w - r, y + h - r, 0),
                          (x + r, y + h - r, 1.5708), (x + r, y + r, 3.1416)):
            cr.arc(ax, ay, r, s, s + 1.5708)
        cr.close_path()

    class Gallery(Gtk.Window):
        def __init__(self):
            super().__init__()
            os.makedirs(THUMBS, exist_ok=True)
            self.titles = load_json(os.path.join(ROOT, "titles.json"), {})
            self.tags = load_json(COLORS, {})
            self.all = sorted((os.path.join(WALLS, f) for f in os.listdir(WALLS)
                               if f.lower().endswith(VIDEO + IMAGE)),
                              key=lambda p: (not p.lower().endswith(VIDEO), p))   # live first
            self.surf, self.hits = {}, []
            self.active = current_wall()
            self.filter, self.ticking, self.scroll = "all", False, 0.0
            self.busy, self.pending = False, None
            self.state_mtime = 0
            self.load_palette()
            self.files = self.all
            self.target = self.files.index(self.active) if self.active in self.files else 0
            self.pos = float(self.target)

            GtkLayerShell.init_for_window(self)
            GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
            GtkLayerShell.set_namespace(self, "theme-gallery")
            GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)
            for e in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM,
                      GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
                GtkLayerShell.set_anchor(self, e, True)
            GtkLayerShell.set_exclusive_zone(self, -1)
            disp = Gdk.Display.get_default()
            for m in (disp.get_monitor(i) for i in range(disp.get_n_monitors())):
                g = m.get_geometry()
                if g.x == 0 and g.width >= g.height:
                    GtkLayerShell.set_monitor(self, m)
                    break
            vis = self.get_screen().get_rgba_visual()
            if vis:
                self.set_visual(vis)
            self.set_app_paintable(True)
            self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.SCROLL_MASK |
                            Gdk.EventMask.SMOOTH_SCROLL_MASK)
            self.connect("draw", self.on_draw)
            self.connect("key-press-event", self.on_key)
            self.connect("button-press-event", self.on_click)
            self.connect("scroll-event", self.on_scroll)
            self.connect("destroy", self.on_destroy)
            self.show_all()
            GLib.timeout_add(400, self.load_palette)
            threading.Thread(target=self.load_thumbs, daemon=True).start()

        # ---------------------------------------------------------- Loading
        def load_palette(self):
            """The bar colors follow the theme, even while the gallery is open."""
            try:
                mt = os.path.getmtime(STATE)
            except OSError:
                mt = -1
            if mt != self.state_mtime:
                self.state_mtime = mt
                self.pal = {**DEFAULT_PAL, **(load_json(STATE, {}).get("palette") or {})}
                self.queue_draw()
            return True

        def load_thumbs(self):
            tags = dict(self.tags)
            for p in sorted(self.all, key=lambda p: abs(self.all.index(p) - self.target)):
                try:
                    im = thumb_for(p)
                    key = os.path.basename(p)
                    if key not in tags:
                        tags[key] = color_tags(im)
                    r, g, b = im.split()
                    from PIL import Image
                    data = bytearray(Image.merge("RGBA", (b, g, r, Image.new("L", im.size, 255))).tobytes())
                except Exception as e:     # broken file: tile stays empty, the rest keeps loading
                    print(p, e, file=sys.stderr)
                    continue
                GLib.idle_add(self.add_thumb, p, data, key, tags[key])
            if tags != self.tags or not os.path.exists(COLORS):
                with open(COLORS + ".tmp", "w") as fh:
                    json.dump(tags, fh)
                os.replace(COLORS + ".tmp", COLORS)

        def add_thumb(self, p, data, key, tags):
            self.surf[p] = cairo.ImageSurface.create_for_data(data, cairo.FORMAT_RGB24, IW, IH)
            self.tags[key] = tags
            self.queue_draw()
            return False

        # ---------------------------------------------------------- Drawing
        def text(self, cr, s, x, cy, size, color, width=None, center=False):
            lay = PangoCairo.create_layout(cr)
            lay.set_font_description(Pango.FontDescription(f"JetBrainsMono Nerd Font Bold {size}px"))
            lay.set_text(s, -1)
            if width:
                lay.set_width(int(width * Pango.SCALE))
                lay.set_ellipsize(Pango.EllipsizeMode.END)
            w, h = lay.get_pixel_size()
            cr.set_source_rgba(*color)
            cr.move_to(x - w / 2 if center else x, cy - h / 2)
            PangoCairo.show_layout(cr, lay)

        def on_draw(self, _w, cr):
            W, H = self.get_allocated_width(), self.get_allocated_height()
            cr.set_operator(cairo.OPERATOR_SOURCE)
            cr.set_source_rgba(0, 0, 0, 0.12)
            cr.paint()
            cr.set_operator(cairo.OPERATOR_OVER)
            self.cy = H / 2 + 10
            self.tiles = layout(self.pos, len(self.files), W / 2, W)
            for t in sorted(self.tiles, key=lambda t: -abs(t[0] - self.pos)):
                self.draw_tile(cr, *t)
            if not self.files:
                self.text(cr, "No wallpaper in this color", W / 2, self.cy, 20, rgb(self.pal["text"]), center=True)
            self.draw_bar(cr, W / 2, self.cy - BIG_H / 2 - 46)
            return False

        def draw_tile(self, cr, i, x, w, h):
            p = self.files[i]
            main_tile = abs(i - self.pos) < 0.5
            cr.save()
            cr.translate(x, self.cy)
            cr.save()
            cr.transform(cairo.Matrix(1, 0, -SKEW, 1, 0, 0))
            rounded(cr, -w / 2, -h / 2, w, h, 12)
            cr.restore()
            outline = cr.copy_path()
            cr.save()
            cr.clip()
            s = self.surf.get(p)
            if s:
                f = max(h / IH, (w + SKEW * h) / IW)
                cr.scale(f, f)
                cr.set_source_surface(s, -IW / 2, -IH / 2)
                cr.paint()
            else:
                cr.set_source_rgba(*rgb(self.pal["surface0"], 0.9))
                cr.paint()
            cr.restore()
            cr.append_path(outline)
            accent = p == self.active or main_tile
            cr.set_line_width(3 if main_tile else 2)
            cr.set_source_rgba(*rgb(self.pal["mauve" if accent else "surface1"], 0.95 if accent else 0.6))
            cr.stroke()
            cr.restore()

        def draw_bar(self, cr, cx, cy):
            items = [(k, "text", t, 58) for k, t in (("all", "All"), ("live", "Live"), ("images", "Images"))]
            items += [(n, "dot", c, 30) for n, c in DOTS]
            items += [("theme:" + k, "text", e, 34) for k, e in THEMES]
            name_w = 220
            total = name_w + sum(i[3] for i in items) + 48
            x = cx - total / 2
            rounded(cr, x, cy - 23, total, 46, 14)
            cr.set_source_rgba(*rgb(self.pal["crust"], 0.92))
            cr.fill()
            self.bar = (x, cy - 23, total, 46)
            if self.files:
                p = self.files[self.target]
                name = self.titles.get(base(p)) or base(p).replace("-", " ").title()
                self.text(cr, ("● " if p == self.active else "") + name, x + 16, cy, 14,
                          rgb(self.pal["mauve"]), width=name_w - 24)
            x += name_w
            self.hits = []
            for key, kind, val, w in items:
                if key in ("red", "theme:sakura"):      # separator before colors / themes
                    cr.set_source_rgba(*rgb(self.pal["surface1"]))
                    cr.rectangle(x + 7, cy - 10, 2, 20)
                    cr.fill()
                    x += 16
                on = key == self.filter
                if kind == "dot":
                    rounded(cr, x + 4, cy - 11, 22, 22, 7)
                    cr.set_source_rgba(*rgb(val))
                    cr.fill_preserve()
                    cr.set_line_width(3)
                    cr.set_source_rgba(*rgb(self.pal["text"], 1 if on else 0))
                    cr.stroke()
                else:
                    if on:
                        rounded(cr, x + 1, cy - 15, w - 2, 30, 9)
                        cr.set_source_rgba(*rgb(self.pal["surface0"]))
                        cr.fill()
                    self.text(cr, val, x + w / 2, cy, 14, rgb(self.pal["text" if on else "subtext0"]), center=True)
                self.hits.append((x, x + w, key))
                x += w

        # ---------------------------------------------------------- Movement
        def go(self, i):
            if not self.files:
                return
            self.target = min(max(i, 0), len(self.files) - 1)
            self.queue_draw()
            if not self.ticking:
                self.ticking, self.last = True, None
                self.add_tick_callback(self.tick)

        def tick(self, _w, clock):
            now = clock.get_frame_time() / 1e6
            dt = min(now - self.last, 0.05) if self.last else 0.008
            self.last = now
            self.pos += (self.target - self.pos) * (1 - 2.718 ** (-dt * 13))
            self.ticking = abs(self.target - self.pos) > 0.002
            if not self.ticking:
                self.pos = float(self.target)
            self.queue_draw()
            return self.ticking

        def set_filter(self, key):
            cur = self.files[self.target] if self.files else self.active
            self.filter = "all" if key == self.filter else key
            want = {"all": lambda p: True,
                    "live": lambda p: p.lower().endswith(VIDEO),
                    "images": lambda p: not p.lower().endswith(VIDEO)}.get(
                self.filter, lambda p: self.filter in self.tags.get(os.path.basename(p), ()))
            self.files = [p for p in self.all if want(p)]
            self.target = self.files.index(cur) if cur in self.files else 0
            self.pos = float(self.target)
            self.queue_draw()

        # ---------------------------------------------------------- Applying
        def choose(self, i):
            self.go(i)
            if self.files and self.files[self.target] != self.active:
                self.active = self.files[self.target]
                self.run(["pick", "wallpaper", self.active])
            self.destroy()

        def run(self, args):
            """Only one change at a time; with fast clicking the last one counts."""
            if self.busy:
                self.pending = args
                return
            self.busy, self.pending = True, None
            proc = self.spawn(["python3", os.path.join(ROOT, "themesync.py")] + args)
            GLib.child_watch_add(GLib.PRIORITY_DEFAULT, proc.pid,
                                 lambda *_a: GLib.timeout_add(PICK_GAP, self.done))

        def done(self):
            self.busy = False
            if self.pending:
                self.run(self.pending)
            return False

        @staticmethod
        def spawn(cmd):
            return subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def on_destroy(self, *_a):
            if self.pending:      # a last click right before closing is not lost
                self.spawn(["sh", "-c", 'sleep 1.5; exec "$@"', "sh", "python3",
                            os.path.join(ROOT, "themesync.py")] + self.pending)
                self.pending = None
            Gtk.main_quit()

        # ---------------------------------------------------------- Input
        def on_click(self, _w, e):
            if e.type != Gdk.EventType.BUTTON_PRESS or e.button != 1:
                return True
            bx, by, bw, bh = self.bar
            if bx <= e.x <= bx + bw and by <= e.y <= by + bh:
                for a, b, key in self.hits:
                    if a <= e.x < b:
                        if key.startswith("theme:"):
                            self.run(["apply", key[6:]])
                        else:
                            self.set_filter(key)
                        break
                return True
            for i, x, w, h in self.tiles:
                if abs(e.y - self.cy) <= h / 2 and abs(e.x - x + SKEW * (e.y - self.cy)) <= w / 2:
                    self.choose(i)
                    return True
            self.destroy()
            return True

        def on_scroll(self, _w, e):
            ok, dx, dy = e.get_scroll_deltas()
            if not ok:
                dx, dy = 0, {Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.DOWN: 1}.get(e.direction, 0)
            self.scroll += dx + dy
            steps = int(self.scroll)
            if steps:
                self.scroll -= steps
                self.go(self.target + steps)
            return True

        def on_key(self, _w, e):
            k = Gdk.keyval_name(e.keyval)
            if k == "Escape":
                self.destroy()
            elif k in ("Return", "KP_Enter", "space"):
                self.choose(self.target)
            elif k in ("Left", "h"):
                self.go(self.target - 1)
            elif k in ("Right", "l"):
                self.go(self.target + 1)
            elif k in ("Up", "Down", "k", "j"):
                keys = ["all", "live", "images"] + [n for n, _ in DOTS]
                self.set_filter(keys[(keys.index(self.filter) + (1 if k in ("Down", "j") else -1)) % len(keys)])
            return True

    if toggle_existing():
        return
    with open(PIDF, "w") as fh:
        fh.write(str(os.getpid()))
    win = Gallery()
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, lambda *_a: win.destroy() or False)
    Gtk.main()
    try:
        if int(open(PIDF).read()) == os.getpid():
            os.remove(PIDF)
    except (OSError, ValueError):
        pass


if __name__ == "__main__":
    check() if sys.argv[1:] == ["--check"] else main()
