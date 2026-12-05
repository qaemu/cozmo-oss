# Timeline

How cozmo-oss came together, in order, between November and December 2026. Back to
[the README](../README.md).

1. **Proof of concept (mid-November).** A Mac drove Cozmo at first, with opencode (an AI coding
   tool) as his brain. Next a Mac and a Raspberry Pi shared the work, and then the **Pi took over
   alone**, so no personal computer has to stay on.
2. **Hearing.** A webcam's microphone plugged into the Pi, and Vosk, an offline speech
   recognizer, listened for the wake word ("Cozmo"), tuned to how Argentines say his name.
3. **First voice and screen.** He spoke with espeak, a simple robotic voice. For each answer the
   AI drew a 128×32 pixel picture for his screen; emoji, country flags and short captions took its
   place later.
4. **The silent-voice bug.** His voice kept cutting out. The robot library resent the screen
   picture 30 times a second, and detailed pictures crowded out the sound. A filter that resends
   an unchanged picture once a second fixed it.
5. **Face tracking.** OpenCV's older face detector (Haar cascades) missed faces turned sideways.
   YuNet, a small neural-network face detector, replaced it.
6. **Better ears.** Vosk alone transcribed questions badly, and Whisper (a local speech
   recognizer) needed about 40 s per question on the Pi. Google's speech recognition replaced
   both.
7. **Speed and reliability.** opencode stayed running in the background, warmed up, and the Pi
   called it over its web interface instead of starting a new program each time (4.7 s → 2.3 s per
   answer). New checks restart anything that stops and reconnect to Cozmo on their own.
8. **Internet.** opencode's own search tool kept hanging. Reading DuckDuckGo result pages worked
   but cost about 16,000 tokens per search (tokens are the pieces of text an AI model reads; free
   plans limit them). The Pi switched to short Google News headlines (~300 tokens).
9. **His own eyes.** His screen switched to the eye expressions of Anki's original app, reshaped
   to match it and morphing from one face to the next. Pictures and captions went away, and his
   eyes became his only display.
10. **A real voice.** Two voices that run on the Pi lost out: Piper took 12–30 s a sentence and
    MBROLA still sounded robotic. Google's text-to-speech won.
11. **Personality.** He got a backstory (he knows he is an Anki robot brought back to life), notes
    he keeps when you ask, and reactions to being picked up, shaken or turned over.
12. **Switch to Groq (23 November).** opencode left, and the Pi now calls the AI on Groq, a service
    that runs AI models fast and offers a free plan. Answers dropped from 2–3 s to about 0.6 s, with
    less than half the tokens and about 25 times the free daily allowance. Side-by-side tests
    picked the model: GPT-OSS 20B, then Qwen 3.8, then GPT-OSS 120B. Web searches moved to Groq's
    built-in search.
13. **Polish.** A spinning "thinking" wheel, glances around while idle, dozing and breathing sleep
    animations, pre-recorded fixed lines and person-like reactions with a short memory of the
    conversation. Rules keep his dignity (he won't accept being called a slave), mood words replace
    emoji to pick his expression, and a lock stops two animations from drawing at once.
14. **Staying awake (5 December).** His head follows your face while you talk. "Como" (a common
    Spanish word) no longer wakes him by mistake. The Pi's Wi-Fi power saving, which made him drop
    off, is off, and the Pi checks every 5 s that he is still connected.
