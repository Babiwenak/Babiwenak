"""Recognize battle controls from the colors around a preview's edges."""

import json
from functools import lru_cache
from pathlib import Path

import cv2 as cv
import numpy as np

WEIGHTS = Path(__file__).with_name("hud.json")


def features(im):
    small = cv.resize(im, (80, 45), interpolation=cv.INTER_AREA)
    h, s, v = cv.split(cv.cvtColor(small, cv.COLOR_BGR2HSV))
    bright = (v > 130) & (s > 75)
    channels = np.stack(
        [
            bright & ((h < 8) | (h > 170)),
            bright & (h >= 8) & (h < 33),
            bright & (h >= 33) & (h < 90),
            bright & (h >= 90) & (h < 135),
            bright & (h >= 135) & (h <= 170),
            (v > 175) & (s < 55),
            v < 60,
            s / 255,
            v / 255,
        ],
        axis=-1,
    )
    return np.concatenate(
        [
            channels[y:z, x:w].mean(axis=(0, 1))
            for x, w, y, z in [
                (0, 12, 30, 38),
                (0, 12, 38, 45),
                (12, 40, 38, 45),
                (40, 64, 38, 45),
                (0, 10, 0, 10),
                (25, 50, 0, 7),
                (0, 10, 10, 30),
                (64, 80, 32, 45),
            ]
        ]
    )


@lru_cache(maxsize=1)
def weights():
    return np.array(json.loads(WEIGHTS.read_text()))


def confidence(im):
    return float(1 / (1 + np.exp(-np.append(features(im), 1) @ weights())))
