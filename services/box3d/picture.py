# RetroDB's own, not ported from Slipcase (PASS-59-340).
"""A 3D box picture (`boxart_3d`) drawn from a game's box faces, for a game no
source has one for.

It copies the picture ScreenScraper serves, so the two sit side by side in the
library: the box turned to the left on a transparent background, the fold as
tall as the picture. The figures below are the medians of about 500 of those,
measured 2026-12-26 with cut3d's outline.
"""

from __future__ import annotations

import numpy as np
from PIL import Image

HEIGHT = 1080
# Shares of the fold's height, for a face as wide as it is tall.
_FRONT_WIDTH = 0.64
_SPINE_WIDTH = 0.6
# How tall the front's far edge is, and how much a spine's loses for each
# share of width it is drawn with.
_FRONT_FAR = 0.773
_SPINE_LOSS = 1.15
# The light along the front's fold: how strong, and how far across it reaches.
_SHEEN = 0.22
_SHEEN_REACH = 0.12
_OVERSAMPLE = 2  # smooth edges


def _map_back(corners, size):
    """Pillow's PERSPECTIVE figures, which lead from the drawn four corners
    (clockwise from top left) back to a flat picture of `size`."""
    w, h = size
    rows, wanted = [], []
    for (x, y), (u, v) in zip(corners, ((0, 0), (w, 0), (w, h), (0, h)), strict=True):
        rows += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        wanted += [u, v]
    return np.linalg.solve(np.array(rows, dtype=float), np.array(wanted, dtype=float))


def _drawn(face, corners, canvas):
    return face.transform(canvas, Image.Transform.PERSPECTIVE,
                          tuple(_map_back(corners, face.size)), Image.Resampling.BICUBIC)


def _lit(front):
    """The front with the light its fold catches."""
    share = np.linspace(0, 1, front.width)
    light = np.clip(1 - share / _SHEEN_REACH, 0, 1) ** 2 * _SHEEN * 255
    mask = Image.fromarray(np.tile(light.round().astype(np.uint8), (front.height, 1)))
    white = Image.new('RGBA', front.size, (255, 255, 255, 255))
    white.putalpha(front.getchannel('A'))
    return Image.composite(white, front, mask)


def draw(front, spine, width_mm, height_mm, depth_mm):
    """The picture, as RGBA, from the box's flat front and spine."""
    tall = HEIGHT * _OVERSAMPLE
    spine_share = _SPINE_WIDTH * depth_mm / height_mm
    fold = max(1, round(tall * spine_share))
    right = fold + max(1, round(tall * _FRONT_WIDTH * width_mm / height_mm))
    front_in = tall * (1 - _FRONT_FAR) / 2
    spine_in = tall * _SPINE_LOSS * spine_share / 2
    canvas = (right, tall)
    out = _drawn(_lit(front.convert('RGBA')),
                 ((fold, 0), (right, front_in), (right, tall - front_in), (fold, tall)), canvas)
    out.alpha_composite(_drawn(
        spine.convert('RGBA'),
        ((0, spine_in), (fold, 0), (fold, tall), (0, tall - spine_in)), canvas))
    return out.resize((max(1, round(right / _OVERSAMPLE)), HEIGHT), Image.Resampling.BOX)
