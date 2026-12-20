"""Bounded preview sampling and user-trained image patch matching."""

from functools import lru_cache
from urllib.parse import urlparse
from urllib.request import urlopen

import cv2 as cv
import numpy as np

from discover import ID, read_page

cv.setNumThreads(1)


def decode(data):
    im = cv.imdecode(np.frombuffer(data, np.uint8), cv.IMREAD_COLOR)
    if im is None:
        raise ValueError("Could not read frame.")
    return im


@lru_cache(maxsize=6)
def sheet(url):
    if urlparse(url).scheme != "https" or urlparse(url).hostname not in {
        "i.ytimg.com",
        "i9.ytimg.com",
    }:
        raise ValueError("Unsupported preview host.")
    with urlopen(url, timeout=12) as f:
        return decode(f.read(4_000_000))


@lru_cache(maxsize=16)
def spec(vid):
    if not ID.fullmatch(vid):
        raise ValueError("Invalid video ID.")
    p = read_page("https://www.youtube.com/watch?v=" + vid, "ytInitialPlayerResponse =")
    items = (
        p.get("storyboards", {})
        .get("playerStoryboardSpecRenderer", {})
        .get("spec", "")
        .split("|")
    )
    if len(items) < 2:
        raise ValueError("No preview available. Use a local recording.")
    return items


def preview(vid, t):
    items = spec(vid)
    level = len(items) - 2
    parts = items[-1].split("#")
    w, h, count, cols, rows, step = map(int, parts[:6])
    if not step:
        raise ValueError("No timed previews available.")
    i = min(count - 1, max(0, int(t * 1000 / step)))
    page, pos = divmod(i, cols * rows)
    url = (
        items[0]
        .replace("$L", str(level))
        .replace("$N", parts[6])
        .replace("$M", str(page))
        + "&sigh="
        + parts[7]
    )
    im = sheet(url)
    y, x = divmod(pos, cols)
    crop = im[y * h : (y + 1) * h, x * w : (x + 1) * w]
    if crop.shape[:2] != (h, w):
        raise ValueError("Incomplete preview.")
    return crop, i * step / 1000


def gray(img):
    return cv.cvtColor(cv.resize(img, (640, 360)), cv.COLOR_BGR2GRAY)


def patches(img, points):
    a = gray(img)
    for kind, x, y in points:
        i, j = round(640 * x), round(360 * y)
        if 14 <= i <= 626 and 14 <= j <= 346:
            p = a[j - 14 : j + 14, i - 14 : i + 14]
            if p.std() > 10:
                yield kind, p.tobytes()


def locate(img, templates):
    a = gray(img)
    found = []
    for kind, data in templates:
        template = np.frombuffer(data, np.uint8).reshape(28, 28)
        mat = cv.matchTemplate(a, template, cv.TM_CCOEFF_NORMED)
        maxima = (mat > 0.83) & (mat == cv.dilate(mat, np.ones((17, 17), np.uint8)))
        for j, i in np.argwhere(maxima)[:60]:
            found.append((float(mat[j, i]), kind, int(i) + 14, int(j) + 14))
    pts = []
    for _, k, x, y in sorted(found, reverse=True):
        if all((x - i) ** 2 + (y - j) ** 2 > 20**2 for _, i, j in pts):
            pts.append([k, x, y])
        if len(pts) >= 60:
            break
    return [[k, x / 640, y / 360] for k, x, y in pts]


def samples(vid):
    """Find likely green stage-one frames with a visible, colorful troop strip."""
    items = spec(vid)
    level = 1
    if len(items) <= level + 1:
        raise ValueError("No timed previews.")
    parts = items[level + 1].split("#")
    w, h, count, cols, rows, step = map(int, parts[:6])
    if not step:
        raise ValueError("No timed previews.")

    for i in range(min(count, 1000)):
        page, pos = divmod(i, cols * rows)
        url = (
            items[0]
            .replace("$L", str(level))
            .replace("$N", parts[6])
            .replace("$M", str(page))
            + "&sigh="
            + parts[7]
        )
        y, x = divmod(pos, cols)
        im = sheet(url)[y * h : (y + 1) * h, x * w : (x + 1) * w]
        if im.shape[:2] != (h, w):
            continue
        yield im, i * step / 1000


def scan(vid):
    from hud import confidence

    scores = []
    for im, t in samples(vid):
        h, w = im.shape[:2]
        hsv = cv.cvtColor(im, cv.COLOR_BGR2HSV)
        hue, s, v = cv.split(hsv)
        grass = np.mean((hue > 35) & (hue < 90) & (s > 40) & (v > 45))
        bar = s[int(h * 0.8) :, int(w * 0.22) : int(w * 0.78)]
        color = np.mean(bar > 100)
        if grass > 0.09 and color > 0.16:
            prob = confidence(im)
            if prob >= 0.5:
                scores.append((float(prob + 0.3 * min(grass, 0.38) + color * 0.15), t))
    picks = []
    for _, t in sorted(scores, reverse=True):
        if all(abs(t - other) >= 85 for other in picks):
            picks.append(t)
        if len(picks) == 12:
            break
    return sorted(picks)
