#!/usr/bin/env python3
"""Cozmo speaks and shows his eyes on his face screen."""
import array
import concurrent.futures
import functools
import hashlib
import io
import os
import shutil
import subprocess
import tempfile
import threading
import time
import wave

import miniaudio
import pycozmo
from gtts import gTTS, gTTSError
from pycozmo.expressions import expressions
from pycozmo.procedural_face import ProceduralFace
from pycozmo import protocol_encoder
from PIL import Image, ImageChops

# Tuning knobs: adjust by ear on the real robot.
VOLUME = 50000  # 0..65535
PITCH = 80      # espeak-ng 0..99, higher = squeakier
SPEED = 150     # words per minute
GOOGLE_ACCENT = "com.ar"  # Google's Spanish voice, from its Argentine site
ENGLISH_ACCENT = "com"  # Google's English voice: "com" American, "co.uk" British, "com.au" Australian
VOICE_PITCH_UP = 1.1  # 1 = Google's own voice; higher sounds smaller and cuter (and a bit faster)
VOICE = "es-419"  # espeak-ng backup voice, when Google cannot be reached; see `espeak-ng --voices`
ENGLISH_VOICE = "en-us"  # the same, in English
SCREEN_SECONDS = 3  # how long an emotion face stays after he stops talking, then back to resting eyes
PEAK = 30000  # loudest sample sent to Cozmo; his encoder breaks above about 30,500
LEAD_SILENCE = 0.3  # seconds; Cozmo's speaker swallows the start of a clip. Raise if first words go missing.


EYE_WIDEN, EYE_FLATTEN = 1.35, 0.85  # bigger than PyCozmo draws them; surprised eyes nearly fill the screen
EYE_GAP = 6  # pixels between his eyes
MORPH_FRAMES = 8  # frames (30 a second) to move from one face to the next
# While he thinks, OpenAI's knot turns on his screen.
KNOT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "knot.png")
KNOT_SIZE = 60  # pixels of the 64-row screen
KNOT_CUTOFF = 100  # 0..255: lower draws thicker lines
KNOT_STEP_DEGREES = 6  # turned per step: 75 degrees a second
SPINNER_SECONDS = 0.08  # time per step
TRANSITION_FRAMES = 12  # frames (30 a second) for the eyes to shrink into the knot
GLANCE_SECONDS = 20  # while resting, he glances left and right this often
GLANCE_PIXELS = 20  # how far his eyes swing sideways (the screen is 128 wide)
GLANCE_HOLD_SECONDS = 0.4  # how long he looks to each side
SLEEP_SECONDS = 60  # with nobody talking to him this long, he falls asleep (on screen only)
DOZE_FRAMES = 45  # frames (1.5 s) for his eyes to droop and close while falling asleep
SLEEP_REFRESH_SECONDS = 15  # while asleep, he switches between two sleeping faces this often
SLEEP_BREATH_PIXELS = 4  # how much lower his eyes sit in the second sleeping face (of 64 rows)
SLEEPY_SECONDS = 4  # how long his eyes stay heavy before he jolts awake, and again before he sleeps
WAKE_FRAMES = 8  # frames (0.27 s) for his eyes to open wide when his name wakes him from sleep
AWE_HOLD_SECONDS = 0.5  # his wide eyes show at least this long before the thinking knot

# His moods, as the model names them ("[feliz]" at the end of an answer), and the eye expression
# (from his app, via PyCozmo) each one shows.
MOODS = {mood: getattr(expressions, name) for mood, name in {
    "feliz": "Happiness", "contento": "Happiness", "emocionado": "Excitement", "divertido": "Excitement",
    "neutral": "Neutral", "asombrado": "Amazement", "sorprendido": "Surprise", "horrorizado": "Horror",
    "asustado": "Fear", "preocupado": "Fear", "triste": "Sadness", "desesperado": "Despair",
    "decepcionado": "Disappointment", "suplicante": "Pleading", "enojado": "Anger", "furioso": "Fury",
    "molesto": "Annoyance", "escéptico": "Skepticism", "burlón": "Skepticism", "burlona": "Skepticism", "sobrador": "Skepticism", "sospechoso": "Suspicion", "aburrido": "Boredom",
    "cansado": "Tiredness", "dormido": "Asleep", "confundido": "Confusion", "mareado": "Confusion",
    "asqueado": "Disgust", "avergonzado": "Embarrassment", "culpable": "Guilt",
}.items()}


@functools.cache
def surprised_height():
    """Height of one surprised eye once reshaped, in 128x64 pixels."""
    box = expressions.Surprise().render().getbbox()
    return round((box[3] - box[1]) * EYE_FLATTEN)


def face_picture(params, neutral, rows):
    """His eyes for these face numbers, `rows` tall. `neutral` (0..1) is how much of the
    resting-eye height applies: 1 for the neutral face, in between while morphing to or from it."""
    # The face's offsets (its first two numbers: sideways, down) are applied after reshaping, which
    # recentres the eyes. No PyCozmo expression uses them: only his glances and sleeping breaths do.
    shift, drop, params = round(params[0]), round(params[1]), [0.0, 0.0] + list(params[2:])
    face = ProceduralFace(params=params).render().convert("L")  # 128x64; his screen lights every other row
    # PyCozmo draws his eyes tall and far apart; his app (and the user's reference picture) has them
    # squarer and almost touching. Each eye is reshaped and moved next to the middle.
    shaped = Image.new("L", face.size)
    for half, side in ((face.crop((0, 0, 64, 64)), -1), (face.crop((64, 0, 128, 64)), 1)):
        box = half.getbbox()
        if not box:
            continue
        eye = half.crop(box)
        # His resting eyes are as tall as his surprised ones, but keep their width.
        height = round(eye.height * EYE_FLATTEN * (1 - neutral) + surprised_height() * neutral)
        eye = eye.resize((max(1, round(eye.width * EYE_WIDEN)), max(1, height)))
        middle = 32 + round(((box[1] + box[3]) / 2 - 32) * EYE_FLATTEN)  # a raised or lowered eye stays so
        shaped.paste(eye, (shift + (64 + EYE_GAP // 2 if side > 0 else 64 - EYE_GAP // 2 - eye.width), drop + middle - eye.height // 2))
    return shaped.resize((128, rows), Image.NEAREST).point(lambda v: 255 if v > 100 else 0).convert("1")


def face_numbers(expression):
    """(face numbers, tall share) of one of PyCozmo's expressions. His resting and awe eyes are
    drawn as tall as his surprised ones; going from resting to awe, the eyes then change shape
    instead of shrinking (they used to squash down when he heard his name)."""
    return expression().params, float(expression in (expressions.Neutral, expressions.Amazement))


def throttle_picture_resends(cli):
    """Resend the screen picture once a second instead of with every sound frame.

    The robot library resends the current picture 30 times a second, next to his sound. With a
    detailed picture (more than about 430 encoded bytes, like a flag he once showed) that silenced his voice for as
    long as it was shown. He keeps a picture up to 30 s without a resend, so once a second is plenty.
    """
    send = cli.conn.send
    last = {"packet": None, "time": 0.0}

    def throttled(packet):
        if isinstance(packet, protocol_encoder.DisplayImage):
            if packet is last["packet"] and time.monotonic() - last["time"] < 1:
                return
            last.update(packet=packet, time=time.monotonic())
        send(packet)

    cli.conn.send = throttled


_clear_timer = None
_speaking = threading.Lock()
_face = None  # (face numbers, neutral share) of the eyes on screen; None while something else shows
_owner = None  # thread that last changed the screen; an older morph stops when it is not this one
_screen = threading.RLock()  # makes "is the screen still mine? then draw" one step
_active_at = time.monotonic()  # when he last heard his name or spoke; he dozes off SLEEP_SECONDS later
_slept_at = None  # _active_at when he fell asleep; he is asleep while _active_at has not moved since
_awe_at = 0.0  # clock time when his wide eyes finished opening


def awake():
    global _active_at
    _active_at = time.monotonic()


def think(cli):
    """On hearing his name: his eyes open wide ("awe") while you talk; slower when he was asleep."""
    global _awe_at
    asleep = _slept_at is not None and _active_at <= _slept_at
    awake()
    if morph(cli, expressions.Amazement, frames=WAKE_FRAMES if asleep else MORPH_FRAMES) is not None:
        _awe_at = time.monotonic()


def wait_for_answer(cli):
    """Once you stop talking: his eyes shrink into OpenAI's knot, which turns until the answer
    comes, so thinking does not look like broken. It stops by itself when anything else
    takes the screen (his answer's eyes)."""
    awake()
    threading.Thread(target=spin, args=(cli,), daemon=True).start()


def to_screen(image, cutoff):
    """A 128x64 drawing squashed onto his 128x32 screen (it lights every other row)."""
    return image.resize((128, 32), Image.LANCZOS).point(lambda v: 255 if v > cutoff else 0).convert("1")


def knot_picture(angle, grow=1.0):
    """OpenAI's knot (knot.png, cut from the README picture) turned `angle` degrees and sized
    by `grow` (0..1), on a 128x64 drawing of the screen's real shape."""
    size = max(1, round(KNOT_SIZE * grow))
    knot = Image.open(KNOT_FILE).convert("L").resize((size, size), Image.LANCZOS).rotate(angle, Image.BICUBIC)
    image = Image.new("L", (128, 64))
    image.paste(knot, (64 - size // 2, 32 - size // 2))
    return image


def eyes_to_knot(face, t, angle):
    """His eyes partway (t from 0 to 1) to the knot: they shrink into the middle of the screen
    while the knot grows out of it, already turning."""
    image = knot_picture(angle, t)
    if face:
        eyes = face_picture(*face, 64).convert("L")  # 128x64, the screen's real shape
        w, h = max(1, round(128 * (1 - t))), max(1, round(64 * (1 - t)))
        small = Image.new("L", (128, 64))
        small.paste(eyes.resize((w, h), Image.LANCZOS), (64 - w // 2, 32 - h // 2))
        image = ImageChops.lighter(image, small)
    return to_screen(image, KNOT_CUTOFF)


def spin(cli):
    """His eyes shrink into OpenAI's knot, which keeps turning until something else takes the
    screen. Never takes the screen back once it has lost it."""
    me = threading.current_thread()
    # His name is confirmed only once a phrase ends: said in one breath with the question, he
    # wakes as you finish. Keep his wide eyes up a moment, or they would only flash.
    before = _face
    speed = KNOT_STEP_DEGREES / SPINNER_SECONDS  # degrees a second, clockwise (negative angles)
    frames = [eyes_to_knot(before, k / TRANSITION_FRAMES, -speed * k / 30) for k in range(TRANSITION_FRAMES + 1)]
    angle = -speed * TRANSITION_FRAMES / 30
    time.sleep(max(0.0, _awe_at + AWE_HOLD_SECONDS - time.monotonic()))
    with _screen:  # checked and taken in one go: a quick answer (offline line) may already be up
        if _face is not before:
            return  # something else took the screen meanwhile
        show(cli, frames[0])  # takes the screen (and cancels any countdown to resting eyes)
    for frame in frames[1:]:
        time.sleep(1 / 30)
        with _screen:
            if _owner is not me:
                return
            cli.display_image(frame)
    while cli.conn.is_alive():
        time.sleep(SPINNER_SECONDS)
        angle = (angle - KNOT_STEP_DEGREES) % 360
        picture = to_screen(knot_picture(angle), KNOT_CUTOFF)
        with _screen:
            if _owner is not me:
                return  # his answer (or resting eyes) took the screen
            cli.display_image(picture)


def rest(cli):
    """His face while he is not answering: neutral eyes, like his app shows."""
    morph(cli, expressions.Neutral)


def idle(cli):
    """While he rests: every GLANCE_SECONDS his eyes swing left, then right, then back. After
    SLEEP_SECONDS with nobody talking to him he gets sleepy, fights it once and falls asleep; his
    sleeping face stays until the next question or touch (he never sleeps for real: he still listens)."""
    global _slept_at
    next_glance = time.monotonic() + GLANCE_SECONDS
    slept_at, refreshed, lower = None, 0.0, False  # when he fell asleep; last face switch; which face
    while cli.conn.is_alive():
        try:
            time.sleep(1)
            now = time.monotonic()
            # Asleep until he is woken: his name or anything he says (touch reactions too) moves _active_at.
            if slept_at is not None and _active_at <= slept_at:
                if now - refreshed >= SLEEP_REFRESH_SECONDS and not _speaking.locked():
                    # Switch to the other sleeping face (eyes a little lower or back up), slowly, like
                    # breathing: he keeps getting fresh pictures from the Pi for as long as he sleeps.
                    asleep, share = face_numbers(expressions.Asleep)
                    lower, refreshed = not lower, now
                    morph(cli, ([asleep[0], SLEEP_BREATH_PIXELS if lower else 0.0] + list(asleep[2:]), share), frames=DOZE_FRAMES)
                continue
            slept_at = None
            resting = _face is not None and list(_face[0]) == list(face_numbers(expressions.Neutral)[0])  # neutral, looking ahead
            if not resting or _speaking.locked():
                next_glance = now + GLANCE_SECONDS  # busy, showing a feeling or asleep
                continue
            if now - _active_at >= SLEEP_SECONDS:
                neutral = face_numbers(expressions.Neutral)
                # Eyes close slowly; the one jolt awake stays quick.
                if play(cli, [(expressions.Tiredness, SLEEPY_SECONDS, DOZE_FRAMES), (neutral, 0.5, MORPH_FRAMES),
                              (expressions.Tiredness, SLEEPY_SECONDS, DOZE_FRAMES), (expressions.Asleep, 0, DOZE_FRAMES)]):
                    slept_at, refreshed, lower = _active_at, time.monotonic(), False
                    _slept_at = slept_at
            elif now >= next_glance:
                neutral, share = face_numbers(expressions.Neutral)
                play(cli, [(([shift] + list(neutral[1:]), share), GLANCE_HOLD_SECONDS, MORPH_FRAMES) for shift in (-GLANCE_PIXELS, GLANCE_PIXELS, 0)])
                next_glance = now + GLANCE_SECONDS
        except Exception as e:  # one bad frame must not end his idle life (glances, sleep) for good
            print("(idle animation failed: %r)" % e, flush=True)
            time.sleep(1)


def play(cli, steps):
    """Morph through (face, seconds to hold it, frames to get there) steps; stops if something else
    takes the screen. True if it played to the end."""
    for face, hold, frames in steps:
        if morph(cli, face, frames=frames) is None:
            return False  # he heard his name meanwhile: the thinking face wins
        time.sleep(hold)
        if _owner is not threading.current_thread():
            return False  # taken while holding: the next step must not grab the screen back
    return True


def morph(cli, expression, seconds=None, frames=MORPH_FRAMES):
    """Move his eyes smoothly from the face on screen to this expression, or to (face numbers,
    neutral share), from neutral when the screen shows something else. Returns the final picture."""
    global _owner, _face
    with _screen:
        _owner = me = threading.current_thread()
        start, start_neutral = _face or face_numbers(expressions.Neutral)
        _face = (start, start_neutral)  # a new object at once: the knot, about to start, sees the screen is taken
    end, end_neutral = expression if isinstance(expression, tuple) else face_numbers(expression)
    for frame in range(1, frames + 1):
        t = frame / frames
        t = t * t * (3 - 2 * t)  # eases in and out, like his own animations
        now = ([a + (b - a) * t for a, b in zip(start, end)], start_neutral + (end_neutral - start_neutral) * t)
        image = face_picture(*now, 32)
        with _screen:  # checked and drawn in one go, so an older animation can never draw over a newer one
            if _owner is not me:  # something newer took the screen (he heard his name): let it be
                return None
            show(cli, image, seconds if frame == frames else None, face=now)
        time.sleep(1 / 30)
    return image


def show(cli, image, seconds=None, face=None):
    """Put an image on his screen, replacing whatever is there. With seconds, go back to resting
    eyes after that long. `face` is set when the image is his eyes, so the next face morphs from it."""
    global _clear_timer, _face, _owner
    with _screen:
        _owner, _face = threading.current_thread(), face
        if _clear_timer:
            _clear_timer.cancel()  # a new picture: the old one's countdown no longer applies
            _clear_timer = None
        cli.display_image(image)
        if seconds:
            _clear_timer = threading.Timer(seconds, rest, (cli,))
            _clear_timer.daemon = True
            _clear_timer.start()


# Lines he always says word for word (touch reactions, errors...) are recorded once with Google's
# voice and kept here: they play about 0.5 s sooner, and also without internet.
RECORDED_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "voice")


# His fixed lines in English, said instead of the Spanish ones after an English question.
ENGLISH = {
    "Listo, me lo acuerdo.": "Got it, I'll remember.",
    "Listo, me olvidé de todo.": "Done, I forgot everything.",
    "Me quedé sin tokens.": "I ran out of tokens.",
    "Perdón, mi cerebro no responde.": "Sorry, my brain isn't answering.",
    "No lo pude encontrar.": "I couldn't find it.",
    "No sé qué decir.": "I don't know what to say.",
    "No te pude escuchar.": "I couldn't hear you.",
    "Estoy sin internet.": "I'm offline.",
    "¡Bajame!": "Put me down!",
    "¡Aaaah!": "Aaaah!",
    "¡Me caigo!": "I'm falling!",
    "¡Dame vuelta!": "Turn me over!",
    "Así veo todo al revés.": "Everything looks upside down.",
    "Me mareo.": "I'm getting dizzy.",
    "Tengo poca batería, llevame al cargador.": "My battery is low, take me to my charger.",
    "Me estoy quedando sin pilas...": "I'm running out of juice...",
}
LANGUAGE_FILE = os.path.expanduser("~/.cozmo_language")  # "es" or "en", written by language.sh


def language():
    """The language he hears and speaks: "es" or "en". Read on every use, so a change applies at once."""
    try:
        with open(LANGUAGE_FILE) as f:
            return "en" if f.read().strip() == "en" else "es"
    except OSError:
        return "es"


def voice(lang):
    """(gTTS language, Google site for the accent, espeak-ng voice)."""
    return ("en", ENGLISH_ACCENT, ENGLISH_VOICE) if lang == "en" else ("es", GOOGLE_ACCENT, VOICE)


def recorded(text, lang="es"):
    """Where the recording of `text` is kept (named after the words and the voice settings, so
    changing the accent or pitch records them again)."""
    key = hashlib.sha1(("%s|%s|%s" % (voice(lang)[1], VOICE_PITCH_UP, text)).encode()).hexdigest()[:16]
    return os.path.join(RECORDED_DIR, key + ".wav")


def record_lines(lines):
    """Record any of these fixed lines not recorded yet, in Spanish and English (run in the
    background at startup)."""
    os.makedirs(RECORDED_DIR, exist_ok=True)
    for text, lang in [(line, "es") for line in lines] + [(ENGLISH[line], "en") for line in lines]:
        path = recorded(text, lang)
        if not os.path.exists(path) and google_voice(text, path + ".part", lang):
            os.replace(path + ".part", path)


def google_voice(text, path, lang="es"):
    """Write Google's voice for `text` as a 22050 Hz wav. False if Google could not be reached."""
    try:
        mp3 = io.BytesIO()
        gTTS(text, lang=voice(lang)[0], tld=voice(lang)[1], timeout=5).write_to_fp(mp3)
        # Decoded at a lower rate and played at 22050 Hz: a little higher and faster.
        sound = miniaudio.decode(mp3.getvalue(), output_format=miniaudio.SampleFormat.SIGNED16,
                                 nchannels=1, sample_rate=round(22050 / VOICE_PITCH_UP))
        with wave.open(path, "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(22050)
            w.writeframes(sound.samples.tobytes())
        return True
    except (gTTSError, OSError, miniaudio.DecodeError) as e:
        print("google voice failed:", repr(e), flush=True)
        return False


def speak_to_file(text, path, lang):
    """Write `text` spoken as a 22050 Hz wav, the rate Cozmo plays: a kept recording if there is
    one, else Google's voice (about 0.5 s online), which sounds natural; offline voices were too
    robotic (espeak, MBROLA) or too slow on the Pi (Piper, 12-30 s). Without internet, espeak."""
    if os.path.exists(recorded(text, lang)):
        shutil.copyfile(recorded(text, lang), path)
        return
    if not google_voice(text, path, lang):
        # espeak-ng writes 22050 Hz 16-bit mono, exactly what Cozmo needs.
        subprocess.run(["espeak-ng", "-v", voice(lang)[2], "-w", path, "-p", str(PITCH), "-s", str(SPEED), "--", text], check=True)


def voice_file(text, path, lang):
    """Write `text` as the wav Cozmo plays: Google's voice, capped loudness, a short lead silence."""
    speak_to_file(text, path, lang)
    with wave.open(path) as w:
        params, frames = w.getparams(), w.readframes(w.getnframes())
    # PyCozmo's sound encoder crashes on very loud samples ("byte must be in range(0, 256)"),
    # which espeak produces now and then: cap them just below that point.
    frames = array.array("h", (max(-PEAK, min(PEAK, x)) for x in array.array("h", frames))).tobytes()
    with wave.open(path, "wb") as w:
        w.setparams(params)
        w.writeframes(b"\0" * (int(LEAD_SILENCE * params.framerate) * params.sampwidth) + frames)


_voice = concurrent.futures.ThreadPoolExecutor(1)


def say(cli, text, mood=""):
    """Speak. His mood ("feliz", see MOODS) shows as his eyes, which stay SCREEN_SECONDS after he
    stops talking; without one he talks with resting eyes."""
    lang = language()
    if lang == "en":
        text = ENGLISH.get(text, text)  # a fixed line: its English version
    with _speaking, tempfile.NamedTemporaryFile(suffix=".wav") as f:  # answers and touch reactions take turns
        # Google makes his voice while his eyes move to the new face (about 0.3 s saved).
        spoken = text and _voice.submit(voice_file, text, f.name, lang)
        expression = MOODS.get(mood.lower(), expressions.Neutral)
        image = morph(cli, expression)
        if spoken:  # empty when there is nothing to say
            spoken.result()
            # Set before every sentence: his voice went silent mid-session while the robot still
            # reported playing every sound frame, as if his own volume had been reset.
            cli.set_volume(VOLUME)
            with wave.open(f.name) as w:
                length = w.getnframes() / w.getframerate()
            started = time.monotonic()
            cli.play_audio(f.name)
            # A timeout means Cozmo vanished (asleep, off): the error ends the loop and run.sh restarts it.
            cli.wait_for(pycozmo.event.EvtAudioCompleted, timeout=60)
            # A sentence once stopped mid-way (2026-11-23): log when playing ends well before its length.
            played = time.monotonic() - started
            if played < length * 0.9:
                print("(voice cut short: played %.1f s of %.1f s)" % (played, length), flush=True)
        awake()  # the sleep countdown starts once he has finished talking
        if image and expression is not expressions.Neutral:  # starts the countdown once he has finished talking
            show(cli, image, SCREEN_SECONDS, face=_face)
