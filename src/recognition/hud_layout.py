"""Per-stream viewport & normalized HUD Region-of-Interest (ROI) definitions.

Supports both PEL 2026 broadcast HUD variants:
  - LAYOUT_OFFICIAL (TEC official room): compact top-left panel, clock at y~0.24
  - LAYOUT_INGAME_OB (4AM / Tianba direct OB): taller top-left panel, clock at y~0.31
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

import cv2
import numpy as np


@dataclass(frozen=True)
class ViewportConfig:
    """Pixel bounding box (x0, y0, x1, y1) of the 16:9 game feed in the stream."""
    team: str
    stream_width: int
    stream_height: int
    x0: int
    y0: int
    x1: int
    y1: int
    layout_type: str = "ingame_ob"  # "official" or "ingame_ob"

    def crop_viewport(self, frame: np.ndarray) -> np.ndarray:
        h, w = frame.shape[:2]
        # If the decoded stream is already standard 16:9 (e.g. Day 2 Tianba 1280x720),
        # do not apply Day 1's vertical letterbox crop (764x720 -> 764x430).
        if self.team == "Tianba" and (w / max(1, h)) > 1.6:
            return frame
        sx = w / self.stream_width
        sy = h / self.stream_height
        ix0 = max(0, int(round(self.x0 * sx)))
        iy0 = max(0, int(round(self.y0 * sy)))
        ix1 = min(w, int(round(self.x1 * sx)))
        iy1 = min(h, int(round(self.y1 * sy)))
        return frame[iy0:iy1, ix0:ix1]


LAYOUT_OFFICIAL: Dict[str, Tuple[float, float, float, float]] = {
    "alive_teams": (0.002, 0.002, 0.112, 0.036),
    "slot_0_name": (0.004, 0.072, 0.088, 0.097),
    "slot_0_hp":   (0.004, 0.100, 0.108, 0.109),
    "slot_1_name": (0.004, 0.114, 0.088, 0.139),
    "slot_1_hp":   (0.004, 0.142, 0.108, 0.151),
    "slot_2_name": (0.004, 0.156, 0.088, 0.181),
    "slot_2_hp":   (0.004, 0.184, 0.108, 0.193),
    "slot_3_name": (0.004, 0.198, 0.088, 0.223),
    "slot_3_hp":   (0.004, 0.226, 0.108, 0.235),
    "game_clock":  (0.967, 0.232, 0.999, 0.268),
    "pov_ammo_mag": (0.466, 0.954, 0.484, 0.986),
    "pov_damage":   (0.524, 0.952, 0.556, 0.986),
}

LAYOUT_INGAME_OB: Dict[str, Tuple[float, float, float, float]] = {
    "alive_teams": (0.002, 0.002, 0.140, 0.042),
    "slot_0_name": (0.004, 0.094, 0.132, 0.128),
    "slot_0_hp":   (0.004, 0.129, 0.136, 0.142),
    "slot_1_name": (0.004, 0.147, 0.132, 0.181),
    "slot_1_hp":   (0.004, 0.182, 0.136, 0.195),
    "slot_2_name": (0.004, 0.200, 0.132, 0.234),
    "slot_2_hp":   (0.004, 0.235, 0.136, 0.248),
    "slot_3_name": (0.004, 0.253, 0.132, 0.287),
    "slot_3_hp":   (0.004, 0.288, 0.136, 0.301),
    "game_clock":  (0.954, 0.294, 0.999, 0.338),
    "pov_ammo_mag": (0.466, 0.954, 0.484, 0.986),
    "pov_damage":   (0.524, 0.952, 0.556, 0.986),
}

LAYOUTS = {
    "official": LAYOUT_OFFICIAL,
    "ingame_ob": LAYOUT_INGAME_OB,
}

DEFAULT_VIEWPORTS: Dict[str, ViewportConfig] = {
    "TEC": ViewportConfig("TEC", 1280, 720, 0, 0, 1280, 720, layout_type="official"),
    "JDG": ViewportConfig("JDG", 1280, 720, 0, 0, 1280, 720, layout_type="ingame_ob"),
    "4AM": ViewportConfig("4AM", 1280, 720, 0, 0, 1280, 720, layout_type="ingame_ob"),
    "Tianba": ViewportConfig("Tianba", 764, 720, 0, 0, 764, 430, layout_type="ingame_ob"),
}


def get_rois(vp: ViewportConfig) -> Dict[str, Tuple[float, float, float, float]]:
    return LAYOUTS[vp.layout_type]


def crop_roi(viewport_img: np.ndarray, roi_name: str, rois: Dict[str, Tuple[float, float, float, float]]) -> np.ndarray:
    x0, y0, x1, y1 = rois[roi_name]
    h, w = viewport_img.shape[:2]
    return viewport_img[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]


def normalize_viewport(frame: np.ndarray, vp: ViewportConfig, target_size: Tuple[int, int] = (1280, 720)) -> np.ndarray:
    cropped = vp.crop_viewport(frame)
    if (cropped.shape[1], cropped.shape[0]) != target_size:
        cropped = cv2.resize(cropped, target_size, interpolation=cv2.INTER_LINEAR)
    return cropped
