#!/bin/bash
# Close the old dashboard (by window PID, including child processes)
for pid in $(hyprctl clients -j | python3 -c "import json,sys;[print(c['pid']) for c in json.load(sys.stdin) if c['title']=='DASHBOARD-'+'CYBERPUNK']"); do
    pkill -P "$pid"; kill "$pid"
done
pkill -f "[c]ava-auto.sh"
sleep 0.3
kitty --config ~/.config/kitty/cyberpunk-dashboard.conf --title "DASHBOARD-CYBERPUNK" --session ~/.config/kitty/cyberpunk.session >/dev/null 2>&1 &
disown
