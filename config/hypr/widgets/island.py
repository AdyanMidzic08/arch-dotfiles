#!/usr/bin/env python3
"""Dynamic Island at the top center (main monitor).
Small: current Spotify song (+ focus countdown).
Click → expands: cover, seekable timeline, previous/play/next, focus timer.
The focus timer sets swaync to "Do Not Disturb" and turns it off again at the end.
`pkill -USR1 -f island.py` opens/closes it with a key binding."""
import os, signal, subprocess, threading, time, hashlib, urllib.request, warnings
if __name__ == "__main__":
    open(os.path.expanduser("~/.cache/island.pid"), "w").write(str(os.getpid()))
warnings.filterwarnings("ignore", category=DeprecationWarning)
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
gi.require_version("Playerctl", "2.0")
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf, GtkLayerShell, Playerctl
import audio_box

PLAYER = "spotify"
W_SMALL, W_BIG = 320, 900
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
MAIN_MONITOR_X = 0
STATE = os.path.expanduser("~/.cache/focus-until")
ART_DIR = os.path.expanduser("~/.cache/island-art")
FOCUS_PRESETS = [15, 25, 45, 60, 90]

CSS = b"""
* { font-family: "JetBrainsMono Nerd Font"; color: #dbebe1; }
window { background: transparent; }
#island {
    background: alpha(#0b110d, 0.96);
    border: 1px solid alpha(#35483c, 0.8);
    border-radius: 16px;
    padding: 0 14px;
}
#island.open { border-radius: 26px; padding: 12px 18px 14px 18px; border-color: alpha(#79f6a7, 0.55); }
.small-title { font-size: 13px; font-weight: 600; }
.small-icon { color: #a6e3a1; font-size: 15px; }
.small-focus { color: #fab387; font-weight: 700; font-size: 13px; }
.title { font-size: 15px; font-weight: 800; }
.artist { color: #a0bfac; font-size: 12px; }
.time { color: #708f7c; font-size: 11px; }
.ctrl { background: transparent; border: none; box-shadow: none; padding: 4px 12px; border-radius: 12px; font-size: 20px; }
.ctrl:hover { background: alpha(#243329, 0.9); }
.ctrl.play { font-size: 28px; color: #79f6a7; }
scale trough { background: #243329; border-radius: 4px; min-height: 5px; }
scale highlight { background: #79f6a7; border-radius: 4px; }
scale slider { background: #dbebe1; min-width: 12px; min-height: 12px; border-radius: 12px; margin: -5px; border: none; box-shadow: none; }
.section { color: #708f7c; font-size: 11px; font-weight: 700; margin-top: 6px; }
.chip { background: #243329; border: none; box-shadow: none; border-radius: 10px; padding: 3px 10px; font-size: 12px; font-weight: 700; }
.chip:hover { background: #79f6a7; }
.chip:hover label { color: #0b110d; }
.chip.stop { background: alpha(#f38ba8, 0.25); }
.chip.stop label { color: #f38ba8; }
.chip.stop:hover { background: #f38ba8; }
.chip.stop:hover label { color: #0b110d; }
.focus-big { color: #fab387; font-size: 22px; font-weight: 800; }
.cover { border-radius: 12px; }
.vsep { background: alpha(#35483c, 0.7); min-width: 1px; margin: 4px 0; }
"""


def fmt(sec):
    sec = max(0, int(sec))
    return f"{sec // 60}:{sec % 60:02d}"


def sh(*cmd):
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class Island(Gtk.Window):
    def __init__(self):
        super().__init__()
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "island")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        for edge in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, edge, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, 10)
        GtkLayerShell.set_exclusive_zone(self, -1)  # above the waybar, not below it
        display = Gdk.Display.get_default()
        for i in range(display.get_n_monitors()):
            m = display.get_monitor(i)
            if m.get_geometry().x == MAIN_MONITOR_X:
                GtkLayerShell.set_monitor(self, m)
        screen = self.get_screen()
        if screen.get_rgba_visual():
            self.set_visual(screen.get_rgba_visual())
        self.set_app_paintable(True)
        self.connect("draw", self.clear_bg)

        self.player = None
        self.length = 0
        self.seeking = False
        self.is_open = False
        self.width = float(W_SMALL)
        self.target_w = W_SMALL
        self.anim = None
        self.close_timer = None
        self.art_url = None
        self.focus_until = self.load_focus()

        # Fixed window size (no flicker from layer resizing); clicks only on the pill
        self.set_size_request(-1, 400)
        self.open_timer = None
        ev = Gtk.EventBox()
        ev.set_halign(Gtk.Align.CENTER)
        ev.set_valign(Gtk.Align.START)
        ev.connect("size-allocate", self.update_input)
        self.ev = ev
        ev.connect("button-release-event", self.on_click)
        ev.connect("enter-notify-event", self.on_enter)
        ev.connect("leave-notify-event", self.on_leave)
        ev.add_events(Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK)
        ev.connect("scroll-event", self.on_scroll)
        self.add(ev)
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.box.set_name("island")
        self.box.set_size_request(W_SMALL, 32)
        ev.add(self.box)

        # --- small ---
        self.small = Gtk.Box(spacing=8)
        self.small.set_size_request(-1, 32)
        ic = Gtk.Label(label="󰓇"); ic.get_style_context().add_class("small-icon")
        self.small_title = Gtk.Label(label="Nothing playing")
        self.small_title.set_ellipsize(3); self.small_title.set_hexpand(True)
        self.small_title.get_style_context().add_class("small-title")
        self.small_focus = Gtk.Label(); self.small_focus.get_style_context().add_class("small-focus")
        pika_s = Gtk.Image.new_from_file(os.path.join(ASSETS, "pikachu-small.gif"))
        self.small.pack_start(pika_s, False, False, 0)
        self.small.pack_start(ic, False, False, 0)
        self.small.pack_start(self.small_title, True, True, 0)
        self.small.pack_end(self.small_focus, False, False, 0)
        self.box.pack_start(self.small, False, False, 0)

        # --- large ---
        self.rev = Gtk.Revealer()
        self.rev.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.rev.set_transition_duration(260)
        self.rev.connect("notify::child-revealed", self.on_revealed)
        wide = Gtk.Box(spacing=18)
        self.rev.add(wide)
        pika = Gtk.Image.new_from_file(os.path.join(ASSETS, "pikachu-big.gif"))
        pika.set_size_request(120, 120)
        pika.set_valign(Gtk.Align.CENTER)
        pika.get_style_context().add_class("pika")
        wide.pack_start(pika, False, False, 0)
        big = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        big.set_size_request(400, -1)
        wide.pack_start(big, True, True, 0)
        vsep = Gtk.Box(); vsep.get_style_context().add_class("vsep")
        wide.pack_start(vsep, False, False, 0)
        self.audio = audio_box.AudioPanel()
        wide.pack_start(self.audio, False, False, 0)
        self.box.pack_start(self.rev, False, False, 0)

        top = Gtk.Box(spacing=14)
        self.cover = Gtk.Image()
        self.cover.set_size_request(72, 72)
        self.cover.get_style_context().add_class("cover")
        meta = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        meta.set_valign(Gtk.Align.CENTER)
        self.title = Gtk.Label(xalign=0); self.title.set_ellipsize(3); self.title.set_max_width_chars(28)
        self.title.get_style_context().add_class("title")
        self.artist = Gtk.Label(xalign=0); self.artist.set_ellipsize(3); self.artist.set_max_width_chars(34)
        self.artist.get_style_context().add_class("artist")
        meta.pack_start(self.title, False, False, 0)
        meta.pack_start(self.artist, False, False, 0)
        top.pack_start(self.cover, False, False, 0)
        top.pack_start(meta, True, True, 0)
        big.pack_start(top, False, False, 0)

        self.scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1, 1)
        self.scale.set_draw_value(False)
        self.scale.connect("button-press-event", lambda *_: setattr(self, "seeking", True))
        self.scale.connect("button-release-event", self.on_seek)
        times = Gtk.Box()
        self.t_cur = Gtk.Label(label="0:00"); self.t_cur.get_style_context().add_class("time")
        self.t_len = Gtk.Label(label="0:00"); self.t_len.get_style_context().add_class("time")
        times.pack_start(self.t_cur, False, False, 0)
        times.pack_end(self.t_len, False, False, 0)
        big.pack_start(self.scale, False, False, 0)
        big.pack_start(times, False, False, 0)

        ctrls = Gtk.Box(spacing=6); ctrls.set_halign(Gtk.Align.CENTER)
        self.btn_play = None
        for icon, fn, extra in (("󰒮", self.prev, None), ("󰐊", self.play_pause, "play"), ("󰒭", self.next, None)):
            b = Gtk.Button(label=icon); b.get_style_context().add_class("ctrl")
            if extra: b.get_style_context().add_class(extra); self.btn_play = b
            b.connect("clicked", fn)
            ctrls.pack_start(b, False, False, 0)
        big.pack_start(ctrls, False, False, 0)

        sec = Gtk.Label(label="󰂛  FOCUS – NO NOTIFICATIONS", xalign=0)
        sec.get_style_context().add_class("section")
        big.pack_start(sec, False, False, 0)
        self.focus_stack = Gtk.Stack()
        self.focus_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        chips = Gtk.Box(spacing=6)
        for m in FOCUS_PRESETS:
            b = Gtk.Button(label=f"{m} min"); b.get_style_context().add_class("chip")
            b.connect("clicked", lambda _b, m=m: self.start_focus(m))
            chips.pack_start(b, False, False, 0)
        running = Gtk.Box(spacing=10)
        self.focus_big = Gtk.Label(); self.focus_big.get_style_context().add_class("focus-big")
        plus = Gtk.Button(label="+5 min"); plus.get_style_context().add_class("chip")
        plus.connect("clicked", lambda *_: self.extend_focus(5))
        stop = Gtk.Button(label="Quit"); stop.get_style_context().add_class("chip"); stop.get_style_context().add_class("stop")
        stop.connect("clicked", lambda *_: self.end_focus(done=False))
        running.pack_start(self.focus_big, False, False, 0)
        running.pack_end(stop, False, False, 0)
        running.pack_end(plus, False, False, 0)
        self.focus_stack.add_named(chips, "chips")
        self.focus_stack.add_named(running, "running")
        big.pack_start(self.focus_stack, False, False, 0)

        self.show_all()
        # Set the click region only after mapping (otherwise the whole 400px strip blocks)
        self.connect("map-event", lambda *_: GLib.idle_add(self.update_input) and False)
        GLib.timeout_add(500, lambda: self.update_input() or False)
        self.small_focus.set_visible(False)
        self.rev.hide()
        self.focus_stack.set_visible_child_name("running" if self.focus_until else "chips")

        # Player
        self.mgr = Playerctl.PlayerManager()
        self.mgr.connect("name-appeared", lambda _m, name: self.attach(name))
        self.mgr.connect("player-vanished", self.on_vanish)
        for name in self.mgr.props.player_names:
            self.attach(name)
        self.update_meta()
        GLib.timeout_add(500, self.tick)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, self.toggle)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR2, self.toggle)

        # Hide when the island monitor is in fullscreen
        self.fs_hidden = False
        threading.Thread(target=self.watch_hypr, daemon=True).start()
        GLib.idle_add(self.check_fullscreen)

    # ---------- Fullscreen ----------
    def watch_hypr(self):
        import socket
        path = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/run/user/%d" % os.getuid()),
                            "hypr", os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", ""), ".socket2.sock")
        events = ("fullscreen", "workspace", "focusedmon", "activewindow", "closewindow",
                  "movewindow", "activespecial", "openwindow", "changefloatingmode")
        while True:
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.connect(path)
                buf = b""
                while True:
                    data = s.recv(4096)
                    if not data:
                        break
                    buf += data
                    *lines, buf = buf.split(b"\n")
                    if any(l.split(b">>")[0].decode(errors="ignore").startswith(events) for l in lines):
                        GLib.idle_add(self.check_fullscreen)
            except OSError:
                pass
            time.sleep(2)

    def check_fullscreen(self):
        import json
        try:
            mons = json.loads(subprocess.run(["hyprctl", "-j", "monitors"], capture_output=True, text=True, timeout=2).stdout)
            mon = next(m for m in mons if m["x"] == MAIN_MONITOR_X)
            ws = {mon["activeWorkspace"].get("id", 0), mon["specialWorkspace"].get("id", 0)} - {0}
            clients = json.loads(subprocess.run(["hyprctl", "-j", "clients"], capture_output=True, text=True, timeout=2).stdout)
            fs = any(c["workspace"].get("id") in ws and c.get("fullscreen", 0) == 2 for c in clients)
        except Exception:
            return False
        if fs != self.fs_hidden:
            self.fs_hidden = fs
            if fs:
                self.set_open(False)
                self.hide()
            else:
                self.show()
        return False

    # ---------- Player ----------
    def attach(self, name):
        if name.name != PLAYER or self.player:
            return
        self.player = Playerctl.Player.new_from_name(name)
        self.player.connect("metadata", lambda *_: self.update_meta())
        self.player.connect("playback-status", lambda *_: self.update_meta())
        self.mgr.manage_player(self.player)
        self.update_meta()

    def on_vanish(self, _m, player):
        if player == self.player:
            self.player = None
            self.update_meta()

    def update_meta(self):
        p = self.player
        if not p:
            self.small_title.set_text("Spotify is off")
            self.title.set_text("Spotify is off"); self.artist.set_text("Click play to start Spotify")
            self.cover.set_from_icon_name("spotify-client", Gtk.IconSize.DIALOG); self.cover.set_pixel_size(72)
            self.btn_play.set_label("󰐊")
            return False
        try:
            title, artist = p.get_title() or "", p.get_artist() or ""
            md = p.props.metadata
            md = md.unpack() if md else {}
            self.length = md.get("mpris:length", 0) / 1e6
            art = md.get("mpris:artUrl")
            playing = p.props.playback_status == Playerctl.PlaybackStatus.PLAYING
        except Exception:
            return False
        self.small_title.set_text(f"{artist} – {title}" if title else "Nothing playing")
        self.title.set_text(title or "Nothing playing"); self.artist.set_text(artist)
        self.btn_play.set_label("󰏤" if playing else "󰐊")
        self.scale.set_range(0, max(1, self.length))
        self.t_len.set_text(fmt(self.length))
        if art and art != self.art_url:
            self.art_url = art
            threading.Thread(target=self.load_art, args=(art,), daemon=True).start()
        return False

    def load_art(self, url):
        try:
            os.makedirs(ART_DIR, exist_ok=True)
            path = os.path.join(ART_DIR, hashlib.md5(url.encode()).hexdigest() + ".jpg")
            if not os.path.exists(path):
                if url.startswith("file://"):
                    path = url[7:]
                else:
                    urllib.request.urlretrieve(url, path)
            GLib.idle_add(self.set_art, path, url)
        except Exception:
            pass

    def set_art(self, path, url):
        if url != self.art_url:
            return False
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 72, 72, True)
            self.cover.set_from_pixbuf(self.round(pb, 12))
        except Exception:
            pass
        return False

    @staticmethod
    def round(pb, r):
        import cairo
        w, h = pb.get_width(), pb.get_height()
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        cr = cairo.Context(surf)
        from math import pi
        cr.new_sub_path()
        cr.arc(w - r, r, r, -pi / 2, 0); cr.arc(w - r, h - r, r, 0, pi / 2)
        cr.arc(r, h - r, r, pi / 2, pi); cr.arc(r, r, r, pi, 3 * pi / 2)
        cr.close_path()
        Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
        cr.fill()
        return Gdk.pixbuf_get_from_surface(surf, 0, 0, w, h)

    def prev(self, *_):
        if self.player: self.player.previous()

    def next(self, *_):
        if self.player: self.player.next()

    def play_pause(self, *_):
        if self.player:
            self.player.play_pause()
        else:
            sh("setsid", "-f", "spotify", "--enable-features=UseOzonePlatform", "--ozone-platform=wayland")

    def on_seek(self, *_):
        self.seeking = False
        if self.player:
            try:
                self.player.set_position(int(self.scale.get_value() * 1e6))
            except Exception:
                pass
        return False

    # ---------- Focus ----------
    def load_focus(self):
        try:
            t = float(open(STATE).read())
            return t if t > time.time() else None
        except Exception:
            return None

    def save_focus(self):
        if self.focus_until:
            open(STATE, "w").write(str(self.focus_until))
        elif os.path.exists(STATE):
            os.remove(STATE)

    def start_focus(self, minutes):
        self.focus_until = time.time() + minutes * 60
        self.save_focus()
        sh("swaync-client", "-dn")
        self.focus_stack.set_visible_child_name("running")
        self.tick()

    def extend_focus(self, minutes):
        if self.focus_until:
            self.focus_until += minutes * 60
            self.save_focus(); self.tick()

    def end_focus(self, done=True):
        self.focus_until = None
        self.save_focus()
        subprocess.run(["swaync-client", "-df"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.focus_stack.set_visible_child_name("chips")
        self.small_focus.set_visible(False)
        if done:
            sh("notify-send", "-a", "Focus", "-i", "alarm-symbolic", "Focus time is over 🎉",
               "Well done! Notifications are back on.")

    # ---------- Ticker ----------
    def tick(self):
        if self.focus_until:
            left = self.focus_until - time.time()
            if left <= 0:
                self.end_focus(done=True)
            else:
                self.small_focus.set_text(f"󰔟 {fmt(left)}")
                self.small_focus.set_visible(True)
                self.focus_big.set_text(f"󰔟 {fmt(left)}")
        if self.player and self.is_open and not self.seeking:
            try:
                pos = self.player.get_position() / 1e6
                self.scale.set_value(pos)
                self.t_cur.set_text(fmt(pos))
            except Exception:
                pass
        return True

    # ---------- Open/close ----------
    def on_click(self, _w, ev):
        if not self.is_open:
            self.set_open(True)
        elif ev.button == 3:
            self.set_open(False)
        return False

    def on_enter(self, *_):
        if self.close_timer:
            GLib.source_remove(self.close_timer); self.close_timer = None
        if not self.is_open and not self.open_timer:
            self.open_timer = GLib.timeout_add(120, self.hover_open)

    def hover_open(self):
        self.open_timer = None
        self.set_open(True)
        return False

    def on_scroll(self, _w, ev):
        ok, dx, dy = ev.get_scroll_deltas()
        up = ev.direction == Gdk.ScrollDirection.UP or (ok and dy < 0)
        down = ev.direction == Gdk.ScrollDirection.DOWN or (ok and dy > 0)
        if up or down:
            self.audio.step_volume(up)
        return True

    def on_leave(self, _w, ev):
        if ev.detail == Gdk.NotifyType.INFERIOR:
            return
        if self.open_timer:
            GLib.source_remove(self.open_timer); self.open_timer = None
        if not self.is_open:
            return
        if self.close_timer:
            GLib.source_remove(self.close_timer)
        self.close_timer = GLib.timeout_add(350, self.auto_close)

    def auto_close(self):
        self.close_timer = None
        self.set_open(False)
        return False

    def toggle(self):
        self.set_open(not self.is_open)
        return True

    def set_open(self, on):
        self.is_open = on
        ctx = self.box.get_style_context()
        (ctx.add_class if on else ctx.remove_class)("open")
        self.small.set_visible(not on)
        if on:
            self.rev.show()
        self.rev.set_reveal_child(on)
        self.target_w = W_BIG if on else W_SMALL
        if on:
            self.tick()
        if not self.anim:
            self.anim = GLib.timeout_add(10, self.step)

    def step(self):
        self.width += (self.target_w - self.width) * 0.22
        if abs(self.target_w - self.width) < 1:
            self.width = self.target_w
        self.box.set_size_request(int(self.width), 32)
        if self.width == self.target_w:
            self.anim = None
            return False
        return True

    def on_revealed(self, *_):
        if not self.rev.get_child_revealed() and not self.is_open:
            self.rev.hide()

    @staticmethod
    def clear_bg(_w, cr):
        import cairo
        cr.set_source_rgba(0, 0, 0, 0)
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        return False

    def update_input(self, *_):
        import cairo
        a = self.ev.get_allocation()
        if not self.get_window():
            return False
        self.input_shape_combine_region(cairo.Region(cairo.RectangleInt(a.x, a.y, a.width, a.height)))
        return False


if __name__ == "__main__":
    prov = Gtk.CssProvider(); prov.load_from_data(CSS + audio_box.CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                             Gtk.STYLE_PROVIDER_PRIORITY_USER)
    Island()
    Gtk.main()
