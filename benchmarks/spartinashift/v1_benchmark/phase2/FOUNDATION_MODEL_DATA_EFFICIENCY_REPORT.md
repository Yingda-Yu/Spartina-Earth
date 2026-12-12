# Foundation-Model Data-Efficiency Report (Phase V P3)

Generated 2026-12-08T00:46:52.869384+00:00. Evidence: 180-run random-init matrix `PHASE5_B_SCALING_RESULTS.csv` (mode `clu`, 5 seeds) + foundation-model runs under `work/experiments_phase3/p3_foundation_models/` on the frozen 16-cell holdout (freeze 0a064242, P2 val threshold sweep). Scratch runs are REUSED, not retrained.

## 1. Weight provenance (checksums, sources, licenses, band mapping)

### Prithvi-EO-2.0-300M

- file: `work/external/foundation_weights/Prithvi_EO_V2_300M.pt`
- sha256: `faab2c8b776f0723f93431747603a7ec586a54fc45473613b4322c29752486e7` (1,326,658,396 bytes)
- official source: https://huggingface.co/ibm-nasa-geospatial/Prithvi-EO-2.0-300M/resolve/main/Prithvi_EO_V2_300M.pt
- license: Apache-2.0
- HF snapshot commit: `9eb1b1102806593963daa333bcc491b1c6f8562f`
- integrity: byte-identical to the locally cached official file; checksum matches the D1/D2 audit records (`docs/data/D1_prithvi_audit.json`, `docs/data/D2_anysat_audit.json`)

### AnySat (base)

- file: `work/external/foundation_weights/AnySat.pth`
- sha256: `ce1246527a28bade624048c448a1fa473ca85791b998f562ce2bcc3dcac93d4f` (503,756,453 bytes)
- official source: https://huggingface.co/g-astruc/AnySat/resolve/main/models/AnySat.pth
- license: MIT (code repo, Copyright (c) 2023 Damien ROBERT; weights MIT per official release)
- integrity: byte-identical to the locally cached official file; checksum matches the D1/D2 audit records (`docs/data/D1_prithvi_audit.json`, `docs/data/D2_anysat_audit.json`)

**Band-mapping caveats (recorded, not hidden):**

- Prithvi-EO-2.0-300M:
  - S2_B2 (blue) -> slot 0 BLUE: DIRECT (S2 SR 0-1 x 10000 -> HLS DN scale)
  - S2_B3 (green) -> slot 1 GREEN: DIRECT
  - S2_B4 (red) -> slot 2 RED: DIRECT
  - S2_B8 (NIR) -> slot 3 NIR: DIRECT
  - S2_B11 (SWIR-1) -> slot 4: MISSING in our schema (s2 optical bands = B2,B3,B4,B8 only); filled with official mean DN (normalized-space 0.0); NOT a real observation
  - S2_B12 (SWIR-2) -> slot 5: MISSING; filled with official mean DN (normalized-space 0.0); NOT a real observation
  - S1 VV/VH: Prithvi is optical-only (no SAR modality) - no mapping exists
- AnySat (base):
  - S2_B2 -> s2 slot 0: DIRECT
  - S2_B3 -> s2 slot 1: DIRECT
  - S2_B4 -> s2 slot 2: DIRECT
  - S2_B8 -> s2 slot 6: DIRECT
  - B5,B6,B7,B8A,B11,B12 -> slots 3,4,5,7,8,9: MISSING; zero-filled after normalization (DEGRADED input, D2 audit convention)
  - S1 VV/VH -> s1-asc modality: FULLY compatible per D2 audit (2-ch); 30 m grid nearest-upsampled x3 to nominal 10 m so the extent invariant holds (documented degradation). NOT exercised in P3 runs: the frozen S2 item lineage (dataset_checksum comparability with scratch baselines) contains S2 products only.

The P3 brief guessed 'Prithvi EO-1.0 100M' but instructed to follow the D1 audit, which names and already verified Prithvi-EO-2.0-300M; EO-2.0-300M is used.

peft is NOT installed in the spartina-earth env (verified 2026-12-08) -> LoRA adaptation mode NOT RUN; frozen-backbone + trainable-head is the only adaptation mode executed. Full fine-tuning estimated out of GPU budget (see report).

## 2. Research question 1 — does pretraining improve sample efficiency?

**Verdict: NO (negative result, real numbers).** Under the documented input degradations, neither official frozen backbone beats ANY random-init scratch architecture at either budget; the effect of pretraining is NEGATIVE at every (model, k) combination:

| comparison | scratch mean±std | FM mean±std | effect (FM − scratch) |
|---|---|---|---|
| Prithvi-EO-2.0-300M (frozen+head) k=20 vs best scratch (dual-head U-Net) k=20 | 0.0594±0.0686 | 0.0024±0.0024 | -0.0570 IoU |
| Prithvi-EO-2.0-300M (frozen+head) k=100 vs best scratch (U-Net) k=100 | 0.0410±0.0331 | 0.0003±0.0001 | -0.0407 IoU |
| AnySat base (frozen+head) k=20 vs best scratch (dual-head U-Net) k=20 | 0.0594±0.0686 | 0.0008±0.0008 | -0.0586 IoU |
| AnySat base (frozen+head) k=100 vs best scratch (U-Net) k=100 | 0.0410±0.0331 | 0.0103±0.0028 | -0.0307 IoU |

Also read as a data-efficiency question (does FM at k=20 reach scratch at k=100?): scratch best at k=100 is 0.0410; FM at k=20 reaches 0.0024 / 0.0008 — it does not.

Scratch (random init) reference table — pooled holdout IoU, per-seed:

| model | k | mean±std | per-seed IoU (s42/s17/s2026/s7/s123) |
|---|---|---|---|
| RF | 20 | 0.0160±0.0111 | 0.002/0.020/0.033/0.019/0.006 |
| RF | 100 | 0.0166±0.0104 | 0.010/0.026/0.032/0.009/0.006 |
| U-Net | 20 | 0.0109±0.0091 | 0.029/0.005/0.005/0.007/0.009 |
| U-Net | 100 | 0.0410±0.0331 | 0.002/0.049/0.089/0.006/0.059 |
| SegFormer-b0 | 20 | 0.0167±0.0077 | 0.015/0.007/0.029/0.022/0.011 |
| SegFormer-b0 | 100 | 0.0246±0.0157 | 0.044/0.014/0.043/0.008/0.014 |
| dual-head U-Net | 20 | 0.0594±0.0686 | 0.015/0.003/0.176/0.099/0.003 |
| dual-head U-Net | 100 | 0.0183±0.0098 | 0.021/0.035/0.007/0.018/0.010 |

Foundation-model runs (official weights, frozen backbone + trainable conv head), per-seed:

| model | k | seed | holdout IoU | F1 | val IoU | thr | run |
|---|---|---|---|---|---|---|---|
| Prithvi-EO-2.0-300M (frozen+head) | 20 | 42 | 0.0000 | n/a | 0.0000 | 0.30 | `FM_prithvi_frozen_k20_s42` |
| Prithvi-EO-2.0-300M (frozen+head) | 20 | 17 | 0.0049 | 0.0097 | 0.0105 | 0.30 | `FM_prithvi_frozen_k20_s17` |
| Prithvi-EO-2.0-300M (frozen+head) | 100 | 42 | 0.0004 | 0.0007 | 0.0000 | 0.30 | `FM_prithvi_frozen_k100_s42` |
| Prithvi-EO-2.0-300M (frozen+head) | 100 | 17 | 0.0002 | 0.0004 | 0.0000 | 0.30 | `FM_prithvi_frozen_k100_s17` |
| AnySat base (frozen+head) | 20 | 42 | 0.0000 | n/a | 0.0000 | 0.30 | `FM_anysat_frozen_k20_s42` |
| AnySat base (frozen+head) | 20 | 17 | 0.0017 | 0.0033 | 0.0011 | 0.30 | `FM_anysat_frozen_k20_s17` |
| AnySat base (frozen+head) | 100 | 42 | 0.0130 | 0.0258 | 0.0372 | 0.30 | `FM_anysat_frozen_k100_s42` |
| AnySat base (frozen+head) | 100 | 17 | 0.0075 | 0.0149 | 0.0004 | 0.30 | `FM_anysat_frozen_k100_s17` |

## 3. Research question 5 — does more data change the ranking?

**Verdict: YES — the ranking is budget-dependent and neither FM model enters the top rank at either budget.**
**k=20** (mean pooled holdout IoU): dual-head U-Net (scratch) 0.0594±0.0686; SegFormer-b0 (scratch) 0.0167±0.0077; RF (scratch) 0.0160±0.0111; U-Net (scratch) 0.0109±0.0091; Prithvi-EO-2.0-300M (frozen+head) 0.0024±0.0024; AnySat base (frozen+head) 0.0008±0.0008

**k=100** (mean pooled holdout IoU): U-Net (scratch) 0.0410±0.0331; SegFormer-b0 (scratch) 0.0246±0.0157; dual-head U-Net (scratch) 0.0183±0.0098; RF (scratch) 0.0166±0.0104; AnySat base (frozen+head) 0.0103±0.0028; Prithvi-EO-2.0-300M (frozen+head) 0.0003±0.0001

## 4. Research question 2 — cross-region generalization

**Verdict: no generalization improvement.** The frozen 16-cell holdout is spatially disjoint from the training cohort (44 ecological-site clusters, queue sha e6e336f6), so every number above IS a cross-region generalization measurement; the FM vs scratch holdout deltas (all negative, section 2) quantify the absence of any generalization gain from pretraining. Per-holdout-cell breakdown (Q6), Prithvi frozen+head vs its scratch U-Net counterpart run (same k, seed, items):

| FM run | holdout product | cell | FM IoU | scratch U-Net IoU |
|---|---|---|---|---|
| `FM_prithvi_frozen_k20_s17` | P83_R00223-C00047_S2_2020_E | CNA10K-R00223-C00047 | 0.0006 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | P83_R00223-C00047_S2_2020_L | CNA10K-R00223-C00047 | 0.0019 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | P83_R00223-C00047_S2_2020_M | CNA10K-R00223-C00047 | 0.0007 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | P83_R00228-C00077_S2_2020_L | CNA10K-R00228-C00077 | 0.0006 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | P83_R00228-C00077_S2_2020_M | CNA10K-R00228-C00077 | 0.0006 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | P83_R00230-C00081_S2_2020_L | CNA10K-R00230-C00081 | 0.0005 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | P83_R00230-C00081_S2_2020_M | CNA10K-R00230-C00081 | 0.0010 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | P83_R00232-C00086_S2_2020_L | CNA10K-R00232-C00086 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | P83_R00232-C00086_S2_2020_M | CNA10K-R00232-C00086 | 0.0000 | 0.0005 |
| `FM_prithvi_frozen_k20_s17` | P83_R00232-C00087_S2_2020_L | CNA10K-R00232-C00087 | 0.0012 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | P83_R00232-C00087_S2_2020_M | CNA10K-R00232-C00087 | 0.0001 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | P83_R00252-C00121_S2_2020_E | CNA10K-R00252-C00121 | 0.0008 | 0.0028 |
| `FM_prithvi_frozen_k20_s17` | P83_R00287-C00145_S2_2020_E | CNA10K-R00287-C00145 | 0.0000 | 0.0223 |
| `FM_prithvi_frozen_k20_s17` | P83_R00287-C00145_S2_2020_L | CNA10K-R00287-C00145 | 0.0000 | 0.0029 |
| `FM_prithvi_frozen_k20_s17` | P83_R00287-C00145_S2_2020_M | CNA10K-R00287-C00145 | 0.0458 | 0.0013 |
| `FM_prithvi_frozen_k20_s17` | P83_R00310-C00157_S2_2020_L | CNA10K-R00310-C00157 | 0.0000 | 0.0249 |
| `FM_prithvi_frozen_k20_s17` | P83_R00310-C00157_S2_2020_M | CNA10K-R00310-C00157 | 0.0019 | 0.0276 |
| `FM_prithvi_frozen_k20_s17` | V02_R00320-C00161_S2_2020_L | CNA10K-R00320-C00161 | 0.0153 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | P83_R00324-C00160_S2_2020_L | CNA10K-R00324-C00160 | 0.0000 | 0.0034 |
| `FM_prithvi_frozen_k20_s17` | P83_R00338-C00154_S2_2020_E | CNA10K-R00338-C00154 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | P83_R00338-C00154_S2_2020_L | CNA10K-R00338-C00154 | 0.0011 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | P83_R00338-C00154_S2_2020_M | CNA10K-R00338-C00154 | 0.0017 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | P83_R00343-C00158_S2_2020_L | CNA10K-R00343-C00158 | 0.0240 | 0.0572 |
| `FM_prithvi_frozen_k20_s17` | P83_R00343-C00158_S2_2020_M | CNA10K-R00343-C00158 | 0.0247 | 0.0003 |
| `FM_prithvi_frozen_k20_s17` | P83_R00369-C00141_S2_2020_E | CNA10K-R00369-C00141 | 0.0230 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | P83_R00369-C00141_S2_2020_L | CNA10K-R00369-C00141 | 0.0257 | 0.0002 |
| `FM_prithvi_frozen_k20_s17` | P83_R00369-C00141_S2_2020_M | CNA10K-R00369-C00141 | 0.0262 | 0.0004 |
| `FM_prithvi_frozen_k20_s17` | V02_R00374-C00138_S2_2020_E | CNA10K-R00374-C00138 | 0.0003 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | V02_R00374-C00138_S2_2020_L | CNA10K-R00374-C00138 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | V02_R00374-C00138_S2_2020_M | CNA10K-R00374-C00138 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | V02_R00377-C00131_S2_2020_E | CNA10K-R00377-C00131 | 0.0017 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | V02_R00377-C00131_S2_2020_L | CNA10K-R00377-C00131 | 0.0029 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | V02_R00377-C00131_S2_2020_M | CNA10K-R00377-C00131 | 0.0040 | 0.0000 |
| `FM_prithvi_frozen_k20_s17` | P83_R00421-C00107_S2_2020_E | CNA10K-R00421-C00107 | 0.0000 | 0.0063 |
| `FM_prithvi_frozen_k20_s17` | P83_R00421-C00107_S2_2020_L | CNA10K-R00421-C00107 | 0.0000 | 0.0034 |
| `FM_prithvi_frozen_k20_s17` | P83_R00421-C00107_S2_2020_M | CNA10K-R00421-C00107 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00223-C00047_S2_2020_E | CNA10K-R00223-C00047 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00223-C00047_S2_2020_L | CNA10K-R00223-C00047 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00223-C00047_S2_2020_M | CNA10K-R00223-C00047 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00228-C00077_S2_2020_L | CNA10K-R00228-C00077 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00228-C00077_S2_2020_M | CNA10K-R00228-C00077 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00230-C00081_S2_2020_L | CNA10K-R00230-C00081 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00230-C00081_S2_2020_M | CNA10K-R00230-C00081 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00232-C00086_S2_2020_L | CNA10K-R00232-C00086 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00232-C00086_S2_2020_M | CNA10K-R00232-C00086 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00232-C00087_S2_2020_L | CNA10K-R00232-C00087 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00232-C00087_S2_2020_M | CNA10K-R00232-C00087 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00252-C00121_S2_2020_E | CNA10K-R00252-C00121 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00287-C00145_S2_2020_E | CNA10K-R00287-C00145 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00287-C00145_S2_2020_L | CNA10K-R00287-C00145 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00287-C00145_S2_2020_M | CNA10K-R00287-C00145 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00310-C00157_S2_2020_L | CNA10K-R00310-C00157 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00310-C00157_S2_2020_M | CNA10K-R00310-C00157 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | V02_R00320-C00161_S2_2020_L | CNA10K-R00320-C00161 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00324-C00160_S2_2020_L | CNA10K-R00324-C00160 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00338-C00154_S2_2020_E | CNA10K-R00338-C00154 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00338-C00154_S2_2020_L | CNA10K-R00338-C00154 | 0.0000 | 0.0198 |
| `FM_prithvi_frozen_k20_s42` | P83_R00338-C00154_S2_2020_M | CNA10K-R00338-C00154 | 0.0000 | 0.0219 |
| `FM_prithvi_frozen_k20_s42` | P83_R00343-C00158_S2_2020_L | CNA10K-R00343-C00158 | 0.0000 | 0.0162 |
| `FM_prithvi_frozen_k20_s42` | P83_R00343-C00158_S2_2020_M | CNA10K-R00343-C00158 | 0.0000 | 0.0017 |
| `FM_prithvi_frozen_k20_s42` | P83_R00369-C00141_S2_2020_E | CNA10K-R00369-C00141 | 0.0000 | 0.0024 |
| `FM_prithvi_frozen_k20_s42` | P83_R00369-C00141_S2_2020_L | CNA10K-R00369-C00141 | 0.0000 | 0.0063 |
| `FM_prithvi_frozen_k20_s42` | P83_R00369-C00141_S2_2020_M | CNA10K-R00369-C00141 | 0.0000 | 0.0092 |
| `FM_prithvi_frozen_k20_s42` | V02_R00374-C00138_S2_2020_E | CNA10K-R00374-C00138 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | V02_R00374-C00138_S2_2020_L | CNA10K-R00374-C00138 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | V02_R00374-C00138_S2_2020_M | CNA10K-R00374-C00138 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | V02_R00377-C00131_S2_2020_E | CNA10K-R00377-C00131 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | V02_R00377-C00131_S2_2020_L | CNA10K-R00377-C00131 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | V02_R00377-C00131_S2_2020_M | CNA10K-R00377-C00131 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00421-C00107_S2_2020_E | CNA10K-R00421-C00107 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00421-C00107_S2_2020_L | CNA10K-R00421-C00107 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k20_s42` | P83_R00421-C00107_S2_2020_M | CNA10K-R00421-C00107 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s17` | P83_R00223-C00047_S2_2020_E | CNA10K-R00223-C00047 | 0.0000 | 0.0055 |
| `FM_prithvi_frozen_k100_s17` | P83_R00223-C00047_S2_2020_L | CNA10K-R00223-C00047 | 0.0000 | 0.0147 |
| `FM_prithvi_frozen_k100_s17` | P83_R00223-C00047_S2_2020_M | CNA10K-R00223-C00047 | 0.0000 | 0.0074 |
| `FM_prithvi_frozen_k100_s17` | P83_R00228-C00077_S2_2020_L | CNA10K-R00228-C00077 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s17` | P83_R00228-C00077_S2_2020_M | CNA10K-R00228-C00077 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s17` | P83_R00230-C00081_S2_2020_L | CNA10K-R00230-C00081 | 0.0000 | 0.0072 |
| `FM_prithvi_frozen_k100_s17` | P83_R00230-C00081_S2_2020_M | CNA10K-R00230-C00081 | 0.0000 | 0.0086 |
| `FM_prithvi_frozen_k100_s17` | P83_R00232-C00086_S2_2020_L | CNA10K-R00232-C00086 | 0.0000 | 0.0001 |
| `FM_prithvi_frozen_k100_s17` | P83_R00232-C00086_S2_2020_M | CNA10K-R00232-C00086 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s17` | P83_R00232-C00087_S2_2020_L | CNA10K-R00232-C00087 | 0.0000 | 0.1005 |
| `FM_prithvi_frozen_k100_s17` | P83_R00232-C00087_S2_2020_M | CNA10K-R00232-C00087 | 0.0000 | 0.0725 |
| `FM_prithvi_frozen_k100_s17` | P83_R00252-C00121_S2_2020_E | CNA10K-R00252-C00121 | 0.0000 | 0.0119 |
| `FM_prithvi_frozen_k100_s17` | P83_R00287-C00145_S2_2020_E | CNA10K-R00287-C00145 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s17` | P83_R00287-C00145_S2_2020_L | CNA10K-R00287-C00145 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s17` | P83_R00287-C00145_S2_2020_M | CNA10K-R00287-C00145 | 0.0000 | 0.0977 |
| `FM_prithvi_frozen_k100_s17` | P83_R00310-C00157_S2_2020_L | CNA10K-R00310-C00157 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s17` | P83_R00310-C00157_S2_2020_M | CNA10K-R00310-C00157 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s17` | V02_R00320-C00161_S2_2020_L | CNA10K-R00320-C00161 | 0.0230 | 0.0037 |
| `FM_prithvi_frozen_k100_s17` | P83_R00324-C00160_S2_2020_L | CNA10K-R00324-C00160 | 0.0000 | 0.0011 |
| `FM_prithvi_frozen_k100_s17` | P83_R00338-C00154_S2_2020_E | CNA10K-R00338-C00154 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s17` | P83_R00338-C00154_S2_2020_L | CNA10K-R00338-C00154 | 0.0000 | 0.0022 |
| `FM_prithvi_frozen_k100_s17` | P83_R00338-C00154_S2_2020_M | CNA10K-R00338-C00154 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s17` | P83_R00343-C00158_S2_2020_L | CNA10K-R00343-C00158 | 0.0000 | 0.1923 |
| `FM_prithvi_frozen_k100_s17` | P83_R00343-C00158_S2_2020_M | CNA10K-R00343-C00158 | 0.0000 | 0.3311 |
| `FM_prithvi_frozen_k100_s17` | P83_R00369-C00141_S2_2020_E | CNA10K-R00369-C00141 | 0.0000 | 0.1658 |
| `FM_prithvi_frozen_k100_s17` | P83_R00369-C00141_S2_2020_L | CNA10K-R00369-C00141 | 0.0000 | 0.1597 |
| `FM_prithvi_frozen_k100_s17` | P83_R00369-C00141_S2_2020_M | CNA10K-R00369-C00141 | 0.0000 | 0.0085 |
| `FM_prithvi_frozen_k100_s17` | V02_R00374-C00138_S2_2020_E | CNA10K-R00374-C00138 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s17` | V02_R00374-C00138_S2_2020_L | CNA10K-R00374-C00138 | 0.0000 | 0.0006 |
| `FM_prithvi_frozen_k100_s17` | V02_R00374-C00138_S2_2020_M | CNA10K-R00374-C00138 | 0.0000 | 0.0001 |
| `FM_prithvi_frozen_k100_s17` | V02_R00377-C00131_S2_2020_E | CNA10K-R00377-C00131 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s17` | V02_R00377-C00131_S2_2020_L | CNA10K-R00377-C00131 | 0.0000 | 0.0180 |
| `FM_prithvi_frozen_k100_s17` | V02_R00377-C00131_S2_2020_M | CNA10K-R00377-C00131 | 0.0000 | 0.0192 |
| `FM_prithvi_frozen_k100_s17` | P83_R00421-C00107_S2_2020_E | CNA10K-R00421-C00107 | 0.0000 | 0.0423 |
| `FM_prithvi_frozen_k100_s17` | P83_R00421-C00107_S2_2020_L | CNA10K-R00421-C00107 | 0.0000 | 0.2336 |
| `FM_prithvi_frozen_k100_s17` | P83_R00421-C00107_S2_2020_M | CNA10K-R00421-C00107 | 0.0000 | 0.0685 |
| `FM_prithvi_frozen_k100_s42` | P83_R00223-C00047_S2_2020_E | CNA10K-R00223-C00047 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s42` | P83_R00223-C00047_S2_2020_L | CNA10K-R00223-C00047 | 0.0075 | 0.0000 |
| `FM_prithvi_frozen_k100_s42` | P83_R00223-C00047_S2_2020_M | CNA10K-R00223-C00047 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s42` | P83_R00228-C00077_S2_2020_L | CNA10K-R00228-C00077 | 0.0000 | 0.0107 |
| `FM_prithvi_frozen_k100_s42` | P83_R00228-C00077_S2_2020_M | CNA10K-R00228-C00077 | 0.0000 | 0.0091 |
| `FM_prithvi_frozen_k100_s42` | P83_R00230-C00081_S2_2020_L | CNA10K-R00230-C00081 | 0.0000 | 0.0311 |
| `FM_prithvi_frozen_k100_s42` | P83_R00230-C00081_S2_2020_M | CNA10K-R00230-C00081 | 0.0000 | 0.0891 |
| `FM_prithvi_frozen_k100_s42` | P83_R00232-C00086_S2_2020_L | CNA10K-R00232-C00086 | 0.0000 | 0.0030 |
| `FM_prithvi_frozen_k100_s42` | P83_R00232-C00086_S2_2020_M | CNA10K-R00232-C00086 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s42` | P83_R00232-C00087_S2_2020_L | CNA10K-R00232-C00087 | 0.0000 | 0.0244 |
| `FM_prithvi_frozen_k100_s42` | P83_R00232-C00087_S2_2020_M | CNA10K-R00232-C00087 | 0.0000 | 0.0429 |
| `FM_prithvi_frozen_k100_s42` | P83_R00252-C00121_S2_2020_E | CNA10K-R00252-C00121 | 0.0000 | 0.0338 |
| `FM_prithvi_frozen_k100_s42` | P83_R00287-C00145_S2_2020_E | CNA10K-R00287-C00145 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s42` | P83_R00287-C00145_S2_2020_L | CNA10K-R00287-C00145 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s42` | P83_R00287-C00145_S2_2020_M | CNA10K-R00287-C00145 | 0.0000 | 0.3148 |
| `FM_prithvi_frozen_k100_s42` | P83_R00310-C00157_S2_2020_L | CNA10K-R00310-C00157 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s42` | P83_R00310-C00157_S2_2020_M | CNA10K-R00310-C00157 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s42` | V02_R00320-C00161_S2_2020_L | CNA10K-R00320-C00161 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s42` | P83_R00324-C00160_S2_2020_L | CNA10K-R00324-C00160 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s42` | P83_R00338-C00154_S2_2020_E | CNA10K-R00338-C00154 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s42` | P83_R00338-C00154_S2_2020_L | CNA10K-R00338-C00154 | 0.0000 | 0.0092 |
| `FM_prithvi_frozen_k100_s42` | P83_R00338-C00154_S2_2020_M | CNA10K-R00338-C00154 | 0.0000 | 0.0093 |
| `FM_prithvi_frozen_k100_s42` | P83_R00343-C00158_S2_2020_L | CNA10K-R00343-C00158 | 0.0000 | 0.3334 |
| `FM_prithvi_frozen_k100_s42` | P83_R00343-C00158_S2_2020_M | CNA10K-R00343-C00158 | 0.0000 | 0.1455 |
| `FM_prithvi_frozen_k100_s42` | P83_R00369-C00141_S2_2020_E | CNA10K-R00369-C00141 | 0.0000 | 0.1392 |
| `FM_prithvi_frozen_k100_s42` | P83_R00369-C00141_S2_2020_L | CNA10K-R00369-C00141 | 0.0000 | 0.2229 |
| `FM_prithvi_frozen_k100_s42` | P83_R00369-C00141_S2_2020_M | CNA10K-R00369-C00141 | 0.0000 | 0.0387 |
| `FM_prithvi_frozen_k100_s42` | V02_R00374-C00138_S2_2020_E | CNA10K-R00374-C00138 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s42` | V02_R00374-C00138_S2_2020_L | CNA10K-R00374-C00138 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s42` | V02_R00374-C00138_S2_2020_M | CNA10K-R00374-C00138 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s42` | V02_R00377-C00131_S2_2020_E | CNA10K-R00377-C00131 | 0.0000 | 0.1932 |
| `FM_prithvi_frozen_k100_s42` | V02_R00377-C00131_S2_2020_L | CNA10K-R00377-C00131 | 0.0000 | 0.0519 |
| `FM_prithvi_frozen_k100_s42` | V02_R00377-C00131_S2_2020_M | CNA10K-R00377-C00131 | 0.0000 | 0.0419 |
| `FM_prithvi_frozen_k100_s42` | P83_R00421-C00107_S2_2020_E | CNA10K-R00421-C00107 | 0.0000 | 0.0640 |
| `FM_prithvi_frozen_k100_s42` | P83_R00421-C00107_S2_2020_L | CNA10K-R00421-C00107 | 0.0000 | 0.0000 |
| `FM_prithvi_frozen_k100_s42` | P83_R00421-C00107_S2_2020_M | CNA10K-R00421-C00107 | 0.0000 | 0.0664 |

## 5. Research question 4 — optical/SAR complementarity (AnySat)

**NOT RUN.** AnySat's S1 VV/VH path is fully compatible per the D2 audit (weights support the s1-asc modality), but the frozen S2 item lineage used by every scratch baseline contains S2 products only; training an S1/Fusion head would change the training data, breaking dataset-checksum comparability. The optical/SAR complementarity question remains open for a follow-up with a matched S1 item set.

## 6. Adaptation-mode scope (honest scoping)

- Executed: frozen backbone + trainable 3-layer conv segmentation head; logits bilinearly upsampled to the 30 m grid; identical bce_w/balanced/threshold-sweep/early-stop recipe as the scratch matrix; dataset_checksum asserted equal to the scratch counterpart run of the same (k, seed).
- LoRA: **NOT RUN** — `peft` is not installed in the spartina-earth environment.
- Full fine-tuning: **NOT RUN** — estimated out of GPU budget (Prithvi-300M AdamW ≈ 4.8 GB optimizer state + full-image forwards for ~235 items x 40 epochs per run, 8 runs, on two RTX 3090s shared with the P2 agent).
- Prithvi input is DEGRADED (4/6 bands; SWIR-1/SWIR-2 mean-filled) and AnySat S2 is DEGRADED (4/10 bands zero-filled after normalization) — FM numbers are lower bounds under these documented degradations.

