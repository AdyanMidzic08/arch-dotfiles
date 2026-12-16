-- ==========================================
-- ARCH LINUX DARK MINIMAL CONFIGURATION
-- Hyprland Lua 0.57.0
-- Theme: Catppuccin Mocha (mauve/blue)
-- ==========================================

------------------
---- MONITORS ----
------------------

hl.monitor({
	output = "DP-1",
	mode = "1920x1080@120",
	position = "0x0",
	scale = 1,
	transform = 0,
})

hl.monitor({
	output = "HDMI-A-1",
	mode = "1920x1080@74.97",
	position = "1920x0",
	scale = 1,
	transform = 3,
})

---------------------
---- MY PROGRAMS ----
---------------------

local terminal = "kitty"
local fileManager = "nemo"
local browser = "firefox"
local music = "spotify --enable-features=UseOzonePlatform --ozone-platform=wayland"
local notion = browser .. " --app=https://notion.so"
local gitHub = browser .. " --app=https://github.com"
local launcher = "bash ~/.config/hypr/scripts/look.sh launcher"
local runner = "rofi -show run"
local codeEditor = "code --disable-gpu"
-------------------
---- AUTOSTART ----
-------------------

hl.on("hyprland.start", function()
	hl.exec_cmd("bash ~/.config/hypr/scripts/look.sh start")  -- Bar + widgets (Caelestia or classic look)
	hl.exec_cmd("pkill -x mako; systemctl --user start swaync")
	hl.exec_cmd("nm-applet --indicator")
	hl.exec_cmd("command -v blueman-applet && blueman-applet")
	hl.exec_cmd("hyprctl setcursor Bibata-Modern-Ice 26")
	hl.exec_cmd("bash ~/.config/hypr/scripts/wallpaper-picker.sh daemon")  -- awww (GIFs) or hyprpaper as fallback
	hl.exec_cmd("python3 ~/.config/hypr/scripts/wallpaper-pause.py")  -- Pauses live wallpapers while windows are open
	hl.exec_cmd("hypridle")
	hl.exec_cmd("wl-paste --watch cliphist store")
	hl.exec_cmd("systemctl --user start hyprpolkitagent")
	hl.exec_cmd("bash ~/.config/hypr/scripts/dashboard.sh")
end)

-------------------------------
---- ENVIRONMENT VARIABLES ----
-------------------------------

hl.env("XCURSOR_SIZE", "26")
hl.env("HYPRCURSOR_SIZE", "26")
hl.env("XCURSOR_THEME", "Bibata-Modern-Ice")
hl.env("HYPRCURSOR_THEME", "Bibata-Modern-Ice")
hl.env("QT_QPA_PLATFORMTHEME", "qt6ct")

-- NVIDIA (GTX 1660 Super) – prevents flickering / graphics glitches
hl.env("LIBVA_DRIVER_NAME", "nvidia")
hl.env("__GLX_VENDOR_LIBRARY_NAME", "nvidia")
hl.env("NVD_BACKEND", "direct")
hl.env("ELECTRON_OZONE_PLATFORM_HINT", "auto")
hl.env("MOZ_ENABLE_WAYLAND", "1")
hl.env("QT_QPA_PLATFORM", "wayland;xcb")
hl.env("SDL_VIDEODRIVER", "wayland,x11")

-----------------------
---- LOOK AND FEEL ----
-----------------------

-- Colors come from Theme-Sync (ALT+SHIFT+Space) – fallback = Catppuccin Mocha
local themeColors = { accent = "rgba(CBA6F7FF)", accent2 = "rgba(89B4FAFF)", inactive = "rgba(313244AA)" }
do
	local ok, tc = pcall(dofile, os.getenv("HOME") .. "/.config/hypr/theme-colors.lua")
	if ok and type(tc) == "table" then themeColors = tc end
end

hl.config({
	general = {
		gaps_in = 6,
		gaps_out = 14,

		border_size = 2,

		col = {
			active_border = {
				colors = {
					themeColors.accent,
					themeColors.accent2,
				},
				angle = 45,
			},

			inactive_border = themeColors.inactive,
		},

		resize_on_border = false,
		allow_tearing = false,
		layout = "dwindle",
	},

	decoration = {
		rounding = 12,
		rounding_power = 2,

		active_opacity = 1.0,
		inactive_opacity = 0.92,

		shadow = {
			enabled = true,
			range = 20,
			render_power = 3,
			color = 0x66000000,
		},

		blur = {
			enabled = true,
			size = 6,
			passes = 3,
			noise = 0.02,
			vibrancy = 0.17,
			popups = true,
		},
	},

	animations = {
		enabled = true,
	},
})

-- This way work mode (scripts/work-mode.sh) also survives a config reload
local workFlag = io.open(os.getenv("XDG_RUNTIME_DIR") .. "/hypr/" .. (os.getenv("HYPRLAND_INSTANCE_SIGNATURE") or "") .. "/work-mode")
if workFlag then
	workFlag:close()
	hl.config({ animations = { enabled = false }, decoration = { blur = { enabled = false }, shadow = { enabled = false } } })
end

-----------------------
---- ANIMATIONS ----
-----------------------

hl.curve("easeOutQuint", {
    type = "bezier",
    points = { { 0.23, 1 }, { 0.32, 1 } },
})

hl.curve("easeInOutCubic", {
    type = "bezier",
    points = { { 0.65, 0.05 }, { 0.36, 1 } },
})

hl.curve("linear", {
    type = "bezier",
    points = { { 0, 0 }, { 1, 1 } },
})

hl.curve("almostLinear", {
    type = "bezier",
    points = { { 0.5, 0.5 }, { 0.75, 1 } },
})

hl.curve("quick", {
    type = "bezier",
    points = { { 0.15, 0 }, { 0.1, 1 } },
})

hl.curve("bouncy", {
    type = "spring",
    mass = 1,
    stiffness = 200,
    damping = 16,
})

hl.curve("overshot", {
    type = "bezier",
    points = { { 0.05, 0.9 }, { 0.1, 1.1 } },
})

hl.curve("easy", {
    type = "spring",
    mass = 1,
    stiffness = 238.1191,
    damping = 24.21279333,
})

hl.animation({ leaf = "global", enabled = true, speed = 8, bezier = "default" })
hl.animation({ leaf = "border", enabled = true, speed = 5, bezier = "easeOutQuint" })
hl.animation({ leaf = "windows", enabled = true, speed = 4.5, spring = "easy" })
hl.animation({ leaf = "windowsIn", enabled = true, speed = 4.3, spring = "bouncy", style = "popin 80%" })
hl.animation({ leaf = "windowsOut", enabled = true, speed = 3.8, bezier = "easeOutQuint", style = "popin 85%" })
hl.animation({ leaf = "windowsMove", enabled = true, speed = 5, spring = "bouncy", style = "slide" })
hl.animation({ leaf = "fadeIn", enabled = true, speed = 3.5, bezier = "easeOutQuint" })
hl.animation({ leaf = "fadeOut", enabled = true, speed = 3.2, bezier = "easeOutQuint" })
hl.animation({ leaf = "fade", enabled = true, speed = 3.5, bezier = "quick" })
hl.animation({ leaf = "layers", enabled = true, speed = 4, bezier = "easeOutQuint" })
hl.animation({ leaf = "layersIn", enabled = true, speed = 4, bezier = "overshot", style = "popin 90%" })
hl.animation({ leaf = "layersOut", enabled = true, speed = 3.5, bezier = "easeOutQuint", style = "fade" })
hl.animation({ leaf = "fadeLayersIn", enabled = true, speed = 3.5, bezier = "almostLinear" })
hl.animation({ leaf = "fadeLayersOut", enabled = true, speed = 3.2, bezier = "almostLinear" })
hl.animation({ leaf = "workspaces", enabled = true, speed = 4.5, bezier = "easeInOutCubic", style = "slidefade 15%" })
hl.animation({ leaf = "workspacesIn", enabled = true, speed = 4.5, bezier = "easeInOutCubic", style = "slidefade 15%" })
hl.animation({ leaf = "workspacesOut", enabled = true, speed = 4.5, bezier = "easeInOutCubic", style = "slidefade 15%" })
hl.animation({ leaf = "specialWorkspace", enabled = true, speed = 4, bezier = "easeOutQuint", style = "slidevert" })
hl.animation({ leaf = "borderangle", enabled = true, speed = 60, bezier = "linear", style = "loop" })
hl.animation({ leaf = "zoomFactor", enabled = true, speed = 7, bezier = "quick" })

-----------------------
---- LAYOUTS ----
-----------------------

hl.config({
	dwindle = {
		preserve_split = true,
	},
})

hl.config({
	master = {
		new_status = "master",
	},
})

hl.config({
	scrolling = {
		fullscreen_on_one_column = true,
	},
})

----------------
---- MISC ----
----------------

hl.config({
	misc = {
		force_default_wallpaper = -1,
		disable_hyprland_logo = true,
		animate_manual_resizes = false,
		animate_mouse_windowdragging = false,
	},
})

-- NVIDIA: no automatic HDR switch for fullscreen videos
-- (otherwise "Flip event timeout" in the driver -> mpv goes black and quits)
hl.config({
	render = {
		cm_auto_hdr = 0,
	},
})

hl.config({
	layers = {
		allow_new_top_layers_over_existing_fullscreen = true,
	},
})

----------------
---- INPUT ----
----------------

hl.config({
	input = {
		kb_layout = "de",
		kb_variant = "",
		kb_model = "",
		kb_options = "",
		kb_rules = "",

		repeat_rate = 25,
		repeat_delay = 300,

		follow_mouse = 1,
		sensitivity = 0,

		touchpad = {
			natural_scroll = false,
			scroll_factor = 0.2,
		},
	},
})

hl.gesture({
	fingers = 3,
	direction = "horizontal",
	action = "workspace",
})

hl.device({
	name = "epic-mouse-v1",
	sensitivity = -0.1,
})

-- Second interface of the keyboard: Caps got stuck here and switched to upper case on focus changes
hl.device({
	name = "rongyuan-2.4g-wireless-device-1",
	kb_layout = "de",
	kb_options = "caps:none",
})

---------------------------
---- DASHBOARD RULES ----
---------------------------

-- Dashboard workspace always on the main monitor
hl.workspace_rule({ workspace = "10", monitor = "DP-1" })

-- All windows are tiled (like the terminal): 1st = full screen, 2nd = half, and so on
-- ALT+Shift+T = window pops out and sits large in the center (again = back into the tile)
-- (dialogs and the small tools below still float automatically)

-- Terminal is tiled: 1st kitty = full screen, 2nd = half, 3rd = quarter, and so on
hl.window_rule({
	name = "tile-terminal",
	match = { class = "^(kitty)$" },
	tile = true,
})

hl.window_rule({
	match = { title = "DASHBOARD-CYBERPUNK" },
	tile = true,
})

hl.window_rule({
	match = { title = "DASHBOARD-CYBERPUNK" },
	workspace = "10 silent",
	no_initial_focus = true,
})

-- Wallpaper (video + image) without pop-in zoom: a new background appears instantly and cleanly
hl.layer_rule({
	name = "no-anim-wallpaper",
	match = { namespace = "^(mpvpaper|awww-daemon|caelestia-.*)$" },
	no_anim = true,
})

---------------------
---- KEYBINDINGS ----
---------------------

local mainMod = "ALT"
local secondMod = "ALT + SHIFT"

-- Applications

hl.bind(mainMod .. " + T", hl.dsp.exec_cmd(terminal))
hl.bind(mainMod .. " + E", hl.dsp.exec_cmd(fileManager))
hl.bind(mainMod .. " + B", hl.dsp.exec_cmd(browser))
hl.bind(mainMod .. " + M", hl.dsp.exec_cmd(music))
hl.bind(mainMod .. " + N", hl.dsp.exec_cmd(notion))
hl.bind(mainMod .. " + G", hl.dsp.exec_cmd(gitHub))
hl.bind(mainMod .. " + C", hl.dsp.exec_cmd(codeEditor))
hl.bind(mainMod .. " + Space", hl.dsp.exec_cmd(launcher))
hl.bind(secondMod .. " + Space", hl.dsp.exec_cmd("python3 ~/.config/theme-sync/gallery.py"))  -- Theme gallery (wallpaper + colors)
hl.bind(secondMod .. " + R", hl.dsp.exec_cmd(runner))
hl.bind(mainMod .. " + W", hl.dsp.exec_cmd("bash ~/.config/hypr/scripts/wallpaper-picker.sh"))
hl.bind(secondMod .. " + W", hl.dsp.exec_cmd("bash ~/.config/hypr/scripts/wallpaper-picker.sh random"))

-- New extras
hl.bind("Print", hl.dsp.exec_cmd("bash ~/.config/hypr/scripts/screenshot.sh region"))
hl.bind("SHIFT + Print", hl.dsp.exec_cmd("bash ~/.config/hypr/scripts/screenshot.sh screen"))
hl.bind(mainMod .. " + Print", hl.dsp.exec_cmd("bash ~/.config/hypr/scripts/screenshot.sh window"))
hl.bind(secondMod .. " + C", hl.dsp.exec_cmd("hyprpicker -a -f hex && notify-send 'Color copied' \"$(wl-paste)\""))
hl.bind(mainMod .. " + X", hl.dsp.exec_cmd("bash ~/.config/waybar/power-menu.sh"))
hl.bind(mainMod .. " + O", hl.dsp.exec_cmd("swaync-client -t -sw"))  -- Notifications (with the record button)
hl.bind(mainMod .. " + Y", hl.dsp.exec_cmd(terminal .. " -e yazi"))
hl.bind(mainMod .. " + F1", hl.dsp.exec_cmd("bash ~/.config/hypr/scripts/keybinds.sh"))
hl.bind(mainMod .. " + I", hl.dsp.exec_cmd("bash ~/.config/hypr/scripts/panel.sh media"))  -- Media: drawer or Dynamic Island
hl.bind(mainMod .. " + A", hl.dsp.exec_cmd("bash ~/.config/hypr/scripts/panel.sh media"))  -- same (audio)
-- Popup panels (widgets/panels.py)
local panel = "bash ~/.config/hypr/scripts/panel.sh "
hl.bind(mainMod .. " + D", hl.dsp.exec_cmd(panel .. "dashboard"))   -- Clock, calendar, weather
hl.bind(mainMod .. " + U", hl.dsp.exec_cmd(panel .. "system"))      -- CPU/RAM/GPU + processes
hl.bind(secondMod .. " + N", hl.dsp.exec_cmd(panel .. "network"))   -- Network overview
hl.bind(mainMod .. " + Z", hl.dsp.exec_cmd(panel .. "sketch"))      -- Sketch pad
hl.bind(secondMod .. " + B", hl.dsp.exec_cmd(panel .. "night"))     -- Night light
hl.bind(secondMod .. " + P", hl.dsp.exec_cmd("flock -no $XDG_RUNTIME_DIR/work-mode.lock bash ~/.config/hypr/scripts/work-mode.sh"))  -- Work mode (saves RAM)
hl.bind(secondMod .. " + D", hl.dsp.exec_cmd("flock -no $XDG_RUNTIME_DIR/look.lock bash ~/.config/hypr/scripts/look.sh toggle"))  -- Switch design (Caelestia ↔ classic)
hl.bind(secondMod .. " + E", hl.dsp.exec_cmd("bash ~/.config/hypr/scripts/ws-name.sh"))  -- Name the workspace (left bar)

-- Window management

hl.bind(mainMod .. " + Q", hl.dsp.window.close())

hl.bind(secondMod .. " + Q", hl.dsp.exit())

-- Alt+Tab window switcher (rofi, Catppuccin)
-- While the switcher is open, the submap "alttab" is active: it has no
-- binds for Tab/arrows, so the keys reach rofi (otherwise Hyprland swallows
-- ALT+arrow for focus). alttab.py resets the submap when it exits.
hl.define_submap("alttab", function()
	hl.bind("CTRL + ALT + Escape", hl.dsp.submap("reset")) -- Emergency exit
end)
hl.bind(mainMod .. " + Tab", function()
	hl.dispatch(hl.dsp.submap("alttab"))
	hl.dispatch(hl.dsp.exec_cmd("python3 ~/.config/hypr/scripts/alttab.py"))
end)

-- If something focuses a minimized window (e.g. an app wants to activate itself),
-- Hyprland would unfold the whole minimized workspace with ALL windows.
-- Instead, bring only that one window to the current workspace.
local unminimizing = false
hl.on("workspace.special_active", function()
	if unminimizing then return end
	local m = hl.get_active_monitor and hl.get_active_monitor()
	local sp = m and m.active_special_workspace
	if not sp or sp.name ~= "special:minimized" then return end
	unminimizing = true
	local w = hl.get_active_window()
	if w and w.workspace and w.workspace.name == "special:minimized" then
		RestoreMinimized(w.address)
	end
	-- Close the minimized workspace again if it is still open
	local m2 = hl.get_active_monitor()
	local sp2 = m2 and m2.active_special_workspace
	if sp2 and sp2.name == "special:minimized" then
		hl.dispatch(hl.dsp.workspace.toggle_special("minimized"))
	end
	unminimizing = false
end)

hl.bind(mainMod .. " + P", hl.dsp.window.pseudo())

-- Clipboard

hl.bind(mainMod .. " + V", hl.dsp.exec_cmd("cliphist list | rofi -dmenu | cliphist decode | wl-copy"))

-- Lock screen

hl.bind(mainMod .. " + L", hl.dsp.exec_cmd("hyprlock"))

-- BTOP

hl.bind(mainMod .. " + R", hl.dsp.exec_cmd("kitty --title BTOP btop"))

-- Focus movement

-- ALT+H = minimize (see below), focus left with the arrow key
hl.bind(mainMod .. " + left", hl.dsp.focus({ direction = "left" }))
hl.bind(mainMod .. " + right", hl.dsp.focus({ direction = "right" }))
hl.bind(mainMod .. " + up", hl.dsp.focus({ direction = "up" }))
hl.bind(mainMod .. " + down", hl.dsp.focus({ direction = "down" }))

-- Minimize like on a Mac: the window disappears into the dock (special workspace "minimized")
-- Fix: leave fullscreen/maximized first (otherwise the workspace stays stuck in fullscreen state)
-- and then "nudge" the mouse so the window below receives clicks again.
-- Remembers which monitor a window was minimized from; when restored
-- (dock, Alt+Tab) it lands on the active workspace of THAT monitor, not
-- wherever you are right now. Unknown -> main monitor DP-1. Globals, so dock.py and
-- alttab.py can call them through `hyprctl eval`.
-- Since 2026-12-16: also remembers workspace + position/size and restores the window
-- exactly there (instead of wherever the mouse is).
MinimizedFrom = MinimizedFrom or {}
function MarkMinimized(addr)
	local w = hl.get_window("address:" .. addr)
	if not w or MinimizedFrom[addr] then return end
	MinimizedFrom[addr] = {
		mon = w.monitor and w.monitor.name,
		ws = w.workspace and w.workspace.id,
		floating = w.floating,
		x = w.at.x, y = w.at.y, w = w.size.x, h = w.size.y,
	}
end
function RestoreMinimized(addr)
	local info = MinimizedFrom[addr]
	MinimizedFrom[addr] = nil
	if type(info) ~= "table" then info = { mon = info } end  -- old entry (monitor name only)
	local m = hl.get_monitor(info.mon or "DP-1") or hl.get_monitor("DP-1")
	local ws = (info.ws and info.ws > 0) and info.ws or (m and m.active_workspace and m.active_workspace.id) or 1
	local sel = "address:" .. addr
	local cur = hl.get_cursor_pos()  -- the mouse should not jump along
	local split = 0
	if info.x and not info.floating then
		-- Dwindle splits the focused window, the side would come from the mouse →
		-- focus the window at the old spot and set the side with force_split
		hl.dispatch(hl.dsp.focus({ workspace = ws }))
		local cx, cy = info.x + info.w / 2, info.y + info.h / 2
		for _, o in ipairs(hl.get_windows()) do
			if o.address ~= addr and o.workspace and o.workspace.id == ws and not o.floating
				and cx >= o.at.x and cx < o.at.x + o.size.x and cy >= o.at.y and cy < o.at.y + o.size.y then
				hl.dispatch(hl.dsp.focus({ window = "address:" .. o.address }))
				local wide = o.size.x > o.size.y  -- wide → side by side, otherwise stacked
				local before = wide and cx < o.at.x + o.size.x / 2 or (not wide and cy < o.at.y + o.size.y / 2)
				split = before and 1 or 2  -- 1 = left/top, 2 = right/bottom
				break
			end
		end
	end
	if split ~= 0 then hl.config({ dwindle = { force_split = split } }) end
	hl.dispatch(hl.dsp.window.move({ workspace = tostring(ws), follow = true, window = sel }))
	if split ~= 0 then hl.config({ dwindle = { force_split = 0 } }) end
	if info.x and info.floating then
		hl.dispatch(hl.dsp.window.move({ x = info.x, y = info.y, window = sel }))
		hl.dispatch(hl.dsp.window.resize({ x = info.w, y = info.h, window = sel }))
	end
	if cur then hl.dispatch(hl.dsp.cursor.move({ x = cur.x, y = cur.y })) end
end

hl.bind(mainMod .. " + H", function()
	local w = hl.get_active_window()
	if not w then return end
	MarkMinimized(w.address)
	local addr = "address:" .. w.address
	if w.fullscreen and w.fullscreen ~= 0 then
		hl.dispatch(hl.dsp.window.fullscreen({ action = "unset", window = addr }))
	end
	hl.dispatch(hl.dsp.window.move({ workspace = "special:minimized", follow = false, window = addr }))
	hl.timer(function()
		local p = hl.get_cursor_pos()
		if p then
			hl.dispatch(hl.dsp.cursor.move({ x = p.x + 1, y = p.y }))
			hl.dispatch(hl.dsp.cursor.move({ x = p.x, y = p.y }))
		end
	end, { timeout = 60, type = "oneshot" })
end)

hl.bind(mainMod .. " + l", function()
	hl.dispatch(hl.dsp.focus({ direction = "right" }))
end)

hl.bind(mainMod .. " + k", hl.dsp.focus({ direction = "up" }))

hl.bind(mainMod .. " + j", hl.dsp.focus({ direction = "down" }))

-- Move windows

hl.bind(secondMod .. " + h", hl.dsp.window.move({ direction = "left" }))

hl.bind(secondMod .. " + l", hl.dsp.window.move({ direction = "right" }))

hl.bind(secondMod .. " + k", hl.dsp.window.move({ direction = "up" }))

hl.bind(secondMod .. " + j", hl.dsp.window.move({ direction = "down" }))

-- Floating and fullscreen

hl.bind(secondMod .. " + T", function()
	local w = hl.get_active_window()
	if not w then return end
	local addr = "address:" .. w.address
	if w.floating then
		hl.dispatch(hl.dsp.window.float({ action = "disable", window = addr }))
	else
		hl.dispatch(hl.dsp.window.float({ action = "enable", window = addr }))
		hl.dispatch(hl.dsp.window.resize({ x = 1400, y = 860, window = addr }))
		hl.dispatch(hl.dsp.window.center({ window = addr }))
	end
end)

hl.bind(secondMod .. " + F", hl.dsp.window.fullscreen({ action = "toggle" }))

-- Maximize (bar + gaps stay, other windows are behind it); again = back to the old position
hl.bind(mainMod .. " + F", hl.dsp.window.fullscreen({ mode = "maximized", action = "toggle" }))

-- Workspaces

for i = 1, 10 do
	local key = i % 10

	hl.bind(mainMod .. " + " .. key, hl.dsp.focus({ workspace = i }))

	hl.bind(secondMod .. " + " .. key, hl.dsp.window.move({ workspace = i }))
end

-- Special workspace

hl.bind(mainMod .. " + S", hl.dsp.workspace.toggle_special("magic"))

hl.bind(mainMod .. " + SHIFT + S", hl.dsp.window.move({ workspace = "special:magic" }))

-- Workspace scrolling

hl.bind(mainMod .. " + mouse_down", hl.dsp.focus({ workspace = "e+1" }))

hl.bind(mainMod .. " + mouse_up", hl.dsp.focus({ workspace = "e-1" }))

-- Mouse movement

hl.bind(mainMod .. " + mouse:272", hl.dsp.window.drag(), { mouse = true })

hl.bind(mainMod .. " + mouse:273", hl.dsp.window.resize(), { mouse = true })

-- Volume

hl.bind(
	"XF86AudioRaiseVolume",
	hl.dsp.exec_cmd("wpctl set-volume -l 1 @DEFAULT_AUDIO_SINK@ 5%+"),
	{ locked = true, repeating = true }
)

hl.bind(
	"XF86AudioLowerVolume",
	hl.dsp.exec_cmd("wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-"),
	{ locked = true, repeating = true }
)

hl.bind(
	"XF86AudioMute",
	hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle"),
	{ locked = true, repeating = true }
)

hl.bind(
	"XF86AudioMicMute",
	hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle"),
	{ locked = true, repeating = true }
)

-- Brightness

hl.bind("XF86MonBrightnessUp", hl.dsp.exec_cmd("brightnessctl -e4 -n2 set 5%+"), { locked = true, repeating = true })

hl.bind("XF86MonBrightnessDown", hl.dsp.exec_cmd("brightnessctl -e4 -n2 set 5%-"), { locked = true, repeating = true })

-- Media

hl.bind("XF86AudioNext", hl.dsp.exec_cmd("playerctl next"), { locked = true })

hl.bind("XF86AudioPause", hl.dsp.exec_cmd("playerctl play-pause"), { locked = true })

hl.bind("XF86AudioPlay", hl.dsp.exec_cmd("playerctl play-pause"), { locked = true })

hl.bind("XF86AudioPrev", hl.dsp.exec_cmd("playerctl previous"), { locked = true })

-------------------------------
---- WINDOWS AND WORKSPACES ----
-------------------------------

hl.window_rule({
	name = "suppress-maximize-events",
	match = { class = ".*" },
	suppress_event = "maximize",
})

hl.window_rule({
	name = "fix-xwayland-drags",
	match = {
		class = "^$",
		title = "^$",
		xwayland = true,
		float = true,
		fullscreen = false,
		pin = false,
	},

	no_focus = true,
})

hl.window_rule({
	name = "move-hyprland-run",
	match = { class = "hyprland-run" },

	move = "20 monitor_h-120",
	float = true,
})

-- Fullscreen: always opaque, no blur/shadow (prevents graphics glitches)
hl.window_rule({
	name = "clean-fullscreen",
	match = { fullscreen = true },
	opaque = true,
	no_blur = true,
	no_shadow = true,
})

-- IntelliJ: opaque + no blur (blur behind the IDE cost GPU time on every frame -> lag)
hl.window_rule({
	name = "idea-no-blur",
	match = { class = "^(jetbrains-.*)$" },
	opaque = true,
	no_blur = true,
	no_shadow = true,
})

-- VS Code: the blurred wallpaper shines through (colors are set by Theme-Sync)
hl.window_rule({
	name = "vscode-glass",
	match = { class = "^(code-oss|Code - OSS|code)$" },
	opacity = "0.86 0.82",
})

-- Videos/games never transparent
hl.window_rule({
	name = "opaque-media",
	match = { class = "^(mpv|steam_app_.*|gamescope|vlc)$" },
	opaque = true,
	no_blur = true,
	no_anim = true, -- no spring animation when toggling fullscreen (otherwise black frame/distortion)
})

-- Small tools float centered
for _, cls in ipairs({ "org.pulseaudio.pavucontrol", "blueman-manager", "nm-connection-editor", "com.gabm.satty" }) do
	hl.window_rule({ match = { class = cls }, float = true, center = true, size = "900 600" })
end

hl.window_rule({ match = { title = "BTOP" }, float = true, center = true, size = "1300 800" })

-- ==========================================
-- END OF CONFIGURATION
-- ==========================================
