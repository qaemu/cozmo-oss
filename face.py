"""Cozmo looks for a face with his camera and turns toward it."""
import math
import os
import queue
import time

import cv2
import numpy as np
import pycozmo
from pycozmo.robot import RobotStatusFlag

SEARCH_SECONDS = 4  # how long he looks for a face after hearing his name
# Camera field of view in degrees; tune if he over- or under-turns.
FOV_X, FOV_Y = 58, 44
CENTERED_DEGREES = 5  # close enough: stop correcting
TURN_SPEED = 40  # wheel speed in mm/s while turning in place
# OpenCV's small neural face detector (YuNet, from github.com/opencv/opencv_zoo).
# Unlike the classic one it also finds faces turned to the side, and is faster on the Pi.
MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "face_detection_yunet_2023mar.onnx")
MIN_SCORE = 0.6  # 0..1; lower finds more faces but also things that are not faces
DETECTOR = cv2.FaceDetectorYN.create(MODEL, "", (320, 240), MIN_SCORE)


def find_face(image):
    """Centre of the most certain face as (x, y) fractions from -0.5 to 0.5 of the frame, or None."""
    frame = cv2.cvtColor(np.asarray(image.convert("L")), cv2.COLOR_GRAY2BGR)
    height, width = frame.shape[:2]
    DETECTOR.setInputSize((width, height))
    _, faces = DETECTOR.detect(frame)
    if faces is None:
        return None
    x, y, w, h = max(faces, key=lambda f: f[-1])[:4]
    return (x + w / 2) / width - 0.5, (y + h / 2) / height - 0.5


def turn(cli, degrees):
    """Turn in place by about this many degrees (positive = left), using his own compass."""
    target = cli.pose.rotation.angle_z.radians + math.radians(degrees)
    speed = TURN_SPEED if degrees > 0 else -TURN_SPEED
    cli.drive_wheels(-speed, speed)
    deadline = time.time() + 2
    try:
        while time.time() < deadline:
            # wrap the error to -pi..pi so a turn across +-180 degrees still stops
            error = (target - cli.pose.rotation.angle_z.radians + math.pi) % (2 * math.pi) - math.pi
            if error * speed <= 0:  # reached or passed it
                return
            time.sleep(0.02)
    finally:
        cli.stop_all_motors()


def look_at_face(cli, stop=None, follow=False, seconds=SEARCH_SECONDS):
    """Look for a face for up to `seconds` (or until `stop`, a threading.Event, is set) and turn
    head and body to face it. With follow, keep following it instead of stopping once centred.
    True if found."""
    frames = queue.Queue(maxsize=1)

    def on_frame(_cli, image):
        if frames.empty():  # skip frames while busy, the newest one is what matters
            frames.put(image)

    cli.add_handler(pycozmo.event.EvtNewRawCameraImage, on_frame)
    cli.enable_camera(enable=True, color=False)
    found = False
    try:
        deadline = time.time() + seconds
        while time.time() < deadline and not (stop and stop.is_set()):
            try:
                face = find_face(frames.get(timeout=0.1))  # short: notices "stop" quickly
            except queue.Empty:
                continue
            if face is None:
                continue
            found = True
            dx, dy = -face[0] * FOV_X, -face[1] * FOV_Y  # degrees to turn left and to tilt up
            if abs(dx) < CENTERED_DEGREES and abs(dy) < CENTERED_DEGREES:
                if not follow:
                    break
                continue  # looking at you: keep watching in case you move
            head = cli.head_angle.radians + math.radians(dy)
            cli.set_head_angle(min(max(head, pycozmo.MIN_HEAD_ANGLE.radians), pycozmo.MAX_HEAD_ANGLE.radians))
            # On the charger only the head moves: turning would pull him off it.
            if abs(dx) >= CENTERED_DEGREES and not cli.robot_status & RobotStatusFlag.IS_ON_CHARGER:
                turn(cli, dx)
            (stop.wait if stop else time.sleep)(0.3)  # let the head settle before the next look
            while not frames.empty():  # drop frames taken while moving
                frames.get()
    finally:
        cli.enable_camera(enable=False)
        cli.del_handler(pycozmo.event.EvtNewRawCameraImage, on_frame)
    print("(face found)" if found else "(no face seen)", flush=True)
    return found
