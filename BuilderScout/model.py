"""Stage-one planning. All coordinates are fractions of the scouting frame."""

from heapq import nsmallest
from itertools import product
from math import exp

UNITS = ["Baby Dragon", "Power P.E.K.K.A", "Cannon Cart", "Bomber"]
KINDS = ["Air", "Ground", "Both", "Wall"]
EDGES = {
    "NW": (0.26, 0.265),
    "NE": (0.74, 0.265),
    "SE": (0.74, 0.68),
    "SW": (0.26, 0.68),
}
DEMOS = [
    [
        ["Air", 0.34, 0.44],
        ["Air", 0.51, 0.30],
        ["Air", 0.67, 0.45],
        ["Air", 0.54, 0.55],
        ["Both", 0.59, 0.42],
        ["Ground", 0.47, 0.39],
        ["Wall", 0.41, 0.53],
        ["Wall", 0.56, 0.63],
    ],
    [
        ["Ground", 0.33, 0.48],
        ["Ground", 0.51, 0.32],
        ["Ground", 0.58, 0.48],
        ["Ground", 0.65, 0.47],
        ["Both", 0.42, 0.55],
        ["Air", 0.62, 0.36],
        ["Wall", 0.45, 0.41],
        ["Wall", 0.49, 0.54],
        ["Wall", 0.57, 0.58],
    ],
    [
        ["Air", 0.33, 0.40],
        ["Air", 0.56, 0.33],
        ["Ground", 0.52, 0.51],
        ["Ground", 0.53, 0.63],
        ["Both", 0.39, 0.56],
        ["Wall", 0.47, 0.4],
        ["Wall", 0.59, 0.45],
    ],
]


def validate(points):
    if not isinstance(points, list) or not 1 <= len(points) <= 80:
        raise ValueError("Mark at least one defense.")
    for k, x, y in points:
        if k not in KINDS or not (0 <= x <= 1 and 0 <= y <= 1):
            raise ValueError("Check map markers.")
    if all(p[0] == "Wall" for p in points):
        raise ValueError("Mark a defense too.")


def features(points):
    """Counts, centrality and smooth exposure at each of four approach lanes."""
    validate(points)
    f = []
    for kind in KINDS:
        ps = [(x, y) for k, x, y in points if k == kind]
        f.append(len(ps))
        for a, b in [(0.5, 0.47), *EDGES.values()]:
            f.append(sum(exp(-12 * ((x - a) ** 2 + (y - b) ** 2)) for x, y in ps))
    return f


def armies(n, allowed):
    if type(n) is not int or not 1 <= n <= 6 or len(allowed) != 4:
        raise ValueError("Choose 1 to 6 camps.")
    for a, p, c, b in product(range(n + 1), range(n + 1), range(n + 1), range(2)):
        army = [a, p, c, b]
        if (
            sum(army) != n
            or (b and not p + c)
            or any(m and not ok for m, ok in zip(army, allowed))
        ):
            continue
        yield army


def prior(f, army, lane):
    a, p, c, b = army
    n = sum(army)
    d, g, r = a / n, (p + c + b) / n, c / n
    air, ground, both, walls = [f[i] + 0.8 * f[i + lane + 2] for i in range(0, 24, 6)]
    # Explicit preferences for specialized forces, wall breaking and ranged support.
    exposure = air * d + ground * g + both + walls * g * (0.43 if not b else 0.08)
    cover = abs(r - 0.35 * g) * 2.8 + (1.2 if b and walls < 1.5 else 0)
    return 0.72 - 0.055 * exposure - 0.08 * cover - 0.25 * (d - 0.40) ** 2 - 0.025 * b


def rank(points, n=6, allowed=(True,) * 4, history=()):
    f = features(points)

    def neighbors():
        for row in history:
            if sum(row["army"]) != n:
                continue
            dist = sum((x - y) ** 2 for x, y in zip(f, row["features"]))
            if dist < 55:
                yield dist, row

    near = nsmallest(32, neighbors(), key=lambda pair: pair[0])
    plans = []
    for army in armies(n, allowed):
        choices = []
        for j, lane in enumerate(EDGES):
            score = prior(f, army, j)
            weight = 0
            for dist, row in near:
                mismatch = sum(abs(x - y) for x, y in zip(row["army"], army))
                w = exp(-dist / 10 - 0.90 * mismatch) * (
                    1 if row["lane"] == lane else 0.25
                )
                if w < 0.01:
                    continue
                weight += w
                score += w * row["result"] / 100
            choices.append(
                {
                    "army": army,
                    "lane": lane,
                    "score": score / (1 + weight),
                    "support": round(weight, 2),
                }
            )
        plans.append(max(choices, key=lambda x: x["score"]))
    if not plans:
        raise ValueError("Enable at least one attacking troop.")
    return sorted(plans, key=lambda x: -x["score"])[:3]
