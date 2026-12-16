"""Audio section in the expanded Dynamic Island: choose speakers + volume."""
import ctypes, json, re, signal, subprocess, threading, time
from gi.repository import Gtk, GLib

VOL_MAX = 150

CSS = b"""
.a-head { color: #708f7c; font-size: 11px; font-weight: 700; margin: 0 4px 4px 4px; }
.sink { background: transparent; border: none; box-shadow: none; border-radius: 12px; padding: 5px 8px; }
.sink:hover { background: alpha(#243329, 0.9); }
.sink.active { background: alpha(#79ddf6, 0.16); }
.sink-icon { font-size: 16px; color: #a0bfac; }
.sink.active .sink-icon, .sink.active .sink-name { color: #79ddf6; }
.sink-name { font-size: 12px; font-weight: 600; }
.check { color: #79ddf6; font-size: 14px; }
.mute { background: transparent; border: none; box-shadow: none; padding: 2px 8px; border-radius: 10px; font-size: 18px; color: #79ddf6; }
.mute:hover { background: alpha(#243329, 0.9); }
.mute.muted { color: #5e7868; }
.vol-label { color: #dbebe1; font-size: 12px; font-weight: 700; min-width: 44px; }
.audio-panel scale highlight { background: #79ddf6; }
"""


def pactl(*args):
    try:
        return subprocess.run(["pactl", *args], capture_output=True, text=True, timeout=3).stdout
    except Exception:
        return ""


def nice_name(sink):
    name, desc = sink["name"], sink.get("description", "")
    m = re.search(r"pro-output-(\d+)", name)
    if "pci-0000_01" in name or ("High Definition Audio Controller" in desc and m):
        return "󰍹", f"Monitor (HDMI/DP {m.group(1)})" if m else "Monitor"
    if "usb" in name.lower() or "headset" in desc.lower():
        d = re.sub(r"(Analog Stereo|Digital Stereo|Wireless Gaming Headset|Gaming Headset)", "", desc)
        return "󰋋", (re.sub(r"\s+", " ", d).strip().title() or "USB-Audio") + " Headset"
    if "bluez" in name:
        return "󰂯", desc
    if "analog" in name:
        return "󰓃", "Speakers (jack)"
    return "󰓃", desc


class AudioPanel(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        self.get_style_context().add_class("audio-panel")
        self.set_size_request(290, -1)
        self.updating = False
        self.sinks, self.default, self.volume, self.muted = [], None, 0, False

        head = Gtk.Label(label="󰓃  OUTPUT DEVICE", xalign=0)
        head.get_style_context().add_class("a-head")
        self.pack_start(head, False, False, 0)
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.pack_start(self.list, False, False, 0)

        head2 = Gtk.Label(label="󰕾  VOLUME", xalign=0)
        head2.get_style_context().add_class("a-head")
        self.pack_start(head2, False, False, 6)
        row = Gtk.Box(spacing=6)
        self.mute_btn = Gtk.Button(label="󰕾")
        self.mute_btn.get_style_context().add_class("mute")
        self.mute_btn.connect("clicked", lambda *_: pactl("set-sink-mute", "@DEFAULT_SINK@", "toggle"))
        self.scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, VOL_MAX, 1)
        self.scale.set_draw_value(False)
        self.scale.add_mark(100, Gtk.PositionType.BOTTOM, None)
        self.scale.connect("value-changed", self.on_volume)
        self.vol_label = Gtk.Label(label="0%")
        self.vol_label.get_style_context().add_class("vol-label")
        row.pack_start(self.mute_btn, False, False, 0)
        row.pack_start(self.scale, True, True, 0)
        row.pack_start(self.vol_label, False, False, 0)
        self.pack_start(row, False, False, 0)

        self.refresh()
        threading.Thread(target=self.subscribe, daemon=True).start()

    def refresh(self):
        try:
            sinks = json.loads(pactl("-f", "json", "list", "sinks") or "[]")
        except Exception:
            sinks = []
        self.default = pactl("get-default-sink").strip()
        self.sinks = sinks
        cur = next((s for s in sinks if s["name"] == self.default), None)
        if cur:
            vols = [v["value_percent"] for v in cur["volume"].values()]
            self.volume = int(vols[0].rstrip("%")) if vols else 0
            self.muted = cur["mute"]
        mctx = self.mute_btn.get_style_context()
        self.mute_btn.set_label("󰝟" if self.muted else "󰕾")
        (mctx.add_class if self.muted else mctx.remove_class)("muted")
        self.updating = True
        self.scale.set_value(min(self.volume, VOL_MAX))
        self.updating = False
        self.vol_label.set_text(f"{self.volume}%")
        self.build_list()
        return False

    def build_list(self):
        for c in self.list.get_children():
            c.destroy()
        for s in self.sinks:
            icon, name = nice_name(s)
            active = s["name"] == self.default
            b = Gtk.Button()
            b.get_style_context().add_class("sink")
            if active:
                b.get_style_context().add_class("active")
            row = Gtk.Box(spacing=10)
            i = Gtk.Label(label=icon); i.get_style_context().add_class("sink-icon")
            n = Gtk.Label(label=name, xalign=0); n.set_ellipsize(3); n.set_max_width_chars(24)
            n.get_style_context().add_class("sink-name")
            row.pack_start(i, False, False, 0)
            row.pack_start(n, True, True, 0)
            if active:
                c = Gtk.Label(label="󰄬"); c.get_style_context().add_class("check")
                row.pack_end(c, False, False, 0)
            b.add(row)
            b.connect("clicked", lambda _b, name=s["name"]: self.set_sink(name))
            self.list.pack_start(b, False, False, 0)
        self.list.show_all()

    def set_sink(self, name):
        pactl("set-default-sink", name)
        try:  # move running streams (Spotify, browser …) along
            for inp in json.loads(pactl("-f", "json", "list", "sink-inputs") or "[]"):
                pactl("move-sink-input", str(inp["index"]), name)
        except Exception:
            pass

    def on_volume(self, scale):
        if self.updating:
            return
        v = int(scale.get_value())
        self.vol_label.set_text(f"{v}%")
        pactl("set-sink-volume", "@DEFAULT_SINK@", f"{v}%")

    def step_volume(self, up):
        if up and self.volume < VOL_MAX:
            pactl("set-sink-volume", "@DEFAULT_SINK@", f"+{min(5, VOL_MAX - self.volume)}%")
        elif not up:
            pactl("set-sink-volume", "@DEFAULT_SINK@", "-5%")

    def subscribe(self):
        pending = [False]

        def fire():
            pending[0] = False
            self.refresh()
            return False
        def die_with_parent():  # otherwise pactl is left behind as an orphan after every island restart
            try:
                ctypes.CDLL("libc.so.6").prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG
            except Exception:
                pass
        while True:
            proc = subprocess.Popen(["pactl", "subscribe"], stdout=subprocess.PIPE, text=True,
                                    preexec_fn=die_with_parent)
            for line in proc.stdout:
                if ("sink" in line or "server" in line) and "sink-input" not in line and not pending[0]:
                    pending[0] = True
                    GLib.timeout_add(80, fire)
            proc.wait()
            time.sleep(2)  # PipeWire gone/restarted → reconnect and refresh the list
            GLib.idle_add(fire)
