#!/usr/bin/env python3
"""Sends a question to Groq (GPT-OSS 120B; GPT-OSS 20B for web searches) and returns what Cozmo says and shows."""
import collections
import concurrent.futures
import http.client
import json
import os
import re
import time

# Cozmo's personality and rules (persona.md) and what he was told to remember (memory.txt).
BRAIN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "brain")
# Normal answers: GPT-OSS 120B, low effort. Tested 2026-11-23 against Qwen 3.8 27B (odd lines like
# "ya no podés caminar por el escritorio", even at low temperature) and GPT-OSS 20B (echoed "te odio"):
# the only one whose answers all made sense, at the same ~0.8 s and ~800 tokens.
MODEL = {"model": "openai/gpt-oss-120b", "reasoning_effort": "low", "include_reasoning": False}
# Web searches: only GPT-OSS models can use Groq's browser search.
SEARCH_MODEL = {"model": "openai/gpt-oss-20b", "reasoning_effort": "low", "include_reasoning": False}
MAX_TOKENS = 400  # its hidden thinking counts too; a one- or two-sentence answer needs far less
KEY_FILE = os.path.expanduser("~/.groq_key")  # the user's Groq API key, saved there by the user
TIMEOUT = 20  # seconds
MAX_WAIT_SECONDS = 20  # waits up to this long when Groq's per-minute token cap is reached


EMOJI = r"[\U0001F000-\U0001FAFF\u2300-\u23FF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D]"


def clean(texts):
    """Join the model's text parts into one reply."""
    # dict.fromkeys drops repeated sentences; Cozmo once said one answer twice.
    # Joined by line breaks, so separate parts never run into one another.
    text = "\n".join(dict.fromkeys(t.strip() for t in texts))
    # Models sneak in markdown, search citations ("【1†L12-L15】") and emoji; they would be read
    # aloud or are not wanted. Qwen may also show its thinking between <think> tags.
    return re.sub(r"(?s)<think>.*?</think>|[*_`#]|【[^】]*】|" + EMOJI, "", text).strip()




def split_reply(reply):
    """Split "words [mood]" into (words to say, mood). The mood is never read aloud."""
    found = re.search(r"\[\s*([^\]]+?)\s*\]\s*\.?\s*$", reply)
    if not found:
        return " ".join(reply.split()), ""
    return " ".join(reply[:found.start()].split()), found.group(1).lower()


# Internet: when the question says "internet" or "google", or when the model answers "BUSCAR: words"
# because it lacks the facts (news, weather, prices, sunset...), the question is asked again with
# Groq's built-in browser search turned on: real search results, about 3 s and 3,000-5,000 tokens.
# (Google News headlines fetched by the Pi were cheaper but often useless: gold "45 euros a kilo".)
WEB_WORDS = ("internet", "google")
SEARCH = re.compile(r"^\W*BUSCAR\W*(.+)", re.I | re.S)  # the model asking for a search
SEARCH_PERSONA = ("Sos Cozmo, un robotito argentino. Respondé en una sola frase corta, con vos: el dato que "
                  "te preguntaron, redondeado, sin fechas, decimales ni términos técnicos (\"Unos tres mil setecientos "
                  "dólares la onza.\"). Palabras reales, sin símbolos. Si no lo encontrás, decí que no lo encontraste.")
SEARCH_PERSONA_EN = ("You are Cozmo, a little Argentine robot. Answer in one short English sentence: the fact asked, "
                     "rounded, with no dates, decimals or technical terms (\"About three thousand seven hundred dollars "
                     "an ounce.\"). Real words, no symbols. If you can't find it, say you couldn't find it.")


# Lines he always says word for word: recorded once (say.record_lines), so they play at once.
REMEMBERED = "Listo, me lo acuerdo."
FORGOT = "Listo, me olvidé de todo."
NO_TOKENS = "Me quedé sin tokens."
BROKEN = "Perdón, mi cerebro no responde."
NOT_FOUND = "No lo pude encontrar."
NOTHING = "No sé qué decir."
FIXED_LINES = (REMEMBERED, FORGOT, NO_TOKENS, BROKEN, NOT_FOUND, NOTHING)


def heard_first(text):
    """The recognizer's best guess, without the "[day date, time]" prefix or the other guesses."""
    return text.split("]", 1)[-1].split("|")[0].strip()


def wants_web(text):
    """Only when the best guess mentions the internet or Google: a far-fetched alternative guess
    once set off a 16,000-token search nobody asked for."""
    return any(word in heard_first(text).lower() for word in WEB_WORDS)


class OutOfTokens(Exception):
    """Groq's free daily or per-minute allowance is used up."""


HOST, PATH = "api.groq.com", "/openai/v1/chat/completions"
_opener = concurrent.futures.ThreadPoolExecutor(1)
_connection = None  # future of a Groq connection opened when he heard his name
_opened_at = 0.0
FRESH_SECONDS = 30  # a waiting connection older than this is replaced: Groq closes idle ones


def connect():
    connection = http.client.HTTPSConnection(HOST, timeout=TIMEOUT)
    connection.connect()  # the secure handshake: about 0.2-0.3 s from the Pi
    return connection


def prepare():
    """Open the connection to Groq now (he calls this on hearing his name), while the question is
    still being spoken. Kept open between questions instead, Groq would close it when idle."""
    global _connection, _opened_at
    if _connection is not None and time.time() - _opened_at > FRESH_SECONDS:
        _connection.add_done_callback(lambda f: f.exception() or f.result().close())  # Groq dropped it by now
        _connection = None
    if _connection is None:
        _connection, _opened_at = _opener.submit(connect), time.time()


def post(body, headers):
    """Send the request on the prepared connection, or a new one; (status, body bytes)."""
    global _connection
    future, _connection = _connection, None
    try:
        connection = future.result() if future else connect()
    except OSError as e:
        print("(early Groq connection failed: %r)" % e, flush=True)
        connection = connect()
    try:
        return send(connection, body, headers)
    except (http.client.RemoteDisconnected, ConnectionError) as e:
        # A connection that waited too long (an answer that needed no model, a wake with no
        # question): Groq had closed it. Once more on a new one.
        print("(Groq connection was closed: %r; reconnecting)" % e, flush=True)
        return send(connect(), body, headers)


def send(connection, body, headers):
    """One request on this connection, which is then closed; (status, body bytes)."""
    try:
        connection.request("POST", PATH, body, headers)
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


def ask(text, lang="es"):
    """Ask GPT-OSS 120B on Groq. If it answers "BUSCAR: words" (it lacks the facts), ask again with
    web search on; the connection for that second call is opened while the first one thinks."""
    global _connection
    if wants_web(text):
        return searched(model(text, search=True, lang=lang))
    spare = _opener.submit(connect)
    reply = model(text, lang=lang)
    if not SEARCH.match(reply):
        spare.add_done_callback(lambda f: f.exception() or f.result().close())  # not needed
        return reply
    print("(looking it up: %s)" % SEARCH.match(reply).group(1).split("\n")[0].strip(), flush=True)
    _connection = spare
    return searched(model(text, search=True, lang=lang))


def searched(reply):
    """Asking to search again means the search had nothing: never read the request aloud."""
    return NOT_FOUND if SEARCH.match(reply) else reply


def model(text, search=False, lang="es"):
    """One request to GPT-OSS 20B on Groq; with search, it may use Groq's browser search.
    Adds its time and tokens to TIMES."""
    with open(os.path.join(BRAIN_DIR, "persona.md")) as f:
        persona = f.read()
    with open(KEY_FILE) as f:
        key = f.read().strip()
    if search:
        # Every search step re-reads the instructions, so a short version saves about 1,000 tokens.
        persona, text = (SEARCH_PERSONA_EN, text + "\n(Search the web and answer with what you find.)") if lang == "en" \
            else (SEARCH_PERSONA, text + "\n(Buscalo en la web y respondé con lo que encuentres.)")
    elif lang == "en":
        text += "\n(Answer in English.)"  # the Spanish persona otherwise pulls some answers into Spanish
    body = {**(SEARCH_MODEL if search else MODEL), "max_completion_tokens": MAX_TOKENS,
            "messages": [{"role": "system", "content": persona}] + ([] if search else recent_talk())
                        + [{"role": "user", "content": text}]}
    if search:
        body["tools"] = [{"type": "browser_search"}]
    headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json",
               "User-Agent": "cozmo"}  # Groq's firewall turns away Python's default name
    TIMES.setdefault("sent", time.time())
    status, raw = post(json.dumps(body).encode(), headers)
    # The free tier also caps tokens per minute (8,000), and one web search uses about 5,000:
    # when Groq says to try again in a few seconds, wait and retry once instead of giving up.
    waited = 0.0
    while status == 429:
        wait = re.search(rb"try again in ([\d.]+)(m?s)", raw)
        seconds = wait and float(wait.group(1)) / (1000 if wait.group(2) == b"ms" else 1) + 0.2
        if not seconds or waited + seconds > MAX_WAIT_SECONDS:
            break  # the daily allowance, or too long a wait
        print("(groq busy: waiting %.1f s)" % seconds, flush=True)
        time.sleep(seconds)
        waited += seconds
        status, raw = post(json.dumps(body).encode(), headers)
    if status == 429:
        raise OutOfTokens(raw.decode(errors="replace")[:300])
    if status == 400 and not search and b"tool_use_failed" in raw:
        return "BUSCAR: " + text  # it tried to search on its own: same as asking for a search
    if status != 200:
        raise OSError("Groq said %d: %s" % (status, raw.decode(errors="replace")[:300]))
    reply = json.loads(raw)
    TIMES["done"] = time.time()
    usage = reply.get("usage", {})
    TIMES["model"] = TIMES.get("model", 0.0) + usage.get("total_time", 0.0)  # Groq's own time, queue included
    TIMES["tokens"] = TIMES.get("tokens", 0) + usage.get("total_tokens", 0)
    return clean([reply["choices"][0]["message"].get("content") or ""])


UNITS = "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis diecisiete dieciocho diecinueve veinte veintiuno veintidós veintitrés veinticuatro veinticinco veintiséis veintisiete veintiocho veintinueve".split()
TENS = {3: "treinta", 4: "cuarenta", 5: "cincuenta"}


def number_words(n):
    """0..59 in Spanish words."""
    return UNITS[n] if n < 30 else TENS[n // 10] + ("" if n % 10 == 0 else " y " + UNITS[n % 10])


def spoken_time(hour, minute, lang="es"):
    """The time as said aloud: "es la una y veintidós de la tarde", or "it's 1:22 PM" in English
    (Google's English voice reads that right). Done here, not by the model: GPT-OSS said
    "son las una" and 15:45 as "las cuatro y cuarto", even when given the words."""
    twelve = hour % 12 or 12
    if lang == "en":
        return "it's %d:%02d %s" % (twelve, minute, "AM" if hour < 12 else "PM")
    start = "es la una" if twelve == 1 else "son las " + number_words(twelve)
    rest = {0: " en punto", 15: " y cuarto", 30: " y media"}.get(minute, " y " + number_words(minute))
    part = "de la madrugada" if hour < 6 else "de la mañana" if hour < 12 else "del mediodía" if hour < 13 \
        else "de la tarde" if hour < 20 else "de la noche"
    return "%s%s %s" % (start, rest, part)


# Only the bare question: "a qué hora juega River" or "qué hora es en Japón" go to the model.
TIME_QUESTION = re.compile(r"^\W*(?:(?:a|ah|y|che)[\s,]+)?qu[eé]\s+hora\s+(?:es|son)\W*$"
                           r"|^\W*(?:what\s+time\s+is\s+it|what(?:'s|\s+is)\s+the\s+time)\W*$", re.I)


def time_answer(text, lang="es"):
    """ "¿Qué hora es?" answered here, always right and with no model call. A reply, or None."""
    if not TIME_QUESTION.match(heard_first(text)):
        return None
    now = time.localtime()
    said = spoken_time(now.tm_hour, now.tm_min, lang)
    return said[0].upper() + said[1:] + ".", ""


# What he has been told to remember, one note per line. Saving and forgetting are done here,
# without the model; the notes ride along with every question, a few tokens each, so they are capped.
MEMORY = os.path.join(BRAIN_DIR, "memory.txt")
MAX_NOTES = 15
REMEMBER = re.compile(r"^(?:acordate|acuérdate|acuerdate|recordá|recorda|recuerda)\b(?:\s+de)?(?:\s+que)?\s+(.+)"
                      r"|^remember\b(?:\s+that)?\s+(.+)", re.I)
FORGET = re.compile(r"^(?:olvidate|olvídate|olvida)\b.*\btodo\b|^forget\b.*\beverything\b", re.I)


def notes():
    try:
        with open(MEMORY) as f:
            return [line.strip() for line in f if line.strip()]
    except FileNotFoundError:
        return []


def memory_command(text):
    """Handle "acordate que ..." and "olvidate de todo" without the model. A reply, or None."""
    heard = heard_first(text)
    if FORGET.match(heard):
        if os.path.exists(MEMORY):
            os.remove(MEMORY)
        return FORGOT, "neutral"
    found = REMEMBER.match(heard)
    if found:
        kept = (notes() + [(found.group(1) or found.group(2)).rstrip(".")])[-MAX_NOTES:]  # the oldest note goes first
        with open(MEMORY, "w") as f:
            f.write("\n".join(kept) + "\n")
        return REMEMBERED, "feliz"
    return None


# The last few exchanges, so he can react like a person (hold a grudge, accept an apology, follow up).
TALK_TURNS = 4  # exchanges kept
TALK_MINUTES = 10  # older ones are forgotten
_talk = collections.deque(maxlen=TALK_TURNS)  # (time, question words, his answer)


def recent_talk():
    """The recent exchanges as chat messages (a few dozen tokens each)."""
    now = time.time()
    messages = []
    for when, question, reply in _talk:
        if now - when < TALK_MINUTES * 60:
            messages += [{"role": "user", "content": question}, {"role": "assistant", "content": reply}]
    return messages


TIMES = {}  # the last question: clock times "sent" and "done", Groq's own "model" seconds, "tokens"


def answer(text, lang="es"):
    """Ask Groq. Returns (words to say, mood word or ""): always something to say. lang ("es" or
    "en") is the question's language; the model answers in it on its own."""
    TIMES.clear()
    command = memory_command(text) or time_answer(text, lang)
    if command:
        return command
    remembered = notes()
    if remembered:
        text += "\n[Notas: " + "; ".join(remembered) + "]"
    try:
        reply = ask(text, lang)
    except OutOfTokens as e:
        print("groq: out of free allowance:", e, flush=True)
        return NO_TOKENS, ""
    except (OSError, http.client.HTTPException, ValueError, KeyError, IndexError) as e:  # OSError: network errors, timeouts
        print("groq failed:", repr(e)[-500:], flush=True)
        return BROKEN, ""
    speech, mood = split_reply(reply)
    _talk.append((time.time(), heard_first(text), "%s [%s]" % (speech, mood) if mood else speech))
    return speech or NOTHING, mood


assert clean(["**hi**"]) == "hi"
assert wants_web("[lunes] buscá en Google el clima") and wants_web("qué dice internet | x") and not wants_web("[l] qué hora es | internet")
assert clean(["hi", "hi", "yo"]) == "hi\nyo"
assert split_reply("París, sobre el Sena. [feliz]") == ("París, sobre el Sena.", "feliz")
assert split_reply("Hola") == ("Hola", "")
assert clean(["Sí 😀"]) == "Sí"

assert REMEMBER.match("Acordate que me llamo Ana").group(1) == "me llamo Ana"
assert REMEMBER.match("Remember that my name is Ana").group(2) == "my name is Ana"
assert FORGET.match("forget everything") and not REMEMBER.match("do you remember me")
assert REMEMBER.match("acordate de comprar pan").group(1) == "comprar pan"
assert not REMEMBER.match("te acordás de mí") and FORGET.match("olvidate de todo") and not FORGET.match("olvidate de eso")

assert spoken_time(13, 22) == "es la una y veintidós de la tarde"
assert spoken_time(15, 45) == "son las tres y cuarenta y cinco de la tarde"
assert spoken_time(0, 0) == "son las doce en punto de la madrugada"
assert spoken_time(21, 30) == "son las nueve y media de la noche"
assert spoken_time(13, 5, "en") == "it's 1:05 PM" and spoken_time(0, 0, "en") == "it's 12:00 AM"
assert TIME_QUESTION.match("What time is it?") and TIME_QUESTION.match("what's the time") and not TIME_QUESTION.match("what time is it in Japan")
assert TIME_QUESTION.match("qué hora es") and TIME_QUESTION.match("A qué hora es?") and TIME_QUESTION.match("che, qué hora son")
assert not TIME_QUESTION.match("a qué hora juega River") and not TIME_QUESTION.match("qué hora es en Japón")
assert SEARCH.match("BUSCAR: atardecer hoy Buenos Aires").group(1) == "atardecer hoy Buenos Aires"
assert not SEARCH.match("París, sobre el Sena.")
assert clean(["Anochece a las **7:42 p.m.** 【1†L12-L15】"]) == "Anochece a las 7:42 p.m."
