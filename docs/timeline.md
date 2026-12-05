# Timeline

How cozmo-oss was built, in order, between November and December 2026. Back to
[the README](../README.md).

1. **Proof of concept (mid-November).** Cozmo was first driven from a Mac, using opencode (an AI
   coding tool) as his brain. It then moved to a Mac and a Raspberry Pi working together, and
   finally to the **Pi alone**, so no personal computer has to stay on.
2. **Hearing.** A webcam's microphone was plugged into the Pi, and the wake word ("Cozmo") was
   detected with Vosk, an offline speech recognizer, tuned to how Argentines say his name.
3. **First voice and screen.** He spoke with espeak, a simple robotic voice. For each answer the
   AI drew a 128×32 pixel picture for his screen; this was later replaced by emoji, country flags
   and short captions.
4. **The silent-voice bug.** His voice kept going silent. The cause: the robot library resent the
   screen picture 30 times a second, and detailed pictures crowded out the sound. A filter that
   resends an unchanged picture only once a second fixed it.
5. **Face tracking.** OpenCV's older face detector (Haar cascades) missed faces turned sideways;
   it was replaced by YuNet, a small neural-network face detector.
6. **Better ears.** Transcribing questions with Vosk alone was unreliable, and Whisper (a local
   speech recognizer) took about 40 s per question on the Pi, so both were replaced by Google's
   speech recognition.
7. **Speed and reliability.** opencode was kept running in the background, warmed up so it was
   ready, and called directly over its web interface instead of starting a new program each time
   (4.7 s → 2.3 s per answer). Checks were added to restart anything that stopped and to
   reconnect to Cozmo automatically.
8. **Internet.** opencode's own search tool kept hanging. Reading DuckDuckGo result pages worked
   but cost about 16,000 tokens per search (tokens are the pieces of text an AI model reads; free
   plans limit them). The Pi then fetched short Google News headlines instead (~300 tokens).
9. **His own eyes.** His screen moved to the eye expressions of Anki's original app, reshaped to
   match it and morphing smoothly from one face to the next. Pictures and captions were removed:
   his eyes became his only display.
10. **A real voice.** Two voices that run on the Pi were tried, Piper (too slow, 12–30 s a
    sentence) and MBROLA (still robotic); Google's text-to-speech was chosen.
11. **Personality.** He got a backstory (he knows he is an Anki robot brought back to life),
    notes he keeps when asked, and reactions to being picked up, shaken or turned over.
12. **Switch to Groq (23 November).** opencode was removed and the AI is now called directly on
    Groq, a service that runs AI models fast and offers a free plan: answers went from 2–3 s to
    about 0.6 s, with less than half the tokens and about 25 times the free daily allowance. The
    model was chosen by testing several side by side: GPT-OSS 20B, then Qwen 3.8, then GPT-OSS
    120B. Web searches moved to Groq's built-in search.
13. **Polish.** A spinning "thinking" wheel, glances around while idle, dozing and breathing
    sleep animations, pre-recorded fixed lines, person-like reactions with a short memory of the
    conversation, rules so he keeps his dignity (he won't accept being called a slave), mood words
    instead of emoji to pick his expression, and a lock so two animations never draw at once.
14. **Staying awake (5 December).** His head now follows your face while you talk. "Como" (a
    common Spanish word) no longer wakes him by mistake. The Pi's Wi-Fi power saving, which made
    him drop off, was turned off, and the Pi checks every 5 s that he is still connected.
