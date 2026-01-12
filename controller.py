import json
import time
import os
import RPi.GPIO as GPIO
from datetime import datetime

# ---------- GPIO PINS ----------
TRIG = 23
ECHO = 24

SERVO_PIN = 17
CLOSED_DUTY = 5.5
OPEN_DUTY = 9.5

THRESHOLD_CM = 10  # < = occupied

# ---------- FILES ----------
STATUS_FILE = os.path.join(os.path.dirname(__file__), "status.json")
CMD_FILE = os.path.join(os.path.dirname(__file__), "command.json")

GPIO.setmode(GPIO.BCM)
GPIO.setup(TRIG, GPIO.OUT)
GPIO.setup(ECHO, GPIO.IN)
GPIO.setup(SERVO_PIN, GPIO.OUT)

pwm = GPIO.PWM(SERVO_PIN, 50)
pwm.start(0)

def write_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f)
    os.replace(tmp, path)

def read_json(path):
    try:
        with open(path, "r") as f:
            return json.load(f)
    except Exception:
        return None

def set_servo(duty):
    pwm.ChangeDutyCycle(duty)
    time.sleep(0.6)
    pwm.ChangeDutyCycle(0)

def get_distance_cm(timeout=0.02):
    GPIO.output(TRIG, False)
    time.sleep(0.05)

    GPIO.output(TRIG, True)
    time.sleep(0.00001)
    GPIO.output(TRIG, False)

    start = time.time()
    while GPIO.input(ECHO) == 0:
        if time.time() - start > timeout:
            return None
        pulse_start = time.time()

    start = time.time()
    while GPIO.input(ECHO) == 1:
        if time.time() - start > timeout:
            return None
        pulse_end = time.time()

    duration = pulse_end - pulse_start
    dist = duration * 17150
    return round(dist, 2)

def stable_distance(samples=5, delay=0.05):
    vals = []
    for _ in range(samples):
        d = get_distance_cm()
        if d is not None and 2 <= d <= 400:
            vals.append(d)
        time.sleep(delay)
    if not vals:
        return None
    return round(sum(vals) / len(vals), 2)

def init_files():
    if not os.path.exists(CMD_FILE):
        write_json(CMD_FILE, {"open_request": False})
    write_json(STATUS_FILE, {
        "timestamp": datetime.utcnow().isoformat(),
        "distance_cm": None,
        "slot_status": "UNKNOWN",
        "barrier": "CLOSED",
        "last_action": "INIT"
    })

def main():
    init_files()

    barrier_state = "CLOSED"
    set_servo(CLOSED_DUTY)

    while True:
        dist = stable_distance()

        if dist is None:
            slot_status = "UNKNOWN"
            occupied = None
        else:
            occupied = dist < THRESHOLD_CM
            slot_status = "OCCUPIED" if occupied else "FREE"

        # Default behaviour: keep closed unless authorised open request AND slot is FREE
        cmd = read_json(CMD_FILE) or {"open_request": False}
        open_request = bool(cmd.get("open_request", False))

        last_action = "NONE"

        if slot_status == "OCCUPIED":
            if barrier_state != "CLOSED":
                set_servo(CLOSED_DUTY)
                barrier_state = "CLOSED"
                last_action = "CLOSE (occupied)"
            # clear any open request
            if open_request:
                write_json(CMD_FILE, {"open_request": False})

        elif slot_status == "FREE":
            if open_request:
                # open for 4 seconds then close
                set_servo(OPEN_DUTY)
                barrier_state = "OPEN"
                last_action = "OPEN (authorised)"
                time.sleep(4)
                set_servo(CLOSED_DUTY)
                barrier_state = "CLOSED"
                last_action = "CLOSE (auto)"
                write_json(CMD_FILE, {"open_request": False})

        status = {
            "timestamp": datetime.utcnow().isoformat(),
            "distance_cm": dist,
            "slot_status": slot_status,
            "barrier": barrier_state,
            "last_action": last_action
        }
        write_json(STATUS_FILE, status)

        time.sleep(0.4)

try:
    main()
except KeyboardInterrupt:
    pass
finally:
    pwm.stop()
    GPIO.cleanup()
