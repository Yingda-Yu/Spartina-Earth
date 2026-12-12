#!/usr/bin/env bash
# Deep (U-Net seed 42) for Tracks B / E on GPU 4 (serial).
#   Track B: CY_S2_CMSA_2020to2021 (train S2/CMSA 2020 -> test 2021)
#   Track E: S1_CMSA2020 (SAR-only), SARFUSE_CMSA2020 (optical+SAR fusion)
# Track D deep cross-sensor = NOT_SUPPORTED (band-schema mismatch; zero-fill
# prohibited). Track F deep = NOT_RUN this phase (classical executed).
set -uo pipefail
cd "$(dirname "$0")"
PY=/data/yingda/software/miniconda3/envs/spartina-earth/bin/python3.11
export SPARTINA_DEVICE=cuda:4
LOGDIR=../../work/issue21/logs
mkdir -p "$LOGDIR"

"$PY" train.py --config configs/unet_trackB_cyS2.yaml --seed 42 \
    > "$LOGDIR/e03_trackB_cyS2.log" 2>&1
echo "unet trackB exit=$?"
"$PY" train.py --config configs/unet_trackE_s1.yaml --seed 42 \
    > "$LOGDIR/e03_trackE_s1.log" 2>&1
echo "unet trackE_s1 exit=$?"
"$PY" train.py --config configs/unet_trackE_sarfuse.yaml --seed 42 \
    > "$LOGDIR/e03_trackE_sarfuse.log" 2>&1
echo "unet trackE_sarfuse exit=$?"
echo TRACKS_BE_DEEP_DONE
