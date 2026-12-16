#!/usr/bin/env python3
"""Popup panels in the style of ilyamiro's Serpantinum, rebuilt in Catppuccin Mocha.

One process, five panels (open on the focused monitor, Esc / click outside closes):
  dashboard  – clock with seconds ring, calendar, weather (wttr.in)
  network    – radial network overview (IP, gateway, DNS, traffic, ping)
  system     – CPU / RAM / GPU / temperature as rings + top processes
  sketch     – sketch pad (colors, eraser, undo, save, copy)
  night      – night light via hyprsunset (color temperature, brightness, schedule)

Control: scripts/panel.sh <name>  (writes ~/.cache/panels.cmd and sends SIGUSR1)."""
import os, sys, json, math, time, signal, subprocess, threading, urllib.request, warnings, shutil, datetime
if __name__ == "__main__":
    open(os.path.expanduser("~/.cache/panels.pid"), "w").write(str(os.getpid()))
warnings.filterwarnings("ignore", category=DeprecationWarning)
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Gdk, GLib, GtkLayerShell, Pango, PangoCairo
import cairo, psutil

CMD_FILE = os.path.expanduser("~/.cache/panels.cmd")
WEATHER_CACHE = os.path.expanduser("~/.cache/panels-weather.json")
NIGHT_STATE = os.path.expanduser("~/.cache/panels-nightlight.json")
SKETCH_DIR = os.path.expanduser("~/Pictures/Sketches")
FONT = "JetBrainsMono Nerd Font"

# Catppuccin Mocha
C = dict(crust="#11111b", mantle="#181825", base="#1e1e2e", s0="#313244", s1="#45475a", s2="#585b70",
         o0="#6c7086", o1="#7f849c", sub0="#a6adc8", sub1="#bac2de", text="#cdd6f4", mauve="#cba6f7",
         pink="#f5c2e7", red="#f38ba8", peach="#fab387", yellow="#f9e2af", green="#a6e3a1",
         teal="#94e2d5", sky="#89dceb", blue="#89b4fa", lavender="#b4befe")


def rgb(name, a=1.0):
    h = C.get(name, name).lstrip("#")
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)


CSS = f"""
* {{ font-family: "{FONT}"; color: {C['text']}; }}
window {{ background: transparent; }}
#panel {{
    background: alpha({C['crust']}, 0.97);
    border: 1px solid alpha({C['s1']}, 0.9);
    border-radius: 22px;
    padding: 18px;
}}
.card {{ background: alpha({C['base']}, 0.9); border-radius: 16px; padding: 14px; }}
.h {{ color: {C['o1']}; font-size: 11px; font-weight: 800; letter-spacing: 1px; }}
.big {{ font-size: 44px; font-weight: 800; }}
.huge {{ font-size: 54px; font-weight: 800; }}
.sec {{ color: {C['mauve']}; font-size: 18px; font-weight: 700; }}
.dim {{ color: {C['o1']}; font-size: 12px; }}
.sub {{ color: {C['sub0']}; font-size: 13px; }}
.val {{ font-size: 14px; font-weight: 700; }}
.accent {{ color: {C['mauve']}; }}
.peach {{ color: {C['peach']}; }}
.wicon {{ font-size: 46px; color: {C['yellow']}; }}
.ficon {{ font-size: 20px; color: {C['yellow']}; }}
.cal-head {{ color: {C['o1']}; font-size: 11px; font-weight: 800; }}
.cal-kw {{ color: {C['s2']}; font-size: 11px; }}
.cal-day {{ font-size: 13px; min-width: 30px; min-height: 26px; border-radius: 9px; }}
.cal-other {{ color: {C['s2']}; }}
.cal-we {{ color: {C['peach']}; }}
.cal-today {{ background: {C['mauve']}; color: {C['crust']}; font-weight: 800; }}
.month {{ font-size: 15px; font-weight: 800; }}
button.flat {{ background: transparent; border: none; box-shadow: none; padding: 2px 8px; border-radius: 10px; min-height: 0; }}
button.flat:hover {{ background: {C['s0']}; }}
.chip {{ background: {C['s0']}; border: none; box-shadow: none; border-radius: 11px; padding: 5px 12px; font-size: 12px; font-weight: 700; min-height: 0; }}
.chip:hover {{ background: {C['s1']}; }}
.chip.on {{ background: {C['mauve']}; }}
.chip.on label {{ color: {C['crust']}; }}
.tool {{ background: transparent; border: none; box-shadow: none; border-radius: 10px; padding: 4px 9px; font-size: 16px; min-height: 0; }}
.tool:hover {{ background: {C['s0']}; }}
.tool.on {{ background: {C['s1']}; }}
.swatch {{ border-radius: 20px; min-width: 20px; min-height: 20px; padding: 0; border: 2px solid transparent; box-shadow: none; }}
.swatch.on {{ border-color: {C['text']}; }}
.toolbar {{ background: alpha({C['base']}, 0.95); border-radius: 14px; padding: 4px 8px; }}
.proc-name {{ font-size: 12px; }}
.proc-val {{ font-size: 12px; color: {C['sub0']}; }}
.warn {{ color: {C['peach']}; font-size: 12px; }}
scale trough {{ background: {C['s0']}; border-radius: 6px; min-height: 8px; }}
scale highlight {{ background: {C['mauve']}; border-radius: 6px; }}
scale slider {{ background: {C['text']}; min-width: 16px; min-height: 16px; border-radius: 16px; margin: -5px; border: none; box-shadow: none; }}
switch {{ background: {C['s0']}; border: none; border-radius: 20px; }}
switch:checked {{ background: {C['mauve']}; }}
switch slider {{ background: {C['text']}; border-radius: 20px; border: none; box-shadow: none; }}
checkbutton check {{ background: {C['s0']}; border: none; border-radius: 5px; }}
checkbutton check:checked {{ background: {C['mauve']}; color: {C['crust']}; }}
progressbar trough {{ background: {C['s0']}; border-radius: 5px; min-height: 6px; }}
progressbar progress {{ background: {C['mauve']}; border-radius: 5px; min-height: 6px; }}
""".encode()


def sh(*cmd):
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except FileNotFoundError:
        pass


def out(*cmd, timeout=3):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception:
        return ""


def lbl(text="", cls=None, xalign=0.5, **kw):
    l = Gtk.Label(label=text, xalign=xalign, **kw)
    for c in (cls.split() if cls else []):
        l.get_style_context().add_class(c)
    return l


def add_cls(w, *cls):
    for c in cls:
        w.get_style_context().add_class(c)
    return w


def card(child, cls="card"):
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    add_cls(b, *cls.split())
    b.pack_start(child, True, True, 0)
    return b


def rounded(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


def text(cr, s, x, y, size=12, color="text", weight=Pango.Weight.NORMAL, align="center"):
    layout = PangoCairo.create_layout(cr)
    fd = Pango.FontDescription(FONT)
    fd.set_absolute_size(size * Pango.SCALE)
    fd.set_weight(weight)
    layout.set_font_description(fd)
    layout.set_text(s, -1)
    w, h = layout.get_pixel_size()
    dx = {"center": -w / 2, "left": 0, "right": -w}[align]
    cr.set_source_rgba(*rgb(color))
    cr.move_to(x + dx, y - h / 2)
    PangoCairo.show_layout(cr, layout)


def ease(t):
    return 1 - (1 - t) ** 3


# ───────────────────────────── Ring gauge ─────────────────────────────
class Ring(Gtk.DrawingArea):
    def __init__(self, title, color="mauve", size=120, unit="%"):
        super().__init__()
        self.title, self.color, self.unit = title, color, unit
        self.value, self.shown, self.label = 0.0, 0.0, "–"
        self.set_size_request(size, size)
        self.connect("draw", self.on_draw)

    def set(self, frac, label):
        self.value, self.label = max(0.0, min(1.0, frac)), label

    def step(self):
        d = self.value - self.shown
        if abs(d) > 0.002:
            self.shown += d * 0.2
            self.queue_draw()

    def on_draw(self, _w, cr):
        a = self.get_allocation()
        cx, cy, r = a.width / 2, a.height / 2, min(a.width, a.height) / 2 - 8
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_width(9)
        start = math.pi * 0.75
        cr.set_source_rgba(*rgb("s0"))
        cr.arc(cx, cy, r, start, start + math.pi * 1.5)
        cr.stroke()
        if self.shown > 0.005:
            cr.set_source_rgba(*rgb(self.color))
            cr.arc(cx, cy, r, start, start + math.pi * 1.5 * self.shown)
            cr.stroke()
        text(cr, self.label, cx, cy - 4, 19, "text", Pango.Weight.HEAVY)
        text(cr, self.title, cx, cy + 20, 11, "o1", Pango.Weight.BOLD)


# ───────────────────────────── Panel base ─────────────────────────────
class Panel(Gtk.Window):
    name = "panel"

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.t = 0.0
        self.target = 0.0
        self.anim_id = None
        self.is_open = False
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "panel-" + self.name)
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        for e in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, e, True)
        GtkLayerShell.set_exclusive_zone(self, -1)
        try:
            GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)
        except Exception:
            GtkLayerShell.set_keyboard_interactivity(self, True)
        self.set_app_paintable(True)
        screen = self.get_screen()
        if screen.get_rgba_visual():
            self.set_visual(screen.get_rgba_visual())

        self.backdrop = Gtk.EventBox()
        self.backdrop.set_visible_window(False)
        self.backdrop.connect("button-press-event", lambda *_: self.close() or True)
        self.add(self.backdrop)
        self.connect("draw", self.draw_backdrop)
        self.connect("key-press-event", self.on_key)

        self.holder = Gtk.EventBox(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        self.holder.set_visible_window(False)
        self.holder.connect("button-press-event", lambda *_: True)  # clicks inside the panel do not close it
        self.backdrop.add(self.holder)
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.body.set_name("panel")
        self.holder.add(self.body)
        self.build(self.body)
        self.body.show_all()
        self.backdrop.show_all()

    # subclasses
    def build(self, box): ...
    def on_open(self): ...
    def tick(self): ...
    def tick_ms(self): return 1000
    def handle_key(self, ev): return False

    def draw_backdrop(self, _w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0.067, 0.067, 0.106, 0.38 * ease(self.t))
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        return False

    def on_key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.close()
            return True
        return self.handle_key(ev)

    def open(self, monitor):
        if monitor is not None:
            GtkLayerShell.set_monitor(self, monitor)
        self.is_open = True
        self.on_open()
        self.tick()
        self.show()
        self.present()
        self._animate(1.0)
        GLib.timeout_add(self.tick_ms(), self._tick_loop)

    def _tick_loop(self):
        if not self.is_open:
            return False
        self.tick()
        return True

    def close(self):
        if not self.is_open:
            return
        self.is_open = False
        self._animate(0.0)

    def toggle(self, monitor):
        self.close() if self.is_open else self.open(monitor)

    def _animate(self, target):
        self.target = target
        if self.anim_id is None:
            self.anim_id = GLib.timeout_add(14, self._anim_step)

    def _anim_step(self):
        speed = 0.09 if self.target > self.t else 0.12
        self.t = min(self.target, self.t + speed) if self.target > self.t else max(self.target, self.t - speed)
        e = ease(self.t)
        self.body.set_opacity(e)
        self.holder.set_margin_top(int(36 * (1 - e)))
        self.queue_draw()
        if self.t == self.target:
            self.anim_id = None
            if self.t == 0.0:
                self.hide()
            return False
        return True


# ───────────────────────────── Dashboard ─────────────────────────────
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def weather_icon(code, night=False):
    code = int(code)
    if code == 113:
        return "󰖔" if night else "󰖙"
    if code == 116:
        return "󰼱" if night else "󰖕"
    if code in (119, 122):
        return "󰖐"
    if code in (143, 248, 260):
        return "󰖑"
    if code in (200, 386, 389, 392, 395):
        return "󰖓"
    if code in (227, 230, 323, 326, 329, 332, 335, 338, 368, 371):
        return "󰼶"
    if code in (179, 182, 185, 281, 284, 311, 314, 317, 320, 350, 362, 365, 374, 377):
        return "󰙿"
    if code in (176, 263, 266, 293, 296, 353):
        return "󰖗"
    return "󰖖"


class ClockFace(Gtk.DrawingArea):
    def __init__(self):
        super().__init__()
        self.set_size_request(250, 250)
        self.connect("draw", self.on_draw)

    def on_draw(self, _w, cr):
        a = self.get_allocation()
        cx, cy = a.width / 2, a.height / 2
        r = min(cx, cy) - 10
        now = datetime.datetime.now()
        sec = now.second + now.microsecond / 1e6
        # minute ticks
        for i in range(60):
            ang = i / 60 * 2 * math.pi - math.pi / 2
            inner = r - (9 if i % 5 == 0 else 4)
            cr.set_line_width(2 if i % 5 == 0 else 1)
            passed = i <= int(sec)
            cr.set_source_rgba(*rgb("mauve" if passed else "s1", 0.95 if passed else 0.7))
            cr.move_to(cx + math.cos(ang) * inner, cy + math.sin(ang) * inner)
            cr.line_to(cx + math.cos(ang) * r, cy + math.sin(ang) * r)
            cr.stroke()
        # seconds arc
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_width(4)
        cr.set_source_rgba(*rgb("s0"))
        cr.arc(cx, cy, r - 18, 0, 2 * math.pi)
        cr.stroke()
        cr.set_source_rgba(*rgb("mauve"))
        cr.arc(cx, cy, r - 18, -math.pi / 2, -math.pi / 2 + sec / 60 * 2 * math.pi)
        cr.stroke()
        ang = -math.pi / 2 + sec / 60 * 2 * math.pi
        cr.set_source_rgba(*rgb("text"))
        cr.arc(cx + math.cos(ang) * (r - 18), cy + math.sin(ang) * (r - 18), 5, 0, 2 * math.pi)
        cr.fill()
        text(cr, now.strftime("%H:%M"), cx, cy - 8, 50, "text", Pango.Weight.HEAVY)
        text(cr, f":{now.second:02d}", cx, cy + 34, 16, "mauve", Pango.Weight.BOLD)
        text(cr, f"{DAYS[now.weekday()]}, {MONTHS[now.month - 1]} {now.day}", cx, cy + 58, 12, "sub0")


class Dashboard(Panel):
    name = "dashboard"

    def build(self, box):
        self.month_off = 0
        row = Gtk.Box(spacing=14)
        box.pack_start(row, True, True, 0)

        # Calendar
        cal = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        head = Gtk.Box()
        prev = add_cls(Gtk.Button(label="󰅁"), "flat")
        nxt = add_cls(Gtk.Button(label="󰅂"), "flat")
        prev.connect("clicked", lambda *_: self.shift_month(-1))
        nxt.connect("clicked", lambda *_: self.shift_month(1))
        self.month_lbl = lbl("", "month")
        head.pack_start(prev, False, False, 0)
        head.pack_start(self.month_lbl, True, True, 0)
        head.pack_start(nxt, False, False, 0)
        cal.pack_start(head, False, False, 0)
        self.grid = Gtk.Grid(column_spacing=2, row_spacing=2)
        cal.pack_start(self.grid, False, False, 0)
        row.pack_start(card(cal), False, False, 0)

        # Clock
        self.face = ClockFace()
        clock = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        clock.pack_start(self.face, True, True, 0)
        row.pack_start(card(clock), False, False, 0)

        # Weather
        w = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        w.set_size_request(270, -1)
        self.w_place = lbl("Weather", "h", xalign=0)
        w.pack_start(self.w_place, False, False, 0)
        now = Gtk.Box(spacing=12)
        self.w_icon = lbl("󰖐", "wicon")
        tb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.w_temp = lbl("–°", "big", xalign=0)
        self.w_desc = lbl("loading …", "sub", xalign=0)
        tb.pack_start(self.w_temp, False, False, 0)
        tb.pack_start(self.w_desc, False, False, 0)
        now.pack_start(self.w_icon, False, False, 0)
        now.pack_start(tb, False, False, 0)
        w.pack_start(now, False, False, 0)
        self.w_extra = lbl("", "dim", xalign=0)
        w.pack_start(self.w_extra, False, False, 2)
        self.days = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        w.pack_start(self.days, False, False, 6)
        row.pack_start(card(w), False, False, 0)

        # Footer
        foot = Gtk.Box(spacing=26)
        self.f_sun = lbl("", "sub", xalign=0)
        self.f_up = lbl("", "sub", xalign=0)
        self.f_kw = lbl("", "sub", xalign=0)
        for x in (self.f_sun, self.f_kw, self.f_up):
            foot.pack_start(x, False, False, 0)
        box.pack_start(card(foot), False, False, 0)
        self.weather = None
        self.weather_t = 0
        self.load_weather_cache()

    def shift_month(self, d):
        self.month_off += d
        self.fill_calendar()

    def fill_calendar(self):
        for c in self.grid.get_children():
            self.grid.remove(c)
        today = datetime.date.today()
        y, m = today.year, today.month + self.month_off
        y += (m - 1) // 12
        m = (m - 1) % 12 + 1
        self.month_lbl.set_text(f"{MONTHS[m - 1]} {y}")
        self.grid.attach(lbl("Wk", "cal-head"), 0, 0, 1, 1)
        for i, d in enumerate(["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]):
            self.grid.attach(lbl(d, "cal-head"), i + 1, 0, 1, 1)
        first = datetime.date(y, m, 1)
        start = first - datetime.timedelta(days=first.weekday())
        for r in range(6):
            wk = start + datetime.timedelta(days=r * 7)
            self.grid.attach(lbl(str(wk.isocalendar()[1]), "cal-kw"), 0, r + 1, 1, 1)
            for c in range(7):
                d = start + datetime.timedelta(days=r * 7 + c)
                cls = "cal-day"
                if d == today:
                    cls += " cal-today"
                elif d.month != m:
                    cls += " cal-other"
                elif c >= 5:
                    cls += " cal-we"
                self.grid.attach(lbl(str(d.day), cls), c + 1, r + 1, 1, 1)
        self.grid.show_all()

    def load_weather_cache(self):
        try:
            with open(WEATHER_CACHE) as f:
                self.weather = json.load(f)
            self.weather_t = os.path.getmtime(WEATHER_CACHE)
        except Exception:
            pass

    def fetch_weather(self):
        def run():
            try:
                req = urllib.request.Request("https://wttr.in/?format=j1", headers={"User-Agent": "curl/8"})
                data = json.loads(urllib.request.urlopen(req, timeout=8).read())
                with open(WEATHER_CACHE, "w") as f:
                    json.dump(data, f)
                self.weather, self.weather_t = data, time.time()
                GLib.idle_add(self.show_weather)
            except Exception:
                GLib.idle_add(lambda: self.w_desc.set_text("offline") if not self.weather else None)
        threading.Thread(target=run, daemon=True).start()

    def show_weather(self):
        d = self.weather
        if not d:
            return
        try:
            cur = d["current_condition"][0]
            area = d.get("nearest_area", [{}])[0].get("areaName", [{}])[0].get("value", "")
            astro = d["weather"][0]["astronomy"][0]
            hour = datetime.datetime.now().hour
            night = hour < 6 or hour >= 20
            self.w_place.set_text(("WEATHER · " + area.upper()) if area else "WEATHER")
            self.w_icon.set_text(weather_icon(cur["weatherCode"], night))
            self.w_temp.set_text(f"{cur['temp_C']}°")
            desc = (cur.get("weatherDesc") or [{"value": ""}])[0]["value"]
            self.w_desc.set_text(desc)
            self.w_extra.set_text(f"feels like {cur['FeelsLikeC']}°  ·  󰖝 {cur['windspeedKmph']} km/h  ·  󰖌 {cur['humidity']}%")
            for c in self.days.get_children():
                self.days.remove(c)
            for i, day in enumerate(d["weather"][:3]):
                dt = datetime.date.fromisoformat(day["date"])
                name = "Today" if i == 0 else ("Tomorrow" if i == 1 else DAYS[dt.weekday()])
                r = Gtk.Box(spacing=10)
                r.pack_start(lbl(name, "val", xalign=0, width_chars=11), False, False, 0)
                r.pack_start(lbl(weather_icon(day["hourly"][4]["weatherCode"]), "ficon"), False, False, 0)
                r.pack_end(lbl(f"{day['mintempC']}° / {day['maxtempC']}°", "sub", xalign=1), False, False, 0)
                self.days.pack_start(r, False, False, 0)
            self.days.show_all()
            self.f_sun.set_text(f"󰖜  {self._t24(astro['sunrise'])}    󰖛  {self._t24(astro['sunset'])}")
        except Exception:
            pass

    @staticmethod
    def _t24(s):
        try:
            return datetime.datetime.strptime(s.strip(), "%I:%M %p").strftime("%H:%M")
        except Exception:
            return s

    def on_open(self):
        self.month_off = 0
        self.fill_calendar()
        self.show_weather()
        if time.time() - self.weather_t > 1800:
            self.fetch_weather()

    def tick_ms(self):
        return 100

    def tick(self):
        self.face.queue_draw()
        up = int(time.time() - psutil.boot_time())
        self.f_up.set_text(f"󰔟  up {up // 3600} h {up % 3600 // 60:02d} min")
        today = datetime.date.today()
        self.f_kw.set_text(f"󰃭  Week {today.isocalendar()[1]} · day {today.timetuple().tm_yday} of {366 if today.year % 4 == 0 else 365}")

    def handle_key(self, ev):
        if ev.keyval in (Gdk.KEY_Left, Gdk.KEY_h):
            self.shift_month(-1)
        elif ev.keyval in (Gdk.KEY_Right, Gdk.KEY_l):
            self.shift_month(1)
        else:
            return False
        return True


# ───────────────────────────── System ─────────────────────────────
class System(Panel):
    name = "system"

    def build(self, box):
        box.pack_start(lbl("SYSTEM", "h", xalign=0), False, False, 0)
        rings = Gtk.Box(spacing=12, homogeneous=True)
        self.r_cpu = Ring("CPU", "mauve")
        self.r_ram = Ring("RAM", "blue")
        self.r_gpu = Ring("GPU", "green")
        self.r_vram = Ring("VRAM", "teal")
        self.r_tmp = Ring("TEMP", "peach")
        for r in (self.r_cpu, self.r_ram, self.r_gpu, self.r_vram, self.r_tmp):
            rings.pack_start(card(r), True, True, 0)
        box.pack_start(rings, False, False, 0)

        row = Gtk.Box(spacing=12)
        box.pack_start(row, True, True, 0)
        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        info.set_size_request(300, -1)
        info.pack_start(lbl("STORAGE", "h", xalign=0), False, False, 0)
        self.disks = []
        for mp, name in (("/", "System  /"), (os.path.expanduser("~"), "Home  ~")):
            l = lbl(name, "sub", xalign=0)
            pb = Gtk.ProgressBar()
            info.pack_start(l, False, False, 0)
            info.pack_start(pb, False, False, 0)
            self.disks.append((mp, name, l, pb))
        info.pack_start(lbl("LOAD", "h", xalign=0), False, False, 6)
        self.load_lbl = lbl("", "sub", xalign=0)
        self.cpu_lbl = lbl("", "dim", xalign=0)
        self.gpu_lbl = lbl("", "dim", xalign=0)
        for x in (self.load_lbl, self.cpu_lbl, self.gpu_lbl):
            info.pack_start(x, False, False, 0)
        row.pack_start(card(info), False, False, 0)

        procs = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        procs.set_size_request(340, -1)
        procs.pack_start(lbl("TOP PROCESSES", "h", xalign=0), False, False, 0)
        self.proc_rows = []
        for _ in range(7):
            r = Gtk.Box(spacing=8)
            n = lbl("", "proc-name", xalign=0, ellipsize=Pango.EllipsizeMode.END)
            c = lbl("", "proc-val", xalign=1, width_chars=7)
            m = lbl("", "proc-val", xalign=1, width_chars=9)
            r.pack_start(n, True, True, 0)
            r.pack_start(c, False, False, 0)
            r.pack_start(m, False, False, 0)
            procs.pack_start(r, False, False, 0)
            self.proc_rows.append((n, c, m))
        btn = add_cls(Gtk.Button(label="  Open btop"), "chip")
        btn.set_halign(Gtk.Align.END)
        btn.connect("clicked", lambda *_: (sh("kitty", "--title", "BTOP", "btop"), self.close()))
        procs.pack_end(btn, False, False, 0)
        row.pack_start(card(procs), True, True, 0)

        self.gpu = None
        self.gpu_busy = False
        self.ncpu = psutil.cpu_count() or 1
        try:
            self.cpu_name = next(l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name"))
        except Exception:
            self.cpu_name = "CPU"
        GLib.timeout_add(30, self._anim)

    def _anim(self):
        if self.is_open:
            for r in (self.r_cpu, self.r_ram, self.r_gpu, self.r_vram, self.r_tmp):
                r.step()
        return True

    def tick_ms(self):
        return 1500

    def poll_gpu(self):
        if self.gpu_busy:
            return
        self.gpu_busy = True

        def run():
            o = out("nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu,name,power.draw",
                    "--format=csv,noheader,nounits")
            try:
                p = [x.strip() for x in o.strip().split(",")]
                self.gpu = dict(util=float(p[0]), used=float(p[1]), total=float(p[2]), temp=float(p[3]), name=p[4], power=p[5])
            except Exception:
                self.gpu = None
            self.gpu_busy = False
        threading.Thread(target=run, daemon=True).start()

    def tick(self):
        self.poll_gpu()
        cpu = psutil.cpu_percent()
        vm = psutil.virtual_memory()
        self.r_cpu.set(cpu / 100, f"{cpu:.0f}%")
        self.r_ram.set(vm.percent / 100, f"{vm.used / 2**30:.1f}G")
        temp = None
        try:
            t = psutil.sensors_temperatures()
            for k in ("k10temp", "coretemp", "zenpower", "cpu_thermal"):
                if k in t and t[k]:
                    pick = next((s for s in t[k] if s.label in ("Tctl", "Tdie", "Package id 0")), t[k][0])
                    temp = pick.current
                    break
        except Exception:
            pass
        self.r_tmp.set((temp or 0) / 100, f"{temp:.0f}°" if temp else "–")
        g = self.gpu
        if g:
            self.r_gpu.set(g["util"] / 100, f"{g['util']:.0f}%")
            self.r_vram.set(g["used"] / g["total"], f"{g['used'] / 1024:.1f}G")
            self.gpu_lbl.set_text(f"󰢮 {g['name']} · {g['temp']:.0f}° · {g['power']} W")
        la = os.getloadavg()
        self.load_lbl.set_text(f"Load {la[0]:.2f}  {la[1]:.2f}  {la[2]:.2f}")
        freq = psutil.cpu_freq()
        self.cpu_lbl.set_text(f" {self.cpu_name[:34]}" + (f" · {freq.current / 1000:.1f} GHz" if freq else ""))
        for mp, name, l, pb in self.disks:
            try:
                u = psutil.disk_usage(mp)
                l.set_text(f"{name}    {u.used / 2**30:.0f} / {u.total / 2**30:.0f} GB")
                pb.set_fraction(u.percent / 100)
            except Exception:
                pass
        procs = []
        for p in psutil.process_iter(["name", "cpu_percent", "memory_info"]):
            try:
                procs.append((p.info["cpu_percent"] or 0, p.info["name"], p.info["memory_info"].rss if p.info["memory_info"] else 0))
            except Exception:
                pass
        procs.sort(key=lambda x: (x[0], x[2]), reverse=True)
        for (n, c, m), (cp, name, rss) in zip(self.proc_rows, procs):
            n.set_text(name or "?")
            c.set_text(f"{cp / self.ncpu:.1f}%")
            m.set_text(f"{rss / 2**20:.0f} MB")


# ───────────────────────────── Network ─────────────────────────────
class NetMap(Gtk.DrawingArea):
    W, H = 820, 430

    def __init__(self):
        super().__init__()
        self.set_size_request(self.W, self.H)
        self.connect("draw", self.on_draw)
        self.center = ("󰈀", "Connected", "")
        self.nodes = []  # (icon, title, value, color)
        self.phase = 0.0
        self.online = True

    def on_draw(self, _w, cr):
        a = self.get_allocation()
        cx, cy = a.width / 2, a.height / 2
        n = max(1, len(self.nodes))
        pos = []
        for i in range(len(self.nodes)):
            ang = -math.pi / 2 + i / n * 2 * math.pi + math.pi / n
            pos.append((cx + math.cos(ang) * 290, cy + math.sin(ang) * 150))
        # lines + moving dots
        for i, (x, y) in enumerate(pos):
            col = self.nodes[i][3]
            cr.set_line_width(1.5)
            cr.set_source_rgba(*rgb("s1", 0.9))
            cr.set_dash([4, 5])
            cr.move_to(cx, cy)
            cr.line_to(x, y)
            cr.stroke()
            cr.set_dash([])
            f = (self.phase * 0.6 + i / n) % 1.0
            px, py = cx + (x - cx) * f, cy + (y - cy) * f
            cr.set_source_rgba(*rgb(col, 0.9 * math.sin(f * math.pi)))
            cr.arc(px, py, 3, 0, 2 * math.pi)
            cr.fill()
        # center with pulse
        pulse = (self.phase % 1.0)
        main = "mauve" if self.online else "red"
        cr.set_source_rgba(*rgb(main, 0.35 * (1 - pulse)))
        cr.arc(cx, cy, 62 + 30 * pulse, 0, 2 * math.pi)
        cr.fill()
        grad = cairo.RadialGradient(cx - 18, cy - 18, 8, cx, cy, 64)
        grad.add_color_stop_rgba(0, *rgb("pink"))
        grad.add_color_stop_rgba(1, *rgb(main))
        cr.set_source(grad)
        cr.arc(cx, cy, 62, 0, 2 * math.pi)
        cr.fill()
        icon, t1, t2 = self.center
        text(cr, icon, cx, cy - 16, 30, "crust")
        text(cr, t1, cx, cy + 16, 13, "crust", Pango.Weight.HEAVY)
        text(cr, t2, cx, cy + 33, 10, "crust", Pango.Weight.BOLD)
        # cards
        for (x, y), (ic, title, val, col) in zip(pos, self.nodes):
            w, h = 170, 54
            rounded(cr, x - w / 2, y - h / 2, w, h, 14)
            cr.set_source_rgba(*rgb("base"))
            cr.fill_preserve()
            cr.set_source_rgba(*rgb(col, 0.55))
            cr.set_line_width(1.2)
            cr.stroke()
            text(cr, ic, x - w / 2 + 22, y, 18, col)
            text(cr, title, x - w / 2 + 42, y - 10, 10, "o1", Pango.Weight.BOLD, "left")
            text(cr, val, x - w / 2 + 42, y + 9, 13, "text", Pango.Weight.HEAVY, "left")


def fmt_rate(b):
    for unit in ("B/s", "KB/s", "MB/s", "GB/s"):
        if b < 1024:
            return f"{b:.0f} {unit}" if unit == "B/s" else f"{b:.1f} {unit}"
        b /= 1024
    return f"{b:.1f} TB/s"


class Network(Panel):
    name = "network"

    def build(self, box):
        top = Gtk.Box()
        top.pack_start(lbl("NETWORK", "h", xalign=0), False, False, 0)
        self.sub = lbl("", "dim", xalign=1)
        top.pack_end(self.sub, False, False, 0)
        box.pack_start(top, False, False, 0)
        self.map = NetMap()
        box.pack_start(self.map, True, True, 0)
        btns = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        b1 = add_cls(Gtk.Button(label="󰑓  Reconnect"), "chip")
        b2 = add_cls(Gtk.Button(label="  Settings (nmtui)"), "chip")
        b3 = add_cls(Gtk.Button(label="󰆏  Copy IP"), "chip")
        b1.connect("clicked", lambda *_: self.reconnect())
        b2.connect("clicked", lambda *_: (sh("kitty", "-e", "nmtui"), self.close()))
        b3.connect("clicked", lambda *_: self.copy_ip())
        for b in (b1, b2, b3):
            btns.pack_start(b, False, False, 0)
        box.pack_start(btns, False, False, 0)
        self.prev = None
        self.ping = "–"
        self.ip = ""
        self.iface, self.conn = "", ""
        GLib.timeout_add(33, self._anim)

    def _anim(self):
        if self.is_open:
            self.map.phase += 0.016
            self.map.queue_draw()
        return True

    def tick_ms(self):
        return 1000

    def reconnect(self):
        if self.conn:
            sh("sh", "-c", f'nmcli connection up "{self.conn}" && notify-send "Network" "{self.conn} reconnected"')

    def copy_ip(self):
        if self.ip:
            sh("sh", "-c", f'printf %s "{self.ip}" | wl-copy && notify-send "IP copied" "{self.ip}"')

    def on_open(self):
        self.prev = None
        o = out("nmcli", "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "dev")
        self.iface, self.conn, typ = "", "", ""
        for line in o.splitlines():
            p = line.split(":")
            if len(p) >= 4 and p[2] == "connected" and p[1] in ("ethernet", "wifi"):
                self.iface, typ, self.conn = p[0], p[1], p[3]
                break
        self.typ = typ
        self.gw = (out("ip", "route", "show", "default").split() + [""] * 5)[2] if out("ip", "route", "show", "default") else "–"
        dns = out("resolvectl", "dns", self.iface).split(":")[-1].split() if self.iface else []
        if not dns:
            try:
                dns = [l.split()[1] for l in open("/etc/resolv.conf") if l.startswith("nameserver")]
            except Exception:
                dns = []
        self.dns = dns[0] if dns else "–"
        try:
            sp = open(f"/sys/class/net/{self.iface}/speed").read().strip()
            self.speed = f"{int(sp) // 1000} Gbit/s" if int(sp) >= 1000 else f"{sp} Mbit/s"
        except Exception:
            self.speed = "–"
        self.ssid = ""
        if typ == "wifi":
            for l in out("nmcli", "-t", "-f", "ACTIVE,SSID,SIGNAL", "dev", "wifi").splitlines():
                if l.startswith("yes:"):
                    _, s, sig = l.split(":")[:3]
                    self.ssid = f"{s} ({sig}%)"

    def do_ping(self):
        def run():
            o = out("ping", "-c1", "-W1", "1.1.1.1", timeout=2)
            try:
                self.ping = o.split("time=")[1].split()[0] + " ms"
                self.map.online = True
            except Exception:
                self.ping = "offline"
                self.map.online = False
        threading.Thread(target=run, daemon=True).start()

    def tick(self):
        self.do_ping()
        addrs = psutil.net_if_addrs().get(self.iface, [])
        self.ip = next((a.address for a in addrs if a.family.name == "AF_INET"), "–")
        io = psutil.net_io_counters(pernic=True).get(self.iface)
        now = time.time()
        down = up = 0.0
        if io and self.prev:
            dt = now - self.prev[0]
            down, up = (io.bytes_recv - self.prev[1]) / dt, (io.bytes_sent - self.prev[2]) / dt
        if io:
            self.prev = (now, io.bytes_recv, io.bytes_sent)
        icon = "󰖩" if self.typ == "wifi" else "󰈀"
        self.map.center = (icon, self.iface or "offline", self.speed)
        self.map.nodes = [
            ("󰩟", "IP ADDRESS", self.ip, "mauve"),
            ("󰑩", "GATEWAY", self.gw, "blue"),
            ("󰇖", "DNS", self.dns, "teal"),
            ("󰁅", "DOWNLOAD", fmt_rate(down), "green"),
            ("󰁝", "UPLOAD", fmt_rate(up), "peach"),
            ("󰓅", "PING 1.1.1.1", self.ping, "yellow"),
        ]
        if self.ssid:
            self.map.nodes.append(("󰖩", "Wi-Fi", self.ssid, "pink"))
        tot = io.bytes_recv / 2**30 if io else 0
        self.sub.set_text(f"{self.conn or 'no connection'}  ·  since boot ↓ {tot:.1f} GB")


# ───────────────────────────── Sketch pad ─────────────────────────────
PENS = ["mauve", "red", "peach", "yellow", "green", "blue", "text", "crust"]
PAPERS = [("base", "Dark"), ("mauve", "Purple"), ("text", "Light")]


class Sketch(Panel):
    name = "sketch"
    CW, CH = 760, 500

    def build(self, box):
        self.strokes, self.cur = [], None
        self.pen, self.width, self.eraser, self.paper = "mauve", 4, False, 0
        top = Gtk.Box(spacing=8)
        top.pack_start(lbl("SKETCH PAD", "h", xalign=0), False, False, 0)
        top.pack_end(lbl("Ctrl+Z undo · Ctrl+S save · Ctrl+C copy", "dim", xalign=1), False, False, 0)
        box.pack_start(top, False, False, 0)

        self.area = Gtk.DrawingArea()
        self.area.set_size_request(self.CW, self.CH)
        self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                             | Gdk.EventMask.POINTER_MOTION_MASK)
        self.area.connect("draw", self.on_draw)
        self.area.connect("button-press-event", self.on_press)
        self.area.connect("motion-notify-event", self.on_motion)
        self.area.connect("button-release-event", self.on_release)
        box.pack_start(self.area, True, True, 0)

        bar = add_cls(Gtk.Box(spacing=6, halign=Gtk.Align.CENTER), "toolbar")
        self.sw = {}
        for p in PENS:
            b = add_cls(Gtk.Button(), "swatch")
            prov = Gtk.CssProvider()
            prov.load_from_data(f"button {{ background: {C[p]}; }}".encode())
            b.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
            b.connect("clicked", lambda _b, p=p: self.set_pen(p))
            b.set_valign(Gtk.Align.CENTER)
            bar.pack_start(b, False, False, 2)
            self.sw[p] = b
        bar.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), False, False, 4)
        self.wb = {}
        for w, ic in ((2, "·"), (4, "•"), (9, "●")):
            b = add_cls(Gtk.Button(label=ic), "tool")
            b.connect("clicked", lambda _b, w=w: self.set_width(w))
            bar.pack_start(b, False, False, 0)
            self.wb[w] = b
        bar.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), False, False, 4)
        self.er = add_cls(Gtk.Button(label="󰇾"), "tool")
        self.er.set_tooltip_text("Eraser (E)")
        self.er.connect("clicked", lambda *_: self.set_eraser(not self.eraser))
        bar.pack_start(self.er, False, False, 0)
        for ic, tip, fn in (("󰕌", "Undo", self.undo), ("󰆴", "Clear all", self.clear),
                            ("󰸌", "Change paper color", self.next_paper), ("󰆓", "Save as PNG", self.save),
                            ("󰆏", "Copied to clipboard", self.copy)):
            b = add_cls(Gtk.Button(label=ic), "tool")
            b.set_tooltip_text(tip)
            b.connect("clicked", lambda *_, fn=fn: fn())
            bar.pack_start(b, False, False, 0)
        box.pack_start(bar, False, False, 0)
        self.refresh_tools()

    def refresh_tools(self):
        for p, b in self.sw.items():
            (b.get_style_context().add_class if p == self.pen and not self.eraser else b.get_style_context().remove_class)("on")
        for w, b in self.wb.items():
            (b.get_style_context().add_class if w == self.width else b.get_style_context().remove_class)("on")
        (self.er.get_style_context().add_class if self.eraser else self.er.get_style_context().remove_class)("on")

    def set_pen(self, p):
        self.pen, self.eraser = p, False
        self.refresh_tools()

    def set_width(self, w):
        self.width = w
        self.refresh_tools()

    def set_eraser(self, on):
        self.eraser = on
        self.refresh_tools()

    def undo(self):
        if self.strokes:
            self.strokes.pop()
            self.area.queue_draw()

    def clear(self):
        self.strokes = []
        self.area.queue_draw()

    def next_paper(self):
        self.paper = (self.paper + 1) % len(PAPERS)
        self.area.queue_draw()

    def on_press(self, _w, ev):
        if ev.button == 3:
            self.set_eraser(not self.eraser)
            return True
        if ev.button != 1:
            return False
        w = self.width * (4 if self.eraser else 1)
        self.cur = ("erase" if self.eraser else self.pen, w, [(ev.x, ev.y)])
        self.strokes.append(self.cur)
        self.area.queue_draw()
        return True

    def on_motion(self, _w, ev):
        if self.cur is not None and ev.state & Gdk.ModifierType.BUTTON1_MASK:
            self.cur[2].append((ev.x, ev.y))
            self.area.queue_draw()
        return True

    def on_release(self, *_):
        self.cur = None
        return True

    def render(self, cr, w, h):
        rounded(cr, 0, 0, w, h, 16)
        cr.clip()
        cr.set_source_rgba(*rgb(PAPERS[self.paper][0]))
        cr.paint()
        # dot grid
        dot = "s0" if self.paper == 0 else "o1"
        cr.set_source_rgba(*rgb(dot, 0.5 if self.paper == 0 else 0.25))
        for x in range(20, int(w), 24):
            for y in range(20, int(h), 24):
                cr.rectangle(x, y, 1.4, 1.4)
        cr.fill()
        cr.push_group()
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        for col, width, pts in self.strokes:
            if col == "erase":
                cr.set_operator(cairo.OPERATOR_CLEAR)
            else:
                cr.set_operator(cairo.OPERATOR_OVER)
                cr.set_source_rgba(*rgb(col))
            cr.set_line_width(width)
            if len(pts) == 1:
                cr.arc(pts[0][0], pts[0][1], width / 2, 0, 2 * math.pi)
                cr.fill()
                continue
            cr.move_to(*pts[0])
            for i in range(1, len(pts) - 1):  # smooth through midpoints
                mx, my = (pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2
                x0, y0 = cr.get_current_point()
                cx_, cy_ = pts[i]
                cr.curve_to(x0 + 2 / 3 * (cx_ - x0), y0 + 2 / 3 * (cy_ - y0),
                            mx + 2 / 3 * (cx_ - mx), my + 2 / 3 * (cy_ - my), mx, my)
            cr.line_to(*pts[-1])
            cr.stroke()
        cr.pop_group_to_source()
        cr.set_operator(cairo.OPERATOR_OVER)
        cr.paint()

    def on_draw(self, w, cr):
        a = w.get_allocation()
        self.render(cr, a.width, a.height)

    def _png(self, path):
        a = self.area.get_allocation()
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, a.width, a.height)
        self.render(cairo.Context(surf), a.width, a.height)
        surf.write_to_png(path)

    def save(self):
        os.makedirs(SKETCH_DIR, exist_ok=True)
        path = os.path.join(SKETCH_DIR, datetime.datetime.now().strftime("sketch-%Y%m%d-%H%M%S.png"))
        self._png(path)
        sh("notify-send", "-i", path, "Sketch saved", path.replace(os.path.expanduser("~"), "~"))

    def copy(self):
        path = os.path.expanduser("~/.cache/panels-sketch.png")
        self._png(path)
        sh("sh", "-c", f'wl-copy --type image/png < "{path}" && notify-send "Sketch copied" "Now in the clipboard"')

    def handle_key(self, ev):
        ctrl = ev.state & Gdk.ModifierType.CONTROL_MASK
        k = Gdk.keyval_to_lower(ev.keyval)
        if ctrl and k == Gdk.KEY_z:
            self.undo()
        elif ctrl and k == Gdk.KEY_s:
            self.save()
        elif ctrl and k == Gdk.KEY_c:
            self.copy()
        elif k == Gdk.KEY_e:
            self.set_eraser(not self.eraser)
        elif k == Gdk.KEY_Delete:
            self.clear()
        elif Gdk.KEY_1 <= k <= Gdk.KEY_8:
            self.set_pen(PENS[k - Gdk.KEY_1])
        else:
            return False
        return True


# ───────────────────────────── Night light ─────────────────────────────
TMIN, TMAX = 2500, 6500


def temp_color(k):
    """Rough approximation of the light color for the display."""
    f = (k - TMIN) / (TMAX - TMIN)
    stops = [(0, (1.0, 0.55, 0.25)), (0.45, (1.0, 0.82, 0.55)), (0.8, (1.0, 0.96, 0.9)), (1, (0.85, 0.9, 1.0))]
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        if f <= b:
            t = (f - a) / (b - a)
            return tuple(ca[i] + (cb[i] - ca[i]) * t for i in range(3))
    return stops[-1][1]


class TempDial(Gtk.DrawingArea):
    def __init__(self, panel):
        super().__init__()
        self.p = panel
        self.set_size_request(230, 230)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.SCROLL_MASK)
        self.connect("draw", self.on_draw)
        self.connect("button-press-event", self.on_drag)
        self.connect("motion-notify-event", lambda w, e: self.on_drag(w, e) if e.state & Gdk.ModifierType.BUTTON1_MASK else None)
        self.connect("scroll-event", self.on_scroll)

    def geom(self):
        a = self.get_allocation()
        return a.width / 2, a.height / 2, min(a.width, a.height) / 2 - 16

    def on_drag(self, _w, ev):
        cx, cy, _ = self.geom()
        ang = math.atan2(ev.y - cy, ev.x - cx)
        rel = (ang - math.pi * 0.75) % (2 * math.pi)
        if rel > math.pi * 1.5:
            rel = 0 if rel > math.pi * 1.75 else math.pi * 1.5
        self.p.set_temp(TMIN + rel / (math.pi * 1.5) * (TMAX - TMIN))
        return True

    def on_scroll(self, _w, ev):
        d = 100 if ev.direction == Gdk.ScrollDirection.UP else -100 if ev.direction == Gdk.ScrollDirection.DOWN else 0
        if ev.direction == Gdk.ScrollDirection.SMOOTH:
            d = -ev.delta_y * 100
        self.p.set_temp(self.p.state["temp"] + d)
        return True

    def on_draw(self, _w, cr):
        cx, cy, r = self.geom()
        start, span = math.pi * 0.75, math.pi * 1.5
        steps = 90
        cr.set_line_width(14)
        for i in range(steps):
            k = TMIN + i / steps * (TMAX - TMIN)
            cr.set_source_rgba(*temp_color(k), 1 if self.p.state["on"] else 0.35)
            cr.arc(cx, cy, r, start + span * i / steps, start + span * (i + 1) / steps + 0.01)
            cr.stroke()
        f = (self.p.state["temp"] - TMIN) / (TMAX - TMIN)
        ang = start + span * f
        kx, ky = cx + math.cos(ang) * r, cy + math.sin(ang) * r
        cr.set_source_rgba(*rgb("crust"))
        cr.arc(kx, ky, 11, 0, 2 * math.pi)
        cr.fill()
        cr.set_source_rgba(*rgb("text"))
        cr.arc(kx, ky, 7, 0, 2 * math.pi)
        cr.fill()
        # light bulb in the center
        cr.set_source_rgba(*temp_color(self.p.state["temp"]), 0.18 if self.p.state["on"] else 0.05)
        cr.arc(cx, cy, r - 30, 0, 2 * math.pi)
        cr.fill()
        text(cr, f"{int(self.p.state['temp'])} K", cx, cy - 6, 30, "text", Pango.Weight.HEAVY)
        text(cr, "ON" if self.p.state["on"] else "OFF", cx, cy + 26, 12, "peach" if self.p.state["on"] else "o1", Pango.Weight.HEAVY)


class Night(Panel):
    name = "night"
    PRESETS = [("󰌵 Candle", 2500), ("󰖔 Evening", 3500), ("󰖨 Warm", 4500), ("󰖙 Day", 6500)]

    def build(self, box):
        self.state = dict(on=False, temp=4000, gamma=100, auto=False, start="20:00", end="07:00")
        try:
            self.state.update(json.load(open(NIGHT_STATE)))
        except Exception:
            pass
        self.has = bool(shutil.which("hyprsunset"))
        self.apply_id = None
        top = Gtk.Box()
        top.pack_start(lbl("NIGHT LIGHT", "h", xalign=0), False, False, 0)
        self.sw = Gtk.Switch(active=self.state["on"])
        self.sw.connect("notify::active", lambda s, _p: self.set_on(s.get_active()))
        top.pack_end(self.sw, False, False, 0)
        box.pack_start(top, False, False, 0)
        if not self.has:
            box.pack_start(lbl("hyprsunset is missing – install with:  sudo pacman -S hyprsunset", "warn"), False, False, 0)

        row = Gtk.Box(spacing=14)
        box.pack_start(row, True, True, 0)
        self.dial = TempDial(self)
        row.pack_start(card(self.dial), False, False, 0)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        right.set_size_request(300, -1)
        right.pack_start(lbl("PRESETS", "h", xalign=0), False, False, 0)
        pg = Gtk.Grid(column_spacing=6, row_spacing=6, column_homogeneous=True)
        self.preset_btns = []
        for i, (name, k) in enumerate(self.PRESETS):
            b = add_cls(Gtk.Button(label=name), "chip")
            b.connect("clicked", lambda _b, k=k: (self.set_temp(k), self.sw.set_active(True)))
            pg.attach(b, i % 2, i // 2, 1, 1)
            self.preset_btns.append((b, k))
        right.pack_start(pg, False, False, 0)
        right.pack_start(lbl("COLOR TEMPERATURE", "h", xalign=0), False, False, 4)
        self.t_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, TMIN, TMAX, 50)
        self.t_scale.set_draw_value(False)
        self.t_scale.set_value(self.state["temp"])
        self.t_scale.connect("value-changed", lambda s: self.set_temp(s.get_value(), from_scale=True))
        right.pack_start(self.t_scale, False, False, 0)
        right.pack_start(lbl("BRIGHTNESS (SOFTWARE)", "h", xalign=0), False, False, 4)
        self.g_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 40, 100, 1)
        self.g_scale.set_draw_value(False)
        self.g_scale.set_value(self.state["gamma"])
        self.g_scale.connect("value-changed", lambda s: self.set_gamma(s.get_value()))
        right.pack_start(self.g_scale, False, False, 0)
        self.auto = Gtk.CheckButton(label=f"  Automatic {self.state['start']} – {self.state['end']}")
        self.auto.set_active(self.state["auto"])
        self.auto.connect("toggled", lambda c: self.set_auto(c.get_active()))
        right.pack_start(self.auto, False, False, 6)
        row.pack_start(card(right), True, True, 0)
        self.refresh_presets()
        # Restore the state at startup + check the schedule
        GLib.timeout_add_seconds(2, lambda: self.restore() and False)
        GLib.timeout_add_seconds(60, self.schedule)

    def save(self):
        try:
            json.dump(self.state, open(NIGHT_STATE, "w"))
        except Exception:
            pass

    def in_window(self):
        now = datetime.datetime.now().strftime("%H:%M")
        s, e = self.state["start"], self.state["end"]
        return (s <= now or now < e) if s > e else (s <= now < e)

    def restore(self):
        if self.state["auto"]:
            self.state["on"] = self.in_window()
            self.sw.set_active(self.state["on"])
        if self.state["on"] or self.state["gamma"] < 100:
            self.apply()

    def schedule(self):
        if self.state["auto"]:
            want = self.in_window()
            if want != self.state["on"]:
                self.sw.set_active(want)
        return True

    def set_on(self, on):
        self.state["on"] = on
        self.dial.queue_draw()
        self.queue_apply()

    def set_auto(self, on):
        self.state["auto"] = on
        self.save()
        self.schedule()

    def set_temp(self, k, from_scale=False):
        k = int(round(max(TMIN, min(TMAX, k)) / 50) * 50)
        self.state["temp"] = k
        if not from_scale:
            self.t_scale.set_value(k)
        self.dial.queue_draw()
        self.refresh_presets()
        if self.state["on"]:
            self.queue_apply()

    def set_gamma(self, g):
        self.state["gamma"] = int(g)
        self.queue_apply()

    def refresh_presets(self):
        for b, k in self.preset_btns:
            (b.get_style_context().add_class if abs(k - self.state["temp"]) < 50 else b.get_style_context().remove_class)("on")

    def queue_apply(self):
        if self.apply_id:
            GLib.source_remove(self.apply_id)
        self.apply_id = GLib.timeout_add(120, self.apply)

    def apply(self):
        self.apply_id = None
        self.save()
        if not self.has:
            return False
        st = dict(self.state)

        def run():
            running = bool(out("pgrep", "-x", "hyprsunset").strip())
            if not running:
                if not st["on"] and st["gamma"] >= 100:
                    return
                sh("hyprsunset", "-t", str(st["temp"] if st["on"] else 6500))
                time.sleep(0.8)
            if st["on"]:
                out("hyprctl", "hyprsunset", "temperature", str(st["temp"]))
            else:
                out("hyprctl", "hyprsunset", "identity")
            out("hyprctl", "hyprsunset", "gamma", str(st["gamma"]))
        threading.Thread(target=run, daemon=True).start()
        return False

    def on_open(self):
        self.sw.set_active(self.state["on"])

    def handle_key(self, ev):
        if ev.keyval in (Gdk.KEY_Left, Gdk.KEY_Down):
            self.set_temp(self.state["temp"] - 100)
        elif ev.keyval in (Gdk.KEY_Right, Gdk.KEY_Up):
            self.set_temp(self.state["temp"] + 100)
        elif ev.keyval in (Gdk.KEY_space, Gdk.KEY_Return):
            self.sw.set_active(not self.sw.get_active())
        else:
            return False
        return True


# ───────────────────────────── App ─────────────────────────────
class App:
    def __init__(self):
        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.panels = {cls.name: cls(self) for cls in (Dashboard, System, Network, Sketch, Night)}
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, self.on_signal)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, lambda: Gtk.main_quit() or False)

    def focused_monitor(self):
        try:
            mons = json.loads(out("hyprctl", "monitors", "-j"))
            m = next(x for x in mons if x.get("focused"))
            disp = Gdk.Display.get_default()
            for i in range(disp.get_n_monitors()):
                g = disp.get_monitor(i).get_geometry()
                if g.x == m["x"] and g.y == m["y"]:
                    return disp.get_monitor(i)
        except Exception:
            pass
        return None

    def on_signal(self):
        try:
            name = open(CMD_FILE).read().strip()
        except Exception:
            name = "dashboard"
        p = self.panels.get(name)
        if p:
            for other in self.panels.values():
                if other is not p:
                    other.close()
            p.toggle(self.focused_monitor())
        return True


if __name__ == "__main__":
    App()
    Gtk.main()
