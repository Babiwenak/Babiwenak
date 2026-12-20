"""Train the preview classifier and evaluate with entire videos held out."""

import json
from pathlib import Path

import numpy as np

import hud
import vision


def dataset():
    labels = json.loads(Path(__file__).with_name("labels.json").read_text())
    for vid, groups in labels.items():
        wanted = {
            t: int(group == "battle") for group, times in groups.items() for t in times
        }
        for im, t in vision.samples(vid):
            if t in wanted:
                yield vid, hud.features(im), wanted.pop(t)
            if not wanted:
                break
        if wanted:
            raise ValueError(
                f"Missing samples for {vid}. Check preview intervals before retraining."
            )


def fit(x, y):
    # L2 regularization on standardized features. Fold scaling into final coefficients.
    mean = x.mean(axis=0)
    scale = np.maximum(x.std(axis=0), 0.04)
    z = (x - mean) / scale
    w = np.zeros(z.shape[1])
    bias = 0.0
    for _ in range(500):
        err = 1 / (1 + np.exp(-(z @ w + bias))) - y
        w -= 0.1 * (z.T @ err / len(y) + 0.1 * w)
        bias -= 0.1 * err.mean()
    return np.append(w / scale, bias - mean @ (w / scale))


def train(rows):
    groups, x, y = map(np.asarray, zip(*rows))
    confusion = np.zeros((2, 2), dtype=int)
    for vid in np.unique(groups):
        test = groups == vid
        w = fit(x[~test], y[~test])
        predicted = (x[test] @ w[:-1] + w[-1] >= 0).astype(int)
        np.add.at(confusion, (y[test], predicted), 1)
        print(vid, int((predicted == y[test]).sum()), "/", len(predicted))
    print("Rows = actual other, battle. Columns = predicted other, battle.")
    print(confusion)
    hud.WEIGHTS.write_text(json.dumps(fit(x, y).round(7).tolist()) + "\n")


if __name__ == "__main__":
    train(dataset())
