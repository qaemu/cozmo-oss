<h1 align="center">cosmo-oss</h1>

<p align="center">
  Anki's discontinued Cozmo robot as a Spanish-speaking voice assistant with a personality, running on a Raspberry Pi.
</p>

<p align="center">
  <b>English</b> | <a href="README/README_es.md">Español</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.13-3776ab" alt="Python 3.13">
  <img src="https://img.shields.io/badge/Raspberry%20Pi-3B%2B-c51a4a" alt="Raspberry Pi 3B+">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT license"></a>
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#how-fast-is-it">Speed</a> ·
  <a href="#timeline">Timeline</a> ·
  <a href="docs/engineering.md">Docs</a>
</p>

Anki closed in 2019 and Cozmo's app went with it. This project gives him a new brain on a
Raspberry Pi 3B+ that bridges his own Wi-Fi and the internet. Say "Cosmo" and he turns his head to
find your face, follows you with his eyes while you talk, thinks (a spinning wheel of dots on his
screen), answers out loud in about a second and shows how he feels with his own animated eyes.
He searches the web when he doesn't know something, remembers what you tell him, protests when
you pick him up and dozes off when you ignore him. No phone, app or computer has to stay on.

<p align="center">
  <img src="docs/images/cozmo-oss-front.png" alt="Cozmo seen from the front, his screen showing a knot logo drawn in his own blue scanlines" width="640">
  <br>
  <sub>Cozmo's face with the GPT-OSS knot on his screen, drawn in the same blue lines as his eyes.</sub>
</p>

## How fast is it

Measured on the Pi with real questions; every answer logs a timing line like these.

| Step | Time |
|---|---|
| From your last word to the end of listening | 1.0 s (the silence that ends a question) |
| Google speech recognition | 0.4–1.0 s |
| Answer from the language model (Groq, GPT-OSS 120B) | 0.4–0.8 s, of which the model itself 0.1–0.2 s |
| Google voice for the answer | ~0.5 s, made while his eyes move to the new mood |
| Fixed lines ("¡Bajame!", error messages) | 0.002 s, pre-recorded |
| Questions that need a web search | 3–4 s |

Over the project, the AI step went from about 30 s (first version) to 2.3 s, and then to about
0.4 s after moving to Groq. Tokens per question went from 1,000–1,200 to about 500–800.

## Install

You need an **Anki Cozmo** and his charger, a **Raspberry Pi 3B+** or newer with Raspberry Pi OS /
Debian connected to the internet by **Ethernet** (its Wi-Fi is used for Cozmo), a **USB
microphone** (a webcam's works; this build uses a Logitech C925e) and a free **Groq API key** from
[console.groq.com](https://console.groq.com).

System packages, code and Python environment:

```bash
sudo apt update && sudo apt install -y python3-venv espeak-ng flac alsa-utils git
git clone https://github.com/qaemu/cozmo-oss.git ~/cozmo
python3 -m venv ~/cozmo-venv
~/cozmo-venv/bin/pip install -r ~/cozmo/requirements.txt
```

Models (wake word and face detector):

```bash
mkdir -p ~/cozmo/models && cd ~/cozmo/models
wget https://alphacephei.com/vosk/models/vosk-model-small-es-0.42.zip
unzip vosk-model-small-es-0.42.zip && rm vosk-model-small-es-0.42.zip
wget https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx
```

### Join Cozmo's Wi-Fi

Put Cozmo on his charger and raise and lower his lift: his screen shows his network name
(`Cozmo_XXXXXX`) and password. Then:

```bash
sudo nmcli dev wifi connect Cozmo_XXXXXX password <shown-on-his-screen>
sudo nmcli con modify Cozmo_XXXXXX 802-11-wireless.powersave 2
```

The second line turns off Wi-Fi power saving, which made him drop off. Set the same name as
`COZMO_WIFI` in `run.sh`, and let the `pi` user manage the network so the watchdog can rejoin it:

```bash
sudo tee /etc/polkit-1/rules.d/50-pi-network.rules > /dev/null <<'EOF'
polkit.addRule(function(action, subject) {
    if (action.id.indexOf("org.freedesktop.NetworkManager.") == 0 && subject.user == "pi") {
        return polkit.Result.YES;
    }
});
EOF
```

### Key and microphone

```bash
read -rsp "Groq key: " k && printf %s "$k" > ~/.groq_key && chmod 600 ~/.groq_key && echo
```

The key stays in `~/.groq_key` on the Pi and never enters the repository. Find your microphone
with `arecord -L` and set `MIC_DEVICE` in `cozmo.py` (for example `plughw:C925e`); `run.sh` sets
the webcam's microphone gain to the maximum, so adjust that line for another microphone.

## Quick start

Run it in the foreground:

```bash
~/cozmo-venv/bin/python -u ~/cozmo/cozmo.py
```

When it prints `listening: say "cosmo"`, say *"Cosmo, ¿cuál es la capital de Francia?"*. Then try
*"Cosmo, ¿cómo estás?"*, *"Cosmo, buscá en Google el precio del oro"*, *"Cosmo, acordate que me
llamo Ana"* or pick him up.

To start him at every boot:

```bash
(crontab -l 2>/dev/null; echo '@reboot $HOME/cozmo/run.sh') | crontab -
```

The log is `~/cozmo.log`. After changing the code, kill only the Python process
(`pkill -f "[c]ozmo/cozmo.py"`): `run.sh` starts it again within 5 s. His personality lives in
`brain/persona.md`, which is read on every question: edit it and the next answer uses it.

## When not to use it

- **Without internet.** Speech recognition, answers and his natural voice are online; offline
  he only says his pre-recorded lines, with a robotic fallback voice.
- **For many web searches in a row.** Groq's free tier allows 8,000 tokens a minute and a search
  uses 4,000–10,000, so the question after a search may wait a few seconds.
- **In languages other than Spanish**, unless you change the prompts, the voice and the wake word.
- **To read his lift position.** PyCozmo reports it as 0 mm on this robot.

## How it works

1. **Wake word**: Vosk (small Spanish model) with a tiny grammar, "cosmo" plus look-alike decoys,
   listens all the time on the Pi.
2. **Listening**: his eyes open wide, the connection to Groq opens in the background, and his
   camera (YuNet face detector) steers his head to follow your face. The question starts after
   0.4 s of speech and ends after 1 s of silence.
3. **Understanding**: Google speech recognition (es-AR) returns up to three guesses.
4. **Answering**: GPT-OSS 120B on Groq, with his persona, the last few minutes of conversation
   and saved notes. If it asks to search, the question goes again with Groq's browser search.
   "What time is it" is answered on the Pi without a model.
5. **Speaking and feeling**: the answer's mood word becomes one of his eye expressions; Google's
   voice, pitched up a little, plays on his speaker.

Details (architecture, technology choices, the hardware problems solved in software, files and
settings): [docs/engineering.md](docs/engineering.md).

## Timeline

1. **Proof of concept (week 1).** Cozmo driven from a Mac, with opencode as the AI. Moved to a Mac +
   Pi split, then to the **Pi alone**, so no personal computer has to stay on.
2. **Hearing.** Webcam microphone on the Pi, Vosk wake word tuned for the Argentine "cosmo".
3. **First voice and screen.** espeak voice. The model drew 128×32 pixel art for each answer,
   later replaced by emoji, country flags and captions.
4. **The silent-voice bug.** Traced to the 30-per-second screen resends and fixed with the send
   filter.
5. **Face tracking.** Haar cascades replaced by YuNet.
6. **Better ears.** Vosk-only transcription and Whisper (too slow) replaced by Google speech
   recognition.
7. **Speed and reliability.** Background AI service with warm-up, HTTP API instead of a CLI
   (4.7 s → 2.3 s), watchdogs, automatic reconnection.
8. **Internet.** A web-search tool that hung, then DuckDuckGo pages (16,000 tokens per search),
   then Pi-side Google News headlines (~300 tokens).
9. **His own eyes.** PyCozmo's procedural expressions, reshaped to match his app, morphing between
   faces. Pictures and captions removed; his eyes are his only display.
10. **A real voice.** Piper (too slow) and MBROLA tried; Google TTS chosen.
11. **Personality.** Backstory prompt (he knows he is a revived Anki robot), memory notes,
    reactions to being handled.
12. **Switch to Groq (Nov 23).** Removed the opencode middleman: 2–3 s → ~0.6 s per answer, less
    than half the tokens, ~25× the free allowance. Model chosen by side-by-side tests (GPT-OSS
    20B → Qwen 3.8 → GPT-OSS 120B). Real web search through Groq's browser tool.
13. **Polish.** Spinning "thinking" wheel, idle glances, dozing and breathing sleep animations,
    pre-recorded fixed lines, person-like reactions with short-term memory, dignity rules, mood
    words instead of emoji, a lock so animations never draw over each other.
14. **Staying awake (Dec 5).** Head follows your face while you listen, false wakes on "como"
    removed, Wi-Fi power saving disabled, link watchdog every 5 s.

## Credits

Built on [PyCozmo](https://github.com/zayfod/pycozmo) by Kaloyan Tenchov, the open implementation
of Cozmo's protocol that makes this possible, and on [Vosk](https://alphacephei.com/vosk/),
[OpenCV Zoo YuNet](https://github.com/opencv/opencv_zoo), [Groq](https://groq.com) and
[gTTS](https://github.com/pndurette/gTTS). Cozmo was created by Anki; this project is not
affiliated with Anki or Digital Dream Labs. The picture at the top is an Anki product photo of
Cozmo, edited to show a knot on his screen; the knot is OpenAI's logo, a trademark of OpenAI,
which is not affiliated with this project either.

## License

MIT: see [LICENSE](LICENSE). The downloaded models keep their own licenses (Vosk models
Apache 2.0, YuNet MIT) and are not included in this repository.
