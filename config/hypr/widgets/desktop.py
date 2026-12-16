#!/usr/bin/env python3
"""Desktop layer like on Windows (Catppuccin Mocha).
Sits between wallpaper and windows on every monitor.
  - main monitor shows the files from ~/Desktop as icons (right click → show/hide)
  - dragging on empty space = selection rectangle (Ctrl = add to selection)
  - click = select, Ctrl+click = toggle, double click / Enter = open
  - Ctrl+A = all, Del = trash, Esc = clear selection, F5 = reload
Only what changes is drawn (icons/labels are pre-rendered) → no stutter.
PID in ~/.cache/desktop.pid, settings in desktop-settings.json."""
import json, math, os, subprocess, time, warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Gdk, GLib, Gio, GdkPixbuf, GtkLayerShell, Pango, PangoCairo
import cairo

DESKTOP = os.path.expanduser("~/Desktop")
SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "desktop-settings.json")
MAIN_MONITOR_X = 0          # DP-1 is at x=0 → the icons live there
CELL_W, CELL_H = 96, 100
ICON = 52
LABEL_H = 34
MARGIN_X, MARGIN_Y = 16, 14
DRAG_THRESHOLD = 2
RISE = 8                    # px an icon slides up when it appears

# Catppuccin Mocha
MAUVE = (0xcb / 255, 0xa6 / 255, 0xf7 / 255)
TEXT = (0xcd / 255, 0xd6 / 255, 0xf4 / 255)
SURFACE = (0x31 / 255, 0x32 / 255, 0x44 / 255)
CRUST = (0x11 / 255, 0x11 / 255, 0x1b / 255)

CSS = b"""
* { font-family: "JetBrainsMono Nerd Font"; }
menu {
    background: alpha(#141f18, 0.96);
    border: 1px solid alpha(#79f6a7, 0.6);
    border-radius: 12px;
    padding: 6px;
}
menu menuitem { color: #dbebe1; padding: 5px 12px; border-radius: 7px; }
menu menuitem:hover { background: #79f6a7; color: #141f18; }
menu menuitem.danger:hover { background: #f38ba8; }
menu menuitem check { color: #79f6a7; }
menu menuitem:hover check { color: #141f18; }
menu separator { background: alpha(#35483c, 0.8); min-height: 1px; margin: 4px 6px; }
"""

LAYERS = []


def load_settings():
    try:
        return {"icons": True, **json.load(open(SETTINGS_FILE))}
    except Exception:
        return {"icons": True}


SETTINGS = load_settings()


def save_settings():
    try:
        json.dump(SETTINGS, open(SETTINGS_FILE, "w"))
    except Exception:
        pass


def spawn(cmd):
    subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, cwd=DESKTOP)


def rounded(cr, x, y, w, h, r):
    r = max(0, min(r, w / 2, h / 2))
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


def approach(v, target, dt, speed):
    """Smooth approach (exponential) – independent of the frame rate."""
    v += (target - v) * (1 - math.exp(-speed * dt))
    return target if abs(target - v) < 0.004 else v


def norm(r):
    x0, y0, x1, y1 = r
    return min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)


class Item:
    def __init__(self, path):
        self.path = path
        self.name = os.path.basename(path)
        self.is_dir = os.path.isdir(path)
        self.x = self.y = 0
        self.selected = False
        self.sel = 0.0      # animated selection value 0..1
        self.hover = 0.0
        self.hovered = False
        self.appear = 0.0   # fade in when first shown
        self.render()

    def render(self):
        """Render icon and label once (instead of on every frame)."""
        pb = self.load_icon()
        self.icon = Gdk.cairo_surface_create_from_pixbuf(pb, 1, None) if pb else None
        self.icon_w = pb.get_width() if pb else 0
        self.icon_h = pb.get_height() if pb else 0
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, CELL_W, LABEL_H)
        cr = cairo.Context(surf)
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(Pango.FontDescription("JetBrainsMono Nerd Font 8.5"))
        layout.set_width((CELL_W - 10) * Pango.SCALE)
        layout.set_alignment(Pango.Alignment.CENTER)
        layout.set_wrap(Pango.WrapMode.WORD_CHAR)
        layout.set_ellipsize(Pango.EllipsizeMode.END)
        layout.set_height(-2)
        layout.set_text(self.name, -1)
        cr.set_source_rgba(*CRUST, 0.75)          # shadow → readable on any wallpaper
        cr.move_to(6, 2)
        PangoCairo.show_layout(cr, layout)
        cr.set_source_rgba(*TEXT, 1)
        cr.move_to(5, 1)
        PangoCairo.show_layout(cr, layout)
        self.label = surf

    def load_icon(self):
        theme = Gtk.IconTheme.get_default()
        try:
            info = Gio.File.new_for_path(self.path).query_info(
                "standard::icon,standard::content-type", 0, None)
            ctype = info.get_content_type() or ""
            if ctype.startswith("image/"):
                try:
                    return GdkPixbuf.Pixbuf.new_from_file_at_scale(self.path, ICON, ICON, True)
                except Exception:
                    pass
            if ctype == "application/x-desktop":
                app = Gio.DesktopAppInfo.new_from_filename(self.path)
                if app and app.get_icon():
                    ii = theme.lookup_by_gicon(app.get_icon(), ICON, Gtk.IconLookupFlags.FORCE_SIZE)
                    if ii:
                        self.name = app.get_display_name() or self.name
                        return ii.load_icon()
            ii = theme.lookup_by_gicon(info.get_icon(), ICON, Gtk.IconLookupFlags.FORCE_SIZE)
            if ii:
                return ii.load_icon()
        except Exception:
            pass
        try:
            return theme.load_icon("folder" if self.is_dir else "text-x-generic", ICON,
                                   Gtk.IconLookupFlags.FORCE_SIZE)
        except Exception:
            return None

    def rect(self):
        return (self.x, self.y, CELL_W, CELL_H)

    def damage_rect(self):
        return (self.x - 2, self.y - 2, CELL_W + 4, CELL_H + RISE + 4)


class DesktopLayer(Gtk.Window):
    def __init__(self, monitor, has_icons):
        super().__init__()
        self.has_icons = has_icons
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "desktop")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.BOTTOM)
        GtkLayerShell.set_monitor(self, monitor)
        for e in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM,
                  GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, e, True)
        GtkLayerShell.set_exclusive_zone(self, 0)   # the space of the waybar stays free
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND)
        screen = self.get_screen()
        if screen.get_rgba_visual():
            self.set_visual(screen.get_rgba_visual())
        self.set_app_paintable(True)

        self.items = []
        self.icons_alpha = 1.0 if self.icons_on() else 0.0
        self.band = None          # (x0, y0, x1, y1) while dragging
        self.band_alpha = 0.0
        self.band_shown = None    # last drawn rectangle (for the fade-out)
        self.press = None         # (x, y, item, ctrl)
        self.base_sel = set()
        self.last_t = None
        self.ticking = False
        self.menu = None

        self.area = Gtk.DrawingArea()
        self.area.set_can_focus(True)
        self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                             Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK |
                             Gdk.EventMask.KEY_PRESS_MASK)
        self.area.connect("draw", self.on_draw)
        self.area.connect("button-press-event", self.on_press)
        self.area.connect("button-release-event", self.on_release)
        self.area.connect("motion-notify-event", self.on_motion)
        self.area.connect("leave-notify-event", self.on_leave)
        self.area.connect("key-press-event", self.on_key)
        self.area.connect("size-allocate", lambda *a: self.layout())
        self.add(self.area)

        if has_icons:
            self.reload_timer = None
            self.reload()
            self.dirmon = Gio.File.new_for_path(DESKTOP).monitor_directory(0, None)
            self.dirmon.connect("changed", self.on_dir_changed)
        self.show_all()
        self.area.connect("map", lambda *a: GLib.timeout_add(120, self._kick))
        self.last_draw = time.monotonic()
        GLib.timeout_add(2000, self.watchdog)

    def icons_on(self):
        return self.has_icons and SETTINGS["icons"]

    def watchdog(self):
        # If the layer starts while windows cover it, Hyprland sends no frames
        # and GTK gets stuck → rebuild the surface.
        if self.ticking and time.monotonic() - self.last_draw > 2:
            self.ticking = False
            self.hide()
            self.show_all()
            self.last_draw = time.monotonic()
            GLib.timeout_add(120, self._kick)
        return True

    def _kick(self):
        self.ticking = False   # register the tick callback again now that the window is visible
        self.layout()
        self.area.queue_draw()
        self.animate()
        return False

    # ---------- Redraw only where needed ----------
    def damage(self, r, pad=3):
        x, y, w, h = r
        self.area.queue_draw_area(int(x - pad), int(y - pad), int(w + 2 * pad) + 1, int(h + 2 * pad) + 1)

    def damage_band(self, r):
        if r:
            self.damage(norm(r))

    # ---------- Files ----------
    def reload(self):
        os.makedirs(DESKTOP, exist_ok=True)
        old = {i.path: i for i in self.items}
        names = [n for n in os.listdir(DESKTOP) if not n.startswith(".")]
        paths = [os.path.join(DESKTOP, n) for n in names]
        paths.sort(key=lambda p: (not os.path.isdir(p), os.path.basename(p).lower()))
        items = []
        for p in paths:
            if p in old:
                it = old[p]
                it.render()
            else:
                it = Item(p)
            items.append(it)
        self.items = items
        self.layout()
        self.area.queue_draw()
        self.animate()

    def on_dir_changed(self, *a):
        if self.reload_timer:
            GLib.source_remove(self.reload_timer)
        self.reload_timer = GLib.timeout_add(250, self._reload_now)

    def _reload_now(self):
        self.reload_timer = None
        self.reload()
        return False

    def layout(self):
        h = self.get_allocated_height() or 1000
        rows = max(1, (h - 2 * MARGIN_Y) // CELL_H)
        for n, it in enumerate(self.items):     # column by column like on Windows
            it.x = MARGIN_X + (n // rows) * (CELL_W + 4)
            it.y = MARGIN_Y + (n % rows) * CELL_H

    def item_at(self, x, y):
        if not self.icons_on():
            return None
        for it in self.items:
            ix, iy, w, h = it.rect()
            if ix + 6 <= x <= ix + w - 6 and iy <= y <= iy + h:
                return it
        return None

    def selected(self):
        return [i for i in self.items if i.selected]

    def set_selection(self, sel):
        for it in self.items:
            it.selected = it in sel
        self.animate()

    def set_icons(self, on):
        if not self.has_icons:
            return
        if not on:
            for it in self.items:
                it.selected = it.hovered = False
        else:
            for it in self.items:
                it.appear = 0.0       # slide up smoothly again when shown
        self.animate()

    # ---------- Animation ----------
    def animate(self):
        if not self.ticking:
            self.ticking = True
            self.last_t = None
            self.area.add_tick_callback(self.on_tick)

    def on_tick(self, widget, clock):
        t = clock.get_frame_time() / 1e6
        dt = 1 / 60 if self.last_t is None else min(0.05, t - self.last_t)
        self.last_t = t
        busy = False
        ia_target = 1.0 if self.icons_on() else 0.0
        if self.icons_alpha != ia_target:
            self.icons_alpha = approach(self.icons_alpha, ia_target, dt, 12)
            self.area.queue_draw()
            busy = True
        for it in self.items:
            changed = False
            for attr, target, speed in (("sel", 1.0 if it.selected else 0.0, 40 if it.selected else 16),
                                        ("hover", 1.0 if it.hovered else 0.0, 26),
                                        ("appear", 1.0, 10)):
                v = getattr(it, attr)
                if v != target:
                    setattr(it, attr, approach(v, target, dt, speed))
                    changed = True
            if changed:
                self.damage(it.damage_rect())
                busy = True
        if not self.band and self.band_alpha > 0:       # fade out after releasing
            self.damage_band(self.band_shown)
            self.band_alpha = approach(self.band_alpha, 0.0, dt, 20)
            busy = True
        if not busy:
            self.ticking = False
            if not self.band:
                self.band_shown = None
            return False
        return True

    # ---------- Drawing ----------
    def on_draw(self, w, cr):
        self.last_draw = time.monotonic()
        cx0, cy0, cx1, cy1 = cr.clip_extents()
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        if self.icons_alpha > 0.004:
            for it in self.items:
                x, y, iw, ih = it.damage_rect()
                if x < cx1 and x + iw > cx0 and y < cy1 and y + ih > cy0:
                    self.draw_item(cr, it)
        self.draw_band(cr)

    def draw_item(self, cr, it):
        x, y, w, h = it.rect()
        ease = 1 - (1 - it.appear) ** 3
        alpha = ease * self.icons_alpha
        cr.save()
        cr.translate(0, (1 - ease) * RISE)    # slides up slightly when appearing
        if it.sel > 0.004:
            rounded(cr, x + 4, y + 2, w - 8, h - 4, 10)
            cr.set_source_rgba(*MAUVE, (0.22 * it.sel + 0.06 * it.hover) * alpha)
            cr.fill_preserve()
            cr.set_source_rgba(*MAUVE, 0.65 * it.sel * alpha)
            cr.set_line_width(1.2)
            cr.stroke()
        elif it.hover > 0.004:
            rounded(cr, x + 4, y + 2, w - 8, h - 4, 10)
            cr.set_source_rgba(*SURFACE, 0.55 * it.hover * alpha)
            cr.fill()
        if it.icon:
            scale = 1 + 0.06 * it.hover          # icon grows a little on hover
            cr.save()
            cr.translate(x + w / 2, y + 8 + ICON / 2)
            cr.scale(scale, scale)
            cr.set_source_surface(it.icon, -it.icon_w / 2, -it.icon_h / 2)
            cr.paint_with_alpha(alpha)
            cr.restore()
        cr.set_source_surface(it.label, x, y + 13 + ICON)
        cr.paint_with_alpha(alpha)
        cr.restore()

    def draw_band(self, cr):
        r = self.band or self.band_shown
        if not r or self.band_alpha < 0.004:
            return
        x, y, w, h = norm(r)
        a = self.band_alpha
        rounded(cr, x + 0.75, y + 0.75, w - 1.5, h - 1.5, 5)
        cr.set_source_rgba(*MAUVE, 0.15 * a)
        cr.fill_preserve()
        cr.set_source_rgba(*MAUVE, 0.9 * a)
        cr.set_line_width(1.5)
        cr.stroke()

    # ---------- Mouse ----------
    def on_press(self, w, ev):
        self.area.grab_focus()
        ctrl = bool(ev.state & Gdk.ModifierType.CONTROL_MASK)
        it = self.item_at(ev.x, ev.y)
        if ev.type == Gdk.EventType._2BUTTON_PRESS:
            if ev.button == 1 and it:
                self.open_items([it])
            return True
        if ev.type != Gdk.EventType.BUTTON_PRESS:
            return True
        if ev.button == 1:
            # clear a rectangle that is still fading out → a new one can start right away
            if self.band_shown and not self.band:
                self.damage_band(self.band_shown)
                self.band_shown = None
                self.band_alpha = 0.0
            self.press = (ev.x, ev.y, it, ctrl)
            if it:
                if ctrl:
                    it.selected = not it.selected
                    self.animate()
                elif not it.selected:
                    self.set_selection({it})
            else:
                self.base_sel = set(self.selected()) if ctrl else set()
                if not ctrl:
                    self.set_selection(set())
        elif ev.button == 3:
            if it and not it.selected:
                self.set_selection({it})
            elif not it:
                self.set_selection(set())
            self.popup_menu(ev, it)
        return True

    def on_motion(self, w, ev):
        if self.press and self.press[2] is None:
            x0, y0 = self.press[0], self.press[1]
            if self.band or abs(ev.x - x0) > DRAG_THRESHOLD or abs(ev.y - y0) > DRAG_THRESHOLD:
                old = self.band
                self.band = (x0, y0, ev.x, ev.y)
                self.band_shown = self.band
                self.band_alpha = 1.0             # there instantly, no fade-in
                self.damage_band(old)
                self.damage_band(self.band)
                self.update_band_selection()
            return True
        hov = self.item_at(ev.x, ev.y)
        changed = False
        for it in self.items:
            h = it is hov
            if it.hovered != h:
                it.hovered = h
                changed = True
        if changed:
            self.animate()
        return True

    def update_band_selection(self):
        if not self.icons_on():
            return
        bx, by, bw, bh = norm(self.band)
        bx2, by2 = bx + bw, by + bh
        changed = False
        for it in self.items:
            ix, iy, w, h = it.rect()
            hit = ix + 6 < bx2 and ix + w - 6 > bx and iy + 4 < by2 and iy + h - 4 > by
            sel = hit or it in self.base_sel
            if it.selected != sel or it.hovered:
                it.selected = sel
                it.hovered = False
                changed = True
        if changed:
            self.animate()

    def on_release(self, w, ev):
        if ev.button == 1 and self.press:
            x0, y0, it, ctrl = self.press
            moved = abs(ev.x - x0) > DRAG_THRESHOLD or abs(ev.y - y0) > DRAG_THRESHOLD
            if it and not ctrl and not moved:
                self.set_selection({it})
            self.press = None
            if self.band:
                self.band_shown = self.band
                self.band = None
                self.animate()
        return True

    def on_leave(self, w, ev):
        if any(i.hovered for i in self.items):
            for i in self.items:
                i.hovered = False
            self.animate()
        return False

    # ---------- Keyboard ----------
    def on_key(self, w, ev):
        ctrl = bool(ev.state & Gdk.ModifierType.CONTROL_MASK)
        k = ev.keyval
        if not self.icons_on():
            return False
        if ctrl and k in (Gdk.KEY_a, Gdk.KEY_A):
            self.set_selection(set(self.items))
        elif k == Gdk.KEY_Delete:
            self.trash(self.selected())
        elif k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.open_items(self.selected())
        elif k == Gdk.KEY_Escape:
            self.set_selection(set())
        elif k == Gdk.KEY_F5:
            self.reload()
        else:
            return False
        return True

    # ---------- Actions ----------
    def open_items(self, items):
        for it in items:
            if it.path.endswith(".desktop"):
                spawn(["gio", "launch", it.path])
            else:
                spawn(["xdg-open", it.path])

    def trash(self, items):
        for it in items:
            try:
                Gio.File.new_for_path(it.path).trash(None)
            except Exception as e:
                spawn(["notify-send", "Trash", f"{it.name}: {e}"])

    def new_folder(self):
        n, name = 1, "New folder"
        while os.path.exists(os.path.join(DESKTOP, name)):
            n += 1
            name = f"New folder {n}"
        os.makedirs(os.path.join(DESKTOP, name))

    def popup_menu(self, ev, it):
        m = Gtk.Menu()

        def add(label, cb, css=None):
            mi = Gtk.MenuItem(label=label)
            mi.connect("activate", lambda *a: cb())
            if css:
                mi.get_style_context().add_class(css)
            m.append(mi)

        sel = self.selected()
        if it and sel:
            add("󰏌  Open", lambda: self.open_items(sel))
            add("  Show in file manager", lambda: spawn(["nemo", sel[0].path]))
            m.append(Gtk.SeparatorMenuItem())
            add("󰩺  Move to trash", lambda: self.trash(sel), "danger")
        else:
            show = Gtk.CheckMenuItem(label="Show desktop icons")
            show.set_active(SETTINGS["icons"])
            show.connect("toggled", lambda mi: toggle_icons(mi.get_active()))
            m.append(show)
            m.append(Gtk.SeparatorMenuItem())
            if self.icons_on():
                add("  New folder", self.new_folder)
            add("  Desktop in file manager", lambda: spawn(["nemo", DESKTOP]))
            add("  Open terminal here", lambda: spawn(["kitty", "--directory", DESKTOP]))
            m.append(Gtk.SeparatorMenuItem())
            add("󰸉  Change wallpaper",
                lambda: spawn(["bash", os.path.expanduser("~/.config/hypr/scripts/wallpaper-picker.sh")]))
            if self.icons_on():
                add("󰑐  Refresh", self.reload)
        m.show_all()
        m.attach_to_widget(self.area, None)
        m.popup_at_pointer(ev)
        self.menu = m   # keep a reference


def toggle_icons(on):
    SETTINGS["icons"] = on
    save_settings()
    for layer in LAYERS:
        layer.set_icons(on)


if __name__ == "__main__":
    prov = Gtk.CssProvider()
    prov.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                             Gtk.STYLE_PROVIDER_PRIORITY_USER)
    open(os.path.expanduser("~/.cache/desktop.pid"), "w").write(str(os.getpid()))
    display = Gdk.Display.get_default()
    for i in range(display.get_n_monitors()):
        mon = display.get_monitor(i)
        LAYERS.append(DesktopLayer(mon, mon.get_geometry().x == MAIN_MONITOR_X))
    Gtk.main()
