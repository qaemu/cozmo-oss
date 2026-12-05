# Timeline

How cozmo-oss was built, in order. Back to [the README](../README.md).

1. **Proof of concept (week 1).** Cozmo driven from a Mac, with opencode as the AI. Moved to a Mac +
   Pi split, then to the **Pi alone**, so no personal computer has to stay on.
2. **Hearing.** Webcam microphone on the Pi, Vosk wake word tuned for how Argentines say "Cozmo".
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
