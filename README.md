<p align="center">
  <img src="docs/images/cozmo-oss-header.png" alt="Cozmo with a knot on his screen" width="480">
</p>

<h1 align="center">cozmo-oss</h1>

<p align="center">
  <b>English</b> | <a href="README/README_es.md">Español</a>
</p>

<p align="center">
  <a href="#what-it-does">Use case</a> ·
  <a href="#how-fast-is-it">Speed</a> ·
  <a href="#install">Install</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="docs/engineering.md">Docs</a>
</p>

[Cozmo](https://en.wikipedia.org/wiki/Cozmo) is a small toy robot made by Anki, a company that
closed in 2019 and took his app with it. cozmo-oss brings him back as a voice assistant that runs on
a Raspberry Pi (a small, cheap computer). Say "Cozmo", ask anything in Spanish, and he looks at you,
answers out loud in about a second and shows how he feels with his eyes.


## How it works

1. **Wake word**: a speech recognizer that runs offline on the Pi ([Vosk](https://alphacephei.com/vosk/))
   listens all the time for "Cozmo". It only knows that word and a few similar ones ("cosmos",
   "cosas"), so ordinary conversation doesn't wake him.
2. **Listening**: his eyes open wide, and his camera finds your face (with the YuNet face
   detector) and turns his head to follow you. The question starts after 0.4 s of speech and ends
   after 1 s of silence.
3. **Understanding**: Google's speech recognition turns your question into text, set to Argentine
   Spanish, with up to three guesses at what you said.
4. **Answering**: the text goes to an AI language model, GPT-OSS 120B (an open model released by
   OpenAI), which runs for free on [Groq](https://groq.com)'s servers. It also receives his
   personality (written in `brain/persona.md`), the last few minutes of conversation and any notes
   you asked him to keep. If the model needs current facts, the question is sent again with web
   search turned on. "What time is it?" is answered by the Pi itself.
5. **Speaking and feeling**: each answer ends with a mood word (like "happy") that picks one of
   his eye expressions; Google's text-to-speech voice, pitched up a little, says the answer
   through his speaker.

Details (architecture, technology choices, the hardware problems solved in software, files and
settings): [docs/engineering.md](docs/engineering.md).

How it was built, step by step: [docs/timeline.md](docs/timeline.md).

## What it does

- **Answers questions** out loud, in Argentine Spanish, in about a second.
- **Looks at you**: finds your face with his camera and follows you while you talk.
- **Shows how he feels** with animated eyes: happy, sad, angry, scared, surprised and more.
- **Searches the web** when he doesn't know something, like news, prices or the weather.
- **Remembers** the last few minutes of conversation, and notes you ask him to keep ("acordate
  que..." means "remember that...").
- **Reacts like a person**: kind when you're kind, hurt when insulted, forgiving when you apologise.
- **Reacts to being handled**: picked up, dropped, shaken or turned upside down.
- **Lives on your desk**: glances around, dozes off when ignored and wakes up when you call him.

## How fast is it

Measured on the Pi with real questions; the program logs how long each step takes.

| Step | Time |
|---|---|
| From your last word to the end of listening | 1.0 s (the silence that ends a question) |
| Google speech recognition | 0.4–1.0 s |
| Answer from the language model (Groq, GPT-OSS 120B) | 0.4–0.8 s, of which the model itself 0.1–0.2 s |
| Google voice for the answer | ~0.5 s, made while his eyes move to the new mood |
| Fixed lines ("¡Bajame!", which means "put me down!", and error messages) | 0.002 s, pre-recorded |
| Questions that need a web search | 3–4 s |

While this project was being built, the AI step went from about 30 s in its first version to
2.3 s, and then to about 0.4 s after moving to Groq. Tokens per question went from 1,000–1,200 to
about 500–800 (tokens are the pieces of text an AI model reads and writes; free plans limit how
many you can use).

## Limitations

- **It needs the internet.** Running everything on the Pi was tried: on a Raspberry Pi 3B+ (1 GB
  of RAM) Whisper, a speech recognizer that runs locally, took about 40 s to transcribe one
  question, and Piper, a local text-to-speech voice, took 12–30 s to speak one sentence. So hearing, answering and speaking run in the cloud; only the wake word, face
  tracking and animations run on the Pi.
- **Free tiers have limits.** Groq's free plan allows about 1,000 requests a day and 8,000 tokens a
  minute. A normal question uses about 500–800 tokens and a web search 4,000–10,000, so the
  question right after a search can wait a few seconds. Google's free speech recognition and
  voice have no published quota and could change or slow down without notice.
- **Choosing a model is a trade-off.** The first versions used the free models of opencode (an
  AI coding tool): about 40 questions a day, and models that vanished without notice. On Groq,
  GPT-OSS 20B (the smaller version) was fast but gave dumb answers, Qwen 3.8 27B (another open
  model) sounded natural but sometimes made no sense, and GPT-OSS 120B
  was the only one that always made sense, at the same speed. Only GPT-OSS models can search the
  web on Groq, so searches use GPT-OSS 20B.
- **Web searches are expensive.** Groq's search always opens a full web page, which is most of the
  tokens, and there is no setting to stop it. Cheaper Google News headlines fetched by the Pi were
  tried, but got facts like prices badly wrong. A dedicated search service would be cheaper but needs
  another account.
- **It can still be wrong.** The model sometimes misreads or invents. Times are answered by the
  Pi itself, because every model kept saying them wrong.
- **Memory is short.** He remembers the last few minutes of conversation (forgotten on restart)
  and up to 15 saved notes. Every note is sent with every question, so each one costs tokens.
- **The robot has quirks.** The position of his lift (the small forklift arms on his front) can't
  be read: PyCozmo, the Python library that talks to him, always reports 0 mm. Its motor also
  stays stiff. He sometimes drops off his own Wi-Fi: the Pi reconnects within seconds, but if he
  switches himself off he has to be woken by hand.
- **The wake word is tuned for Spanish.** Similar Spanish words ("como", meaning "how" or "like",
  and "cosas", "things") woke him by mistake, so "como" no longer wakes him, and a mumbled "Cozmo"
  can be missed.

## Install

You need an **Anki Cozmo** and his charger, a **Raspberry Pi 3B+** or newer with Raspberry Pi OS /
Debian connected to the internet by **Ethernet** (its Wi-Fi is used for Cozmo), a **USB
microphone** (a webcam's works; this build uses a Logitech C925e) and a free **Groq API key** (a secret code
that lets the program use Groq) from [console.groq.com](https://console.groq.com).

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
`COZMO_WIFI` in `run.sh`. `run.sh` checks his Wi-Fi every 15 s and reconnects it when it drops; to
let it do that without a password, add this system permission rule (polkit) for the `pi` user:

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

When it prints `listening: say "cozmo"`, say *"Cozmo, ¿cuál es la capital de Francia?"* ("what's
the capital of France?"). Then try *"Cozmo, ¿cómo estás?"* ("how are you?"), *"Cozmo, buscá en
Google el precio del oro"* ("google the price of gold"), *"Cozmo, acordate que me llamo Ana"*
("remember that my name is Ana"), or pick him up.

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
- **In languages other than Spanish**, unless you change his personality file, the voice and the
  wake word.
- **To read his lift position.** PyCozmo reports it as 0 mm on this robot.

## Credits

Built on [PyCozmo](https://github.com/zayfod/pycozmo) by Kaloyan Tenchov, the open implementation
of Cozmo's protocol that makes this possible, and on [Vosk](https://alphacephei.com/vosk/),
[OpenCV Zoo YuNet](https://github.com/opencv/opencv_zoo), [Groq](https://groq.com) and
[gTTS](https://github.com/pndurette/gTTS) (Google's text-to-speech for Python). Cozmo was created
by Anki; this project is not affiliated with Anki or with Digital Dream Labs, the company that
bought Anki's robots. The picture at the top is an Anki product photo of
Cozmo, edited to show a knot on his screen; the knot is OpenAI's logo, a trademark of OpenAI,
which is not affiliated with this project either.

## License

MIT: see [LICENSE](LICENSE). The downloaded models keep their own licenses (Vosk models
Apache 2.0, YuNet MIT) and are not included in this repository.
