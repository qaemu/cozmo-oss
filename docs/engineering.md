# Engineering notes

The technical detail behind [the README](../README.md): the choices, the hardware problems solved
in software, the files and the settings. STT means speech to text (speech recognition) and TTS
means text to speech (a synthetic voice).

## Architecture

```
          Ethernet (internet)                       Wi-Fi (Cozmo's own network)
Groq API  <────────────────>   Raspberry Pi 3B+   <───────────────────────────>   Cozmo
Google STT / TTS                    │   PyCozmo: UDP network messages, 30 frames a second
                                    │   (screen images, audio, motors, camera, sensors)
                           USB webcam microphone
```

The Pi works as a bridge. One network card reaches the internet over Ethernet; the other joins the
Wi-Fi access point that Cozmo creates. No computer or phone takes part.

### One question, step by step

1. **Wake word**: Vosk, an offline speech recognizer, runs its small Spanish model on the
   microphone stream with a tiny vocabulary: "cozmo" plus decoys such as "cosmos" and "cosas".
   The decoys catch similar-sounding words so they don't count as his name.
2. **Listening**: his eyes open wide (the "awe" expression). One background thread opens the Groq
   connection early; another follows your face with the camera (YuNet face detector) and his head
   motor.
3. **End of question**: the program measures sound energy. Your question starts after 0.4 s of
   speech and ends after 1 s of silence. His eyes then shrink into OpenAI's knot, which turns while he thinks.
4. **Transcription**: Google speech recognition runs in Argentine Spanish (es-AR) or US English
   (en-US), the language set with `language.sh` (saved in `~/.cozmo_language`). Up to 3 guesses go
   to the model. His voice and fixed lines use the same language.
5. **Answer**: GPT-OSS 120B on Groq gets a persona prompt (his personality and rules, in
   `brain/persona.md`), the recent conversation and the saved notes. When it replies
   `BUSCAR: ...` (Spanish for "search"), the Pi asks again through Groq's built-in browser search
   on GPT-OSS 20B. The Pi answers a plain "what time is it" itself, with no model.
6. **Speaking**: Google TTS makes the voice while his eyes move to the new mood. The Pi decodes it,
   resamples it and streams it to his speaker. Fixed lines ("¡Bajame!", error messages) come
   pre-recorded.

The program logs one timing line per question, for example:
`listening 2.2 s | google 0.4 s | to groq 0.0 s | groq 0.4 s, of which the model 0.1 s | 470 tokens`.

## Technologies

| Area | Choice | Why |
|---|---|---|
| Robot link | [PyCozmo](https://github.com/zayfod/pycozmo) 0.8 | Python implementation of Cozmo's Wi-Fi protocol, worked out by the community; needs no Anki app or servers |
| Computer | Raspberry Pi 3B+ (1 GB RAM), Debian 13 | Small, cheap and on all day; Ethernet + Wi-Fi bridge internet and robot |
| Wake word | Vosk small Spanish model, grammar-restricted | Offline and light enough for the Pi |
| Speech to text | Google Web Speech (SpeechRecognition library) | Accurate for Argentine Spanish; Whisper, a local recognizer, took ~40 s per question on the Pi |
| Language model | Groq: `openai/gpt-oss-120b` (answers), `openai/gpt-oss-20b` + `browser_search` (web) | Free tier, ~0.4 s answers; the one tested model that made sense on every test question |
| Text to speech | Google TTS (gTTS) + miniaudio decoding; espeak-ng offline fallback | Natural voice in ~0.5 s; the local voices Piper (12–30 s on the Pi) and MBROLA (robotic) lost |
| Vision | OpenCV YuNet face detector | Finds faces turned sideways, which OpenCV's older Haar cascade detector missed, and runs fast on the Pi |
| Eyes | PyCozmo's face expressions (eyes drawn from a few numbers), reshaped and blended | The expressions Anki's app used, morphing at 30 frames a second |
| Supervision | cron `@reboot` + shell watchdogs + NetworkManager | Brings him back after reboots, crashes, Wi-Fi drops and the robot sleeping |

## Where electronics meets software

The hard problems came from physical limits, and the fixes live in code.

- **A 128×32 screen that lights every other row.** PyCozmo draws Cozmo's OLED as 128×64, but only
  half the rows light up. Each eye and animation starts at the real 128×64 shape and gets squashed;
  otherwise circles come out as ovals.
- **Screen and voice share bandwidth.** PyCozmo resends the current screen image 30 times a second
  next to the audio stream. Detailed images (over ~430 encoded bytes) silenced his voice. A send
  filter now resends an unchanged image once a second.
- **Audio encoding limits.** His speaker takes 22,050 Hz audio in an encoding that crashes on loud
  samples, so the code clamps samples below that point. The speaker also swallows the start of a
  clip, so each sentence opens with 0.3 s of silence.
- **Motion sensors as touch sensors.** "Upside down" means the accelerometer's gravity vector
  points up through his body. "Shaken" means several jolts away from 9.81 m/s² within a second.
  "Picked up" and "falling" come from firmware status flags. Each state has to last a moment to
  count.
- **A head motor driven by a camera.** The code converts the face position in the 320×240 image
  to degrees through the camera's field of view (58° × 44°) and feeds them to the head motor in a
  closed loop. On the charger he moves his head alone, so he can't drive himself off it.
- **Sensors you can't trust.** His lift (the forklift arms on his front) reports 0 mm in any
  position, because Anki's app calibrated it at startup and PyCozmo doesn't. Lift-based reactions
  are gone. The lift motor holds its position and won't go limp. The code lowers the lift at
  startup because a raised lift blocked the camera.
- **A small computer.** 1 GB of RAM and four slow cores ruled out local speech recognition and
  local voices. The Pi keeps the wake word and vision; the cloud handles language and speech.
  Waiting steps overlap: the Groq connection opens while you talk, the voice builds while his eyes
  move, and the web search starts while the model decides.
- **Radio and power management.** The robot drops off when its link falters. The Pi's Wi-Fi power
  saving is off. A watchdog (a check that runs on its own) confirms every 5 s that he still talks
  and resets the Wi-Fi when it sticks half-connected.
- **Battery.** The program logs his voltage every 2 minutes. Below 3.6 V off the charger he asks
  you to charge him.

## Files

| File | What it does |
|---|---|
| `cozmo.py` | Main loop: wake word, recording, transcription, answering, reconnection, watchdogs |
| `ask.py` | The brain: Groq requests, web search, memory notes, conversation memory, time answers |
| `say.py` | Voice, eye expressions, animations (morph, spinner, glances, sleep) |
| `face.py` | Face detection and head tracking |
| `touch.py` | Reactions to being picked up, dropped, shaken, turned over, low battery |
| `brain/persona.md` | His personality and answer rules (the Pi reads it on each question, so edits apply live) |
| `run.sh` | Runs at boot: microphone gain, Wi-Fi watchdog, restart loop, log |
| `language.sh` | Sets the language he hears and speaks: `es` or `en`, read on every question |
| `install.sh` | One-command setup on the Pi: packages, code, models, Cozmo's Wi-Fi, microphone, Groq key, start at boot |

## Things to tune

| Setting | File | Effect |
|---|---|---|
| Whole file | `brain/persona.md` | Personality, answer length, examples. The Pi reads it on each question; no restart needed |
| `VOICE_PITCH_UP`, `GOOGLE_ACCENT` | `say.py` | Voice pitch and accent |
| `QUIET_SECONDS`, `QUESTION_START_SECONDS` | `cozmo.py` | When a question starts and ends |
| `EYE_WIDEN`, `EYE_FLATTEN`, `EYE_GAP` | `say.py` | Shape of his eyes |
| `GLANCE_SECONDS`, `SLEEP_SECONDS`, `DOZE_FRAMES` | `say.py` | Idle and sleep animations |
| `KNOT_*`, `SPINNER_SECONDS`, `TRANSITION_FRAMES` | `say.py` | The turning knot while he thinks |
| `MODEL`, `SEARCH_MODEL` | `ask.py` | Which Groq models answer and search |
