"""Spectral features for classical baselines (E01/E02).

Indices computed ONLY when the required bands exist for the sensor
family. Scale-agnostic: landed SR values are ratios-compatible.
"""
from __future__ import annotations

import numpy as np

from dataset import OPTICAL_BANDS


def spectral_features(bands: np.ndarray, band_names: tuple[str, ...],
                      family: str) -> dict[str, np.ndarray]:
    """Return {feature_name: (H,W) float32 NaN-aware} for available bands."""
    idx = {n: i for i, n in enumerate(band_names)}
    feats: dict[str, np.ndarray] = {}
    eps = 1e-6

    def ratio(a: str, b: str) -> np.ndarray | None:
        if a in idx and b in idx:
            na, nb = bands[idx[a]], bands[idx[b]]
            with np.errstate(invalid="ignore", divide="ignore"):
                r = (na - nb) / (na + nb + eps)
            return r.astype(np.float32)
        return None

    if family == "landsat":
        # L8/L7 SR: B4 red, B5 NIR, B3 green, B6 SWIR1 naming follows
        # landed band order SR_B1..SR_B7 (B1..B7 without pan/cirrus).
        r = idx.get("SR_B4"); n = idx.get("SR_B5"); g = idx.get("SR_B3")
        s = idx.get("SR_B6")
        if r is not None and n is not None:
            feats["NDVI"] = ratio("SR_B5", "SR_B4")
        if g is not None and n is not None:
            feats["NDWI"] = ratio("SR_B3", "SR_B5")
        if r is not None and s is not None:
            na = bands[n]; nr = bands[r]; ns = bands[s]
            with np.errstate(invalid="ignore", divide="ignore"):
                evi = 2.5 * (na - nr) / (na + 2.4 * nr + 1.0 + eps)
            feats["EVI"] = evi.astype(np.float32)
        if s is not None and n is not None:
            feats["NDMI"] = ratio("SR_B5", "SR_B6")
            feats["MNDWI"] = ratio("SR_B3", "SR_B6")
        feats["WET"] = ratio("SR_B5", "SR_B7")  # NIR/SWIR2 wetness proxy
    elif family == "s2":
        feats["NDVI"] = ratio("B8", "B4")
        feats["NDWI"] = ratio("B3", "B8")
        if "B4" in idx and "B2" in idx:
            na = bands[idx["B8"]]; nr = bands[idx["B4"]]; nb = bands[idx["B2"]]
            with np.errstate(invalid="ignore", divide="ignore"):
                evi = 2.5 * (na - nr) / (na + 2.4 * nr + 1.0 + eps)
            feats["EVI"] = evi.astype(np.float32)
    return feats


def feature_matrix(bands: np.ndarray, band_names: tuple[str, ...],
                   family: str, variant: str) -> tuple[np.ndarray, list[str]]:
    """(C,H,W) float32 stack for one variant: raw | indices | both."""
    parts: list[np.ndarray] = []
    names: list[str] = []
    if variant in ("raw", "both"):
        parts.append(bands)
        names.extend(band_names)
    if variant in ("indices", "both"):
        f = spectral_features(bands, band_names, family)
        for k, v in f.items():
            parts.append(v[None])
            names.append(k)
    return np.concatenate(parts, axis=0).astype(np.float32), names
