"""Cozmo reacts when he is handled: picked up, dropped, shaken or turned over, or low on battery.
(His lift is not watched: PyCozmo reads its height as 0 mm wherever it is.)
All on the Pi, no tokens: a corny line with a matching face (mood word -> say.MOODS)."""
import collections
import random
import time

import pycozmo
from pycozmo.robot import RobotStatusFlag

from say import say

LOW_BATTERY_VOLTS = 3.6  # about 3.5 is empty; on the charger he reads about 4.6
HOLD_SECONDS = 0.5  # a state must last this long to count, so a quick wobble is ignored
SHAKE_FORCE = 4000  # mm/s2 away from gravity that counts as a jolt
SHAKE_JOLTS = 3  # jolts within a second that count as shaking
INSTANT = ("falling", "shaken")  # react at once, even right after another reaction
COOLDOWN_SECONDS = 4  # at most one reaction this often, or a long handling becomes a speech

LINES = {
    "picked up": ("sorprendido", ["¡Bajame!"]),
    "falling": ("horrorizado", ["¡Aaaah!", "¡Me caigo!"]),
    "upside down": ("preocupado", ["¡Dame vuelta!", "Así veo todo al revés."]),
    "shaken": ("mareado", ["Me mareo."]),
    "low battery": ("cansado", ["Tengo poca batería, llevame al cargador.", "Me estoy quedando sin pilas..."]),
}


def touch_lines():
    """Every line he may say when handled."""
    return tuple(line for _, lines in LINES.values() for line in lines)


def states(cli, jolts):
    """Which handled-states hold right now."""
    flags, accel = cli.robot_status, cli.accel
    gravity = (accel.x ** 2 + accel.y ** 2 + accel.z ** 2) ** 0.5
    return {
        # Shaking: several jolts well above or below gravity (9,810 mm/s2) within a second.
        "shaken": len(jolts) >= SHAKE_JOLTS,
        "picked up": bool(flags & RobotStatusFlag.IS_PICKED_UP),
        "falling": bool(flags & RobotStatusFlag.IS_FALLING),
        # Flat, gravity pulls straight down through him (z); upside down it points the other way.
        "upside down": gravity > 0 and accel.z < -0.6 * gravity,
        "low battery": 0 < cli.battery_voltage < LOW_BATTERY_VOLTS and not flags & RobotStatusFlag.IS_ON_CHARGER,
    }


def react(cli):
    """Watch his sensors ten times a second; react once each time a state starts."""
    since, done, last, jolts = {}, set(), 0.0, collections.deque()
    time.sleep(1)  # let his first sensor report arrive
    a = cli.accel
    print("(sensors: gravity x %.0f y %.0f z %.0f, battery %.2f V)" % (a.x, a.y, a.z, cli.battery_voltage), flush=True)
    while cli.conn.is_alive():
        time.sleep(0.1)
        now = time.monotonic()
        a = cli.accel
        if abs((a.x ** 2 + a.y ** 2 + a.z ** 2) ** 0.5 - 9810) > SHAKE_FORCE:
            jolts.append(now)
        while jolts and now - jolts[0] > 1:
            jolts.popleft()
        for name, on in states(cli, jolts).items():
            if not on:
                since.pop(name, None)
                if name != "low battery" or cli.robot_status & RobotStatusFlag.IS_CHARGING:
                    done.discard(name)  # low battery is said once, until he is charged again
                continue
            since.setdefault(name, now)
            if name in done or now - since[name] < (0 if name in INSTANT else HOLD_SECONDS) or (now - last < COOLDOWN_SECONDS and name not in INSTANT):
                continue
            done.add(name)
            last = now
            mood, lines = LINES[name]
            print(time.strftime("%H:%M:%S"), "(%s)" % name, flush=True)
            try:
                say(cli, random.choice(lines), mood)
            except pycozmo.exception.Timeout:
                return  # he vanished; the main loop reconnects and starts a new watcher
