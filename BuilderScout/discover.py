"""Collect public YouTube links and chapter cues. No credentials or media files."""

import argparse
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

HOME = Path.home() / ".builderscout"
FEED = HOME / "queue.json"
ID = re.compile(r"[\w-]{11}", re.ASCII)
TOPIC = re.compile(r"builder\s*(?:base|hall)|\bbh\s*(?:[4-9]|10)\b", re.IGNORECASE)
ATTACK = re.compile(
    r"attack|strateg|serang|replay|6.star|army|armies|push", re.IGNORECASE
)
TROOPS = {
    "Baby Dragon": r"baby\s*dragon",
    "Power P.E.K.K.A": r"p\.?e\.?k\.?k\.?a",
    "Cannon Cart": r"cannon\s*cart",
    "Bomber": r"\bbombers?\b",
    "Hog Glider": r"hog\s*glider",
    "Night Witch": r"night\s*witch",
    "Drop Ship": r"drop\s*ship",
    "Beta Minion": r"minion",
    "Boxer Giant": r"giant",
    "Sneaky Archer": r"archer",
}


def read_page(url, marker):
    with urllib.request.urlopen(url, timeout=15) as response:
        page = response.read(8_000_000).decode("utf8", "replace")
    if marker not in page:
        raise ValueError("YouTube page format changed or access requires consent.")
    return json.JSONDecoder().raw_decode(page.split(marker, 1)[1].lstrip())[0]


def tags(title):
    return [
        name for name, pat in TROOPS.items() if re.search(pat, title, re.IGNORECASE)
    ]


def videos(node):
    if isinstance(node, list):
        for elem in node:
            yield from videos(elem)
    elif isinstance(node, dict):
        v = node.get("videoRenderer")
        if v:
            title = "".join(
                r.get("text", "") for r in v.get("title", {}).get("runs", [])
            ).strip()
            vid = v.get("videoId", "")
            if ID.fullmatch(vid) and TOPIC.search(title) and ATTACK.search(title):
                yield {"id": vid, "title": title, "units": tags(title), "chapters": []}
        else:
            for elem in node.values():
                yield from videos(elem)


def chapters(desc):
    result = []
    for line in desc.splitlines():
        match = re.match(r"^\s*(\d{1,2}:\d\d(?::\d\d)?)\s*[-–:|]?\s*(.+)", line)
        if not match:
            continue
        seconds = 0
        for x in match[1].split(":"):
            seconds = seconds * 60 + int(x)
        result.append({"t": seconds, "label": match[2][:120], "units": tags(match[2])})
    return result[:40]


def queue():
    return json.loads(
        (FEED if FEED.exists() else Path(__file__).with_name("seeds.json")).read_text()
    )


def refresh(query, details=0, scans=0):
    data = read_page(
        "https://www.youtube.com/results?"
        + urllib.parse.urlencode({"search_query": query}),
        "var ytInitialData =",
    )
    hits = {v["id"]: v for v in videos(data)}
    if not hits:
        raise ValueError("No relevant results. Kept the previous queue.")
    prior = {v["id"]: v for v in queue()}
    for key, v in hits.items():
        if key in prior:
            v.update(prior[key])
        if details and not v["chapters"]:
            details -= 1
            try:
                p = read_page(
                    "https://www.youtube.com/watch?v=" + key,
                    "ytInitialPlayerResponse =",
                )
                v["chapters"] = chapters(p["videoDetails"]["shortDescription"])
            except (OSError, ValueError, KeyError) as err:
                print("Skipped chapters", key, err)
    items = sorted((hits | prior).values(), key=lambda v: not v.get("priority", False))[
        :500
    ]
    if scans:
        import vision

        for video in items:
            if scans <= 0:
                break
            if "picks" in video:
                continue
            scans -= 1
            try:
                video["picks"] = vision.scan(video["id"])
            except (OSError, ValueError, KeyError) as err:
                print("Skipped video", video["id"], err)
    HOME.mkdir(exist_ok=True)
    temp = FEED.with_suffix(".tmp")
    temp.write_text(json.dumps(items, ensure_ascii=False, indent=2))
    temp.replace(FEED)
    return len(hits), len(items)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "--query", default="clash of clans builder base BH10 attack strategy"
    )
    p.add_argument("--chapters", type=int, default=3)
    p.add_argument(
        "--scan", type=int, default=0, help="How many unscanned videos to check per run"
    )
    p.add_argument("--daily", action="store_true")
    a = p.parse_args()
    while True:
        try:
            print(
                "%d matches, %d in queue"
                % refresh(a.query, max(0, a.chapters), max(0, a.scan)),
                flush=True,
            )
        except (OSError, ValueError) as e:
            if not a.daily:
                raise SystemExit(str(e))
            print(e, flush=True)
        if not a.daily:
            break
        time.sleep(86400)
