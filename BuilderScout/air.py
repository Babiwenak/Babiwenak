"""One-shot local capture, analysis and calibrated deployment for a test device."""

import argparse
import json
import subprocess
import time
from contextlib import closing
from pathlib import Path

import app
import model
import vision


def adb(port, *args):
    if not port or not 1 <= port <= 65535:
        raise ValueError("Specify a connected local ADB port.")
    return subprocess.check_output(
        ["adb", "-s", f"127.0.0.1:{port}", *map(str, args)], timeout=10
    )


def capture(path, port):
    if path.exists():
        raise ValueError("Choose a new screenshot filename.")
    if port:
        data = adb(port, "exec-out", "screencap", "-p")
        vision.decode(data)
        path.write_bytes(data)
    else:
        subprocess.run(["screencapture", "-i", "-x", str(path.resolve())], check=True)


def analyze(path, n):
    im = vision.decode(path.read_bytes())
    with closing(app.db()) as c:
        points = vision.locate(im, c.execute("select * from patches"))
        if not points:
            raise ValueError("No matches. Teach markers in the app at this zoom first.")
        plan = model.rank(points, n, history=app.history(c))[0]
    return dict(**plan, points=points, units=model.UNITS)


def sequence(plan, cal):
    army = plan["army"]
    if (
        plan["units"] != model.UNITS
        or plan["lane"] not in model.EDGES
        or army not in list(model.armies(sum(army), [True] * 4))
    ):
        raise ValueError("Invalid plan.")
    # Tank first, then break walls, add ranged support and finish with air.
    units = [model.UNITS[i] for i in [1, 3, 2, 0] for _ in range(army[i])]
    if len(cal["slots"]) != len(units):
        raise ValueError("Calibrate one slot per camp.")
    taps = []
    for slot, unit in zip(cal["slots"], units):
        taps.extend([slot["switch"], cal["picker"][unit]])
    for i, slot in enumerate(cal["slots"]):
        taps.extend([slot["select"], cal["drops"][plan["lane"]][i]])
    w, h = cal["size"]
    for x, y in taps:
        if type(x) is not int or type(y) is not int or not (0 <= x < w and 0 <= y < h):
            raise ValueError("Invalid tap coordinates.")
    return taps


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int)
    p.add_argument("--capture", type=Path)
    p.add_argument("--analyze", type=Path)
    p.add_argument("--camps", type=int, default=6)
    p.add_argument("--plan", type=Path)
    p.add_argument("--calibration", type=Path)
    p.add_argument("--execute", action="store_true")
    a = p.parse_args()
    if a.capture:
        capture(a.capture, a.port)
    if a.analyze:
        print(json.dumps(analyze(a.analyze, a.camps), indent=2))
    if a.plan and a.calibration:
        plan = json.loads(a.plan.read_text())
        cal = json.loads(a.calibration.read_text())
        taps = sequence(plan, cal)
        print("Proposed taps", taps)
        if a.execute:
            if (
                input(
                    "Use only on a permitted test screen. Type APPLY to send taps once: "
                )
                != "APPLY"
            ):
                return
            screen = vision.decode(adb(a.port, "exec-out", "screencap", "-p"))
            if list(screen.shape[:2][::-1]) != cal["size"]:
                raise ValueError("Screen size changed.")
            for x, y in taps:
                adb(a.port, "shell", "input", "tap", x, y)
                time.sleep(0.35)
    elif a.execute or a.plan or a.calibration:
        p.error("Supply --plan and --calibration together.")
    elif not a.capture and not a.analyze:
        p.print_help()


if __name__ == "__main__":
    main()
