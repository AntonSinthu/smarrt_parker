import json
import os
import time
from datetime import datetime

BASE_DIR = os.path.dirname(__file__)
STATUS_FILE = os.path.join(BASE_DIR, "status.json")
CMD_FILE = os.path.join(BASE_DIR, "command.json")

THRESHOLD_CM = 10

def write_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f)
    os.replace(tmp, path)

def read_json(path, default):
    try:
        with open(path, "r") as f:
            return json.load(f)
    except Exception:
        return default

def main():
    # init files
    if not os.path.exists(CMD_FILE):
        write_json(CMD_FILE, {"open_request": False})

    barrier = "CLOSED"
    last_action = "INIT"

    # Fake distance pattern (far -> near -> far)
    pattern = [120, 80, 40, 20, 12, 9, 7, 6, 8, 12, 20, 40, 80, 120]
    i = 0

    while True:
        dist = float(pattern[i])
        i = (i + 1) % len(pattern)

        slot_status = "OCCUPIED" if dist < THRESHOLD_CM else "FREE"

        cmd = read_json(CMD_FILE, {"open_request": False})
        open_request = bool(cmd.get("open_request", False))

        if slot_status == "OCCUPIED":
            barrier = "CLOSED"
            last_action = "CLOSE (occupied)"
            if open_request:
                write_json(CMD_FILE, {"open_request": False})

        elif slot_status == "FREE":
            if open_request:
                barrier = "OPEN"
                last_action = "OPEN (authorised)"
                # keep open 3 cycles
                for _ in range(3):
                    write_json(STATUS_FILE, {
                        "timestamp": datetime.utcnow().isoformat(),
                        "distance_cm": dist,
                        "slot_status": slot_status,
                        "barrier": barrier,
                        "last_action": last_action
                    })
                    time.sleep(1)
                barrier = "CLOSED"
                last_action = "CLOSE (auto)"
                write_json(CMD_FILE, {"open_request": False})
            else:
                last_action = "NONE"

        write_json(STATUS_FILE, {
            "timestamp": datetime.utcnow().isoformat(),
            "distance_cm": dist,
            "slot_status": slot_status,
            "barrier": barrier,
            "last_action": last_action
        })

        time.sleep(1)

if __name__ == "__main__":
    main()

