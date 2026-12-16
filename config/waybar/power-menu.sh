#!/bin/bash
options="󰌾  Lock\n󰍃  Log out\n󰒲  Suspend\n󰜉  Reboot\n⏻  Shut down"
chosen=$(echo -e "$options" | rofi -dmenu -i -p "  Power" -theme-str '
  window { width: 340px; }
  listview { lines: 5; }
  inputbar { children: [prompt]; }')
case "$chosen" in
    *Lock) hyprlock ;;
    *"Log out")
        ok=$(echo -e "No, go back\nYes, log out (all programs will be closed)" | rofi -dmenu -i -p "  Really log out?" -theme-str '
          window { width: 520px; }
          listview { lines: 2; }
          inputbar { children: [prompt]; }')
        [[ $ok == Yes* ]] && hyprctl eval 'hl.dispatch(hl.dsp.exit())' ;;
    *Suspend) loginctl lock-session; sleep 1; systemctl suspend ;;
    *Reboot) systemctl reboot ;;
    *"Shut down") systemctl poweroff ;;
esac
