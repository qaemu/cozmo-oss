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

[Cozmo](https://en.wikipedia.org/wiki/Cozmo) is a small toy robot made by Anki. Anki closed in 2019
and took his app with it. cozmo-oss turns him into a voice assistant that runs on a Raspberry Pi, a
small, cheap computer. You say "Cozmo" and ask anything in Spanish or English. He looks at you,
answers out loud in your language in about a second and shows his mood with his eyes.


## How it works

1. **Wake word**: [Vosk](https://alphacephei.com/vosk/), a speech recognizer that runs offline on
   the Pi, listens for "Cozmo". It knows that word plus a few similar ones ("cosmos", "cosas"), so
   your everyday conversation doesn't wake him.
2. **Listening**: his eyes open wide. His camera finds your face with the YuNet face detector and
   he turns his head to follow you. Your question starts after 0.4 s of speech and ends after 1 s
   of silence.
3. **Understanding**: Google's speech recognition turns your question into text twice at once, as
   Argentine Spanish and as English. Common words like "the" or "qué" pick the language, and he
   answers in it.
4. **Answering**: the Pi sends the text to GPT-OSS 120B, an open AI model from OpenAI, which runs
   for free on [Groq](https://groq.com)'s servers. The Pi adds his personality (`brain/persona.md`),
   the last few minutes of conversation and any notes you asked him to keep. When the model needs
   current facts, the Pi asks again with web search on. The Pi answers "What time is it?" itself.
5. **Speaking and feeling**: the model ends each answer with a mood word like "happy", and that
   word picks his eye expression. Google's text-to-speech voice, pitched up a little, reads the
   answer through his speaker.

Architecture, technology choices, the hardware problems solved in software, files and settings:
[docs/engineering.md](docs/engineering.md).

How the project was built, step by step: [docs/timeline.md](docs/timeline.md).

## What it does

- **Answers questions** out loud in Argentine Spanish or English, in about a second.
- **Looks at you**: finds your face with his camera and follows you while you talk.
- **Shows his mood** with animated eyes: happy, sad, angry, scared, surprised and more.
- **Searches the web** for news, prices or the weather.
- **Remembers** the last few minutes of conversation, plus notes you ask him to keep ("acordate
  que..." means "remember that...").
- **Reacts like a person**: kind when you're kind, hurt when you insult him, forgiving when you
  apologise.
- **Reacts when you handle him**: pick him up, drop him, shake him or turn him over.
- **Lives on your desk**: glances around, dozes off when you ignore him and wakes up when you call.

## How fast is it

Timings come from real questions on the Pi; the program logs each step.

| Step | Time |
|---|---|
| From your last word to the end of listening | 1.0 s (the silence that ends a question) |
| Google speech recognition | 0.4–1.0 s |
| Answer from the language model (Groq, GPT-OSS 120B) | 0.4–0.8 s, of which the model itself 0.1–0.2 s |
| Google voice for the answer | ~0.5 s, made while his eyes move to the new mood |
| Fixed lines ("¡Bajame!", which means "put me down!", and error messages) | 0.002 s, pre-recorded |
| Questions that need a web search | 3–4 s |

The AI step took about 30 s in the first version. It dropped to 2.3 s, then to about 0.4 s on Groq.
Each question went from 1,000–1,200 tokens to 500–800. Tokens are the pieces of text an AI model
reads and writes, and free plans cap how many you get.

## Limitations

- **It needs the internet.** The first plan ran everything on a Raspberry Pi 3B+ (1 GB of RAM).
  Whisper, a local speech recognizer, took about 40 s to transcribe one question. Piper, a local
  text-to-speech voice, took 12–30 s per sentence. So hearing, answering and speaking run in the
  cloud, and the Pi handles the wake word, face tracking and animations.
- **Free tiers have limits.** Groq's free plan allows about 1,000 requests a day and 8,000 tokens a
  minute. A normal question uses 500–800 tokens and a web search 4,000–10,000, so the question
  after a search can wait a few seconds. Google publishes no quota for its free speech recognition
  and voice, and could change or slow them without notice.
- **Choosing a model is a trade-off.** The first versions used the free models of opencode, an AI
  coding tool: about 40 questions a day, and models that vanished without notice. On Groq,
  GPT-OSS 20B (the smaller version) was fast but gave dumb answers. Qwen 3.8 27B, another open
  model, sounded natural but sometimes made no sense. GPT-OSS 120B made sense on every test question, at the same speed. Groq lets only GPT-OSS models search the web, so searches use
  GPT-OSS 20B.
- **Web searches are expensive.** Groq's search opens a full web page, which eats most of the
  tokens, and Groq has no setting to stop it. Cheaper Google News headlines fetched by the Pi
  got prices badly wrong. A dedicated search service would cost less and needs another
  account.
- **It can be wrong.** The model sometimes mishears or invents. The Pi answers time questions
  itself because every model tested got the time wrong.
- **Memory is short.** He keeps the last few minutes of conversation until a restart, and up to 15
  saved notes. The Pi sends every note with every question, so each note costs tokens.
- **The robot has quirks.** PyCozmo, the Python library that talks to him, reports his lift (the
  small forklift arms on his front) at 0 mm, and its motor stays stiff. He sometimes drops off his
  own Wi-Fi. The Pi reconnects within seconds, but if he switches himself off you have to wake him
  by hand.
- **The wake word is tuned for Spanish.** Similar words ("como", meaning "how" or "like", and
  "cosas", "things") woke him by mistake. "Como" no longer wakes him, and he can miss a mumbled
  "Cozmo".

## Install

You need:

- an **Anki Cozmo** and his charger;
- a **Raspberry Pi 3B+** or newer with Raspberry Pi OS / Debian, online through **Ethernet** (Cozmo
  takes its Wi-Fi);
- a **USB microphone** (a webcam's works; this build uses a Logitech C925e);
- a free **Groq API key**, the secret code that lets the program use Groq, from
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

Put Cozmo on his charger and raise and lower his lift. His screen shows his network name
(`Cozmo_XXXXXX`) and password. Then:

```bash
sudo nmcli dev wifi connect Cozmo_XXXXXX password <shown-on-his-screen>
sudo nmcli con modify Cozmo_XXXXXX 802-11-wireless.powersave 2
```

The second line turns off Wi-Fi power saving, which made him drop off. Put the same name in
`COZMO_WIFI` inside `run.sh`. `run.sh` checks his Wi-Fi every 15 s and reconnects it. To let it
reconnect without a password, add this polkit rule (a system permission) for the `pi` user:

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

The key lives in `~/.groq_key` on the Pi and stays out of the repository. Find your microphone with
`arecord -L` and set `MIC_DEVICE` in `cozmo.py` (for example `plughw:C925e`). `run.sh` sets the
webcam microphone's gain to the maximum; edit that line for another microphone.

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

The log is `~/cozmo.log`. After changing the code, kill the Python process alone
(`pkill -f "[c]ozmo/cozmo.py"`) and `run.sh` starts it again within 5 s. The Pi reads
`brain/persona.md`, his personality, on each question, so your edits apply from the next answer.

## When not to use it

- **Without internet.** Speech recognition, answers and his natural voice need the internet.
  Offline he says his pre-recorded lines in a robotic fallback voice.
- **For many web searches in a row.** Groq's free tier allows 8,000 tokens a minute and a search
  uses 4,000–10,000, so the question after a search may wait a few seconds.
- **In languages other than Spanish and English**, unless you change his personality file, the
  voices and the speech recognition languages.
- **To read his lift position.** PyCozmo reports 0 mm on this robot.

## Credits

cozmo-oss builds on [PyCozmo](https://github.com/zayfod/pycozmo) by Kaloyan Tenchov, the open
implementation of Cozmo's protocol, and on [Vosk](https://alphacephei.com/vosk/),
[OpenCV Zoo YuNet](https://github.com/opencv/opencv_zoo), [Groq](https://groq.com) and
[gTTS](https://github.com/pndurette/gTTS) (Google's text-to-speech for Python). Anki created Cozmo.
This project has no ties to Anki or to Digital Dream Labs, the company that bought Anki's robots.
The header picture is an Anki product photo of Cozmo, edited to show a knot on his screen. The knot
is OpenAI's logo, a trademark of OpenAI, which has no ties to this project either.

## License

MIT: see [LICENSE](LICENSE). The downloaded models keep their own licenses (Vosk models
Apache 2.0, YuNet MIT) and this repository doesn't include them.
