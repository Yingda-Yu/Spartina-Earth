#!/usr/bin/env bash
# Tracks B / D / E / F — classical baselines (RF both-variant, seed 42),
# parallel on CPU. Deep counterparts run separately on GPU.
#   B  CY_S2_CMSA_2020to2021        (cross-year S2, train 2020 -> test 2021)
#   B  CY_L8_GEODATA_2015to2020     (cross-year L8, train 2015 -> test 2020)
#   D  XS_S2_GEODATA2020            (cross-sensor L8->S2, common schema)
#   E  S1_CMSA2020 / SARFUSE_CMSA2020 (SAR-only / fusion)
#   F  ID_S2_CMSA2020 --obs-limit 1|2|3 (sparse temporal)
set -uo pipefail
cd "$(dirname "$0")"
PY=/data/yingda/software/miniconda3/envs/spartina-earth/bin/python3.11
LOGDIR=../../work/issue21/logs
mkdir -p "$LOGDIR"

"$PY" train_classical.py --task CY_S2_CMSA_2020to2021 --model rf --variant both \
    --seed 42 --run-tag trackB_s2_cy2021 > "$LOGDIR/e01_tracksBDEF_b_cyS2.log" 2>&1 &
"$PY" train_classical.py --task CY_L8_GEODATA_2015to2020 --model rf --variant both \
    --seed 42 --run-tag trackB_l8_cy2020 > "$LOGDIR/e01_tracksBDEF_b_cyL8.log" 2>&1 &
"$PY" train_classical.py --task XS_S2_GEODATA2020 --model rf --variant both \
    --seed 42 --run-tag trackD_commonschema > "$LOGDIR/e01_tracksBDEF_d_xsS2.log" 2>&1 &
"$PY" train_classical.py --task S1_CMSA2020 --model rf --variant both \
    --seed 42 --run-tag trackE_saronly > "$LOGDIR/e01_tracksBDEF_e_s1.log" 2>&1 &
"$PY" train_classical.py --task SARFUSE_CMSA2020 --model rf --variant both \
    --seed 42 --run-tag trackE_fusion > "$LOGDIR/e01_tracksBDEF_e_sarfuse.log" 2>&1 &
"$PY" train_classical.py --task ID_S2_CMSA2020 --model rf --variant both \
    --seed 42 --obs-limit 1 --run-tag trackF_n1 > "$LOGDIR/e01_tracksBDEF_f_n1.log" 2>&1 &
"$PY" train_classical.py --task ID_S2_CMSA2020 --model rf --variant both \
    --seed 42 --obs-limit 2 --run-tag trackF_n2 > "$LOGDIR/e01_tracksBDEF_f_n2.log" 2>&1 &
"$PY" train_classical.py --task ID_S2_CMSA2020 --model rf --variant both \
    --seed 42 --obs-limit 3 --run-tag trackF_n3 > "$LOGDIR/e01_tracksBDEF_f_n3.log" 2>&1 &
wait
echo TRACKS_BDEF_CLASSICAL_DONE
