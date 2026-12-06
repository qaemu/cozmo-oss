#!/usr/bin/env python3
"""Cozmo voice assistant: say "cosmo", ask something, he answers. Runs on the Raspberry Pi.

Usage: python cozmo.py            listen on the microphone forever
       python cozmo.py test.wav   run once on a recording (mono 16-bit WAV)
"""
import concurrent.futures
import itertools
import json
import math
import os
import queue
import re
import socket
import subprocess
import sys
import threading
import time
import wave

import numpy as np
import pycozmo
import speech_recognition as sr
from vosk import KaldiRecognizer, Model, SetLogLevel

import ask as ask_module
from ask import FIXED_LINES, answer, spoken_time
from face import look_at_face
from touch import react, touch_lines
from say import ENGLISH, VOLUME, idle, record_lines, rest, say, set_language, think, throttle_picture_resends, wait_for_answer

MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "vosk-model-small-es-0.42")
MIC_DEVICE = "plughw:C925e"  # the webcam's microphone; pick another from `arecord -L`
RATE = 16000
CHUNK = 4000  # bytes, an eighth of a second
# The local Vosk model only listens for his name; questions go to Google (see transcribe()).
# Only words the Spanish model knows work here: it has "cosmo" but not "cozmo".
WAKE_PHRASES = ["cosmo"]
# Sound-alike words the wake listener may hear instead, so they do not wake him.
# Remove one if he starts ignoring his name.
DECOYS = ["cosmos", "como", "cosa", "cosas"]
WAKE_CONFIDENCE = 0.6  # 0..1; raise if he wakes by mistake, lower if he ignores you
# Words that make him listen tentatively, with Google confirming the name afterwards (see
# confirm_name()). "como" was one, since "cozmo" is often heard so, but every "como" or "cómo" in a
# nearby conversation woke him (awe eyes, head hunting for a face): dropped on 2026-11-25.
MAYBE_NAMES = []
MAYBE_CONFIDENCE = 0.7
# How Google writes his name.
NAME_WORDS = {"cosmo", "cozmo", "kosmo", "kozmo", "cosmos", "kosmou"}
# Google writes an aspirated "cohmo, qué hora es" as "Cómo qué hora es", but a real "cómo estás"
# as "Cómo estás": "cómo" counts as his name only when a question word follows it.
QUESTION_WORDS = {"qué", "que", "cuál", "cual", "cuáles", "cuánto", "cuanto", "cuánta", "cuántos",
                  "cuándo", "cuando", "dónde", "donde", "quién", "quien", "quiénes", "por", "cómo",
                  "como", "decime", "contame", "buscá", "busca", "sos", "tenés"}
RECENT_SECONDS = 10  # audio kept so a question said right after the wake phrase is not cut
FOLLOW_SECONDS = 30  # longest he follows your face per question (listening + thinking)
LINK_CHECK_SECONDS = 5  # how often the link to Cozmo is checked
LINK_SILENT_SECONDS = 10  # this long without a word from him counts as gone
HEAD_DEGREES = 19.5  # head tilt: -25 (down) to 44.5 (all the way up)
CHECK_IN_SECONDS = 120  # how often his battery is logged
RETRY_SECONDS = 5  # how often to look for Cozmo while he is off or asleep
GUESSES = 3  # how many readings of each question are sent to the language model
# Google's speech recognition languages: each question is sent as both at once and the one Google
# is surer of wins; he answers in that language.
LANGUAGES = {"es": "es-AR", "en": "en-US"}
RECOGNIZER = sr.Recognizer()
RECOGNIZER.operation_timeout = 10  # seconds to wait for Google
# The question ends after this much quiet. Raise it if he cuts you off mid-sentence.
QUIET_SECONDS = 1.0  # the question ends after this much silence
QUESTION_START_SECONDS = 0.4  # this much speech after his name starts the question
# Speech is anything this many times louder than the room's background, and at least
# MIN_SPEECH_LEVEL. Lower SPEECH_FACTOR if he misses quiet speech, raise it in a noisy room.
SPEECH_FACTOR = 2  # was 3; lowered with the mic at full gain, so quiet speech counts
MIN_SPEECH_LEVEL = 400
MAX_COMMAND_SECONDS = 6  # give up waiting for the question after this long
MAX_QUESTION_SECONDS = 12  # longest question recorded


def mic():
    """Yield raw audio from the microphone until closed."""
    proc = subprocess.Popen(
        ["arecord", "-q", "-D", MIC_DEVICE, "-r", str(RATE), "-f", "S16_LE", "-c", "1", "-t", "raw"],
        stdout=subprocess.PIPE,
    )
    # arecord throws audio away if it is not read in time, and on the Pi speech
    # recognition runs slower than real time: a thread keeps reading into a queue,
    # so recognition can fall behind without losing words.
    audio = queue.Queue()

    def pump():
        while chunk := proc.stdout.read(CHUNK):
            audio.put(chunk)
        audio.put(None)

    threading.Thread(target=pump, daemon=True).start()
    try:
        while (chunk := audio.get()) is not None:
            yield chunk
        raise RuntimeError("arecord stopped: is the microphone connected?")
    finally:
        proc.kill()  # terminate() makes arecord print a harmless error every time
        proc.wait()


def wav_chunks(path):
    """Yield a recording followed by two seconds of silence, for testing without a mic."""
    with wave.open(path) as w:
        data = w.readframes(w.getnframes()) + b"\0" * (w.getframerate() * 2 * 2)
    for i in range(0, len(data), CHUNK):
        yield data[i:i + CHUNK]


def loudness(chunk):
    """Root-mean-square level of 16-bit audio: about 150-400 for a quiet room, thousands for speech."""
    samples = np.frombuffer(chunk, np.int16).astype(np.float32)
    return float(np.sqrt(np.mean(samples * samples))) if len(samples) else 0.0


def listen(model, chunks, rate, on_wake=None):
    """Wait for a wake phrase, then return (audio of the question that follows, maybe, said_at):
    audio is b"" if none, maybe is True when the name was only "como" and the audio still holds it,
    and said_at is the clock time the name started being said.
    on_wake, if given, is called the moment the wake phrase is heard."""
    # ponytail: Vosk with a tiny grammar as the wake word. If it triggers by mistake
    # too often, swap in a trained wake-word model (openWakeWord, Porcupine).
    wake = KaldiRecognizer(model, rate, json.dumps(WAKE_PHRASES + DECOYS + ["[unk]"]))
    wake.SetWords(True)
    recent, recent_start = bytearray(), 0  # last seconds of audio, and its offset in the stream
    for chunk in chunks:
        recent += chunk
        extra = len(recent) - RECENT_SECONDS * rate * 2
        if extra > 0:
            del recent[:extra]
            recent_start += extra
        # Only finished phrases count: Vosk's in-progress guesses flicker
        # through the wake phrase on unrelated speech.
        if not wake.AcceptWaveform(chunk):
            continue
        phrase = json.loads(wake.Result()).get("result", [])
        words = [w for w in phrase if w["word"] != "[unk]"]
        # Only the name's own confidence counts: words of the question that
        # sound like a decoy ("cosas", "como") score low and must not block him.
        name = next((w for w in words if w["word"] in WAKE_PHRASES and w["conf"] >= WAKE_CONFIDENCE), None)
        maybe = not name and words and words[0]["word"] in MAYBE_NAMES and words[0]["conf"] >= MAYBE_CONFIDENCE
        if maybe:
            name = words[0]
        if not name:
            if words:  # shown so the wake word can be tuned from the log
                print("(not a wake: %s)" % " ".join("%s %.2f" % (w["word"], w["conf"]) for w in words), flush=True)
            continue
        print("(maybe wake)" if maybe else "(wake)", flush=True)
        # Vosk only confirms the name once the phrase is over: work back from the audio position.
        said_at = time.time() - ((recent_start + len(recent)) / (2 * rate) - name["start"])
        if on_wake:
            on_wake()
        # The room's background level, from the quietest stretches of the last seconds.
        step = CHUNK
        levels = sorted(loudness(recent[i:i + step]) for i in range(0, len(recent), step))
        threshold = max(levels[len(levels) // 5] * SPEECH_FACTOR, MIN_SPEECH_LEVEL)
        # The phrase is only confirmed a moment after it ends, and the question
        # may already have started: start from everything after the wake phrase.
        # When only maybe woken, the name is kept in the audio so Google can confirm it.
        cut = max(int(name["start" if maybe else "end"] * rate) * 2 - recent_start, 0)
        return record_question(bytes(recent[cut:]), chunks, rate, threshold), maybe, said_at
    return b"", False, time.time()


def record_question(start, chunks, rate, threshold):
    """Audio from the wake phrase until QUIET_SECONDS of quiet after speech (b"" if nobody speaks)."""
    audio = bytearray()
    spoken, quiet = 0.0, 0.0  # seconds of speech so far, and of silence since the last
    pieces = [start[i:i + CHUNK] for i in range(0, len(start), CHUNK)]
    for chunk in itertools.chain(pieces, chunks):  # chain, not *chunks: the mic never ends
        audio += chunk
        seconds = len(chunk) / (rate * 2)
        if loudness(chunk) > threshold:
            spoken, quiet = spoken + seconds, 0.0
        else:
            quiet += seconds
        # The tail of his name can sound like speech: the question has only started after
        # QUESTION_START_SECONDS of it. Until then a pause after "cosmo" is fine.
        spoke = spoken >= QUESTION_START_SECONDS
        if spoke and quiet >= QUIET_SECONDS:
            break
        if not spoke and len(audio) > MAX_COMMAND_SECONDS * rate * 2:
            return b""  # woken, but no question followed
        if len(audio) > MAX_QUESTION_SECONDS * rate * 2:
            break
    return bytes(audio) if spoke else b""


def confirm_name(heard):
    """Google's readings of audio that should start with his name, without the name; [] if it
    did not start with his name."""
    confirmed = []
    for text in heard:
        words = text.split()
        first = words[0].lower().strip(",.") if words else ""
        second = words[1].lower().strip(",.¿?") if len(words) > 1 else ""
        if first in NAME_WORDS or (first in ("cómo", "como") and second in QUESTION_WORDS):
            confirmed.append(" ".join(words[1:]).lstrip(", "))
    return list(dict.fromkeys(t for t in confirmed if t))


assert confirm_name(["Cómo qué hora es", "Como qué hora es"]) == ["qué hora es"]
assert confirm_name(["Cosmo qué hora es"]) == ["qué hora es"]
assert confirm_name(["Cómo estás Todo bien", "cómo éstas todo bien"]) == []


def recognize(audio, rate, language):
    """Google's readings of the audio in one language: (confidence 0..1, up to GUESSES readings).
    Confidence is -1 when Google heard no words."""
    # ponytail: this is Google's free, unofficial endpoint (what the SpeechRecognition library
    # uses by default). It may get rate-limited or switched off; then use a keyed speech API.
    try:
        result = RECOGNIZER.recognize_google(sr.AudioData(audio, rate, 2), language=language, show_all=True)
    except sr.UnknownValueError:
        return -1.0, []
    alternatives = result.get("alternative", []) if isinstance(result, dict) else []
    heard = list(dict.fromkeys(a["transcript"].strip() for a in alternatives if a.get("transcript")))[:GUESSES]
    return (alternatives[0].get("confidence", 0.0) if heard else -1.0), heard


_google = concurrent.futures.ThreadPoolExecutor(len(LANGUAGES))
# Common words of each language. Google's Spanish confidence is about 0.95 whatever it hears
# (English audio included, written as English words), so the words decide, not the confidence.
# ponytail: word lists, not a language model; add words here if he picks the wrong language.
ENGLISH_WORDS = set("the an is are am was were what what's how who where when why which do does did don't you "
                    "your you're i i'm it it's my of to in on and can tell this that there please hello hi hey thanks thank "
                    "good morning night".split())
SPANISH_WORDS = set("el la los las un una es son qué que cuál cual cómo como quién quien dónde donde cuándo por "
                    "para de del en y mi tu sos te se lo le está estás hay decime contame hola gracias buen buenos buenas "
                    "noches".split())


def language_of(readings):
    """ "en" or "es" by counting common words; None when they don't tell."""
    words = re.findall(r"[\w']+", " ".join(readings).lower())
    score = sum(w in ENGLISH_WORDS for w in words) - sum(w in SPANISH_WORDS for w in words)
    return "en" if score > 0 else "es" if score < 0 else None


def transcribe(audio, rate):
    """(readings of the question, most likely first; "es" or "en"). Google is asked in Spanish and
    in English at the same time (no extra wait). The words of both best readings pick the
    language; if they don't tell, the surer reading wins, Spanish on a tie.

    Raises sr.RequestError if Google cannot be reached.
    """
    found = {lang: _google.submit(recognize, audio, rate, code) for lang, code in LANGUAGES.items()}
    found = {lang: future.result() for lang, future in found.items()}
    lang = language_of([heard[0] for _, heard in found.values() if heard]) \
        or max(found, key=lambda lang: (found[lang][0], lang == "es"))
    print("(language %s; google: %s)" % (lang, " / ".join("%s %.2f %s" % (l, c, h[:1]) for l, (c, h) in found.items())), flush=True)
    return found[lang][1], lang


# Google's readings of real test clips, Spanish reading first.
assert language_of(["Where is the capital of Friends", "what is the capital of France"]) == "en"
assert language_of(["Tell me a jo", "tell me a joke"]) == "en"
assert language_of(["Cuál es la capital de Francia", "cual es la capital de Francia"]) == "es"
assert language_of(["me gusta mucho la música", "me gusta mucho La Musica"]) == "es"
assert language_of(["Hello", "hello"]) == "en" and language_of(["Hola", "Bola"]) == "es"


class CozmoGone(Exception):
    """Cozmo stopped answering: asleep, off or out of range."""


def alive(cli, before, since):
    """True if Cozmo sent anything since the packet count `before`, taken at clock time `since`
    (he sends about 30 packets a second). Counted while Google transcribes, so it adds no wait."""
    # The library has no "robot disconnected" event, so watch its packet counter.
    time.sleep(max(0.0, since + 0.2 - time.time()))
    return cli.conn.recv_thread.received_packets != before


def connect():
    """Connect to Cozmo, trying again every RETRY_SECONDS until he answers."""
    # protocol_log_level hides the network statistics line printed every minute.
    pycozmo.setup_basic_logging(protocol_log_level="WARNING")
    waiting = False
    while True:
        cli = pycozmo.Client(enable_procedural_face=False)
        cli.start()
        cli.connect()
        try:
            cli.wait_for_robot(timeout=RETRY_SECONDS)
            return cli
        except pycozmo.exception.ConnectionTimeout:
            cli.disconnect()
            cli.stop()
            if not waiting:  # once, not every 5 seconds, so the log stays small
                print(time.strftime("%H:%M:%S"), "(Cozmo not found: is he on? Looking every %d s)" % RETRY_SECONDS, flush=True)
                waiting = True


NOT_HEARD = "No te pude escuchar."
OFFLINE = "Estoy sin internet."  # pre-recorded, so he can say it with the internet down
DAYS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
# Every fixed line needs its English version (say.ENGLISH), said after an English question.
assert set(FIXED_LINES + touch_lines() + (NOT_HEARD, OFFLINE)) <= set(ENGLISH)


def online():
    """True if the Pi can reach Google right now (a 2 s check, made only after Google failed)."""
    try:
        socket.create_connection(("www.google.com", 443), timeout=2).close()
        return True
    except OSError:  # no Ethernet, no router or no DNS: offline
        return False


def question(heard, lang):
    """What the model is sent: the time (the model has no clock) and the guesses at what was said,
    the date and time in the question's language."""
    now = time.localtime()
    if lang == "en":
        when = "%s %d %s" % (time.strftime("%A", now), now.tm_mday, time.strftime("%B %Y, ", now))
    else:
        when = "%s %d/%d/%d, " % (DAYS[now.tm_wday], now.tm_mday, now.tm_mon, now.tm_year)
    return "[%s%s] %s" % (when, spoken_time(now.tm_hour, now.tm_min, lang), " | ".join(heard))




def check_in(cli):
    """Every CHECK_IN_SECONDS, log his battery: shows whether he goes offline because it runs down."""
    while cli.conn.is_alive():
        time.sleep(CHECK_IN_SECONDS)
        charging = cli.robot_status & pycozmo.robot.RobotStatusFlag.IS_ON_CHARGER
        print(time.strftime("%H:%M:%S"), "(check-in: battery %.2f V%s)" % (cli.battery_voltage, ", on charger" if charging else ""), flush=True)


def watch_link(cli):
    """Every LINK_CHECK_SECONDS, check that Cozmo is still sending. If he has been silent for
    LINK_SILENT_SECONDS (asleep, off, his Wi-Fi gone), log when and end the program: run.sh starts
    it again, which reconnects as soon as he is back. Before, a drop was only noticed the next time
    someone said his name, sometimes hours later."""
    last, heard_at = cli.conn.recv_thread.received_packets, time.time()
    while True:
        time.sleep(LINK_CHECK_SECONDS)
        now = cli.conn.recv_thread.received_packets
        if now != last:
            last, heard_at = now, time.time()
        elif time.time() - heard_at >= LINK_SILENT_SECONDS:
            print(time.strftime("%H:%M:%S"), "(Cozmo went silent at %s: reconnecting)"
                  % time.strftime("%H:%M:%S", time.localtime(heard_at)), flush=True)
            os._exit(1)


def converse(cli, model, test_wav):
    """Listen and answer until Cozmo goes away (raises) or a test recording is done."""
    while True:
        if test_wav:
            with wave.open(test_wav) as w:
                rate = w.getframerate()
            chunks = wav_chunks(test_wav)
        else:
            rate, chunks = RATE, mic()
        print('listening: say "cosmo" and then your question', flush=True)
        # His thinking face goes up as soon as he hears his name: it covers listening to the
        # question, Google and Groq, so he never looks like he ignored you.
        # From hearing his name until the answer is ready he follows your face with his head.
        looking = {}

        def woken():
            ask_module.prepare()
            think(cli)
            stop = threading.Event()
            thread = threading.Thread(target=look_at_face, args=(cli, stop),
                                      kwargs={"follow": True, "seconds": FOLLOW_SECONDS}, daemon=True)
            thread.start()
            looking.update(stop=stop, thread=thread)

        def stop_looking():
            """Stop following your face (before he talks), and wait until his head is still."""
            if looking:
                looking["stop"].set()
                looking["thread"].join()
                looking.clear()

        audio, maybe, said_at = listen(model, chunks, rate, on_wake=woken)
        listened, packets = time.time(), cli.conn.recv_thread.received_packets
        if audio:
            wait_for_answer(cli)  # you stopped talking: the eyes turn into the thinking knot
        chunks.close()  # stop recording so Cozmo does not hear himself talk
        heard = []
        if audio:
            try:
                heard, lang = transcribe(audio, rate)
                transcribed = time.time()
                set_language(lang)  # his answer, and his fixed lines from now on, in that language
            except sr.RequestError as e:
                print("(Google speech recognition failed: %s)" % e, flush=True)
                stop_looking()
                say(cli, NOT_HEARD if online() else OFFLINE)
                continue
            if maybe:
                print("(google heard: %s)" % " | ".join(heard), flush=True)
                heard = confirm_name(heard)  # [] if it was a normal "cómo...", not his name
        if heard:
            # Checked before asking Groq, so a question is not spent on a sleeping robot.
            if not alive(cli, packets, listened):
                raise CozmoGone
            print("you>", " | ".join(heard), flush=True)
            start = time.time()
            reply, mood = answer(question(heard, lang), lang)
            stop_looking()  # the answer is ready: hold still and talk
            # Battery logged too: a low battery may be why he once went silent.
            print("cozmo> (%.1f s, battery %.2f V)" % (time.time() - start, cli.battery_voltage), reply, "[%s]" % mood if mood else "", flush=True)
            times = ask_module.TIMES
            if "done" in times:  # missing when no model was asked ("acordate que...") or it failed
                print("(timing: listening %.1f s | google %.1f s | to groq %.1f s | groq %.1f s, of which the model %.1f s | %d tokens)"
                      % (listened - said_at, transcribed - listened, times["sent"] - transcribed,
                         times["done"] - times["sent"], times["model"], times["tokens"]), flush=True)
            played = cli.anim_controller.num_audio_frames_played
            say(cli, reply, mood)
            # The robot's own count: 0 means the sound never reached his speaker.
            frames = cli.anim_controller.num_audio_frames_played - played
            print("(robot played %d sound frames)" % frames, flush=True)
            if reply and not frames:
                # His face and voice stream stalled (seen 2026-11-23 after he was handled a lot: blank
                # face, no voice, cause unknown). Reconnecting rebuilds it, as a manual restart did.
                raise CozmoGone("his face and voice stopped: reconnecting")
        else:
            print("(heard no question)", flush=True)
            stop_looking()
            rest(cli)  # take the thinking face down again
        if test_wav:
            return


def main():
    test_wav = sys.argv[1] if len(sys.argv) > 1 else None
    SetLogLevel(-1)  # hide Vosk's startup log
    model = Model(MODEL_DIR)  # loaded once: reconnecting to Cozmo does not reload it
    while True:
        cli = connect()
        try:
            cli.set_volume(VOLUME)
            throttle_picture_resends(cli)
            cli.set_head_angle(math.radians(HEAD_DEGREES))  # tilted up, so his screen faces you
            cli.set_lift_height(pycozmo.MIN_LIFT_HEIGHT.mm)  # lift down: raised, it blocks his camera
            rest(cli)
            threading.Thread(target=check_in, args=(cli,), daemon=True).start()
            threading.Thread(target=watch_link, args=(cli,), daemon=True).start()
            threading.Thread(target=react, args=(cli,), daemon=True).start()
            # Fixed lines recorded once, in the background: they then play without waiting for Google.
            threading.Thread(target=record_lines, args=(FIXED_LINES + touch_lines() + (NOT_HEARD, OFFLINE),), daemon=True).start()
            threading.Thread(target=idle, args=(cli,), daemon=True).start()
            converse(cli, model, test_wav)
            return  # only a test recording ends
        except (CozmoGone, pycozmo.exception.Timeout):
            # Timeout: he vanished in the middle of talking (say() waits at most a minute).
            print(time.strftime("%H:%M:%S"), "(lost Cozmo: looking for him again)", flush=True)
        finally:
            cli.disconnect()
            cli.stop()


if __name__ == "__main__":
    main()
