#!/usr/bin/env bash
# Installs cozmo-oss on a Raspberry Pi (Raspberry Pi OS / Debian), from nothing to Cozmo talking.
#   curl -fsSL https://raw.githubusercontent.com/qaemu/cozmo-oss/main/install.sh | bash
# Safe to run again: each step skips what is already done. Asks for sudo, Cozmo's Wi-Fi password,
# your Groq key and his language along the way.
set -euo pipefail

REPO="https://github.com/qaemu/cozmo-oss.git"
DIR="$HOME/cozmo"
VENV="$HOME/cozmo-venv"
VOSK="vosk-model-small-es-0.42"
YUNET="https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"

step() { printf '\n\033[1m%s\033[0m\n' "$*"; }

main() {
    step "1/9 System packages"
    sudo apt-get update -qq
    sudo apt-get install -y -qq python3-venv espeak-ng flac alsa-utils git wget unzip network-manager

    step "2/9 Code in $DIR"
    if [ -d "$DIR/.git" ]; then
        git -C "$DIR" pull --ff-only || echo "(kept your local changes; not updated)"
    else
        git clone -q "$REPO" "$DIR"
    fi

    step "3/9 Python environment in $VENV (a few minutes on a Pi 3)"
    [ -d "$VENV" ] || python3 -m venv "$VENV"
    "$VENV/bin/pip" install -q -r "$DIR/requirements.txt"

    step "4/9 Wake word and face detector models"
    mkdir -p "$DIR/models"
    if [ ! -d "$DIR/models/$VOSK" ]; then
        wget -q -O /tmp/vosk.zip "https://alphacephei.com/vosk/models/$VOSK.zip"
        unzip -q /tmp/vosk.zip -d "$DIR/models" && rm /tmp/vosk.zip
    fi
    [ -f "$DIR/models/$(basename "$YUNET")" ] || wget -q -P "$DIR/models" "$YUNET"

    step "5/9 Cozmo's Wi-Fi"
    echo "Put Cozmo on his charger and raise and lower his lift: his screen shows his network name and password."
    read -rp "Network name (like Cozmo_76C519): " wifi
    if nmcli -t -f NAME con show | grep -qx "$wifi"; then
        echo "(already known)"
    else
        read -rp "Password on his screen: " password
        sudo nmcli dev wifi connect "$wifi" password "$password"
    fi
    sudo nmcli con modify "$wifi" 802-11-wireless.powersave 2  # power saving made him drop off
    sed -i "s/^COZMO_WIFI=\"[^\"]*\"/COZMO_WIFI=\"$wifi\"/" "$DIR/run.sh"
    # Lets run.sh rejoin his Wi-Fi without a password when it drops.
    sudo tee /etc/polkit-1/rules.d/50-pi-network.rules > /dev/null <<EOF
polkit.addRule(function(action, subject) {
    if (action.id.indexOf("org.freedesktop.NetworkManager.") == 0 && subject.user == "$USER") {
        return polkit.Result.YES;
    }
});
EOF

    step "6/9 Microphone"
    mapfile -t mics < <(arecord -l | sed -n 's/^card [0-9]*: \([^ ]*\) .*/\1/p' | sort -u)
    if [ "${#mics[@]}" -eq 0 ]; then
        echo "No microphone found: plug in a USB microphone and run this again." && exit 1
    elif [ "${#mics[@]}" -eq 1 ]; then
        mic=${mics[0]}
    else
        echo "Microphones: ${mics[*]}"
        read -rp "Which one? " mic
    fi
    echo "Using $mic"
    sed -i "s/^MIC_DEVICE = \"[^\"]*\"/MIC_DEVICE = \"plughw:$mic\"/" "$DIR/cozmo.py"
    sed -i "s/amixer -q -c [^ ]* /amixer -q -c $mic /" "$DIR/run.sh"

    step "7/9 Groq key (free at https://console.groq.com)"
    if [ -s "$HOME/.groq_key" ]; then
        echo "(already saved in ~/.groq_key)"
    else
        read -rsp "Paste your key (hidden): " key && echo
        (umask 077 && printf %s "$key" > "$HOME/.groq_key")
    fi

    step "8/9 Language"
    if [ -s "$HOME/.cozmo_language" ]; then
        echo "(already set: $(cat "$HOME/.cozmo_language"); change it with $DIR/language.sh es|en)"
    else
        read -rp "Should Cozmo hear and speak Spanish or English? (es/en) [es]: " lang
        "$DIR/language.sh" "${lang:-es}" || "$DIR/language.sh" es
    fi

    step "9/9 Start at every boot, and now"
    (crontab -l 2>/dev/null | grep -v 'cozmo/run.sh' || true; echo "@reboot $DIR/run.sh") | crontab -
    if ! pgrep -f "[c]ozmo/run.sh" > /dev/null; then
        setsid -f "$DIR/run.sh" < /dev/null > /dev/null 2>&1  # its own session: survives this terminal closing
    fi

    step "Done"
    echo "Say \"Cozmo\" and ask him something. His log: tail -f ~/cozmo.log"
}

# Everything runs from main so the whole script is read first: with `curl | bash`, the questions
# can then read from the keyboard instead of from the script itself.
main "$@" < /dev/tty
