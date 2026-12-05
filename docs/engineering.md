# Engineering notes

The technical detail behind [the README](../README.md): the choices, the hardware problems solved
in software, the files and the settings. STT means speech to text (speech recognition) and TTS
text to speech (a synthetic voice).

## Architecture

```
          Ethernet (internet)                       Wi-Fi (Cozmo's own network)
Groq API  <────────────────>   Raspberry Pi 3B+   <───────────────────────────>   Cozmo
Google STT / TTS                    │   PyCozmo: UDP network messages, 30 frames a second
                                    │   (screen images, audio, motors, camera, sensors)
                           USB webcam microphone
```

The Pi is a bridge: one network card talks to the internet over Ethernet, the other joins the
Wi-Fi access point that Cozmo creates. Nothing runs on a computer or a phone.

### One question, step by step

1. **Wake word**: Vosk, an offline speech recognizer, with its small Spanish model, is limited to
   a tiny vocabulary: "cozmo" plus look-alike decoys such as "cosmos" and "cosas" that catch
   similar-sounding words, so they don't count as his name. It runs on the microphone stream.
2. **Listening**: his eyes open wide (the "awe" expression), a background thread opens the connection to Groq
   early, and another follows your face with the camera (YuNet face detector) and his head motor.
3. **End of question**: energy-based detection. The question starts after 0.4 s of real speech
   and ends after 1 s of silence. The eyes then spiral into a spinning wheel of dots.
4. **Transcription**: Google speech recognition set to Argentine Spanish (es-AR), up to 3 guesses sent to the model.
5. **Answer**: GPT-OSS 120B on Groq with a persona prompt (his personality and rules, in
   `brain/persona.md`), his recent conversation and saved notes. If it replies `BUSCAR: ...`
   (Spanish for "search"), the question is asked again with Groq's built-in browser search
   (GPT-OSS 20B). Plain "what time is it" is answered on the Pi itself, with no model.
6. **Speaking**: Google TTS (generated while his eyes move to the new mood), decoded, resampled
   and streamed to his speaker. Fixed lines ("¡Bajame!", error messages) are pre-recorded.

Every question logs a timing line, for example:
`listening 2.2 s | google 0.4 s | to groq 0.0 s | groq 0.4 s, of which the model 0.1 s | 470 tokens`.

## Technologies

| Area | Choice | Why |
|---|---|---|
| Robot link | [PyCozmo](https://github.com/zayfod/pycozmo) 0.8 | Python implementation of the way Cozmo talks over Wi-Fi, worked out by the community; no Anki app or servers needed |
| Computer | Raspberry Pi 3B+ (1 GB RAM), Debian 13 | Small, cheap, always on; Ethernet + Wi-Fi to bridge internet and robot |
| Wake word | Vosk small Spanish model, grammar-restricted | Offline, light enough for the Pi |
| Speech to text | Google Web Speech (SpeechRecognition library) | Accurate for Argentine Spanish; Whisper, a local recognizer, took ~40 s per question on the Pi |
| Language model | Groq: `openai/gpt-oss-120b` (answers), `openai/gpt-oss-20b` + `browser_search` (web) | Free tier, ~0.4 s answers; the only tested model whose answers always made sense |
| Text to speech | Google TTS (gTTS) + miniaudio decoding; espeak-ng offline fallback | Natural voice in ~0.5 s; the local voices Piper (12–30 s on the Pi) and MBROLA (robotic) were rejected |
| Vision | OpenCV YuNet face detector | Finds faces turned sideways (OpenCV's older Haar cascade detector did not) and is fast on the Pi |
| Eyes | PyCozmo's face expressions (eyes drawn from a few numbers), reshaped and blended | The expressions Anki's app used, morphing smoothly at 30 frames a second |
| Supervision | cron `@reboot` + shell watchdogs + NetworkManager | Survives reboots, crashes, Wi-Fi drops and the robot sleeping |

## Where electronics meets software

Most of the hard problems were physical limits that had to be solved in code.

- **A 128×32 screen that lights every other row.** Cozmo's OLED is drawn as 128×64 but only half
  the rows light up. Every eye and animation is drawn at the real 128×64 shape and squashed, or
  circles come out as ovals.
- **Shared bandwidth: screen vs. voice.** PyCozmo resends the current screen image 30 times a
  second alongside the audio stream. Detailed images (over ~430 encoded bytes) silenced his voice
  completely. Fix: a send filter that resends an unchanged image only once a second.
- **Audio encoding limits.** His speaker takes 22,050 Hz audio encoded in a way that crashes on
  very loud samples, so samples are clamped below that point. The speaker also swallows the
  start of a clip, so 0.3 s of silence leads every sentence.
- **Motion sensors as touch sensors.** "Upside down" is the accelerometer's gravity vector
  pointing up through his body. "Shaken" is several jolts away from 9.81 m/s² within a second.
  "Picked up" and "falling" are firmware status flags. Each must last a moment to count.
- **A head motor driven by a camera.** Face position in the 320×240 image is converted to degrees
  through the camera's field of view (58° × 44°) and fed to the head motor in a closed loop. On
  the charger only the head moves, so he never drives himself off it.
- **Sensors you can't trust.** His lift (the forklift arms on his front) reports 0 mm wherever it
  is (Anki's app used to calibrate it at startup), so lift-based reactions were removed. The lift motor also holds position and can't be made limp.
  It is lowered at startup because, raised, it blocked the camera.
- **A small computer.** 1 GB of RAM and four slow cores ruled out local speech recognition and
  local voices. The work was split by latency: wake word and vision on the Pi, language and
  speech in the cloud, and every waiting step overlapped with another (the Groq connection opens
  while you talk, the voice is generated while the eyes move, the web search starts while the
  model decides).
- **Radio and power management.** The robot drops off when its link falters. The Pi's own Wi-Fi
  power saving was disabled, a watchdog (a check that runs on its own) makes sure every 5 s that he
  is still talking, and the Wi-Fi
  is reset if it gets stuck half-connected.
- **Battery.** Voltage is logged every 2 minutes. Below 3.6 V off the charger he asks to be
  charged.

## Files

| File | What it does |
|---|---|
| `cozmo.py` | Main loop: wake word, recording, transcription, answering, reconnection, watchdogs |
| `ask.py` | The brain: Groq requests, web search, memory notes, conversation memory, time answers |
| `say.py` | Voice, eye expressions, animations (morph, spinner, glances, sleep) |
| `face.py` | Face detection and head tracking |
| `touch.py` | Reactions to being picked up, dropped, shaken, turned over, low battery |
| `brain/persona.md` | His personality and answer rules (read on every question: edit it live) |
| `run.sh` | Started at boot: microphone gain, Wi-Fi watchdog, restart loop, log |

## Things to tune

| Setting | File | Effect |
|---|---|---|
| `brain/persona.md` | — | Personality, answer length, examples. Read on every question, no restart needed |
| `VOICE_PITCH_UP`, `GOOGLE_ACCENT` | `say.py` | Voice pitch and accent |
| `QUIET_SECONDS`, `QUESTION_START_SECONDS` | `cozmo.py` | When a question starts and ends |
| `EYE_WIDEN`, `EYE_FLATTEN`, `EYE_GAP` | `say.py` | Shape of his eyes |
| `GLANCE_SECONDS`, `SLEEP_SECONDS`, `DOZE_FRAMES` | `say.py` | Idle and sleep animations |
| `SPINNER_*`, `TRANSITION_FRAMES` | `say.py` | The thinking wheel |
| `MODEL`, `SEARCH_MODEL` | `ask.py` | Which Groq models answer and search |
