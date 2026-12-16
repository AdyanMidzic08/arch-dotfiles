#!/usr/bin/env python3
"""Catppuccin dock at the bottom of the main monitor (Mac style).
Left click: focus / start app.  Middle click: new window.
Right click: menu (window list, new window, keep in dock, hide, quit).
Pinned apps are stored in dock-pins.json (default = DEFAULT_PINS)."""
import html, json, math, os, re, socket, subprocess, threading, warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gtk, Gdk, GLib, Gio, GtkLayerShell
import cairo

# (desktop id, window class, custom start command or None)
DEFAULT_PINS = [
    ("kitty.desktop", "kitty", None),
    ("nemo.desktop", "nemo", None),
    ("firefox.desktop", "firefox", None),
    ("code-oss.desktop", "code-oss", "code --disable-gpu"),
    ("jetbrains-idea.desktop", "jetbrains-idea", None),
    ("spotify.desktop", "spotify", "spotify --enable-features=UseOzonePlatform --ozone-platform=wayland"),
    ("discord.desktop", "discord", None),
    ("obsidian.desktop", "md.obsidian.Obsidian", None),
    ("com.anthropic.Claude.desktop", "com.anthropic.Claude", None),
]
PINS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dock-pins.json")
TRASH_DIR = os.path.expanduser("~/.local/share/Trash/files")
ICON = 42
ICON_HOVER = 62          # size directly under the mouse
ZOOM_RANGE = 120         # px: how far the zoom reaches to neighboring icons
MAIN_MONITOR_X = 0       # DP-1 is at x=0
MIN_WS = "special:minimized"

CSS = b"""
* { font-family: "JetBrainsMono Nerd Font"; }
window { background: transparent; }
#dock {
    background: alpha(#1e1e2e, 0.82);
    border: 1px solid alpha(#45475a, 0.7);
    border-radius: 20px;
    padding: 6px 10px 2px 10px;
    margin: 16px 22px 0 22px;
    box-shadow: 0 4px 14px alpha(#11111b, 0.55);
}
.app { background: transparent; border: none; padding: 2px 5px; border-radius: 14px; box-shadow: none; }
.app:hover { background: alpha(#313244, 0.8); }
.dot { min-height: 4px; min-width: 4px; border-radius: 4px; margin-top: 2px; background: transparent; }
.dot.running { background: #6c7086; min-width: 5px; }
.dot.active { background: #cba6f7; min-width: 14px; }
.sep { background: alpha(#45475a, 0.8); min-width: 1px; margin: 8px 6px 10px 6px; }
.grid { color: #89b4fa; font-size: 26px; }
.app.min image { opacity: 0.55; }
.app.min:hover image { opacity: 1; }
.app.min .dot { background: transparent; }
.ws { background: #cba6f7; color: #11111b; font-size: 10px; font-weight: 800; border-radius: 7px; padding: 0 5px; }
.grid:hover { color: #cba6f7; }
tooltip { background: #1e1e2e; border: 1px solid #cba6f7; border-radius: 10px; }
tooltip label { color: #cdd6f4; }
menu {
    background: alpha(#1e1e2e, 0.96);
    border: 1px solid alpha(#cba6f7, 0.6);
    border-radius: 12px;
    padding: 6px;
}
menu menuitem { color: #cdd6f4; padding: 5px 12px; border-radius: 7px; }
menu menuitem:hover { background: #cba6f7; color: #1e1e2e; }
menu menuitem:disabled { color: #6c7086; }
menu menuitem.title label { color: #a6adc8; font-weight: bold; }
menu menuitem.danger:hover { background: #f38ba8; }
menu separator { background: alpha(#45475a, 0.8); min-height: 1px; margin: 4px 6px; }
"""


def hypr(*args):
    try:
        return json.loads(subprocess.check_output(["hyprctl", *args, "-j"], text=True))
    except Exception:
        return [] if args[0] == "clients" else {}


def hl_eval(*dispatches):
    """Run several hl.dsp calls in one hyprctl eval."""
    code = "; ".join(f"hl.dispatch({d})" for d in dispatches)
    subprocess.Popen(["hyprctl", "eval", code], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def focus(addr):
    hl_eval(f"hl.dsp.focus({{window='address:{addr}'}})")


def is_min(win):
    return win["workspace"]["name"] == MIN_WS


def restore(addr):
    """Bring a minimized window back to the current workspace and focus it."""
    # Lua function in hyprland.lua: back to the monitor it was minimized from
    subprocess.Popen(["hyprctl", "eval", f"RestoreMinimized('{addr}')"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def min_origins():
    """Address → number of the workspace a window was minimized from (Lua table in hyprland.lua)."""
    lua = ("local s = '' for a, v in pairs(MinimizedFrom) do if type(v) == 'table' and v.ws then "
           "s = s .. a .. '=' .. v.ws .. ' ' end end error(s)")  # error(): the only way to get text out of hyprctl eval
    out = subprocess.run(["hyprctl", "eval", lua], capture_output=True, text=True).stdout
    return {a: int(n) for a, n in re.findall(r"(0x[0-9a-f]+)=(\d+)", out)}


def ws_names():
    try:
        with open(os.path.expanduser("~/.config/waybar/workspace-names.json")) as f:
            return json.load(f)["hyprland/workspaces#named"]["format-icons"]
    except (OSError, ValueError, KeyError):
        return {}


def minimize(addrs):
    subprocess.run(["hyprctl", "eval", "; ".join(f"MarkMinimized('{a}')" for a in addrs)],
                   capture_output=True)
    hl_eval(*(f"hl.dsp.window.move({{workspace='{MIN_WS}', follow=false, window='address:{a}'}})"
              for a in addrs))


def close(addrs):
    hl_eval(*(f"hl.dsp.window.close({{window='address:{a}'}})" for a in addrs))


def activate(win):
    (restore if is_min(win) else focus)(win["address"])


def run(cmd):
    subprocess.Popen(["setsid", "-f", "sh", "-c", cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def load_pins():
    try:
        with open(PINS_FILE) as f:
            return [tuple(p) for p in json.load(f)]
    except Exception:
        return list(DEFAULT_PINS)


def save_pins(pins):
    with open(PINS_FILE, "w") as f:
        json.dump([list(p) for p in pins], f, indent=2)


def short(text, n=48):
    return text if len(text) <= n else text[:n - 1] + "…"


class AppButton(Gtk.Button):
    def __init__(self, dock, info, wm_class, cmd, pinned=False):
        super().__init__()
        self.dock, self.info, self.wm_class, self.cmd = dock, info, wm_class.lower(), cmd
        self.orig_class = wm_class
        self.pinned = pinned
        self.windows, self.cycle = [], 0
        self.get_style_context().add_class("app")
        self.set_relief(Gtk.ReliefStyle.NONE)
        self.name = info.get_name() if info else wm_class
        self.set_tooltip_text(self.name)
        self.gicon = info.get_icon() if info else Gio.ThemedIcon.new(wm_class)
        self.size = float(ICON)
        self.target = ICON
        self.img = Gtk.Image.new_from_gicon(self.gicon, Gtk.IconSize.DIALOG)
        self.img.set_pixel_size(ICON)
        self.dot = Gtk.Box()
        self.dot.get_style_context().add_class("dot")
        self.dot.set_halign(Gtk.Align.CENTER)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_valign(Gtk.Align.END)
        box.pack_start(self.img, False, False, 0)
        box.pack_start(self.dot, False, False, 0)
        self.add(box)
        self.connect("button-press-event", self.on_press)
        self.connect("button-release-event", self.on_click)
        self.anim = None

    # ---------- Zoom animation (the dock sets the target, fisheye style) ----------
    def zoom(self, target):
        target = round(target)
        if target == self.target:
            return
        self.target = target
        if not self.anim:
            self.anim = GLib.timeout_add(12, self.step)

    def step(self):
        self.size += (self.target - self.size) * 0.3
        if abs(self.target - self.size) < 0.5:
            self.size = self.target
        self.img.set_pixel_size(int(self.size))
        if self.size == self.target:
            self.anim = None
            return False
        return True

    # ---------- Clicks ----------
    def launch(self):
        if self.cmd:
            run(self.cmd)
        elif self.info:
            self.info.launch([], None)

    def on_press(self, _w, ev):
        if ev.button == 3:
            self.dock.popup(self.build_menu(), self, ev)
            return True
        return False

    def on_click(self, _w, ev):
        if ev.button == 3:
            return True
        if ev.button == 2 or not self.windows:
            self.launch()
            return True
        visible = [w for w in self.windows if not is_min(w)]
        if visible:
            self.cycle = (self.cycle + 1) % len(visible)
            focus(visible[self.cycle]["address"])
        else:  # everything minimized → restore the most recently minimized one
            activate(self.windows[-1])
        return True

    # ---------- Right-click menu ----------
    def build_menu(self):
        m = Gtk.Menu()
        active = hypr("activewindow").get("address")
        if self.windows:
            add_item(m, self.name, css="title", sensitive=False)
            for w in self.windows:
                mark = "● " if w["address"] == active else "   "
                suffix = "  (minimized)" if is_min(w) else ""
                add_item(m, mark + short(w["title"] or self.name) + suffix, lambda w=w: activate(w))
            m.append(Gtk.SeparatorMenuItem())
        add_item(m, "New window", self.launch)
        if self.pinned:
            add_item(m, "Remove from dock", lambda: self.dock.unpin(self.wm_class))
        else:
            add_item(m, "Keep in dock", lambda: self.dock.pin(self))
        if self.windows:
            m.append(Gtk.SeparatorMenuItem())
            visible = [w["address"] for w in self.windows if not is_min(w)]
            add_item(m, "Hide", lambda: minimize(visible), sensitive=bool(visible))
            add_item(m, "Quit", lambda: close([w["address"] for w in self.windows]), css="danger")
        return m

    def set_state(self, windows, active_addr):
        self.windows = windows
        ctx = self.dot.get_style_context()
        ctx.remove_class("running"); ctx.remove_class("active")
        if any(w["address"] == active_addr for w in windows):
            ctx.add_class("active")
        elif windows:
            ctx.add_class("running")


def add_item(menu, label, cb=None, css=None, sensitive=True):
    it = Gtk.MenuItem(label=label)
    it.set_sensitive(sensitive)
    if css:
        it.get_style_context().add_class(css)
    if cb:
        it.connect("activate", lambda *_: cb())
    menu.append(it)
    return it


class MinButton(AppButton):
    """A minimized window (right dock section like on a Mac). Click = restore."""
    def __init__(self, dock, info, win):
        super().__init__(dock, info, win["class"], None)
        self.win = win
        self.get_style_context().add_class("min")
        # Badge with the original workspace at the bottom of the icon
        self.ws = Gtk.Label(halign=Gtk.Align.CENTER, valign=Gtk.Align.END, no_show_all=True)
        self.ws.get_style_context().add_class("ws")
        box = self.img.get_parent()
        box.remove(self.img)
        ov = Gtk.Overlay()
        ov.add(self.img)
        ov.add_overlay(self.ws)
        box.pack_start(ov, False, False, 0)
        box.reorder_child(ov, 0)

    def set_origin(self, ws, names):
        self.ws.set_text(html.unescape(names.get(str(ws), str(ws))))
        self.ws.set_visible(ws is not None)
        origin = f" from workspace {ws}" if ws is not None else ""
        self.set_tooltip_text(f"{self.win['title']}  (minimized{origin} – click to open)")

    def on_click(self, _w, ev):
        if ev.button in (1, 2):
            restore(self.win["address"])
        return True

    def build_menu(self):
        m = Gtk.Menu()
        add_item(m, short(self.win["title"] or self.name), css="title", sensitive=False)
        add_item(m, "Open", lambda: restore(self.win["address"]))
        add_item(m, "Close", lambda: close([self.win["address"]]), css="danger")
        return m


class TrashButton(AppButton):
    """Trash on the far right. Click = open in Nemo, right click = menu with empty."""
    def __init__(self, dock):
        super().__init__(dock, None, "user-trash", None)
        self.name = "Trash"
        os.makedirs(TRASH_DIR, exist_ok=True)
        self.monitor = Gio.File.new_for_path(TRASH_DIR).monitor_directory(Gio.FileMonitorFlags.NONE, None)
        self.monitor.connect("changed", lambda *_: GLib.timeout_add(200, self.update_icon))
        self.update_icon()

    def is_full(self):
        try:
            return bool(os.listdir(TRASH_DIR))
        except OSError:
            return False

    def update_icon(self):
        full = self.is_full()
        self.img.set_from_icon_name("user-trash-full" if full else "user-trash", Gtk.IconSize.DIALOG)
        self.img.set_pixel_size(int(self.size))
        n = len(os.listdir(TRASH_DIR)) if full else 0
        self.set_tooltip_text(f"Trash ({n} items)" if full else "Trash (empty)")
        return False

    def launch(self):
        run("nemo trash:///")

    def on_click(self, _w, ev):
        if ev.button in (1, 2):
            self.launch()
        return True

    def build_menu(self):
        m = Gtk.Menu()
        add_item(m, "Open", self.launch)
        add_item(m, "Empty trash", lambda: run("gio trash --empty"),
                 css="danger", sensitive=self.is_full())
        return m


class Dock(Gtk.Window):
    def __init__(self):
        super().__init__()
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "dock")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.TOP)
        # Floats above the windows (no reserved space), hidden until the mouse is at the bottom
        for edge in (GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, edge, True)
        GtkLayerShell.set_exclusive_zone(self, 0)
        display = Gdk.Display.get_default()
        for i in range(display.get_n_monitors()):
            m = display.get_monitor(i)
            if m.get_geometry().x == MAIN_MONITOR_X:
                GtkLayerShell.set_monitor(self, m)
        self.set_app_paintable(True)
        self.connect("draw", self.clear_bg)
        self.set_size_request(-1, ICON_HOVER + 56)
        self.shown = False
        self.hide_timer = None
        self.menu = None
        screen = self.get_screen()
        if screen.get_rgba_visual():
            self.set_visual(screen.get_rgba_visual())

        outer = Gtk.Box()
        outer.set_name("dock")
        outer.set_size_request(-1, ICON_HOVER + 14)  # room for the zoom, the dock does not jump
        outer.set_margin_bottom(14)
        root = Gtk.EventBox()
        root.add_events(Gdk.EventMask.POINTER_MOTION_MASK)
        self.inside = False
        root.connect("enter-notify-event", self.on_pointer_in)
        root.connect("leave-notify-event", self.on_leave)
        root.connect("motion-notify-event", self.on_motion)
        self.add(root)
        self.rev = Gtk.Revealer()
        self.rev.set_transition_type(Gtk.RevealerTransitionType.SLIDE_UP)
        self.rev.set_transition_duration(220)
        self.rev.set_halign(Gtk.Align.CENTER)
        self.rev.set_valign(Gtk.Align.END)
        self.rev.add(outer)
        root.add(self.rev)
        outer.connect("size-allocate", lambda *_: self.update_input())
        self.connect("size-allocate", lambda *_: self.update_input())

        grid = Gtk.Button(label="󰀻")
        grid.get_style_context().add_class("app")
        grid.get_style_context().add_class("grid")
        grid.set_tooltip_text("All apps")
        grid.connect("clicked", lambda *_: run("bash ~/.config/hypr/scripts/look.sh launcher"))
        outer.pack_start(grid, False, False, 0)
        outer.pack_start(self.sep(), False, False, 0)

        self.pins = load_pins()
        self.pinned_box = Gtk.Box()
        outer.pack_start(self.pinned_box, False, False, 0)
        self.buttons = []
        self.extra_sep = self.sep()
        outer.pack_start(self.extra_sep, False, False, 0)
        self.extra_box = Gtk.Box()
        outer.pack_start(self.extra_box, False, False, 0)
        self.extra = {}
        # Minimized windows on the right
        self.min_sep = self.sep()
        outer.pack_start(self.min_sep, False, False, 0)
        self.min_box = Gtk.Box()
        outer.pack_start(self.min_box, False, False, 0)
        self.mins = {}
        # Trash on the far right
        outer.pack_start(self.sep(), False, False, 0)
        self.trash = TrashButton(self)
        outer.pack_start(self.trash, False, False, 0)
        self.peek_timer = None
        self.outer = outer

        self.build_pinned()
        self.show_all()
        self.refresh()
        self.update_input()
        threading.Thread(target=self.listen, daemon=True).start()

    @staticmethod
    def clear_bg(_w, cr):
        cr.set_source_rgba(0, 0, 0, 0)
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        return False

    # ---------- Pinning ----------
    def build_pinned(self):
        for b in self.buttons:
            b.destroy()
        self.buttons = []
        for desk, cls, cmd in self.pins:
            try:
                info = Gio.DesktopAppInfo.new(desk) if desk else None
            except TypeError:
                info = None
            if not info and not cmd:
                continue
            b = AppButton(self, info, cls, cmd, pinned=True)
            self.buttons.append(b)
            self.pinned_box.pack_start(b, False, False, 0)
            b.show_all()

    def pin(self, btn):
        desk = btn.info.get_id() if btn.info else None
        self.pins.append((desk, btn.orig_class, btn.cmd if btn.cmd or desk else btn.wm_class))
        save_pins(self.pins)
        self.build_pinned()
        self.refresh()

    def unpin(self, wm_class):
        self.pins = [p for p in self.pins if p[1].lower() != wm_class]
        save_pins(self.pins)
        self.build_pinned()
        self.refresh()

    # ---------- Menu ----------
    def popup(self, menu, widget, ev):
        if self.menu:
            self.menu.destroy()
        self.menu = menu
        menu.show_all()
        menu.connect("deactivate", self.on_menu_closed)
        if self.hide_timer:
            GLib.source_remove(self.hide_timer); self.hide_timer = None
        menu.popup_at_widget(widget, Gdk.Gravity.NORTH, Gdk.Gravity.SOUTH, ev)

    def on_menu_closed(self, *_):
        self.menu = None
        self.reset_zoom()
        # If the mouse does not come back to the dock (enter event), it is hidden again
        if self.hide_timer:
            GLib.source_remove(self.hide_timer)
        self.hide_timer = GLib.timeout_add(700, self.do_hide)

    # ---------- Fisheye zoom ----------
    def zoomables(self):
        return [*self.buttons, *self.extra.values(), *self.mins.values(), self.trash]

    def on_motion(self, _w, _ev):
        if self.menu:
            return False
        seat = Gdk.Display.get_default().get_default_seat()
        _, px, _py, _ = self.get_window().get_device_position(seat.get_pointer())
        for b in self.zoomables():
            a = b.get_allocation()
            pos = b.translate_coordinates(self, a.width // 2, 0)
            if not pos:
                continue
            d = abs(px - pos[0])
            if d >= ZOOM_RANGE:
                b.zoom(ICON)
            else:
                f = math.cos(d / ZOOM_RANGE * math.pi / 2) ** 2  # 1 under the mouse → 0 at the edge
                b.zoom(ICON + (ICON_HOVER - ICON) * f)
        return False

    def reset_zoom(self):
        for b in self.zoomables():
            b.zoom(ICON)

    # ---------- Auto-Hide ----------
    def on_enter(self, *_):
        if self.hide_timer:
            GLib.source_remove(self.hide_timer); self.hide_timer = None
        if not self.shown:
            self.shown = True
            self.rev.set_reveal_child(True)
            self.update_input()

    def on_pointer_in(self, *_):
        self.inside = True
        self.on_enter()

    def on_leave(self, _w, ev):
        if ev.detail == Gdk.NotifyType.INFERIOR:
            return
        self.inside = False
        if self.menu:  # menu open → dock stays
            return
        self.reset_zoom()
        if self.hide_timer:
            GLib.source_remove(self.hide_timer)
        self.hide_timer = GLib.timeout_add(450, self.do_hide)

    def do_hide(self):
        self.hide_timer = None
        if self.menu:
            return False
        self.shown = False
        self.reset_zoom()
        self.rev.set_reveal_child(False)
        self.update_input()
        return False

    def update_input(self):
        win = self.get_allocation()
        if win.width <= 1:
            return
        dock_w = max(self.outer.get_preferred_width()[1], 300)
        x = (win.width - dock_w) // 2
        if self.shown:
            # whole dock + margin down to the screen edge
            h = ICON_HOVER + 56
            rect = cairo.RectangleInt(x - 10, win.height - h, dock_w + 20, h)
        else:
            # thin strip at the bottom edge as trigger
            rect = cairo.RectangleInt(x - 40, win.height - 8, dock_w + 80, 8)
        self.input_shape_combine_region(cairo.Region(rect))

    def sep(self):
        s = Gtk.Box()
        s.get_style_context().add_class("sep")
        return s

    def refresh(self):
        clients = [c for c in hypr("clients") if c.get("mapped") and c.get("class")]
        active = hypr("activewindow").get("address")
        pinned = {b.wm_class for b in self.buttons}
        for b in self.buttons:
            b.set_state([c for c in clients if c["class"].lower() == b.wm_class], active)
        # Append running apps that are not pinned
        others = {}
        for c in clients:
            cls = c["class"].lower()
            if cls not in pinned and not c["title"].startswith("DASHBOARD"):
                others.setdefault(cls, []).append(c)
        for cls in list(self.extra):
            if cls not in others:
                self.extra.pop(cls).destroy()
        for cls, wins in others.items():
            if cls not in self.extra:
                info = self.find_info(cls)
                b = AppButton(self, info, wins[0]["class"], None if info else cls)
                self.extra[cls] = b
                self.extra_box.pack_start(b, False, False, 0)
                b.show_all()
            self.extra[cls].set_state(wins, active)
        self.extra_sep.set_visible(bool(others))
        # Minimized windows
        mins = {c["address"]: c for c in clients if is_min(c)}
        for addr in list(self.mins):
            if addr not in mins:
                self.mins.pop(addr).destroy()
        for addr, c in mins.items():
            if addr not in self.mins:
                b = MinButton(self, self.find_info(c["class"].lower()), c)
                self.mins[addr] = b
                self.min_box.pack_start(b, False, False, 0)
                b.show_all()
        origins, names = (min_origins(), ws_names()) if mins else ({}, {})
        for i, addr in enumerate(sorted(self.mins, key=lambda a: origins.get(a, 99))):
            self.mins[addr].set_origin(origins.get(addr), names)
            self.min_box.reorder_child(self.mins[addr], i)
        self.min_sep.set_visible(bool(mins))
        self.update_input()
        return False

    def peek(self):
        """Show the dock briefly when a window was minimized (like the Mac animation)."""
        self.on_enter()
        if self.peek_timer:
            GLib.source_remove(self.peek_timer)
        self.peek_timer = GLib.timeout_add(1400, self.end_peek)
        return False

    def end_peek(self):
        self.peek_timer = None
        if not self.inside and not self.menu:
            self.do_hide()
        return False

    @staticmethod
    def find_info(cls):
        try:
            info = Gio.DesktopAppInfo.new(cls + ".desktop")
        except TypeError:      # no .desktop file with that name
            info = None
        if info:
            return info
        for app in Gio.AppInfo.get_all():
            if (app.get_id() or "").lower() == cls + ".desktop":
                return app
            wm = app.get_string("StartupWMClass") if isinstance(app, Gio.DesktopAppInfo) else None
            if wm and wm.lower() == cls:
                return app
        return None

    def listen(self):
        path = f"{os.environ['XDG_RUNTIME_DIR']}/hypr/{os.environ['HYPRLAND_INSTANCE_SIGNATURE']}/.socket2.sock"
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.connect(path)
        buf = b""
        while True:
            data = s.recv(4096)
            if not data:
                break
            buf += data
            lines = buf.split(b"\n"); buf = lines.pop()
            if any(l.split(b">>")[0] in (b"openwindow", b"closewindow", b"activewindowv2", b"movewindow")
                   for l in lines):
                GLib.idle_add(self.refresh)
            if any(l.startswith(b"movewindow>>") and l.endswith(b"," + MIN_WS.encode()) for l in lines):
                GLib.timeout_add(150, self.peek)


if __name__ == "__main__":
    prov = Gtk.CssProvider(); prov.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                             Gtk.STYLE_PROVIDER_PRIORITY_USER)
    open(os.path.expanduser("~/.cache/dock.pid"), "w").write(str(os.getpid()))
    Dock()
    Gtk.main()
