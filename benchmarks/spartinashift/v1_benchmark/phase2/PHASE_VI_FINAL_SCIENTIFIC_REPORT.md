# Phase VI Final Scientific Report — Spartina Earth (P0 + Prototypes A/B/C + preregistration + GOLD + international + atlas-parallel)

**Date:** 2026-12-08 · **Branch:** `reboot/spartina-earth-m2-7-repair` (PR #22 OPEN — NEVER merge)
**Author:** P3 final-synthesis agent · **Companion documents:**
`SPARTINAFM_ARCHITECTURE_DECISION_V7.md` (the decision) ·
`SCIENTIFIC_CLAIM_REGISTRY_V2.csv` (40 claims: Phase VI additions + V1 revisions) ·
predecessors: `PHASE_V_FINAL_SCIENTIFIC_REPORT.md`, `SPARTINAFM_EVIDENCE_BASED_DECISION_V6.md`,
`SCIENTIFIC_CLAIM_REGISTRY.csv` (V1, 40 claims), `PHASE_V_FINAL_INTEGRITY_AUDIT.md` (repo root, P0).

This report consolidates the completed Phase VI workstreams. Every number was verified against the
cited deliverable files before being written here (CSV row counts, per-run metrics, scheduler GPU
records, and checkpoint checksums were re-read on 2026-12-08); fragile numbers carry their
fragility in the same sentence. No new experiments were executed for this synthesis.

---

## 1. Executive summary

**What Phase VI ESTABLISHED**

1. **Sub-token patch representation is the strongest architecture requirement** (Prototype C,
   replicated): C4 (retained 1/1 raw-input skip + deep supervision) and C5 (2.48M-param conv +
   windowed-attention hybrid) improve small-patch object-detection recall over the scratch U-Net by
   **×2.1–2.9 across bins ≤5 ha on 5 seeds each**; the best <0.1 ha bin rises **0.083 → 0.244** (C5);
   C5 posts the best 5-seed pooled holdout IoU (**0.0570** vs U-Net 0.0410) and best boundary F1
   (0.089/0.113) at 6× fewer parameters. The Phase V token ceiling is **confirmed by a clean
   negative**: frozen Prithvi (C1) achieves 0.000 recall in every bin <1 ha, minimum detectable
   area 1.0 ha.
2. **The A4 pool-exact pw-recalibrated multi-source soft objective is a stable 5-seed recipe**
   (Prototype A): mean holdout IoU **0.0955 ± 0.0263** (site-cluster CI [0.0436, 0.1322]), exact
   fixed point p\* = 0.5000 on every seed, no seed-variance inflation (std 0.0263 vs A1 anchors'
   0.0286), no source polarization — **adopted as default training recipe, NOT as a claimed
   superiority** (pairwise tests floor-limited, NOT_DISTINGUISHABLE).
3. **The 6-channel fusion package beats the 4-ch S2-only package in 5/5 seeds** (Prototype B,
   k=100 date-matched; mean +0.0595, dz 0.81, p = 0.0625 = the n=5 floor; 5/5 again at fixed-0.5,
   +0.0518) — directionally robust.
4. **Integrity closed**: the "289 vs ~291" run count resolved exactly (289 trained + 2 inference
   dirs); the GPU 0 question resolved as a **CUDA_VISIBLE_DEVICES labeling convention, zero
   physical GPU 0 use**; 40/40 V1 claims traceable; Phase VI itself ran 58 new GPU runs, all on
   physical GPU 1.
5. **Discipline held and was verified live**: Reserve sealed, `stage_d_eval` 26-unit labels never
   read, confirmatory gate verified refusing without Owner approval, PR #22 open, no submissions.

**What Phase VI REFUTED**

1. **SAR unique information is NOT demonstrated** (Prototype B): the pre-registered signature fails
   (fusion vs s1zeroed 2/3, p = 0.5; fusion vs s2zeroed 1/3, p = 1.0), and the **architecture
   confound is decisive** — the same optical information through the 6-ch architecture beats the
   dedicated 4-ch arm in 3/3 seeds (mean −0.0151, dz −3.992). What survives is a package-level
   input-width result, not a SAR-content result.
2. **The Phase V ~8× fusion magnitude was a threshold lottery** (see CORRECTED below).
3. **Frozen Prithvi + conv head cannot compensate the token ceiling** (C1) — no decoder on frozen
   480 m-token features recovered the task at k=100.
4. **SegFormer-b0 is not the small-patch answer**: sub-0.5-ha detection matches C4/C5 but pooled
   holdout IoU (0.0246), boundary F1 and >5-ha recall trail.

**What Phase VI CORRECTED**

1. **V1 P4-01 / P8-Q6 (fusion ~8×) — status REVISED in `SCIENTIFIC_CLAIM_REGISTRY_V2.csv`**: the
   Phase V T06 headline (0.0596 vs 0.0076) was dominated by which threshold the 3-item val sweep
   froze; Phase V's own checkpoint scores **0.0149 at the protocol's fixed 0.5 ≈ Phase VI seed-42
   fusion's 0.0137**. The direction survives 5/5 seeds; the magnitude claim is withdrawn.
2. **Provenance discovery: Phase V T06 had silently executed on CPU** (`device: 'cpu'` in its
   metrics.json, wall 1686.9 s; scheduler fell back when policy GPUs were foreign-occupied). Phase VI
   fusion runs execute on RTX 3090 in ~200–320 s. Recipe identical; trajectories not bitwise
   comparable.
3. **V1 P5-04 (A4 "best observed run of the phase") — status REVISED**: the s42 point estimate
   0.1162 ranks 2/5 within A4's own seed distribution (upper half, mildly optimistic); the honest
   point estimate is the 5-seed mean 0.0955, and the pairwise claim is NOT_DISTINGUISHABLE.
4. **Run accounting corrected** ("289 vs ~291"): the delta was a counting convention between
   arms-referenced and runs-executed (2 reused P5 anchors), not missing or phantom runs.

---

## 2. Methods and provenance

### 2.1 Run accounting (Phase VI additions)

| Workstream | New runs | Physical GPU | Evidence |
|---|---|---|---|
| Prototype A (A4 seeds) | **4** (PA_A4 s17/s2026/s7/s123; A4 s42 + A1/A2 anchors reused, checksum re-verified) | GPU 1 ×4 (`PROGRESS.json gpu_physical`) | `PHASE_VI_A4_RESULTS.csv` (9 rows), `PHASE_VI_A4_SCIENTIFIC_REPORT.md` |
| Prototype B (fusion) | **41** (tiered matrix: k=100 fusion/s2only/s1only ×5, s1zeroed/s2zeroed ×3, s2onlyfull ×5; k=150 3 arms ×5) | GPU 1 ×41 (`PROGRESS.json gpu`) | `PHASE_VI_FUSION_RESULTS.csv` (41 rows, all OK), `PHASE_VI_FUSION_SCIENTIFIC_REPORT.md` |
| Prototype C (small patch) | **13** (5 Stage-1 screening + 8 Stage-2 C4/C5 replication; 10 baselines reused) | GPU 1 ×13 (`PROGRESS.json gpu_phys`), ≤2 concurrent Phase VI runs, peak ~4.8 GB/24 GB | `HIGH_RESOLUTION_REPRESENTATION_RESULTS.csv` (23 rows), `SMALL_PATCH_SCIENTIFIC_REPORT.md` |
| International (P1–P5) | **0 GPU** — CPU-only reuse of saved Phase V probability maps (`p6_prob_maps.npz`, `p6_point_probs.json`); SF Bay pass via light GEE computations (`getInfo` only, no Drive export, no downloads) | none | `PHASE_VI_INTERNATIONAL_SCIENTIFIC_REPORT.md` + 14 `PHASE_VI_INTL_*` CSVs |
| Confirmatory preregistration | **0** — CPU-only dry-runs (`--apply-selection`, `--dry-run`) | none | `CONFIRMATORY_EVALUATION_PREREGISTRATION.md` |
| GOLD acquisition | **0** — documentary evidence + package materialization only | none | `GOLD_PHASE_VI_ACQUISITION_REPORT.md` |

**Total: 4 + 41 + 13 = 58 new GPU training runs; physical GPU 0 appears ZERO times across all
Phase VI scheduler records** (verified by re-reading the three `PROGRESS.json` files on
2026-12-08: A gpu_physical {1: 4}; B gpu {1: 41}; C gpu_phys {1: 13} over 13 executed runs).
The Phase VI runners enforce GPU 0 prohibition at the scheduler level (explicit assertion before
`CUDA_VISIBLE_DEVICES`), converting the Phase V labeling-convention finding into enforcement
(`PHASE_V_FINAL_INTEGRITY_AUDIT.md` §4–5).

### 2.2 Gates and assertions

- **Confirmatory gate** (`scripts/benchmarks/spartinashift/run_phase6_confirmatory_eval.py`):
  `--execute` requires env `SPARTINA_CONFIRMATORY_APPROVED=1`; refusal verified live (exit 2,
  reads nothing). `--dry-run` verified: registry/queue checksums, disjointness (26-unit eval ∩
  16-cell holdout = ∅, ∩ 24-cell Reserve = ∅, ∩ 227 dev = ∅), 62 expected S2 items over 25 units
  (unit `CNA10K-R00227-C00072` pre-declared MISSING, no landed 2020 EO), train-pool statistics
  reproduction (481 samples, 0 skipped), and **zero confirmation-label opens among 1,825 logged
  raster opens** (process-wide rasterio audit hook). One-shot guard refuses re-runs.
- **Frozen artifacts**: queue sha `e6e336f6…` (227 units), holdout freeze sha `0a064242…`
  (16 cells / 36 products), selected checkpoint sha `50c18825…` (57,417,176 bytes),
  `val_thr_frozen = 0.40`.
- **Stage-2 selection gate** (Prototype C): top-2-by-pooled-holdout-IoU rule recorded in
  `work/experiments_phase3/p6_prototype_c/PROGRESS.json` (`stage2_selection`, timestamp
  2026-12-08T18:39:14Z) **before** any Stage-2 launch: C4 0.0651 and C5 0.0348 advance; C2 0.0099,
  C3 0.0024, C1 0.0004 are screening-only.
- **Reuse gates** (Prototypes A/B/C): every reused Phase V run was checksum-re-verified through
  the exact original code path before scoring; no retraining, no historical artifact modified.

### 2.3 Statistical conventions (inherited and stated)

Exact two-sided Wilcoxon signed-rank over seeds with full sign enumeration; dz = mean(delta)/sd(delta,
ddof=1); site-cluster bootstrap CIs (16 holdout cells; B = 10,000); floors stated: p = 0.0625 at
n = 5, p = 0.25 at n = 3, p = 0.5 at n = 2. Non-significant is reported as NOT_DISTINGUISHABLE,
never "equivalent".

---

## 3. Per-workstream sections

### 3.1 P0 — Final integrity audit (`PHASE_V_FINAL_INTEGRITY_AUDIT.md`, repo root)

- **Run accounting resolved exactly**: 180 (P1) + 90 (P2) + 8 (P3) + 8 (P4 trainings) + 3 (P5)
  = **289 newly trained** + 2 inference-only (T04 310 s, T07 30.5 s) = **291 artifact dirs**. The
  P8 phrasing "180+90+8+8+5" counted P5's 5 arms, 2 of which were reused anchors — a
  counting-convention delta, stated exactly. Quarantined/superseded dirs (P1: 134 `*.incomplete-*`
  + 3 smoke; P5: 1 orphaned + 2 stale) preserved in place, never counted.
- **Completeness**: 199/199 expected checkpoints; 290/291 non-empty predictions (the single
  exception, `B_rf_k5_clu_s42` train.log, is a documented provenance gap, not retrained per the
  no-duplicate-training rule).
- **Claim traceability**: 40/40 V1 claims PASS; 77 file references, 0 unresolved.
- **GPU 0 verdict**: zero physical-GPU-0 appearances in scheduler records; the `cuda:0` strings in
  192 metrics.json files are the renumbered first-visible device under `CUDA_VISIBLE_DEVICES`
  (alias of physical 1/2/3). No authorization discrepancy; no data impact; Phase VI enforces the
  prohibition at the scheduler level.

### 3.2 Prototype A — A4 recalibrated soft supervision on 5 seeds

- Design: Phase V A4 implementation **reused via import** (not forked); 4 new seeds + reused s42;
  A1/A2 anchors reused at seeds {42, 17} (retraining prohibited). Pool-exact pw recalibration per
  seed: pw_rec 219.0 (s42) – 559.5 (s2026); fixed point p\* = 0.5000 exact on all 5 seeds; the C2
  500-clamp is NOT applied (would break the pre-registered fixed point).
- Results (`PHASE_VI_A4_RESULTS.csv`, 9 rows): A4 per-seed IoU 0.0822/0.0870/0.1162/0.0637/0.1285
  (seeds 7/17/42/123/2026) — mean **0.0955 ± 0.0263**, CI [0.0436, 0.1322]. A1 anchors 0.0892/0.0488
  (mean 0.0690); A2 anchors 0.0073/0.0355 (mean 0.0214).
- Paired statistics (n = 2, floor p = 0.5000): A4 > A1 2/2 (dz 4.0869), A4 > A2 2/2 (dz 1.9780) —
  **NOT_DISTINGUISHABLE by construction**; descriptive only.
- Mechanism: 4/5 A4 seeds exceed the A1 anchor mean; s42 ranks 2/5 within A4 (representative,
  mildly optimistic); seed std not inflated; non-collapsed source agreement 0.8870–0.9861 (A2's
  0.998× agreement is a degenerate-predictor artifact and excluded from interpretation).
- **Verdict: NOT_DISTINGUISHABLE pairwise; 5-seed recipe stability SUPPORTED.** Adopted as default
  training recipe in V7, never as claimed superiority.

### 3.3 Prototype B — Optical+SAR fusion replication

- 41/41 runs (tiered matrix); all arms share cluster-stratified selection, the phase3_v2_baseline
  recipe (reused), the frozen 16-cell holdout (36 fusion-domain eval items), and per-seed matched
  S1+S2 pairs (2–5 of 100 units excluded per seed for missing same-tertile 2020 S1 pairs; `s2only`
  stays on the matched subset). Zeroing after normalization = band-mean convention (T07 inherited).
- **Primary endpoint (fusion vs date-matched s2only, k=100)**: 5/5 seeds positive; deltas
  +0.1768/+0.0375/+0.0009/+0.0010/+0.0813; mean **+0.0595**, dz 0.81, p = 0.0625 (floor). At fixed
  0.5: 5/5, mean +0.0518, dz 0.933. k=150 tier mixed: 3/2, +0.0518, p = 0.3125.
- **Unique information NOT demonstrated**: fusion vs s1zeroed 2/3 (+0.0248, p = 0.5); fusion vs
  s2zeroed 1/3 (+0.0082, p = 1.0). **Architecture confound decisive**: s2only vs s1zeroed (same
  optical info, 4-ch vs 6-ch) 0/3, mean −0.0151, dz −3.992; reciprocal s1only vs s2zeroed 1/2,
  −0.0076, dz −0.122.
- **Threshold-lottery mechanism (correction of the Phase V ~8× claim)**: both Phase V T06 and Phase
  VI s42 fusion kept their epoch-0 model; the 3-item val sweep froze 0.3 (Phase V) vs 0.5
  (Phase VI); at the protocol's fixed 0.5, Phase V's own checkpoint scores **0.0149** ≈ Phase VI's
  **0.0137**. Phase V T06 additionally executed on CPU (1686.9 s) — recorded honestly; numeric
  trajectories not bitwise comparable.
- Regional structure (exploratory): mean per-cell delta positive in all six regions
  (East China Sea +0.0903, Bohai +0.0778, Yellow Sea +0.0486, South China Sea +0.0217,
  Zhejiang +0.0023, Jiangsu +0.0018) — underpowered per-cell stratification.
- **Verdicts: (1) fusion package > S2-only package, 5/5 seeds — SUPPORTED directionally, magnitude
  unstable; (2) SAR unique information — NOT DEMONSTRATED (REJECTED signature); (3) input-channel
  width is the licensed interpretation.**

### 3.4 Prototype C — High-resolution / small-patch representation

- Patch geometry re-measured once from frozen holdout labels: **734 components / 51,109 positive px
  / 36 items** — exactly reproducing the Phase V census; bins (ha) <0.1/0.1–0.5/0.5–1/1–5/>5 hold
  257/253/75/92/57 components. Real geometries only; no synthetic patches.
- Stage-1 screening (seed 42): C4 0.0651 > C5 0.0348 > C2 0.0099 > C3 0.0024 > C1 0.0004 →
  pre-registered Stage-2 = {C4, C5}.
- Replicated bin metrics (5 seeds, pooled over 734 real components, each run at its own frozen
  threshold): object-detection recall <0.1/0.1–0.5/0.5–1/1–5 ha — B_unet 0.083/0.098/0.131/0.111;
  **C4 0.205/0.247/0.315/0.324 (×2.5/×2.5/×2.4/×2.9)**; **C5 0.244/0.244/0.277/0.272
  (×2.9/×2.5/×2.1/×2.5)**; B_segformer 0.236/0.245/0.248/0.272 (but pooled IoU 0.0246 and worse
  boundary F1). C5 best <0.1 ha bin (0.244 vs U-Net 0.083), best boundary F1 (0.089/0.113), best
  5-seed pooled holdout IoU (**0.0570** vs 0.0410; best single run 0.1283 at s7) — at **2.48M
  params**, 6× smaller than U-Net.
- **C1 clean negative**: 0.000 recall in all bins <1 ha; only non-zero bin 1–5 ha (1.1%); minimum
  detectable area 1.0 ha; pooled holdout IoU 0.0004 — architectural token ceiling (480 m) confirmed,
  with documented 4/6-band degradation making it a lower bound.
- Cost: all configs equal-compute-class; C5 cheapest of the new configs; baseline VRAM/inference
  re-measured 2026-12-08 from saved checkpoints.
- Scoping: C2/C3 are screening-only (1 seed, eliminated by rule); per-seed pooled IoU is extremely
  noisy (B_unet 0.002–0.089) — the component-level bin metrics are the primary evidence; C5's
  seed-42 threshold (0.70) is a degenerate operating point (detects nothing at ≥50% recall;
  operates ≤0.45).

### 3.5 Confirmatory preregistration (frozen; approval REQUESTED, NOT granted)

- Frozen rule (stated before any confirmation result): population = protocol-comparable
  U-Net-family runs reporting the common exploratory holdout (90 runs); cohort restriction k ≥ 200
  (5 runs); lexicographic ranking → **unique selection `B_unet_k200_clu_s7_20261207`**
  (holdout IoU 0.13282, `val_thr_frozen` 0.40, ckpt sha `50c18825e4a1773c…`). The Phase VI branch
  watches `phase6_runs` but adds no candidate unless it trains on k ≥ 200 under the identical
  protocol — none did.
- 26-unit cohort (24 ecological-site clusters; provinces Guangdong 8, Fujian 5, Shandong 5,
  Zhejiang 3, Jiangsu 2, Guangxi/Tianjin/Hebei 1 each; 62 expected S2 items over 25 units; unit
  `CNA10K-R00227-C00072` pre-declared MISSING_NO_2020_EO). Honest-rejection conditions F1–F7
  pre-declared (checksum, leakage, threshold/pad, preprocessing, cohort sufficiency, post-gate
  modification). Metric values carry no pass/fail gate — whatever the checkpoint achieves **is**
  the confirmatory result, reported verbatim with cluster bootstrap CIs (B = 10,000, seed 20261208)
  and pre-specified subgroups.
- **Status: Owner approval REQUESTED (§12 of the preregistration), NOT granted. The 26-unit labels
  have never been read; the gate refuses; the 16-cell holdout remains exploratory; the Reserve
  stays sealed.**

### 3.6 GOLD acquisition (GOLD = 0)

- China pipeline: 30 slots registered → 30 geometry-confirmed independent (min isolation
  **9.867 km** ≥ 4.9 km rule) → 30 evidence-searched → **15 promoted to ANNOTATION_QUEUE**
  (14 PRESENCE + 1 AMBIGUOUS); 8 kept ambiguous; 7 dropped (5 ABSENCE + 1 NO_EVIDENCE_FOUND +
  1 UNRELATED). Evidence classes: GOV_BULLETIN 17, PEER_REVIEWED 12, NONE_FOUND 1.
- **GOLD-promoted: 0.** Promotion requires (all MISSING today): on-grid imagery landed for the
  candidate cell, two independent qualified annotators + adjudicator (identities never fabricated),
  annotation provenance, per-source license verification (esp. China gov-bulletin redistribution
  rights), and adjudication records. `GOLD_REVIEW_STATUS.csv` has 0 stage-transition rows.
- Global registry: 179 rows — **S1 = 0** (no international species-level segmentation label under
  our control), S2 = 1 (ISP Castro Cove, hybrid-only, license UNKNOWN → internal-only),
  S3 = 146 (occurrence points), S4 = 5, S5 = 5 (generic marsh — never species truth), S6 = 22.
- Three concrete `CANDIDATE_NOT_GOLD` packages materialized:
  `GOLD_PKG_N2-9_YueqingBay.json`, `GOLD_PKG_N2-10_Xiangshui.json`,
  `GOLD_PKG_N2-24_CixiHangzhouBay.json` (reviewer fields UNKNOWN; no labels).

### 3.7 International research (diagnostics; zero new GPU inference)

- **P1 presence-background (labeled SDM-style diagnostic)**: on the native-target US Atlantic cells
  the frozen checkpoint's point responses are statistically indistinguishable from within-cell
  background — Z17N-R00362 (SC/GA) S. alterniflora AUC **0.445 [0.365, 0.532]**; Z18N-R00419 (VA)
  0.673 — while different-species UK marshes concentrate response at points (Essex anglica 0.854 /
  maritima 0.867; SW-NL 0.859; Calais 0.825) and near-zero-magnitude foliosa responses are
  point-concentrated (0.919). **Localization and magnitude dissociate; neither is species
  detection.**
- **P1 permutations (10,000)**: within-UK ordering maritima > anglica > townsendii (p < 1/10,000);
  anglica-vs-maritima collapses to p = 0.0807 when cell-controlled at Essex — the checkpoint
  responds to **Spartina-clade marsh structure, not species identity** (OQ-3 reinforced). The
  pooled anglica-vs-alterniflora contrast (+0.0608, p < 1/10,000) is cross-region and CONFOUNDED —
  descriptive only.
- **P3 SF Bay Landsat trajectory — RAN via GEE computations only** (no Drive export, no staging,
  no downloads; 30 m native resolution throughout): 748 growing-season scenes 2004–2009, 573 with
  <20% land cloud; reporting-region vegetation-proxy fraction flat (0.465→0.483, Δ +0.018) —
  **no treatment-era signal resolvable at region scale** (2025 net infested residue 72,869 m² ≈ 81
  Landsat px program-wide). Contains no model output; per-treatment dates MISSING (not invented).
  Phase V's metadata-level TODO_EXPERIMENT is closed as an availability-count verification.
- **P5 what transfers**: the marsh-vs-background NDVI/NDWI separation DIRECTION in all three
  Northern-Hemisphere regions under both marsh definitions; red band (B4) consistently the weakest
  discriminator; cross-region marsh-stratum overlap moderate (0.43–0.77). Region-specific: absolute
  medians, an Australia sign reversal under the point-buffer definition (NDVI d −0.86), and the US
  Pacific extreme separation (d ±2.1) driven by lagoon/estuary background composition.
- **P2**: species-conditioned native-vs-invaded shifts (anglica AU−UK NDVI +0.197, EU−UK +0.122)
  are pixel-level descriptive with hemisphere/platform/habitat confounds explicit; a true
  **S. alterniflora native-vs-invaded contrast is NOT_RUN** (no cell carries the species on its
  invaded West Coast range; OQ-4). China M3/M4 management declines are treatment-confounded model
  outputs quoted verbatim from the Phase V atlas manifest (no accuracy computable).

### 3.8 Atlas — parallel workstream

The Phase VI atlas is being produced **in parallel** by another agent
(`SPARTINA_ATLAS_PHASE_VI/` + `docs/atlas/ATLAS_DASHBOARD_PHASE_VI.html`); at this synthesis time
(2026-12-08) those files do **not yet exist** (existence checked). The Phase V atlas remains the
reference baseline: `atlas_phase_v/REGIONAL_PREDICTION_MANIFEST.json`,
`atlas_phase_v/ATLAS_UNCERTAINTY_REPORT.md`, `docs/atlas/ATLAS_DASHBOARD_PHASE_V_FINAL.html`
(6 China regions + 3 management cases + 10 international zero-shot panels; checkpoint
`B_unet_k200_clu_s42_20261207`, frozen thr 0.30). If the Phase VI atlas files exist when the
master record is read, cite them there; nothing in this report depends on them.

---

## 4. The six SpartinaFM dimensions (status table)

| # | Dimension | Status | Decisive evidence | Consequence for V7 |
|---|---|---|---|---|
| D1 | Multi-source label uncertainty (training) | **Strongest training requirement** — recipe SUPPORTED across 5 seeds; pairwise NOT_DISTINGUISHABLE | A4: mean 0.0955 ± 0.0263, p\* = 0.5000 exact every seed, no destabilization (Prototype A) | Adopt pool-exact pw-recalibrated soft objective as DEFAULT recipe, not as claimed superiority |
| D2 | Optical+SAR fusion (input width) | **Package-level SUPPORTED (5/5); SAR-content REJECTED** | B: 5/5 fusion > s2only (p = 0.0625 floor); architecture confound dz −3.992 (Prototype B) | 6-ch input-capable stem justified; no SAR-specific claims |
| D3 | Sub-token patch representation | **Strongest architecture requirement — SUPPORTED (replicated ×5)** | C4/C5 ×2.1–2.9 small-patch recall; C1 token ceiling 0.000 <1 ha, min detectable 1.0 ha (Prototype C) | C5-class hybrid backbone is the V7 core |
| D4 | Irregular temporal encoding | **NOT_RUN at architecture level** | T08 training contrast impossible (2020-only labels); Phase VI added no temporal arm | Design headroom only; no implemented temporal module |
| D5 | Missing modality | **NOT_RUN at architecture level** | T07 inference-time zeroing only (OOD by construction); no dropout-trained arm | Design headroom only |
| D6 | Geographic generalization | **Weakest axis — architecture will not fix it** | Phase V T02/T03 negative transfer; Phase VI intl AUC 0.445 native-target vs 0.83–0.87 UK; GOLD = 0 | Label/GOLD acquisition is the binding constraint |

Full reasoning and the explicit NOT-justified list: `SPARTINAFM_ARCHITECTURE_DECISION_V7.md`.

**V7 decision summary (3 lines):** the minimum architecture = **C5-class hybrid (≈2.5M params,
1-px output) extended with a 6-channel input stem, trained with the A4 pool-exact
pw-recalibrated multi-source objective as the default recipe**, with design headroom (not
implemented blocks) for irregular temporal inputs and missing-modality operation. **No large-scale
pretraining** is authorized or proposed — that requires a separate Owner decision. Explicitly NOT
justified: token-patch ViT at 10/30 m for small patches, SAR-specific capability claims, the
Phase V ~8× magnitude, >5-seed-unproven additions (C2/C3), temporal modules without a T08 training
contrast, and any architecture fix for geographic transfer.

---

## 5. Limitations (stated, not hidden)

1. **n = 2 anchor pairs (Prototype A)**: A1/A2 anchors exist only at seeds {42, 17}; retraining is
   prohibited; the paired tests sit at their exact floor p = 0.5000 and cannot reach significance
   by construction. Cross-seed evidence is descriptive.
2. **C2/C3 are screening-only** (1 seed each), eliminated by the pre-registered Stage-1 rule; their
   numbers must not be quoted beyond screening.
3. **k ≤ 150 throughout Phase VI training**; both Phase V T06 and Phase VI seed-42 fusion kept
   epoch-0 models — the recipe's "training" contribution at this scale is close to initialization
   plus one balanced pass, capping what arm comparisons prove about learned features.
4. **The exploratory 16-cell holdout is the only evaluation surface** (36 positive-bearing items;
   shared dependence structure across every comparison); no new holdout was created; the 26-unit
   confirmatory cohort is frozen but **unspent pending Owner approval**.
5. **GOLD is still 0**; all label-quality conclusions rest on SILVER sources whose 48.5%
   contradiction (Phase V) is the motivation for D1 — no GOLD-verified confirmation exists.
6. **C1's negative is a lower bound under documented 4/6-band degradation** (SWIR mean-filled);
   LoRA/full fine-tuning not attempted (out of prototype scope).
7. **Ablation zeroing is OOD by construction** (0 = band mean): ablation deltas bound, not isolate,
   information contributions.
8. **Threshold selection on 3 P2 val items** is the dominant variance source in the fusion
   protocol — the fixed-0.5 sensitivity analysis exists precisely to expose this.
9. **International results are checkpoint-conditional diagnostics** (frozen checkpoint's own China
   holdout IoU 0.079): presence-only semantics, no IoU/F1/accuracy anywhere; native-vs-invaded
   contrast NOT_RUN; SF Bay trajectory has no model output.

---

## 6. Negative-results register

| Result | Evidence | Status |
|---|---|---|
| SAR unique information beyond architecture/input-width effects | Prototype B ablations (2/3, 1/3; confound dz −3.992) | REJECTED (NOT DEMONSTRATED) |
| Frozen Prithvi + trainable conv head recovers small patches | Prototype C C1 (0.000 recall <1 ha; min detectable 1.0 ha) | SUPPORTED negative |
| FPN (C2) / conv-refinement (C3) beat C4/C5 | Stage-1 standings (0.0099 / 0.0024 vs 0.0651 / 0.0348) | Eliminated by pre-registered rule (screening only) |
| SegFormer-b0 as small-patch solution | C pooled metrics (IoU 0.0246; boundary F1 worse than U-Net) | Negative |
| A4 pairwise superiority over anchors | Prototype A n = 2 floor (p = 0.5000 both pairs) | NOT_DISTINGUISHABLE |
| k = 150 strengthens the fusion ordering | Prototype B k=150 (3/2, p = 0.3125) | Not supported (mixed) |
| Region-scale SF Bay Landsat resolves the ISP treatment | Priority 3 (flat trajectory, Δ +0.018; residue ≈ 81 px) | Negative at region scale |
| Cell-controlled species-identity response (anglica vs maritima at Essex) | Priority 1 permutations (p = 0.0807) | Not significant |
| S. alterniflora native-vs-invaded representation contrast | Priority 2 scope (no invaded-range cell; OQ-4) | NOT_RUN |
| GOLD promotion without human annotation chain | GOLD report (0 rows; all requirements MISSING) | Blocked by design |
| Confirmatory evaluation executed | Preregistration gate (refuses without approval) | Blocked pending Owner approval |

---

## 7. Reproducibility index (file map)

All paths relative to `benchmarks/spartinashift/v1_benchmark/phase2/` unless noted.

**Decision & registry (this synthesis)**
- `SPARTINAFM_ARCHITECTURE_DECISION_V7.md` — the P3 decision
- `SCIENTIFIC_CLAIM_REGISTRY_V2.csv` — 40 claims (Phase VI + V1 revisions; 8-column V1 schema)

**P0 audit**
- `PHASE_V_FINAL_INTEGRITY_AUDIT.md` (repo root) — run accounting, completeness, traceability, GPU 0

**Prototype A**
- `PHASE_VI_A4_SCIENTIFIC_REPORT.md` · `PHASE_VI_A4_RESULTS.csv` (9 rows)
- Runner: `scripts/benchmarks/spartinashift/run_phase6_prototype_a.py`
- Run dirs: `work/experiments_phase3/p6_prototype_a/PA_A4_k100_s{17,2026,7,123}/`;
  analysis: `work/experiments_phase3/p6_prototype_a/PHASE_VI_A4_ANALYSIS.json`

**Prototype B**
- `PHASE_VI_FUSION_SCIENTIFIC_REPORT.md` · `PHASE_VI_FUSION_RESULTS.csv` (41 rows)
- Runner: `scripts/benchmarks/spartinashift/run_phase6_prototype_b_fusion.py`
- Run dirs: `work/experiments_phase3/p6_prototype_b/PB_*/`

**Prototype C**
- `SMALL_PATCH_SCIENTIFIC_REPORT.md` · `HIGH_RESOLUTION_REPRESENTATION_RESULTS.csv` (23 rows)
- Runner: `scripts/benchmarks/spartinashift/run_phase6_prototype_c.py`
- Run dirs: `work/experiments_phase3/p6_prototype_c/PC_*/` (+ `PROGRESS.json` incl.
  `stage2_selection`, `holdout_patch_geometry.json`)

**Confirmatory preregistration**
- `CONFIRMATORY_EVALUATION_PREREGISTRATION.md`
- Script: `scripts/benchmarks/spartinashift/run_phase6_confirmatory_eval.py` (CPU-only; gated)

**GOLD**
- `GOLD_PHASE_VI_ACQUISITION_REPORT.md` · `GOLD_NEW_CANDIDATE_REGISTRY.csv` ·
  `GOLD_EVIDENCE_REGISTRY.csv` · `GOLD_REVIEW_STATUS.csv` ·
  `GOLD_PHASE_VI_ANNOTATION_PACKAGES/` (3 CANDIDATE_NOT_GOLD packages) ·
  `GOLD_SITE_EVIDENCE_PACKS/`

**International**
- `PHASE_VI_INTERNATIONAL_SCIENTIFIC_REPORT.md`
- CSVs: `PHASE_VI_INTL_SPECIES_RESPONSE_PROFILES{,_PER_PRODUCT}.csv`,
  `PHASE_VI_INTL_DET_TOL_CURVES.csv`, `PHASE_VI_INTL_PRESENCE_BACKGROUND_AUC.csv`,
  `PHASE_VI_INTL_PERMUTATION_TESTS.csv`, `PHASE_VI_INTL_PERCELL_ENV_STATS.csv`,
  `PHASE_VI_INTL_NATIVE_INVADDED_SHIFTS.csv`, `PHASE_VI_INTL_MARSH_SEPARABILITY.csv`,
  `PHASE_VI_INTL_FEATURE_OVERLAP_MATRIX.csv` (+ `.png`),
  `PHASE_VI_INTL_SFBAY_LANDSAT_SCENE_COUNTS.csv`,
  `PHASE_VI_INTL_SFBAY_LANDSAT_TRAJECTORY_{REGIONS,SUBAREAS}.csv`,
  `PHASE_VI_INTL_MANAGEMENT_CHANGE_SUMMARY.csv`
- Scripts: `scripts/benchmarks/spartinashift/run_phase6_intl_{species_response,native_invaded,sfbay_gee,management_summary}.py`

**Atlas**
- Phase V baseline: `atlas_phase_v/` (manifest + uncertainty report + panels) ·
  `docs/atlas/ATLAS_DASHBOARD_PHASE_V_FINAL.html`
- Phase VI: produced in parallel (`SPARTINA_ATLAS_PHASE_VI/` +
  `docs/atlas/ATLAS_DASHBOARD_PHASE_VI.html` expected; not present at synthesis time — see MASTER)

**Predecessors (cross-referenced baselines)**
- `PHASE_V_FINAL_SCIENTIFIC_REPORT.md` · `SCIENTIFIC_CLAIM_REGISTRY.csv` (V1) ·
  `SPARTINAFM_EVIDENCE_BASED_DECISION_V6.md` · `SPARTINASHIFT_V2_SCIENTIFIC_REPORT.md` ·
  `MULTISOURCE_LABEL_SCIENTIFIC_REPORT.md` · `SMALL_PATCH_RESOLUTION_ANALYSIS.md` ·
  `INTERNATIONAL_OOD_SCIENTIFIC_REPORT.md` · `INTERNATIONAL_PRESENCE_ONLY_RESULTS.csv`

---

## 8. Discipline compliance record

- **GPU policy**: 58 new Phase VI training runs, all on physical GPU 1 under the <4 GiB launch
  gate (nvidia-smi checked immediately before every launch), ≤2 concurrent Phase VI runs, no
  foreign workload displaced; **GPU 0 zero occurrences** (scheduler-level assertion, verified by
  re-reading all three `PROGRESS.json` files). International/preregistration/GOLD work: CPU-only
  artifact reuse; SF Bay pass used light GEE computations only (no Drive export, no scene staging,
  no downloads — M0 bulk-download rule respected).
- **No Reserve contact**: 24-cell Reserve untouched; disjointness asserted in the preregistration
  dry-run.
- **No test-cohort tuning**: the 26-unit `stage_d_eval` labels were never read (1,825 logged
  raster opens, 0 confirmation-label opens); the confirmatory gate refuses without
  `SPARTINA_CONFIRMATORY_APPROVED=1`; **Owner approval is REQUESTED, NOT granted** — nothing in
  this report presumes it.
- **No duplicate training / no historical overwrite**: every Phase V reuse checksum-re-verified
  through the original code path (A4 s42, A1/A2 anchors, B_unet/B_segformer baselines, saved
  probability maps); quarantined dirs preserved.
- **PR #22 OPEN — never merged; no submissions; no promotional claims.**
- **Honest reporting**: negative results registered (§6); REVISED markers recorded in
  `SCIENTIFIC_CLAIM_REGISTRY_V2.csv` (V1 P4-01/P8-Q6 magnitude correction; V1 P5-04
  single-seed-superiority revision); the Phase V T06 CPU-execution discovery recorded in the
  source report and registry rather than silently patched.
