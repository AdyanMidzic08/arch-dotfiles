#!/usr/bin/env python3
"""Rebuild of the Caelestia shell (TikTok @shadoww.dev): frame around the screen, drawer on top
(Dashboard / Media / Performance / Weather) and a big desktop clock. The left bar is waybar (waybar/caelestia.jsonc).

Drawer: mouse to the top edge (center) or scripts/panel.sh <dashboard|media|system|weather>.
Colors, calendar, weather and GPU query come from panels.py → Theme-Sync applies automatically."""
import os, sys, time, math, signal, hashlib, threading, urllib.request, datetime, warnings
from collections import deque
PID, CMD = (os.path.expanduser("~/.cache/caelestia." + x) for x in ("pid", "cmd"))
if __name__ == "__main__":
    signal.signal(signal.SIGUSR1, signal.SIG_IGN)   # a key press during startup would otherwise kill the process
    open(PID, "w").write(str(os.getpid()))
warnings.filterwarnings("ignore", category=DeprecationWarning)
import gi
gi.require_version("Playerctl", "2.0")
from panels import (C, App, Dashboard, System, Ring, MONTHS, DAYS, rgb, ease, lbl, add_cls, card, rounded, sh,
                    weather_icon, Gtk, Gdk, GLib, GtkLayerShell, Pango, cairo, psutil)
from gi.repository import GdkPixbuf, Playerctl
import audio_box

BAR, FRAME, RADIUS = 46, 8, 18      # bar width (= width in caelestia.jsonc), frame thickness, corner radius
W, H, FLARE = 900, 448, 22          # drawer: content + curved transition to the frame
EDGE = GtkLayerShell.Edge
TABS = [("dashboard", "󰕮", "Dashboard"), ("media", "󰲸", "Media"), ("system", "󰓅", "Performance"), ("weather", "󰖐", "Weather")]

CSS = f"""
* {{ font-family: "Rubik", "JetBrainsMono Nerd Font Propo"; color: {C['text']}; }}
window {{ background: transparent; }}
.card {{ background: {C['s0']}; border-radius: 18px; padding: 14px; }}
.tab {{ background: transparent; border: none; box-shadow: none; border-radius: 12px; padding: 5px 0; }}
.tab:hover {{ background: {C['s0']}; }}
.tab label {{ color: {C['sub0']}; font-size: 12px; font-weight: 500; }}
.tab label.ti {{ font-size: 18px; }}
.tab.on label {{ color: {C['mauve']}; }}
.line {{ background: {C['s0']}; min-height: 1px; }}
.line.on {{ background: {C['mauve']}; min-height: 3px; border-radius: 3px; }}
.head {{ font-size: 24px; font-weight: 700; }}
.title {{ font-size: 15px; font-weight: 600; }}
.sub {{ color: {C['sub0']}; font-size: 13px; }}
.dim {{ color: {C['o1']}; font-size: 12px; }}
.accent {{ color: {C['mauve']}; }}
.temp {{ color: {C['mauve']}; font-size: 26px; font-weight: 600; }}
.temp-big {{ color: {C['mauve']}; font-size: 46px; font-weight: 600; }}
.wicon {{ font-size: 40px; color: {C['yellow']}; }}
.wicon-big {{ font-size: 64px; color: {C['yellow']}; }}
.logo {{ font-size: 46px; color: {C['mauve']}; }}
.clock {{ font-size: 34px; font-weight: 700; color: {C['mauve']}; }}
.dots {{ font-size: 18px; color: {C['pink']}; }}
.pct {{ font-size: 24px; font-weight: 600; color: {C['mauve']}; }}
.month {{ font-size: 14px; font-weight: 600; color: {C['mauve']}; }}
.cal-head {{ font-size: 12px; font-weight: 600; }}
.cal-kw {{ color: {C['s2']}; font-size: 11px; }}
.cal-day {{ font-size: 13px; min-width: 32px; min-height: 27px; border-radius: 14px; }}
.cal-other {{ color: {C['s2']}; }}
.cal-we {{ color: {C['pink']}; }}
.cal-today {{ background: {C['mauve']}; color: {C['crust']}; font-weight: 700; }}
button.flat, button.ctl {{ background: transparent; border: none; box-shadow: none; padding: 2px 10px; border-radius: 14px; min-height: 0; }}
button.flat:hover, button.ctl:hover {{ background: {C['s1']}; }}
button.ctl label {{ font-size: 22px; }}
button.play {{ background: {C['mauve']}; }}
button.play:hover {{ background: {C['pink']}; }}
button.play label {{ color: {C['crust']}; }}
scale trough, progressbar trough {{ background: {C['s1']}; border: none; border-radius: 6px; min-height: 6px; }}
scale highlight, progressbar progress {{ background: {C['mauve']}; border: none; border-radius: 6px; min-height: 6px; }}
progressbar.vertical trough, progressbar.vertical progress {{ min-width: 8px; }}
scale slider {{ background: {C['text']}; min-width: 14px; min-height: 14px; border-radius: 14px; margin: -5px; border: none; box-shadow: none; }}
.dclock {{ font-size: 78px; font-weight: 800; text-shadow: 0 2px 10px alpha({C['crust']}, 0.75); }}
.dclock.colon, .dday {{ color: {C['mauve']}; }}
.dmonth, .dday, .dweek {{ font-weight: 700; text-shadow: 0 1px 6px alpha({C['crust']}, 0.9); }}
.dmonth {{ font-size: 17px; letter-spacing: 2px; }}
.dday {{ font-size: 24px; }}
.dweek {{ font-size: 14px; }}
.dsep {{ background: alpha({C['text']}, 0.8); min-width: 3px; border-radius: 3px; }}
""".encode()

V, HZ = Gtk.Orientation.VERTICAL, Gtk.Orientation.HORIZONTAL


def box(orient, spacing, *children, expand=False):
    b = Gtk.Box(orientation=orient, spacing=spacing)
    for c in children:
        b.pack_start(c, expand, expand, 0)
    return b


def layer_window(name, layer, monitor, *edges, click_through=False):
    w = Gtk.Window()
    GtkLayerShell.init_for_window(w)
    GtkLayerShell.set_namespace(w, "caelestia-" + name)
    GtkLayerShell.set_layer(w, layer)
    if monitor is not None:
        GtkLayerShell.set_monitor(w, monitor)
    for e in edges:
        GtkLayerShell.set_anchor(w, e, True)
    GtkLayerShell.set_exclusive_zone(w, -1)
    w.set_app_paintable(True)
    w.set_visual(w.get_screen().get_rgba_visual() or w.get_visual())
    if click_through:
        w.connect("realize", lambda w: w.input_shape_combine_region(cairo.Region()))
    return w


def fmt(sec):
    return f"{int(sec) // 60}:{int(sec) % 60:02d}"


def rate(b):
    return f"{b / 2**20:.1f} MB/s" if b >= 2**20 else f"{b / 1024:.0f} KB/s"


# ───────────────────────────── Frame + clock ─────────────────────────────
def make_frame(monitor):
    """Colored border around the screen with round inner corners, fully click-through."""
    w = layer_window("frame", GtkLayerShell.Layer.TOP, monitor, EDGE.TOP, EDGE.BOTTOM, EDGE.LEFT, EDGE.RIGHT, click_through=True)

    def draw(_w, cr):
        a = w.get_allocation()
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_source_rgba(*rgb("base"))
        cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        cr.rectangle(BAR, 0, a.width - BAR, a.height)   # waybar paints the left side itself
        rounded(cr, BAR, FRAME, a.width - BAR - FRAME, a.height - 2 * FRAME, RADIUS)
        cr.fill()
    w.connect("draw", draw)
    w.show()
    return w


def make_clock(monitor):
    w = layer_window("clock", GtkLayerShell.Layer.BOTTOM, monitor, EDGE.BOTTOM, EDGE.RIGHT, click_through=True)
    GtkLayerShell.set_margin(w, EDGE.BOTTOM, 44)
    GtkLayerShell.set_margin(w, EDGE.RIGHT, 52)
    hh, mm = lbl("", "dclock"), lbl("", "dclock")
    month, day, week = lbl("", "dmonth", 0), lbl("", "dday", 0), lbl("", "dweek", 0)
    date = box(V, 0, month, day, week)
    date.set_valign(Gtk.Align.CENTER)
    sep = add_cls(Gtk.Box(), "dsep")
    sep.set_margin_top(22); sep.set_margin_bottom(22); sep.set_margin_start(14); sep.set_margin_end(8)
    w.add(box(HZ, 4, hh, lbl(":", "dclock colon"), mm, sep, date))

    def tick():
        n = datetime.datetime.now()
        if mm.get_text() != f"{n:%M}" or hh.get_text() != f"{n:%H}":
            hh.set_text(f"{n:%H}"); mm.set_text(f"{n:%M}")
            month.set_text(MONTHS[n.month - 1].upper()); day.set_text(str(n.day)); week.set_text(DAYS[n.weekday()])
        return True
    tick()
    GLib.timeout_add_seconds(1, tick)
    w.show_all()
    return w


# ───────────────────────────── Media ─────────────────────────────
class MediaView(Gtk.Box):
    """Cover, title, buttons – once small (dashboard), once large (media tab)."""
    def __init__(self, player, cover, big):
        super().__init__(orientation=V, spacing=10)
        self.size = cover
        self.art = None
        self.cover = Gtk.DrawingArea(halign=Gtk.Align.CENTER)
        self.cover.set_size_request(cover, cover)
        self.cover.connect("draw", self.draw_cover)
        el = dict(ellipsize=Pango.EllipsizeMode.END, max_width_chars=30 if big else 18)
        self.title, self.artist = lbl("", "head" if big else "title", **el), lbl("", "sub", **el)
        self.bar = Gtk.Scale.new_with_range(HZ, 0, 1, 1)
        self.bar.set_draw_value(False)
        self.bar.connect("change-value", lambda _s, _t, v: player.seek(v))
        self.time = lbl("", "dim")
        self.play = add_cls(Gtk.Button(label="󰐊"), "ctl", "play")
        self.play.connect("clicked", lambda *_: player.toggle())
        prev, nxt = add_cls(Gtk.Button(label="󰒮"), "ctl"), add_cls(Gtk.Button(label="󰒭"), "ctl")
        prev.connect("clicked", lambda *_: player.call("previous"))
        nxt.connect("clicked", lambda *_: player.call("next"))
        ctl = box(HZ, 10, prev, self.play, nxt)
        ctl.set_halign(Gtk.Align.CENTER)
        for x in (self.cover, self.title, self.artist, self.bar, self.time, ctl):
            self.pack_start(x, False, False, 0)
        self.set_valign(Gtk.Align.CENTER)

    def draw_cover(self, _w, cr):
        s = self.size
        rounded(cr, 0, 0, s, s, 20)
        if self.art:
            cr.clip()
            k = s / min(self.art.get_width(), self.art.get_height())
            cr.scale(k, k)
            Gdk.cairo_set_source_pixbuf(cr, self.art, (s / k - self.art.get_width()) / 2, (s / k - self.art.get_height()) / 2)
            cr.paint()
        else:
            cr.set_source_rgba(*rgb("s1"))
            cr.fill()

    def show(self, title, artist, pos, length, playing):
        self.title.set_text(title); self.artist.set_text(artist)
        self.play.set_label("󰏤" if playing else "󰐊")
        self.bar.set_sensitive(length > 0)
        self.bar.set_range(0, max(1, length)); self.bar.set_value(pos)
        self.time.set_text(f"{fmt(pos)} / {fmt(length)}" if length else "")


class Player:
    def __init__(self):
        self.views, self.art_url, self.cur = [], None, None
        self.mgr = Playerctl.PlayerManager()
        self.mgr.connect("name-appeared", lambda _m, n: self.mgr.manage_player(Playerctl.Player.new_from_name(n)))
        for n in self.mgr.props.player_names:
            self.mgr.manage_player(Playerctl.Player.new_from_name(n))

    def refresh(self):
        try:
            ps = self.mgr.props.players
            self.cur = next((p for p in ps if p.props.playback_status == Playerctl.PlaybackStatus.PLAYING), ps[0] if ps else None)
            if self.cur:
                p, md = self.cur, self.cur.props.metadata
                md = md.unpack() if md else {}
                try:
                    pos = p.get_position() / 1e6
                except GLib.Error:      # some players have no position
                    pos = 0
                state = (p.get_title() or "Nothing playing", p.get_artist() or "", pos, md.get("mpris:length", 0) / 1e6,
                         p.props.playback_status == Playerctl.PlaybackStatus.PLAYING)
                url = md.get("mpris:artUrl")
            else:
                state, url = ("Nothing playing", "Play starts Spotify", 0, 0, False), None
        except GLib.Error:              # player just quit → next tick
            return
        for v in self.views:
            v.show(*state)
        if url != self.art_url:
            self.art_url = url
            self.set_art(None, url)
            if url:
                threading.Thread(target=self.load_art, args=(url,), daemon=True).start()

    def load_art(self, url):
        try:
            if url.startswith("file://"):
                path = urllib.request.url2pathname(url[7:])
            elif url.startswith(("https://", "http://")):
                d = os.path.expanduser("~/.cache/island-art")
                os.makedirs(d, exist_ok=True)
                path = os.path.join(d, hashlib.md5(url.encode()).hexdigest() + ".jpg")
                if not os.path.exists(path):
                    data = urllib.request.urlopen(url, timeout=8).read()
                    with open(path + ".part", "wb") as f:
                        f.write(data)
                    os.replace(path + ".part", path)
            else:
                return
            GLib.idle_add(self.set_art, GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 400, 400, True), url)
        except Exception as e:
            print("Cover:", e, file=sys.stderr)

    def set_art(self, pb, url):
        if url == self.art_url:
            for v in self.views:
                v.art = pb
                v.cover.queue_draw()

    def call(self, what, *a):
        if self.cur:
            try:
                getattr(self.cur, what)(*a)
            except GLib.Error:
                pass
            GLib.timeout_add(150, lambda: self.refresh() or False)

    def toggle(self):
        if self.cur:
            self.call("play_pause")
        else:
            sh("spotify", "--enable-features=UseOzonePlatform", "--ozone-platform=wayland")

    def seek(self, v):
        self.call("set_position", int(max(0, v) * 1e6))
        return False


# ───────────────────────────── Drawer ─────────────────────────────
class Drawer:
    # Reused from panels.py (they only work on self.month_*, self.grid, self.weather*, self.gpu*)
    fill_calendar, shift_month = Dashboard.fill_calendar, Dashboard.shift_month
    load_weather_cache, fetch_weather = Dashboard.load_weather_cache, Dashboard.fetch_weather
    poll_gpu = System.poll_gpu

    def __init__(self):
        self.t = self.target = 0.0
        self.anim = self.leave_id = None
        self.tab = "dashboard"
        self.gpu, self.gpu_busy = None, False
        self.weather, self.weather_t = None, 0
        self.net, self.net_last = deque([(0, 0)] * 60, 60), None
        self.player = Player()

        self.win = w = layer_window("drawer", GtkLayerShell.Layer.OVERLAY, None, EDGE.TOP)
        w.set_size_request(W + 2 * FLARE, H + FRAME)
        w.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        w.connect("draw", self.draw)
        w.connect("key-press-event", self.on_key)
        w.connect("enter-notify-event", self.on_enter)
        w.connect("leave-notify-event", self.on_leave)
        self.fixed = Gtk.Fixed()
        w.add(self.fixed)
        self.body = Gtk.Box(orientation=V, spacing=12)
        self.body.set_size_request(W, H)
        self.fixed.put(self.body, FLARE, -H)

        self.tabs = {}
        bar = Gtk.Box(homogeneous=True, margin_start=18, margin_end=18, margin_top=2)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.SLIDE_LEFT_RIGHT, transition_duration=260,
                               margin_start=18, margin_end=18, margin_bottom=18)
        pages = dict(dashboard=self.page_dashboard, media=self.page_media, system=self.page_system, weather=self.page_weather)
        for key, icon, name in TABS:
            b = add_cls(Gtk.Button(), "tab")
            b.add(box(V, 0, lbl(icon, "ti"), lbl(name)))
            b.connect("clicked", lambda _b, k=key: self.select(k))
            line = add_cls(Gtk.Box(valign=Gtk.Align.END), "line")
            bar.pack_start(box(V, 2, b, line), True, True, 0)
            self.tabs[key] = (b, line)
            self.stack.add_named(pages[key](), key)
        self.body.pack_start(bar, False, False, 0)
        self.body.pack_start(self.stack, True, True, 0)
        self.fixed.show_all()
        self.load_weather_cache()

    # ---------- Pages ----------
    def page_dashboard(self):
        self.d_icon, self.d_temp, self.d_desc = lbl("󰖐", "wicon"), lbl("–", "temp", 0), lbl("", "sub", 0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=14)
        wx = box(HZ, 14, self.d_icon, box(V, 0, self.d_temp, self.d_desc))
        self.d_up = lbl("", "sub", 0)
        me = box(HZ, 16, lbl("󰣇", "logo"), box(V, 4, lbl("󰣇  Arch Linux", "sub", 0), lbl("  Hyprland", "sub", 0), self.d_up))
        for x in (wx, me):
            x.set_halign(Gtk.Align.CENTER)

        self.d_hh, self.d_mm = lbl("", "clock"), lbl("", "clock")
        clock = box(V, 2, self.d_hh, lbl("•••", "dots"), self.d_mm)
        clock.set_valign(Gtk.Align.CENTER)

        self.month_off, self.month_lbl = 0, lbl("", "month")
        self.grid = Gtk.Grid(column_spacing=2, row_spacing=1, halign=Gtk.Align.CENTER)
        head = Gtk.Box()
        for icon, d in (("󰅁", -1), ("󰅂", 1)):
            b = add_cls(Gtk.Button(label=icon), "flat")
            b.connect("clicked", lambda _b, d=d: self.shift_month(d))
            (head.pack_start if d < 0 else head.pack_end)(b, False, False, 0)
        head.set_center_widget(self.month_lbl)
        cal = box(V, 4, head, self.grid)

        self.bars = []
        bars = Gtk.Box(spacing=14, halign=Gtk.Align.CENTER)
        for icon in ("󰻠", "󰘚", "󰋊"):
            pb = Gtk.ProgressBar(orientation=V, inverted=True, halign=Gtk.Align.CENTER, vexpand=True)
            col = Gtk.Box(orientation=V, spacing=8)
            col.pack_start(pb, True, True, 0)
            col.pack_end(lbl(icon, "accent"), False, False, 0)
            bars.pack_start(col, False, False, 0)
            self.bars.append(pb)

        mini = MediaView(self.player, 130, False)
        mini.set_size_request(190, -1)
        self.player.views.append(mini)

        g = Gtk.Grid(column_spacing=12, row_spacing=12)
        top = box(HZ, 12, card(wx), card(me), expand=True)
        g.attach(top, 0, 0, 3, 1)
        c = card(clock); c.set_size_request(84, -1)
        g.attach(c, 0, 1, 1, 1)
        c = card(cal); c.set_hexpand(True); c.set_vexpand(True)
        g.attach(c, 1, 1, 1, 1)
        g.attach(card(bars), 2, 1, 1, 1)
        g.attach(card(mini), 3, 0, 1, 2)
        return g

    def page_media(self):
        big = MediaView(self.player, 150, True)
        self.player.views.append(big)
        audio = audio_box.AudioPanel()
        audio.set_valign(Gtk.Align.CENTER)
        row = Gtk.Box(spacing=12)
        row.pack_start(card(big), True, True, 0)
        row.pack_start(card(audio), False, False, 0)
        return row

    def page_system(self):
        self.s = {}
        top = Gtk.Box(spacing=12, homogeneous=True)
        for key, icon, name in (("cpu", "󰻠", "CPU"), ("gpu", "󰢮", "GPU")):
            t, pct, temp, pb = lbl(f"{icon}  {name}", "title", 0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=30), lbl("–", "pct", 1), lbl("–", "sub", 0), Gtk.ProgressBar()
            r = Gtk.Box()
            r.pack_start(temp, False, False, 0)
            r.pack_end(pct, False, False, 0)
            top.pack_start(card(box(V, 8, t, r, pb)), True, True, 0)
            self.s[key] = (t, pct, temp, pb, f"{icon}  {name}")
        try:
            cpu = next(l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name"))
            self.s["cpu"][0].set_text("󰻠  " + cpu)
        except (OSError, StopIteration):
            pass
        low = Gtk.Box(spacing=12)
        self.r_ram, self.r_disk = Ring("RAM", "pink", 130), Ring("SSD", "mauve", 130)
        self.s_ram, self.s_disk = lbl("", "sub"), lbl("", "sub")
        for title, ring, l in (("󰘚  Memory", self.r_ram, self.s_ram), ("󰋊  Storage", self.r_disk, self.s_disk)):
            low.pack_start(card(box(V, 8, lbl(title, "title", 0), ring, l)), True, True, 0)
        self.graph = Gtk.DrawingArea()
        self.graph.set_size_request(280, 110)
        self.graph.connect("draw", self.draw_net)
        self.s_net = lbl("", "sub", 0)
        low.pack_start(card(box(V, 8, lbl("󰛳  Network", "title", 0), self.graph, self.s_net)), True, True, 0)
        return box(V, 12, top, low)

    def page_weather(self):
        self.w_place, self.w_date, self.w_sun = lbl("Weather", "head", 0), lbl("", "sub", 0), lbl("", "sub", 1)
        head = Gtk.Box()
        head.pack_start(box(V, 0, self.w_place, self.w_date), False, False, 0)
        head.pack_end(self.w_sun, False, False, 0)
        self.w_icon, self.w_temp, self.w_desc = lbl("󰖐", "wicon-big"), lbl("–", "temp-big", 0), lbl("loading …", "sub", 0)
        now = box(HZ, 22, self.w_icon, box(V, 0, self.w_temp, self.w_desc))
        now.set_halign(Gtk.Align.CENTER)
        facts = Gtk.Box(spacing=12, homogeneous=True)
        self.w_facts = []
        for icon, name in (("󰖌", "Humidity"), ("󰔏", "Feels like"), ("󰖝", "Wind")):
            v = lbl("–", "title")
            facts.pack_start(card(box(V, 2, lbl(f"{icon}  {name}", "dim"), v)), True, True, 0)
            self.w_facts.append(v)
        self.w_days = Gtk.Box(spacing=12, homogeneous=True)
        return box(V, 10, head, card(now), facts, self.w_days)

    # ---------- Data ----------
    def show_weather(self):
        d = self.weather
        if not d:
            return
        try:
            cur, today = d["current_condition"][0], d["weather"][0]
            hour = datetime.datetime.now().hour
            icon = weather_icon(cur["weatherCode"], hour < 6 or hour >= 20)
            desc = (cur.get("weatherDesc") or [{"value": ""}])[0]["value"]
            for i, t, s in ((self.d_icon, self.d_temp, self.d_desc), (self.w_icon, self.w_temp, self.w_desc)):
                i.set_text(icon); t.set_text(f"{cur['temp_C']}°C"); s.set_text(desc)
            self.w_place.set_text(d.get("nearest_area", [{}])[0].get("areaName", [{}])[0].get("value") or "Weather")
            a = today["astronomy"][0]
            self.w_sun.set_text(f"󰖜  {Dashboard._t24(a['sunrise'])}     󰖛  {Dashboard._t24(a['sunset'])}")
            for l, v in zip(self.w_facts, (f"{cur['humidity']}%", f"{cur['FeelsLikeC']}°C", f"{cur['windspeedKmph']} km/h")):
                l.set_text(v)
            for c in self.w_days.get_children():
                c.destroy()
            for day in d["weather"]:
                dt = datetime.date.fromisoformat(day["date"])
                name = "Today" if dt == datetime.date.today() else DAYS[dt.weekday()]
                col = box(HZ, 12, lbl(weather_icon(day["hourly"][4]["weatherCode"]), "temp"),
                          box(V, 0, lbl(name, "title", 0), lbl(f"{day['maxtempC']}° / {day['mintempC']}°", "sub", 0)))
                col.set_halign(Gtk.Align.CENTER)
                self.w_days.pack_start(card(col), True, True, 0)
            self.w_days.show_all()
        except (KeyError, IndexError, ValueError, TypeError) as e:
            print("Weather:", e, file=sys.stderr)

    def tick(self):
        if not self.target:
            return False
        n = datetime.datetime.now()
        self.player.refresh()
        vm, disk, cpu = psutil.virtual_memory(), psutil.disk_usage("/"), psutil.cpu_percent()
        if self.tab == "dashboard":
            self.d_hh.set_text(f"{n:%H}"); self.d_mm.set_text(f"{n:%M}")
            up = int(time.time() - psutil.boot_time())
            self.d_up.set_text(f"󰔟  up {up // 3600} h {up % 3600 // 60:02d} min")
            for pb, v in zip(self.bars, (cpu, vm.percent, disk.percent)):
                pb.set_fraction(v / 100)
        elif self.tab == "weather":
            self.w_date.set_text(f"{DAYS[n.weekday()]}, {MONTHS[n.month - 1]} {n.day}")
        elif self.tab == "system":
            self.poll_gpu()
            temps = psutil.sensors_temperatures()
            t = next((temps[k][0].current for k in ("k10temp", "coretemp", "zenpower") if temps.get(k)), None)
            g = self.gpu
            for key, pct, temp in (("cpu", cpu, t), ("gpu", g and g["util"], g and g["temp"])):
                _, p, tl, pb, _ = self.s[key]
                if pct is not None:
                    p.set_text(f"{pct:.0f}%"); pb.set_fraction(min(1, pct / 100))
                tl.set_text(f"{temp:.0f}°C" if temp is not None else "–")
            if g:
                self.s["gpu"][0].set_text("󰢮  " + g["name"])
            self.r_ram.set(vm.percent / 100, f"{vm.percent:.0f}%"); self.r_disk.set(disk.percent / 100, f"{disk.percent:.0f}%")
            self.s_ram.set_text(f"{vm.used / 2**30:.1f} / {vm.total / 2**30:.0f} GB")
            self.s_disk.set_text(f"{disk.used / 2**30:.0f} / {disk.total / 2**30:.0f} GB")
        io, now = psutil.net_io_counters(), time.monotonic()
        if self.net_last:
            dt = max(0.1, now - self.net_last[2])
            self.net.append(((io.bytes_recv - self.net_last[0]) / dt, (io.bytes_sent - self.net_last[1]) / dt))
            self.s_net.set_text("󰇚 {}    󰕒 {}".format(*map(rate, self.net[-1])))
            self.graph.queue_draw()
        self.net_last = (io.bytes_recv, io.bytes_sent, now)
        return True

    def step_rings(self):
        if self.tab == "system":
            self.r_ram.step(); self.r_disk.step()
        return bool(self.target)

    def draw_net(self, w, cr):
        a = w.get_allocation()
        top = max(50 * 1024, max(max(p) for p in self.net))
        for i, color in ((0, "mauve"), (1, "pink")):
            cr.move_to(0, a.height)
            for x, p in enumerate(self.net):
                cr.line_to(x / 59 * a.width, a.height - 2 - p[i] / top * (a.height - 6))
            cr.line_to(a.width, a.height)
            cr.set_source_rgba(*rgb(color, 0.22))
            cr.fill_preserve()
            cr.set_source_rgba(*rgb(color))
            cr.set_line_width(2)
            cr.stroke()

    # ---------- Open / close ----------
    def select(self, key):
        self.tab = key
        self.stack.set_visible_child_name(key)
        for k, (b, line) in self.tabs.items():
            for w in (b, line):
                (w.get_style_context().add_class if k == key else w.get_style_context().remove_class)("on")
        self.tick()

    def open(self, monitor, key=None, keyboard=False):
        if monitor is not None:
            GtkLayerShell.set_monitor(self.win, monitor)
        GtkLayerShell.set_keyboard_mode(self.win, GtkLayerShell.KeyboardMode.EXCLUSIVE if keyboard else GtkLayerShell.KeyboardMode.NONE)
        was_open, self.target = self.target, 1.0
        self.month_off = 0
        self.fill_calendar()
        self.show_weather()
        if time.time() - self.weather_t > 1800:
            self.fetch_weather()
        self.select(key or self.tab)
        self.win.show()
        self.animate()
        if not was_open:
            GLib.timeout_add(1000, self.tick)
            GLib.timeout_add(30, self.step_rings)

    def close(self):
        self.leave_id = None
        self.target = 0.0
        self.animate()
        return False

    def animate(self):
        if self.anim is None:
            self.anim = GLib.timeout_add(12, self.step)

    def step(self):
        self.t = min(1.0, self.t + 0.06) if self.target else max(0.0, self.t - 0.08)
        self.fixed.move(self.body, FLARE, round(FRAME - H * (1 - ease(self.t))))
        self.win.queue_draw()
        if self.t != self.target:
            return True
        self.anim = None
        if not self.t:
            self.win.hide()
        return False

    def draw(self, _w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        hgt = H * ease(self.t)
        y, f, r = FRAME + hgt, min(FLARE, hgt / 2), min(26, hgt / 2)
        left, right = FLARE, FLARE + W
        cr.move_to(left - f, 0)
        cr.line_to(left - f, FRAME)
        cr.arc(left - f, FRAME + f, f, -math.pi / 2, 0)
        cr.arc_negative(left + r, y - r, r, math.pi, math.pi / 2)
        cr.arc_negative(right - r, y - r, r, math.pi / 2, 0)
        cr.arc(right + f, FRAME + f, f, math.pi, 1.5 * math.pi)
        cr.line_to(right + f, 0)
        cr.close_path()
        cr.set_source_rgba(*rgb("base"))
        cr.fill()
        return False

    def on_enter(self, *_):
        if self.leave_id:
            GLib.source_remove(self.leave_id)
            self.leave_id = None

    def on_leave(self, _w, ev):
        if ev.detail != Gdk.NotifyType.INFERIOR and ev.mode == Gdk.CrossingMode.NORMAL and not self.leave_id:
            self.leave_id = GLib.timeout_add(350, self.close)

    def on_key(self, _w, ev):
        keys = [k for k, *_ in TABS]
        step = {Gdk.KEY_Right: 1, Gdk.KEY_Tab: 1, Gdk.KEY_Left: -1, Gdk.KEY_ISO_Left_Tab: -1}.get(ev.keyval)
        if ev.keyval == Gdk.KEY_Escape:
            self.close()
        elif step:
            self.select(keys[(keys.index(self.tab) + step) % len(keys)])
        else:
            return False
        return True


# ───────────────────────────── Start ─────────────────────────────
def make_trigger(monitor, drawer):
    """Invisible strip in the top frame: touch it with the mouse → drawer opens."""
    w = layer_window("trigger", GtkLayerShell.Layer.TOP, monitor, EDGE.TOP)
    w.set_size_request(W // 2, FRAME)
    w.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
    pending = []

    def fire():
        pending.clear()
        drawer.open(monitor)
        return False

    def leave(*_):
        if pending:
            GLib.source_remove(pending.pop())
    w.connect("enter-notify-event", lambda *_: pending or drawer.target or pending.append(GLib.timeout_add(130, fire)))
    w.connect("leave-notify-event", leave)
    w.show()
    return w


def main():
    for css in (audio_box.CSS, CSS):
        prov = Gtk.CssProvider()
        prov.load_from_data(css)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    drawer = Drawer()
    disp = Gdk.Display.get_default()
    # shortcut: monitors are only read at startup, after hotplug run `look.sh start` (same for dock/island)
    mons = [disp.get_monitor(i) for i in range(disp.get_n_monitors())]
    keep = [f(m) for m in mons for f in (make_frame, lambda m: make_trigger(m, drawer))]
    keep.append(make_clock(next((m for m in mons if m.get_geometry().x == 0), mons[0])))

    def on_signal():
        try:
            key = open(CMD).read().strip()
        except OSError:
            key = ""
        key = key if key in drawer.tabs else "dashboard"
        if drawer.target and drawer.tab == key:
            drawer.close()
        else:
            drawer.open(App.focused_monitor(None), key, keyboard=True)
        return True
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, on_signal)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, lambda: Gtk.main_quit() or False)
    Gtk.main()


if __name__ == "__main__":
    main()
