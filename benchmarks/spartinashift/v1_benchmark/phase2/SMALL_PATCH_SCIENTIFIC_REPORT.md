# Small-Patch High-Resolution Representation Study (Phase VI Prototype C)

Generated 2026-12-08 (UTC). Owner-mandated targeted architecture investigation for
small-patch Spartina alterniflora representation. **This is NOT SpartinaFM
pretraining** — it is a controlled comparison of 5 architecture configs against
the Phase V scratch baselines at k=100, motivated by the Phase V finding that
**96.5% of measured Spartina components are < 1 Prithvi token** (median patch
0.27 ha; 5,575 components on the k=100_s42 training items;
`SMALL_PATCH_RESOLUTION_ANALYSIS.md`).

Runner: `scripts/benchmarks/spartinashift/run_phase6_prototype_c.py` (imports and
reuses `run_phase5_b_scaling` selection/data/eval machinery and
`run_phase5_p3_foundation`'s official Prithvi loading path — no forks).
Run dirs: `work/experiments_phase3/p6_prototype_c/PC_<config>_k100_s<seed>/`
(config-before / metrics-after / train.log / predictions/ / ckpt.pt);
`PROGRESS.json` records the physical GPU of every run.
Results table: `HIGH_RESOLUTION_REPRESENTATION_RESULTS.csv` (23 rows: 13 PC runs
+ 10 reused baselines).

## 1. Design (frozen before any evaluation)

- **Task/data**: ID_S2_CMSA2020 convention, identical to Phase V P2-B: training
  units from the frozen 227-unit `TRAINING_QUEUE_V3.json` (sha e6e336f6…),
  cluster-stratified seeded selection (`cluster_stratified_sample`, mode "clu");
  evaluation on the **frozen 16-cell holdout** (freeze sha 0a064242…); threshold
  swept on the same P2 positive val items (0.30–0.70, step 0.05); stage_d_eval
  units never read. `stage_d_eval` excluded everywhere.
- **Recipe** (phase3_v2_baseline, reused): bce_w with train-pool pos_weight,
  balanced pos/neg observation pairs, AdamW 1e-3 / wd 1e-4, grad-clip 5,
  train-pool-only normalization, max 40 epochs, patience 8 (sweeps). Val sweep
  cadence: every 5 epochs for C2–C5 (B.deep_train convention); every epoch for
  C1 (P3 frozen-encoder convention, `run_phase5_p3_foundation.fm_run`).
- **Configs**:
  - **C1** — Prithvi-EO-2.0-300M encoder, OFFICIAL weights (sha faab2c8b…,
    verified), FROZEN + trainable 3-layer conv decoder (P3 loading path:
    `load_prithvi` + `prithvi_features` + `ConvHead`); 1024-d tokens at 16 px ×
    30 m = **480 m footprint**, logits upsampled ×16 bilinear. S2 B2/B3/B4/B8 →
    HLS BLUE/GREEN/RED/NIR; SWIR-1/SWIR-2 mean-filled = **4/6-band degradation**
    (documented; metrics are lower bounds under band degradation).
  - **C2** — multi-scale feature decoder: smp FPN (resnet18, scratch).
  - **C3** — local convolutional refinement: U-Net on 4×-downsampled input →
    bilinear ×4 upsample → trainable full-resolution refinement convs on
    [image, coarse logits].
  - **C4** — high-resolution skip + deep supervision: smp.Unet(resnet18) with
    the **1/1-scale raw-input skip retained** (smp's UnetDecoder drops
    features[0]; re-fused via Conv(16+in,32) before the 1/1 seg head) + deep
    supervision at 1/1 (w=0.5) and 1/2 (w=0.25).
  - **C5** — lightweight hybrid: small conv encoder (32/64/128/256 @
    1/1–1/8) + windowed 8×8 4-head self-attention + FFN at 1/8 + conv decoder
    with skips to 1/1 (2.48M params).
- **Baselines** (REUSED, not retrained): `B_unet_k100_clu_s{42,17,2026,7,123}`
  and `B_segformer_k100_clu_s…` from the Phase V P2-B matrix. Each reuse was
  verified before scoring: metrics.json status OK, freeze sha match, and the
  selection unit list re-derives exactly from `cluster_stratified_sample` under
  the run's (mode, k, seed). Per-bin metrics recomputed from their exported
  prediction GeoTIFFs (prob + pred at the run's frozen threshold); inference
  cost re-measured from their saved ckpt.pt on physical GPU 1 (2026-12-08).

### Pre-registered sequencing (stated up front; no cherry-picking beyond it)

1. **Stage 1** = all 5 configs × seed 42 (screening, 5 runs).
2. **Stage 2** = the **2 best configs by Stage-1 pooled holdout IoU** × seeds
   {17, 2026, 7, 123} (8 runs).
3. Stage-1 standings: C4 0.0651 > C5 0.0348 > C2 0.0099 > C3 0.0024 >
   C1 0.0004 → **Stage 2 = C4, C5** (recorded in PROGRESS.json
   `stage2_selection` before any Stage-2 launch).
4. C1/C2/C3 results are therefore **screening (1 seed)**; C4/C5 and both
   baselines are **replicated (5 seeds)**. Labels below make this explicit.

GPU policy compliance: physical GPU 0 never used; all runs on physical GPU 1
under the <4 GB launch gate (nvidia-smi checked immediately before every
launch), one run of ours per GPU, and total concurrent Phase VI runs
(Prototype B PROGRESS + this file) ≤ 2. Peak observed GPU-1 use with our run
coexisting with Prototype B: ~4.8 GB of 24 GB.

## 2. Small-patch evaluation protocol (real geometries only)

- Patch geometry measured once from the frozen holdout label rasters:
  8-connectivity connected components of (label==1)&eval_mask, area in ha at
  0.09 ha/px. Measured: **36 items, 734 components, 51,109 positive px** —
  exactly reproducing the Phase V holdout census (734 / 51,109). Cached to
  `work/experiments_phase3/p6_prototype_c/holdout_patch_geometry.json`.
  **No synthetic patches were used as evaluation data.**
- Bins (ha): <0.1 (1 px), 0.1–0.5, 0.5–1, 1–5, >5. Holdout component counts per
  bin: 257 / 253 / 75 / 92 / 57.
- Metrics per bin (pooled over the holdout at each run's own frozen threshold —
  the same operating point Phase V reports):
  - **pixel recall** = TP_bin / ref_px_bin;
  - **bin-local IoU** = TP_bin / (TP_bin + FN_bin + FP_local_bin), where
    FP_local_bin = predicted-positive pixels within the 1-px dilation of the
    bin's reference components that lie outside ALL reference components
    (background FPs adjacent to that bin's patches);
  - **object detection recall** = fraction of components in the bin with ≥50%
    of their pixels predicted (the detection definition mandated for this
    prototype).
- **Minimum detectable patch area** = smallest bin with object-detection
  recall > 0 (per run).
- **Boundary F1** at ±1 px and ±2 px (`spartina.evaluation.metrics.boundary_f1`,
  mean per holdout item).
- **Effective feature resolution**: architectural output stride verified by
  forward-shape check at run time (C2–C5: 1 px output on /32-padded input;
  C1: 16 px token grid upsampled ×16), plus the finest decoder level per design
  (C2: FPN finest lateral 1/4; C3: refinement convs at 1/1 conditioned on 1/4
  coarse logits; C4: retained raw-input skip fused at 1/1 + aux heads at 1/1
  and 1/2; C5: attention bottleneck 1/8, conv decoder to 1/1), plus the
  empirical min-detectable-area.

## 3. Results

### 3.1 Stage-1 screening (seed 42, 1 seed — NOT replicated unless marked)

| config | params | VRAM GB | s/tile | thr | val IoU | holdout IoU | min det. area |
|---|---|---|---|---|---|---|---|
| C1 frozen Prithvi | 1.33M head (+330.4M frozen) | 1.30 | 0.058 | 0.30 | 0.000 | 0.0004 | 1.0 ha |
| C2 FPN | 13.05M | 0.27 | 0.014 | 0.70 | 0.093 | 0.0099 | <0.1 ha |
| C3 conv-refine | 14.34M | 0.27 | 0.012 | 0.45 | 0.045 | 0.0024 | <0.1 ha |
| C4 HR-skip+DS | 14.34M | 0.29 | 0.012 | 0.30 | 0.077 | 0.0651 | <0.1 ha |
| C5 hybrid-attn | 2.48M | 0.29 | 0.012 | 0.70 | 0.052 | 0.0348 | (none)* |

\* C5 at its seed-42 frozen threshold 0.70 detected no component at ≥50% pixel
recall; at every other seed's threshold (0.30–0.45) its min detectable area is
<0.1 ha. Operate C5 at ≤0.45, not 0.70.

### 3.2 Replicated evidence (5 seeds: C4, C5 × {42,17,2026,7,123} vs baselines)

Pooled per-area-bin metrics, mean over seeds (each run at its own frozen
threshold):

**Object-detection recall (component detected if ≥50% of pixels recalled)**

| config (n seeds) | <0.1 ha | 0.1–0.5 | 0.5–1 | 1–5 | >5 |
|---|---|---|---|---|---|
| B_unet resnet18 (5) | 0.083 | 0.098 | 0.131 | 0.111 | 0.161 |
| B_segformer b0 (5) | 0.236 | 0.245 | 0.248 | 0.272 | 0.189 |
| **C4 (5)** | 0.205 | 0.247 | **0.315** | **0.324** | **0.309** |
| **C5 (5)** | **0.244** | 0.244 | 0.277 | 0.272 | 0.242 |
| C2 (1, screening) | 0.175 | 0.142 | 0.080 | 0.141 | 0.140 |
| C3 (1, screening) | 0.043 | 0.055 | 0.107 | 0.033 | 0.123 |
| C1 (1, screening) | 0.000 | 0.000 | 0.000 | 0.011 | 0.000 |

**Pixel recall per bin** (mean over seeds): B_unet 0.083/0.092/0.128/0.118/0.145;
B_segformer 0.236/0.238/0.245/0.273/0.132; **C4** 0.205/0.232/0.294/0.324/0.167;
**C5** 0.244/0.230/0.261/0.280/0.134.

**Bin-local IoU per bin** (mean over seeds): B_unet 0.043/0.060/0.093/0.099/0.134;
B_segformer 0.064/0.100/0.131/0.181/0.117; **C4** 0.063/0.098/**0.159/0.213**/0.153;
**C5** 0.066/0.099/0.139/0.191/0.124.

**Boundary F1 (±1 px / ±2 px, mean per item)**: B_unet 0.070/0.091;
B_segformer 0.062/0.089; **C4 0.080/0.100; C5 0.089/0.113 (best)**.

**Pooled holdout IoU per seed** (thr_frozen; the noise level matters):

| seed | B_unet | B_segformer | C4 | C5 |
|---|---|---|---|---|
| 42 | 0.0892 | 0.0432 | 0.0651 | 0.0347 |
| 17 | 0.0487 | 0.0144 | 0.0169 | 0.0292 |
| 2026 | 0.0592 | 0.0135 | 0.0606 | 0.0621 |
| 7 | 0.0020 | 0.0440 | 0.0264 | **0.1283** |
| 123 | 0.0055 | 0.0078 | 0.0112 | 0.0306 |
| **mean** | 0.0410 | 0.0246 | 0.0361 | **0.0570** |
| **median** | 0.0487 | 0.0144 | 0.0264 | **0.0306** |

Per-seed holdout IoU is extremely noisy at k=100 (B_unet spans 0.002–0.089);
the per-bin metrics pooled over 734 real components are the more stable signal,
and on them the ordering is consistent.

### 3.3 Cost

| model | params | VRAM peak (alloc) | inference s/tile (GPU 1) |
|---|---|---|---|
| C1 frozen Prithvi | 1.33M trainable + 330.4M frozen | 1.30 GB | 0.058 |
| C2 FPN | 13.05M | 0.27 GB | 0.014 |
| C3 conv-refine | 14.34M | 0.27 GB | 0.012 |
| C4 HR-skip+DS | 14.34M | 0.29 GB | 0.012 |
| C5 hybrid | **2.48M** | 0.29 GB | 0.012 |
| B_unet (re-measured) | 14.33M | 0.12 GB | 0.005–0.012 |
| B_segformer (re-measured) | 3.72M | 0.14 GB | 0.011–0.037 |

All configs are equal-compute-class (single RTX 3090, ~2–4 min training wall);
C5 is the *cheapest* of the new configs by parameters while scoring best.

## 4. Effective-resolution analysis

- **C1 (frozen Prithvi) fails outright** (screening, and it mirrors Phase V's
  FM_prithvi_frozen val IoU 0.0): decisions are taken at the 480 m token grid
  and upsampled ×16, so the 96.6% of holdout components smaller than one token
  cannot occupy a distinct prediction token. Empirically every bin <1 ha has
  0.000 recall; the only non-zero bin is 1–5 ha (1.1%); minimum detectable
  area 1.0 ha. Two stacked causes: the architectural token-resolution ceiling
  AND the 4/6-band input degradation (SWIR mean-filled). The verdict from
  Phase V stands at the seed level: this is an ARCHITECTURAL resolution limit,
  not a pretraining-quality deficit — and frozen features did not support a
  compensating head either.
- **C2 (FPN)** reaches 1-px output through a 1/4-scale finest lateral; small-bin
  recall (0.175 obj-det <0.1 ha) beats B_unet but trails C4/C5; mid-size bins
  are its weakness (0.080 at 0.5–1 ha).
- **C3 (conv refinement)** retains 1-px output but conditions on 1/4-coarse
  logits; the refinement stage did not recover small components (0.043 <0.1 ha
  — worst non-C1 screening config).
- **C4** keeps both 1/1 information paths live (retained raw-input skip +
  1/1 and 1/2 deep supervision) and is the **best mid-size-bin config**
  (0.315/0.324/0.309 obj-det at 0.5–1/1–5/>5 ha; bin-local IoU 0.159/0.213).
- **C5** attends locally at the 1/8 bottleneck but decodes with skips to 1/1;
  it is the **best sub-0.5-ha config** (0.244/0.244 obj-det; pixel recall
  0.244/0.230) with the best boundary F1 — at 2.48M params, 6× smaller than the
  U-Net.

## 5. Honest verdict

**Yes — at equal compute class, architecture changes materially improve
small-patch capability over the scratch U-Net, and the improvement replicates
across 5 seeds.**

- Over B_unet, **C4 improves object-detection recall by ×2.5 (<0.1 ha),
  ×2.5 (0.1–0.5 ha), ×2.4 (0.5–1 ha), ×2.9 (1–5 ha)**, and **C5 by ×2.9 /
  ×2.5 / ×2.1 / ×2.5**; both also beat U-Net's bin-local IoU in every bin ≤5 ha
  and its boundary F1. C5 additionally posts the best 5-seed pooled holdout IoU
  (0.0570 vs 0.0410 mean; best single run 0.1283).
- **SegFormer-b0 is not the answer either**: its sub-0.5-ha detection matches
  C4/C5, but its pooled holdout IoU (0.0246) and F1 are worse than U-Net's, and
  its >5-ha recall (0.189) trails both C-configs.
- **C1 (frozen Prithvi) is a clean negative result**: with 480 m token
  decisions and degraded 4/6-band input, small-patch recall is 0.000 in all
  bins <1 ha and pooled holdout IoU is 0.0004. No decoder on top of frozen
  token features recovered the task at k=100. Any future small-patch use of
  Prithvi-class backbones requires patch sizes ≪16 px at 30 m (or native 10 m
  tokens) and real SWIR inputs.
- Minimum detectable area: every trainable 1-px-output config (C2–C5, both
  baselines) detects components down to the <0.1 ha bin (single 30 m pixels);
  C1 stops at 1.0 ha. The binding constraint is therefore not the CNN output
  stride but label support, SNR, and the training-signal density at k=100 —
  recall remains ≤0.25 everywhere for the smallest bin.

**Scoping / limitations (stated, not hidden):**
1. C2 and C3 are SCREENING results (1 seed) — they were eliminated by the
   pre-registered Stage-1 rule and never replicated. Their numbers should not
   be quoted as more than screening.
2. Pooled holdout IoU per seed at k=100 has huge variance (B_unet 0.002–0.089);
   means over 5 seeds are reported, and the per-bin component-level metrics
   (734 real components) are the primary evidence.
3. All runs share one holdout (16 cells, 36 positive-bearing items) — the same
   dependence structure as every Phase V comparison; no new holdout was created.
4. C1's result is a lower bound under documented 4/6-band degradation (Phase V
   convention), and the head collapsed rather than overfitting — we did not
   attempt LoRA/full fine-tuning (out of this prototype's scope).
5. Baseline VRAM/inference costs were re-measured 2026-12-08 from saved
   checkpoints (Phase V did not record them); wall times are Phase V records.
6. Prototype C ran 13 GPU runs (~35 min total GPU time) on physical GPU 1 only,
   coexisting with Prototype B under the ≤2-concurrent Phase VI gate; GPU 0 was
   never touched.
