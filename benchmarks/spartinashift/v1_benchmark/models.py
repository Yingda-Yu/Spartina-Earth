"""Model factory: classical (RF/XGBoost) + semantic segmentation models.

Deep models use segmentation_models_pytorch (smp 0.4.0) with timm
encoders — real implementations, no placeholders. Bands/normalization
are identity-documented per model config.
"""
from __future__ import annotations

from typing import Any

import numpy as np


# ---------------- classical ----------------

def make_rf(seed: int, n_estimators: int = 300, max_depth: int | None = None,
            n_jobs: int = 16):
    from sklearn.ensemble import RandomForestClassifier
    return RandomForestClassifier(n_estimators=n_estimators, max_depth=max_depth,
                                  random_state=seed, n_jobs=n_jobs,
                                  class_weight="balanced_subsample")


def make_xgb(seed: int):
    try:
        from xgboost import XGBClassifier
    except ImportError as exc:
        raise RuntimeError(
            "xgboost not installed in env — E02 requires `pip install xgboost` "
            "before formal runs") from exc
    return XGBClassifier(n_estimators=300, max_depth=6, learning_rate=0.1,
                         random_state=seed, tree_method="hist", n_jobs=16,
                         eval_metric="logloss")


# ---------------- deep ----------------

def make_unet(in_channels: int, seed: int):
    import torch
    import segmentation_models_pytorch as smp
    torch.manual_seed(seed)
    return smp.Unet(encoder_name="resnet18", encoder_weights=None,
                    in_channels=in_channels, classes=1)


def make_deeplabv3plus(in_channels: int, seed: int):
    import torch
    import segmentation_models_pytorch as smp
    torch.manual_seed(seed)
    return smp.DeepLabV3Plus(encoder_name="resnet50", encoder_weights=None,
                             in_channels=in_channels, classes=1)


def make_segformer(in_channels: int, seed: int, variant: str = "B0"):
    import torch
    import segmentation_models_pytorch as smp
    torch.manual_seed(seed)
    enc = {"B0": "MIT-b0", "B2": "MIT-b2"}[variant]
    return smp.Segformer(encoder_name=enc, encoder_weights=None,
                         in_channels=in_channels, classes=1)


def make_model(model_type: str, in_channels: int, seed: int,
               variant: str | None = None):
    if model_type == "unet":
        return make_unet(in_channels, seed)
    if model_type == "deeplabv3plus":
        return make_deeplabv3plus(in_channels, seed)
    if model_type == "segformer":
        return make_segformer(in_channels, seed, variant or "B0")
    raise ValueError(model_type)


def count_parameters(model) -> dict[str, int]:
    total = sum(p.numel() for p in model.parameters())
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    return {"total": total, "trainable": trainable}
