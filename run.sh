#!/bin/sh
# Keeps Cozmo's voice loop alive on the Pi. Started at boot by the pi user's crontab.
# To restart after a code change, kill only the Python process: this loop brings it back.
COZMO_WIFI="Cozmo_XXXXXX"  # NetworkManager's name for your Cozmo's network (shown on his screen)
{
    # Webcam microphone at full hardware gain (0-15; it came at 11), so quiet speech is heard.
    # Four times louder than the default; lower it if he wakes up to background noise.
    amixer -q -c C925e sset Mic 15
    # Watchdog, checked every 15 s.
    while true; do
        # Watchdog for Cozmo's Wi-Fi: after a drop the Pi sometimes stops trying to rejoin, even
        # with his network in range. Only when fully disconnected: re-activating a working or
        # still-connecting link would knock it down. Needs the polkit rule in
        # /etc/polkit-1/rules.d/50-pi-network.rules (lets user pi manage networking).
        # Also when stuck half-connected ("connecting (configuring)") for 4 checks, about a minute.
        state=$(nmcli -t -f DEVICE,STATE dev | grep '^wlan0:' | cut -d: -f2)
        case "$state" in
            connected) stuck=0 ;;
            disconnected) stuck=4 ;;
            *) stuck=$(( ${stuck:-0} + 1 )) ;;
        esac
        if [ "${stuck:-0}" -ge 4 ]; then
            echo "$(date +%T) (rejoining Cozmo's Wi-Fi; it was $state)"
            nmcli con down "$COZMO_WIFI" > /dev/null 2>&1
            nmcli --wait 45 con up "$COZMO_WIFI"
            stuck=0
        fi
        sleep 15
    done &
    while true; do
        "$HOME/cozmo-venv/bin/python" -u "$HOME/cozmo/cozmo.py"
        sleep 5
    done
} >> "$HOME/cozmo.log" 2>&1  # appended, so a restart never wipes the history of what went wrong
