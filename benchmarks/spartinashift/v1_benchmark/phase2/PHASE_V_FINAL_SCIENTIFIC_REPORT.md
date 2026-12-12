# Phase V Final Scientific Report — Spartina Earth consolidation (P0–P8)

**Date:** 2026-12-08 · **Branch:** `reboot/spartina-earth-m2-7-repair` (PR #22 — NEVER merge)
**Author:** P8 final-synthesis agent · **Companion documents:**
`SPARTINAFM_EVIDENCE_BASED_DECISION_V6.md` (the decision) ·
`SCIENTIFIC_CLAIM_REGISTRY.csv` (40 claims with status and forbidden-overreach columns)

This report consolidates the completed Phase V experiment matrix. Every number was read back
from the deliverable files cited; fragile numbers carry their fragility in the same sentence.

---

## (i) Executive summary — what Phase V established and what it refuted

**Established (highest-confidence results):**

1. **Label-source inconsistency is the binding bottleneck.** The two SILVER 2020 sources
   contradict each other on **48.5% of shared positive pixels (285.1 km², pooled Jaccard 0.515)**
   across a full 227-unit census, and that disagreement predicts holdout error under **every**
   supervision design tested (r = 0.41–0.80 per cell, 6/7 permutation p ≤ 0.0037). The phase's
   best run — **A4 pw-recalibrated soft supervision, holdout IoU 0.1162 / F1 0.2082** — was
   produced by fixing a single calibration parameter (pw → fixed point p* = 0.5, pool-exact
   pw_rec = 219.0), lifting soft multi-source supervision ~24× out of the C2 collapse (≤0.005).
   One-seed caveat stated in the same breath.
2. **Optical+SAR fusion carries a large real signal** at the supervised U-Net level: fusion
   **0.0596 vs S2-only 0.0076** (~8×, disjoint CIs) with a controlled paired design, and
   modality-drop shows **SAR carries the signal** (S1-zeroed −76% vs S2-zeroed −30%). Exploratory,
   single seed-pair — the fragility is stated, the effect is the largest in the phase.
3. **Seed-to-seed training variance dominates the scaling matrix**: 67.6% of total SS
   (σ ≈ 0.031 IoU) vs a non-significant data-scale main effect (p = 0.103/0.16), with a real
   architecture × scale interaction (19.8%, p = 0.030) that reorders model rankings
   (DualHead best k ≤ 20; U-Net best k ≥ 100).
4. **Patch-token resolution is architecturally mismatched to the target**: median patch
   **0.27 ha**; **96.5% of 5,575 components < one Prithvi token (23.04 ha)**. Measured, not simulated.
5. **The international evidence base is now exact**: 27,540 independent occurrence records with
   the 43-record gap fully accounted for (ALA `LOCATION_NOT_SUPPLIED`), taxa never mixed.

**Refuted / honestly negative:**

6. **Foundation models do not improve sample efficiency** under the tested conditions: both
   official checksummed backbones (frozen + head) lose to every scratch architecture at every
   budget (best FM k=20 IoU 0.0024 vs scratch 0.0594) — **lower bounds under documented band
   degradation** (Prithvi 4/6 S2 bands, AnySat 4/10).
7. **The geographic-diversity hypothesis is rejected at small budgets** (G01 concentrated beats
   G02/G03 at k ≤ 50; k=50 G03−G01 = −0.090, p = .014, dz = −1.87), with the mechanism shown to
   be spatial locality (IoU 0.130 < 200 km → 0.010 > 1600 km), not generalization quality; the
   k=100 U-Net reversal (G03 0.0718 > G01 0.0499) is not significant (Wilcoxon p = 0.44/0.13).
8. **No stable data-scaling law exists in the grid**: power-law fits non-identifiable for all
   four models; only log fits identifiable (R² ≤ 0.17) with sign-flipping slopes; no pairwise
   model difference survives Holm across 42 tests (exact Wilcoxon floor 0.0625 at n = 5).
9. **Observation-head supervision (A3) is not distinguishable from the flat dual-head (A2)**
   at n = 2 (Wilcoxon p = 1.0) — an honest negative; the disagreement→error correlation survives
   A3, so contradiction masking alone does not remove the error.
10. **Cross-region transfer within China is essentially negative** except into Jiangsu
    (T02 folds 0.0096–0.0322; T03 Jiangsu 0.1057 the only transferring fold), and one of five
    k=200 seeds collapses to 0.0018 (T01 mean 0.0831 ± 0.0441).

**What was blocked by data, not by analysis:** supervised cross-sensor (T05 — no labeled
Landsat), sparse-temporal training contrast (T08 — all labels 2020-only), cross-year accuracy
(T04 — treatment-confounded, no 2024/2025 labels), international species-level transfer
(I1 — 0 segmentation labels). **The 26-unit stage_d_eval confirmation cohort was never read**;
every evaluation in Phase V is exploratory.

**The SpartinaFM decision (full argument in `SPARTINAFM_EVIDENCE_BASED_DECISION_V6.md`):**
the bottleneck is label quality/consistency, not architecture scale or pretraining; any
SpartinaFM must resolve 0.27 ha patches (sub-token tokens or conv/hybrid decoders); multimodality
(optical+SAR) is justified; large-scale pretraining is **not** justified by current evidence; and
exactly two targeted prototypes are authorized — (1) pw-recalibrated soft multi-source
supervision at scale with ≥5 seeds, (2) S2+S1 fusion at larger k with ≥5 seeds on a checksum-matched
item lineage. Everything else is NOT JUSTIFIED by current evidence.

---

## (ii) Methods and provenance summary

**Run census (file-verified):**

| Workstream | New runs | Nature | Verification |
|---|---|---|---|
| P1 spatial scaling | 180 (135 deep on cuda:0 + 45 RF on CPU) | historical training + full re-analysis | 180/180 verified (config, metrics, checksums, selection == k, queue/holdout prefix match) |
| P2 geographic diversity | 90 (U-Net GPU + RF CPU) | new training | 90/90, 0 failures (`PROGRESS.json`) |
| P3 foundation models | 8 FM runs (frozen backbone + head) | new training | scratch runs reused, dataset checksums asserted equal per (k, seed) |
| P4 SpartinaShift V2 | 8 new training runs (6 LOO folds + 2 T06 arms) + 4 inference-only T07 variants + T04 label-free inference | mixed | 7 of 8 fell back to CPU per GPU policy; 1 fold on policy GPU 1; device recorded per row |
| P5 multi-source labels | 3 new runs (A3 ×2, A4 ×1 on GPU 1) + 7 reused/re-scored arms | mixed | A1/A2 reuse re-verified by dataset checksum; C2/C3 artifacts untouched |
| P6 international | 1 light inference pass (26 S2 products, GPU 2) | inference-only | read-only wrt checkpoints |
| P7 atlas | inference-only (6 China regions + 3 management cases + 10 intl panels) | inference-only | checkpoint sha + config sha recorded in manifest |

Total: **289 training runs** (281 new/reused-training + 8 FM) plus inference-only work; RF runs
are CPU by design. No run was deleted or renamed; quarantined dirs (3 P1 smoke tests, 134
interrupted sweeps, P5 pre-fix attempts) are preserved and excluded from counts.

**Frozen artifacts (identical across all workstreams):**
`TRAINING_QUEUE_V3.json` sha `e6e336f6…` (227 dev units / 44 ecological-site clusters);
frozen 16-cell spatial holdout sha `0a064242…` (36 products, 15 adjacency site groups);
SpartinaSet Registry V3 `A4_FROZEN_2026-12-07` (Stage D registry frozen after A3 FINAL QA_PASS);
26-unit stage_d_eval confirmation cohort frozen and unread; sealed Reserve untouched (asserted by
queue-loader collision checks). Owner P0 additionally froze the unit-accounting lineage
(185→183→157+26; 60 clusters / 44 train-eligible) and the 223-orphan lineage.

**Checkpoints and weights (checksummed):** primary atlas/checkpoint `B_unet_k200_clu_s42_20261207`
ckpt sha256 `fb3e165b…` (config sha `755c08ef…`), uncertainty twin s17 `104e8d15…`;
Prithvi-EO-2.0-300M weights sha256 `faab2c8b…` (Apache-2.0, HF commit `9eb1b110…`);
AnySat base sha256 `ce124652…` (MIT) — both byte-identical to official files and matched to the
D1/D2 audit records.

**Evaluation discipline (uniform):** frozen 16-cell spatial holdout, pooled IoU at each run's
frozen validation threshold (P2-positive-val sweep 0.30–0.70, identical protocol to Phase IV);
0.50-threshold sensitivity rows; cluster-level bootstrap (16 cells, B = 10,000) for P1; paired
statistics over shared seeds with Holm correction; "not distinguishable" language enforced for
non-significant results; **no PR-AUC exists in any metrics file** (precision/recall at two
thresholds reported instead — stated, not papered over); every P4/P5/P6 evaluation flagged
**exploratory**.

**GPU policy compliance (logged):** P5 scheduler enforced the cross-agent cap (GPU 1 only for
P5 runs, <4 GB memory gate, 900 s polling, quarantines recorded); P4 ran 7/8 training runs on
CPU after a foreign job occupied GPUs 1/2, taking policy GPU 1 for one fold; P6 used a single
light pass on GPU 2; GPUs 0/3/7 were never touched by P4–P7; `wall_sec` recorded per run in all
CSVs.

---

## (iii) Per-workstream results (P1–P7)

### P1 — Spatial scaling matrix (180 runs)

Design: 4 models {RF, U-Net, SegFormer-B0, DualHead (S1+S2)} × k ∈ {5…200} × 5 seeds, cluster-stratified
(`clu`, 140 runs) + plain-random controls (`sel`, 40 runs); frozen 16-cell holdout; per-run
threshold freeze; Holm over the 42-test family; cluster-level bootstrap; two-way variance
decomposition; scaling-law fits with identifiability checks.

Key numbers: curves table §4.1 of `SPATIAL_SCALING_SCIENTIFIC_REPORT.md` (all IoU ≤ 0.09;
U-Net k=200 0.083 ± 0.049 best); variance decomposition (seed 67.6% / model 6.0% / k 6.6% ns /
model×k 19.8% p = 0.030 at thr 0.30; 61.1 / 14.8 / 5.2 / 19.0 p = 0.020 at thr 0.50);
DualHead negative scaling (0.059 → 0.020; log slope +0.0118 ± 0.0046); seed-sd does not shrink
with k; clu vs sel 7/8 favor sel (sign-test p = 0.07); regional heterogeneity descriptive only
(East-China-Sea/Yellow-Sea cells score highest; three regions are single cells → no regional test
possible). **Answer set: §7 of the P1 report; no stable scaling law; ranking reorders; nothing
survives Holm.**

### P2 — Geographic diversity (90 runs)

Design: G01 concentrated / G02 dispersed / G03 ecological × k ∈ {20, 50, 100} × 5 seeds ×
{U-Net, RF}; exact matching on k, universe, seeds, recipe, eval provenance, year, label-source
mix; **unmatched on cluster count (by treatment design) and positive-km² support (G01 carries
2–4× more at every budget)**.

Key numbers: U-Net k=50 G01 0.1015 ± 0.0451 vs G02 0.0282 / G03 0.0115 (G02−G01 −0.073 p = .030
dz = −1.47; G03−G01 −0.090 p = .014 dz = −1.87); k=100 U-Net reversal G03 0.0718 > G02 0.0672 >
G01 0.0499 (Wilcoxon p = 0.44/0.13, ns); G01 distance decay 0.1297 (<200 km) → 0.0096
(>1600 km), r = −0.332; RF concentrated-favoring at every budget (ns individually). **Causal
geographic interpretation is blocked** (`GEOGRAPHIC_DIVERSITY_MATCHING_AUDIT.md` §"What claims
are blocked").

### P3 — Foundation models (8 FM runs vs the 180-run scratch matrix)

Weights official and checksummed; adaptation = frozen backbone + trainable conv head only
(LoRA NOT RUN — peft absent; full fine-tuning NOT RUN — GPU budget); inputs band-degraded and
recorded per band (Prithvi SWIR mean-filled; AnySat 4/10 zero-filled). **FM sample efficiency:
NO** — every (model, k) effect negative (best FM k=20 0.0024 ± 0.0024 vs scratch dual-head
0.0594 ± 0.0686; k=100 AnySat 0.0103 vs U-Net 0.0410); ranking budget-dependent with FM never
top. **Small-patch analysis:** median 0.27 ha; 96.5%/96.6% of train/holdout components below one
Prithvi token; 19.2%/14.9% of positive pixels sub-token → Prithvi's deficit is an architectural
resolution limit; AnySat's 30 m token has no such ceiling. **FM-level SAR complementarity NOT
RUN** (dataset-checksum comparability) — the optical/SAR question stays open at FM level.

### P4 — SpartinaShift V2 (41 result rows)

Track verdicts (`SPARTINASHIFT_V2_SUPPORT_MATRIX.csv`): T01 EXECUTED (5 seeds: 0.0794 / 0.1022 /
0.0018 / 0.1328 / 0.0991; mean 0.0831 ± 0.0441); T02 EXECUTED (folds 0.0096 / 0.0264 / 0.0322);
T03 EXECUTED (Jiangsu 0.1057 the only transferring fold; provse 0.0096; provsouth 0.0477);
T04 PARTIAL (label-free, 3 G2 cells, treatment-confounded); **T05 DATA_BOUND** (S1 520 + S2 526
QA-pass 2020 products; no labeled Landsat anywhere); **T06 EXECUTED — fusion 0.0596 [0.0172,
0.0911] vs S2-only 0.0076 [0.0021, 0.0128]**; **T07 EXECUTED — S1-drop −76% / S2-drop −30%**
(full 0.0405; padding artifact 0.0405-vs-0.0596 recorded); T08 PARTIAL (tertiles EARLY 0.0471 /
MID 0.0697 / LATE 0.0527 from existing predictions; training contrast NOT RUN). The identical
T02-centralseg / T03-provse pooled IoU (0.0096) is by-design cohort overlap, documented, not a
bug. **All 8 not-claimable items of the P4 report remain binding.**

### P5 — Multi-source label science (227-unit census + A1–A4 arms)

Census: shared binary-valid domain 32,495,888 px; **contradiction 285.1 km² = 48.5% of shared
positive px; Jaccard 0.515**; per-unit median 0.304; segment heterogeneity (South China Sea
contradiction 74.7%); asymmetric one-sided coverage (GEODATA valid domain subsumes CMSA's).
Mechanism: C2 soft collapse = weighted-BCE calibration mismatch, verified exactly (p* = 0.3204
at pw = 31.267; pool-exact pw = 108.55 for p* = 0.5). Arms: A1 0.0892/0.0488; A2 0.0073/0.0355
(dual-head carries an interference cost); **A3 0.0174/0.0085 — NOT distinguishable from A2
(Wilcoxon p = 1.0, n = 2)**; **A4 0.1162 / F1 0.2082 (pw_rec = 219.0, one seed)** — best observed
run, delta over A1 (0.0270) within A1's seed spread (0.0404). Disagreement→error correlation:
r 0.409–0.804 across all 7 runs. UNKNOWN-protocol robustness |ΔIoU| ≤ 0.0024. Identifiability
bound: no GOLD → no true-distribution claim anywhere.

### P6 — International OOD (presence-only)

Reconciliation: 29,250 raw → 29,207 coordinate-bearing → **27,540 independent records**
(43 = ALA `LOCATION_NOT_SUPPLIED`, 37 × townsendii herbarium specimens; dedup 1,593 GBIF↔iNat +
34 GBIF↔ALA + 40 fallback). Presence-only diagnostics of `B_unet_k200_clu_s42` (own China IoU
0.079): native US alterniflora **0.034** @150 m; UK anglica **0.317**; foliosa **0.000**;
maritima 0.207; ×townsendii 0.006 — a clade/generic-marsh conflation diagnostic, never a
detection claim. Representation analysis: region strata differ strongly in NDVI/NDWI medians
(environment characterization, not species ID); **Calais cell: 1,901 points vs Worthington marsh
fraction exactly 0.0000** — points ≠ mapped extent. **I1 DATA_BOUND** (0 international
species-level segmentation labels). SF Bay: peak years 2004–2009 verified from ISP attributes;
**1,280 Landsat 5/7 scenes metadata-level** (L5 599 / L7 681; 786 growing-season), usable-scene
verification TODO_EXPERIMENT; per-treatment dates MISSING, not invented. Twelve explicit
not-claimable items in the P6 report remain binding.

### P7 — Spartina Atlas real-inference maps

Checkpoint `B_unet_k200_clu_s42` (sha `fb3e165b…`, thr 0.3), uncertainty proxy vs s17
(`104e8d15…`), dataset checksum re-verified (n_items = 476). China regions (single cell each,
descriptive): **Shanghai 28.2429 vs CMSA 29.475 km² evaluable** (best); **Jiangsu FN 20.313 km²**
(worst single FN); **Fujian FP-dominated** (top FPs 0.2844+0.1224+0.0963 vs FN 0.0063 km²);
Guangdong closest in relative terms (0.396 vs 0.4077). Management cases: R00348-C00155
(5.6754 → 1.0062 → 0.7173 km²), C00156 (8.4033 → 2.6433 → 0.7875), R00342-C00158/M4
(11.8116 → 13.5909 → 7.0614) — **all treatment-confounded** (M3 2024-autumn = PRE, treatment
started 2024-12). 10 international zero-shot panels with presence-point overlays (plausibility
screening only). Seed-disagreement proxy 0.004–0.113, explicitly not calibrated. Dashboard:
`docs/atlas/ATLAS_DASHBOARD_PHASE_V_FINAL.html`.

### P0 — Integrity spine

180/180 B-scaling verified; 7-class label pre-deletion guards audited in code; unit accounting
frozen (185→183→157+26; 60 clusters / 44 train-eligible); 223-orphan lineage recorded; Registry
V3 `A4_FROZEN`; Stage D FINAL QA_PASS (813/813 landed, 0 failures, 1,626/1,626 files sha-OK,
independent raster re-read 1,626/1,626 OK, 11 honest no-EO cells documented).

---

## (iv) The eight answers (table)

| Q | Question | Verdict | Key evidence | Status |
|---|---|---|---|---|
| Q1 | Data expansion → generalization? | Directionally yes for U-Net (0.011→0.083, k=20→200); k ns (p = 0.103/0.16); seed variance 67.6%; DualHead hurt (0.059→0.020); no identifiable law | P1 | DIRECTIONAL |
| Q2 | Geographic diversity independent value? | Reversed at k ≤ 50 (G03−G01 −0.090 p = .014); locality mechanism (0.130→0.010, r = −0.332); k=100 U-Net-only reversal ns (p = 0.44); confounds unmatched | P2 | REJECTED (small budgets) / DIRECTIONAL (k=100) |
| Q3 | Multi-source labels a major bottleneck? | 48.5% contradiction (285.1 km², Jaccard 0.515); predicts error for every design (r 0.41–0.80); A4 calibration fix 0.0048→0.1162 | P5 | SUPPORTED |
| Q4 | Foundation models improve data efficiency? | NO (0.0024 vs 0.0594 at k=20; 0.0103 vs 0.0410 at k=100) — lower bounds under band degradation; LoRA/full-FT NOT RUN | P3 | SUPPORTED (negative) |
| Q5 | Small patches resolution-limited? | Median 0.27 ha; 96.5% of components < 1 Prithvi token; 19.2%/14.9% of positive pixels sub-token — architectural | P3 | SUPPORTED |
| Q6 | Optical/SAR stable complementarity? | Fusion 0.0596 vs 0.0076 (~8×, disjoint CIs); S1-drop −76% vs S2-drop −30%; single seed-pair, exploratory; FM level NOT RUN | P4 T06/T07 | SUPPORTED (supervised level) |
| Q7 | Temporal sparsity limits? | Tertiles 0.0471/0.0697/0.0527 (MID highest, modest spread); training contrast NOT RUN; T04 treatment-confounded | P4 T08/T04 | DIRECTIONAL (weak) |
| Q8 | International cross-domain reveals new representation problems? | Weak-transfer + clade-conflation diagnostics (native 0.034 vs UK anglica 0.317 vs foliosa 0.000); 27,540-record exact evidence base; I1 DATA_BOUND | P6 | SUPPORTED (diagnostics) / DATA_BOUND (transfer) |

Full argument and the research decision: `SPARTINAFM_EVIDENCE_BASED_DECISION_V6.md`.

---

## (v) SpartinaFM decision summary

The evidence supports: **(a)** the bottleneck is label quality/consistency (Q3), not architecture
scale or pretraining; **(b)** patch-based ViT token resolution is architecturally mismatched to
0.27 ha median patches — any SpartinaFM must resolve sub-token patches (higher-res tokens or
conv/hybrid); **(c)** SAR fusion carries real signal → multimodality is justified; **(d)**
large pretraining is NOT justified by current evidence (Q4 negative; seed variance dominates;
data scaling not established); **(e)** exactly two minimal targeted prototypes are authorized,
each fixing a documented method flaw: **pw-recalibrated soft multi-source supervision at scale
(≥5 seeds)** and **S2+S1 fusion at larger k with ≥5 seeds on a checksum-matched item lineage**.
Everything else — bigger backbones, new pretraining runs, new loss families, more selection
modes, supervised international or cross-sensor expansion — is **NOT JUSTIFIED** by this phase's
evidence. No paper-driven problems were proposed. Full text:
`SPARTINAFM_EVIDENCE_BASED_DECISION_V6.md` §2.

---

## (vi) Limitations (binding for every number above)

1. **5 seeds everywhere.** Exact Wilcoxon floor p = 0.0625; paired t CIs wide; the Holm-corrected
   42-test family leaves no pairwise model significance. P1 is powered for variance
   decomposition, not ranking.
2. **Pooled 16-cell spatial holdout.** One ecosystem-wide spatial split; regional metrics are
   descriptive (three regions are single cells); the frozen holdout layout weights regions and
   interacts with P2's concentrated selections; the threshold-freeze val cell is a single
   Shanghai cell.
3. **Cluster saturation k ≥ 50** (44 clusters): below k = 50, cluster count co-varies with k, so
   the "data scale" axis is partly a site-diversity axis; the site-count curve has independent
   support only at 5/10/20/44 clusters.
4. **Unmatched P2 covariates.** Positive-km² support (2–4× for G01) and cluster/province coverage
   are unmatched by treatment design; causal geographic attribution is blocked.
5. **Band-degraded FM lower bounds.** Prithvi 4/6 S2 bands (SWIR mean-filled), AnySat 4/10
   (zero-filled); FM conclusions cover frozen-backbone adaptation only (LoRA/full-FT NOT RUN).
6. **One-seed A4.** The phase's best run is a single seed; its delta over A1 is within A1's own
   seed spread. A3 is n = 2 with a pre-registered power caveat (expected effect < 1% of the loss
   domain).
7. **Low absolute IoU regime (0.001–0.20 everywhere).** All differences are fragile at this
   level; conclusions are about relative structure, never deployable quality. Background-weak
   SILVER semantics bias precision upward by definition; IoU is not comparable to field-verified
   accuracy.
8. **Exploratory status and the unspent confirmation cohort.** All evaluations are exploratory;
   the 26-unit stage_d_eval cohort was never read. **Recommended first action of the next
   phase: a pre-specified confirmatory protocol** (arms, seeds, thresholds, success criteria
   frozen before the first evaluation) spending that cohort once, Owner-controlled, on the two
   live candidates (pw-recalibrated soft supervision; S2+S1 fusion).
9. **No PR-AUC** exists in any metrics file (thresholded precision/recall reported instead);
   1 missing P1 `train.log` and 10 missing thr05 blocks are documented, not imputed.
10. **Temporal and cross-sensor domains are data-bounded** (T04/T05/T08, I1) — the corresponding
    questions are open because labels do not exist, not because they were answered.

---

## (vii) Negative-results register

| # | Negative result | Where |
|---|---|---|
| 1 | FM sample efficiency: NO at every (model, k), lower bounds under band degradation | P3 report §2 |
| 2 | No stable scaling law; power-law non-identifiable; log slopes sign-flip (R² ≤ 0.17) | P1 report §6 |
| 3 | No pairwise model difference survives Holm (42 tests) | P1 report §5.1 |
| 4 | Seed variance does not shrink with k | P1 report §4.5 |
| 5 | DualHead hurt by more data (0.059 → 0.020) — directional | P1 report §4.1, §7.3 |
| 6 | clu never beats sel (7/8 favor sel, sign-test p = 0.07) | P1 report §4.4 |
| 7 | Geographic-diversity hypothesis rejected at k ≤ 50 | P2 report §6 |
| 8 | A3 observation heads: not distinguishable from A2 at n = 2; disagreement-error correlation survives | P5 report §3.3 |
| 9 | C2 soft supervision collapsed (fixed point 0.3204 at the grid's bottom edge) — mechanism verified | P5 report §2 |
| 10 | Cross-estuary transfer essentially negative (0.0096–0.0322); only Jiangsu transfers (0.1057) | P4 report T02/T03 |
| 11 | One of five k=200 seeds collapses (0.0018) | P4 report T01 |
| 12 | Native-range US alterniflora detection near zero (0.034 @150 m); foliosa 0.000 — conflation, not detection | P6 report P6.2 |
| 13 | Occurrence points ≠ mapped extent (Calais 1,901 points vs Worthington 0.0000) | P6 representation analysis §2 |
| 14 | OBIS queries: 0 records (honest zeros recorded) | P6 report P6.1 |
| 15 | GBIF establishmentMeans unusable as a nativity label (all 188 "introduced" US alterniflora records are Alaska) | P6 representation analysis §5 |
| 16 | T02-centralseg ≡ T03-provse (0.0096) — by-design overlap, not a transfer success | P4 report cross-track note |

---

## (viii) Reproducibility index

All paths relative to `benchmarks/spartinashift/v1_benchmark/phase2/` unless noted.

| Workstream | Reports / data | Figures | Scripts | Run dirs |
|---|---|---|---|---|
| P0 | `STAGE_D_UNIT_RECONCILIATION.md`, `STAGE_D_FINAL_ACQUISITION_REPORT.md`, `STAGE_D_ACCEPTANCE_QA.json`, `STAGE_D_EXPORT_INDEX.json`, `STAGE_D_FINAL_QA_REPORT.json`, `datasets/spartinaset/SPARTINASET_REGISTRY_V3.json` (+ `…_LABEL_SUPPORT_COMPANION.json`) | — | acquisition pipeline (per manifest) | `work/spartinaset/stage_d/` |
| P1 | `SPATIAL_SCALING_SCIENTIFIC_REPORT.md`, `SPATIAL_SCALING_FINAL_RESULTS.csv` (180 rows), `SCALING_VARIANCE_DECOMPOSITION.csv`, `SCALING_CURVES_MEAN_STD.csv`, `SCALING_PAIRED_MODEL_COMPARISONS.csv` (168 rows), `SCALING_BOOTSTRAP_CELL_CI.csv`, `SCALING_LAW_FITS.csv`, `SCALING_SEED_STD.csv`, `SCALING_VS_CLUSTER_COUNT.csv`, `SCALING_REGIONAL_IOU.csv`, `SCALING_ANALYSIS_SUMMARY.json` | `SCALING_PUBLICATION_FIGURES/` FIG01–FIG07 (png+pdf, 300 dpi) | `phase5_p1_scaling_analysis.py`, `phase5_p1_figures.py` | `work/experiments_phase3/b_scaling_v3/` |
| P2 | `GEOGRAPHIC_DIVERSITY_SCIENTIFIC_REPORT.md`, `GEOGRAPHIC_DIVERSITY_RESULTS.csv` (90 rows), `GEOGRAPHIC_DIVERSITY_MATCHING_AUDIT.md` | — | `scripts/benchmarks/spartinashift/run_phase5_p2_geographic_diversity.py` | `work/experiments_phase3/p2_geographic_diversity/` |
| P3 | `FOUNDATION_MODEL_DATA_EFFICIENCY_REPORT.md`, `SMALL_PATCH_RESOLUTION_ANALYSIS.md`, `FOUNDATION_MODEL_COMPARISON_FINAL.csv` (188 rows) | `FOUNDATION_MODEL_PUBLICATION_FIGURES/` | `scripts/benchmarks/spartinashift/run_phase5_p3_*.py` (per P3 report) | `work/experiments_phase3/p3_foundation_models/` (+ `small_patch_stats.json`) |
| P4 | `SPARTINASHIFT_V2_SCIENTIFIC_REPORT.md`, `SPARTINASHIFT_V2_SUPPORT_MATRIX.csv`, `SPARTINASHIFT_V2_FINAL_RESULTS.csv` (41 rows), `SPARTINASHIFT_V2_TRACK_COHORTS.json` | — | `p4_v2_collect.py`, `p4_v2_support_matrix.py`, `p4_v2_t04_g2_inference.py` (this dir) | per-run dirs recorded in `run_dir` column of the FINAL_RESULTS CSV |
| P5 | `MULTISOURCE_LABEL_SCIENTIFIC_REPORT.md`, `MULTISOURCE_LABEL_RESULTS.csv` (7 arm-rows), `SOURCE_AGREEMENT_UNITS.csv` / `SOURCE_AGREEMENT_SUMMARY.json`, `COLLAPSE_MECHANISM_VERIFICATION.json`, `A3_DOMAIN_PREFLIGHT.json`, `CORRECTNESS_TESTS.json`, `P5_ANALYSIS_UNKNOWN_AND_DISAGREEMENT.json`, `PAIRED_COMPARISONS.json`, `REUSE_VERIFICATION.json` | `MULTISOURCE_LABEL_FIGURES/` | `scripts/benchmarks/spartinashift/{run_phase5_p5_multisource,p5_source_agreement,p5_collapse_mechanism,p5_analysis,p5_paired,p5_figures}.py` | `work/experiments_phase3/p5_multisource/MS_<arm>_k100_s<seed>_20261208/` |
| P6 | `INTERNATIONAL_OOD_SCIENTIFIC_REPORT.md`, `INTERNATIONAL_PRESENCE_ONLY_RESULTS.csv` (44 rows), `GLOBAL_SPECIES_EVIDENCE_DEDUPLICATED.csv` (27,583 data rows), `INTERNATIONAL_REPRESENTATION_ANALYSIS.md`, `SF_BAY_MANAGEMENT_CASE_STUDY.md`, `H_INTERNATIONAL_ACQUISITION_QA.json` | `INTL_REPRESENTATION_FIG1_SPECTRAL.png`, `INTL_REPRESENTATION_FIG2_MARSH_BACKGROUND.png` | `scripts/benchmarks/spartinashift/run_phase6_intl_{dedup,presence_eval,representation,sfbay_case}.py` | scratch `work/external/international_species/p6/` (not committed) |
| P7 | `atlas_phase_v/REGIONAL_PREDICTION_MANIFEST.json`, `atlas_phase_v/ATLAS_UNCERTAINTY_REPORT.md`, `docs/atlas/ATLAS_DASHBOARD_PHASE_V_FINAL.html`, `F_ATLAS_BUILD_LOG.json`, `F_ATLAS_REGIONAL_STATISTICS.csv` | `atlas_phase_v/ATLAS_*_PANELS.png` (region/case/intl) | atlas inference script (per manifest `stage: phase5_P7_spartina_atlas_inference`) | inference-only; product sha256s recorded per region in the manifest |
| P8 | `SPARTINAFM_EVIDENCE_BASED_DECISION_V6.md`, `SCIENTIFIC_CLAIM_REGISTRY.csv`, `PHASE_V_FINAL_SCIENTIFIC_REPORT.md` (this file) | — | — | reads only |

Frozen shared inputs: `TRAINING_QUEUE_V3.json` (sha `e6e336f6…`), holdout freeze (sha
`0a064242…`), `b_scaling_v3/eval_items_frozen_v1.json`. Per-run provenance (git SHA, config,
dataset checksum, seed, device, wall_sec) is inside each run dir's `config.json` / `metrics.json`
and the CSVs' columns.

---

## (ix) Budget accounting vs caps

| Resource | Used | Cap | Source |
|---|---|---|---|
| EO products acquired | **1,298** | 2,000 | Owner P0 acquisition ledger (consolidation brief); repo-verifiable anchor: Stage D A3 FINAL reconciliation — Phase V cumulative **1,227 products / 15.53 GB** at 2026-12-07 (`STAGE_D_FINAL_ACQUISITION_REPORT.md`: Stage D scope 813 landed / 10.45 GB), plus the frozen `intl_h` 51-product export and the small G2 inference set recorded earlier in the phase |
| Landed bytes | **16.31 GB** | 100 GB | Owner P0 ledger; repo anchor 15.53 GB at A3 FINAL (above) |
| Labeled units | **198** | 300 | Owner P0 ledger; repo anchors: 227-unit dev queue (44 clusters) + 26-unit frozen eval cohort; Stage D manifest 183 units with 11 honest no-EO cells (`STAGE_D_UNIT_RECONCILIATION.md`) |
| New acquisition this phase | **0** | — | P1–P8 consumed only frozen cohorts; P6/P7 used the pre-existing QA_PASS `intl_h` export; SF Bay Landsat numbers are metadata-only (no downloads, no GEE tasks) |

Compute: P1 matrix ≈ 13.5 GPU/CPU-hours (historical, per-run `wall_sec` recorded); P2 ≈ 4 h wall
(2 GPUs U-Net + 3 CPU workers RF); P3 8 FM runs within the cross-agent GPU cap; P4 7/8 runs on
CPU per the owner GPU policy after a foreign job occupied GPUs 1/2; P5 all runs on GPU 1 under
the <4 GB gate; P6 single light inference pass on GPU 2. GPUs 0/3/7 untouched by P4–P7.

---

## Closing statement

Phase V's contribution is a **decision-grade negative-space map**: it establishes where the
program's variance actually lives (labels and seeds, not architectures or data volume), closes
the soft-supervision collapse mechanism exactly, demonstrates one large positive effect
(S2+S1 fusion) and one large measured bottleneck (48.5% label contradiction), and marks every
remaining question either DIRECTIONAL, NOT_DISTINGUISHABLE, DATA_BOUND, or NOT_RUN — with the
26-unit confirmation cohort reserved and untouched for the next phase's pre-specified,
single-shot confirmatory protocol.
