# SpartinaFM Evidence-Based Decision (V6) — Phase V P8 Final Synthesis

**Date:** 2026-12-08 · **Branch:** `reboot/spartina-earth-m2-7-repair` (PR #22, never merged)
**Scope:** the final evidence-based answer to the Owner's eight questions and the resulting
SpartinaFM research decision, derived ONLY from the completed Phase V experiment matrix.
Every number below was read back from the deliverable files of P1–P7 in this directory;
nothing is projected, extrapolated, or imported from legacy records.

**Evidence base (all completed 2026-12-08, this directory unless noted):**

| Workstream | Deliverables | Scale |
|---|---|---|
| P1 spatial scaling | `SPATIAL_SCALING_SCIENTIFIC_REPORT.md`, `SPATIAL_SCALING_FINAL_RESULTS.csv`, `SCALING_VARIANCE_DECOMPOSITION.csv`, `SCALING_LAW_FITS.csv`, `SCALING_PAIRED_MODEL_COMPARISONS.csv`, `SCALING_PUBLICATION_FIGURES/` | 180/180 runs verified |
| P2 geographic diversity | `GEOGRAPHIC_DIVERSITY_SCIENTIFIC_REPORT.md`, `GEOGRAPHIC_DIVERSITY_RESULTS.csv`, `GEOGRAPHIC_DIVERSITY_MATCHING_AUDIT.md` | 90/90 runs |
| P3 foundation models | `FOUNDATION_MODEL_DATA_EFFICIENCY_REPORT.md`, `SMALL_PATCH_RESOLUTION_ANALYSIS.md`, `FOUNDATION_MODEL_COMPARISON_FINAL.csv` | 188 comparison rows, 8 FM runs |
| P4 SpartinaShift V2 | `SPARTINASHIFT_V2_SCIENTIFIC_REPORT.md`, `SPARTINASHIFT_V2_SUPPORT_MATRIX.csv`, `SPARTINASHIFT_V2_FINAL_RESULTS.csv` | 41 result rows, 8 new training runs |
| P5 multi-source labels | `MULTISOURCE_LABEL_SCIENTIFIC_REPORT.md`, `MULTISOURCE_LABEL_RESULTS.csv` | 227-unit census + 3 new runs |
| P6 international OOD | `INTERNATIONAL_OOD_SCIENTIFIC_REPORT.md`, `INTERNATIONAL_PRESENCE_ONLY_RESULTS.csv`, `GLOBAL_SPECIES_EVIDENCE_DEDUPLICATED.csv`, `INTERNATIONAL_REPRESENTATION_ANALYSIS.md`, `SF_BAY_MANAGEMENT_CASE_STUDY.md` | 27,540 dedup points, 10 cells presence-only |
| P7 atlas | `atlas_phase_v/REGIONAL_PREDICTION_MANIFEST.json`, `atlas_phase_v/ATLAS_UNCERTAINTY_REPORT.md`, `docs/atlas/ATLAS_DASHBOARD_PHASE_V_FINAL.html` | 6 China regions + 3 management cases + 10 intl panels |

Confidence labels: **SUPPORTED** (established by the executed experiments, with stated fragility),
**DIRECTIONAL** (consistent point estimates, not statistically confirmed), **NOT_DISTINGUISHABLE**
(no power to decide), **DATA_BOUND** (blocked by missing data, not by analysis), **NOT_RUN**
(recorded as open with named blockers), **REJECTED** (hypothesis refuted by the data).

---

## 1. The eight Owner questions

### Q1 — Does training-data expansion improve generalization? → **DIRECTIONAL**

Directionally yes for one architecture, not established as a law, and seed variance dominates everything.

- U-Net rises approximately monotonically from k=20 → 200 (pooled holdout IoU 0.011 → 0.083 ± 0.049), and RF/SegFormer end higher at k=200 than at k=5 (`SPATIAL_SCALING_SCIENTIFIC_REPORT.md` §4.1, §7).
- But the ANOVA data-scale main effect is **not significant** at either threshold (k: p = 0.103 at thr 0.30, p = 0.16 at thr 0.50; `SCALING_VARIANCE_DECOMPOSITION.csv`), and **seed-to-seed variance is the dominant term (67.6% of total SS at thr 0.30, 61.1% at 0.50; within-cell seed σ ≈ 0.031 IoU)**.
- No parametric scaling law is identifiable (`SCALING_LAW_FITS.csv`): power-law fits are degenerate for all four models; only logarithmic fits are identifiable and their slopes **change sign between architectures** (R² ≤ 0.17).
- More data actively **hurt** one architecture: DualHead falls 0.059 (k=20) → 0.020 (k=200), with a positive identifiable log error slope (b = +0.0118 ± 0.0046) — directional, since no per-k paired decline survives Holm correction.
- Seed variance does **not** shrink with k (RF ρ = +0.43, SegFormer ρ = +0.71, both trending up; only DualHead shrinks, ρ = −0.79).

**Verdict sentence:** more 2020-labeled cells helped U-Net in point estimate, but at 5 seeds the matrix is powered for variance decomposition, not for a scaling claim; no stable scaling law exists in this grid (cluster count also saturates at 44 for k ≥ 50, confounding k with site diversity below it).

### Q2 — Does geographic diversity have independent value at a fixed budget? → **REJECTED at small budgets; DIRECTIONAL partial reversal at k=100**

- **The naive hypothesis is reversed at k = 20 and 50** (`GEOGRAPHIC_DIVERSITY_SCIENTIFIC_REPORT.md` §3, §6): concentrated selection (G01) beats dispersed (G02) and ecologically diverse (G03) for U-Net at k=50 — G02−G01 = −0.073 (paired-t p = .030, dz = −1.47), G03−G01 = −0.090 (p = .014, dz = −1.87; G01 0.1015 vs G03 0.0115) — and consistently at k=20 and for RF at every budget (individual k=20 tests ns at n = 5). Status for the hypothesis as posed: **REJECTED**.
- **The mechanism is locality, not generalization quality:** G01's advantage decays from IoU 0.1297 within 200 km of its training centroid to 0.0096 beyond 1600 km (r = −0.332); it wins where it trains and collapses far away (§4.1–4.2).
- **At k=100, U-Net only, the ordering reverses** (G03 0.0718 / G02 0.0672 > G01 0.0499) — not significant (Wilcoxon p = 0.44 / 0.13) and absent for RF: **DIRECTIONAL only**.
- **Causal attribution is blocked** (`GEOGRAPHIC_DIVERSITY_MATCHING_AUDIT.md`): G01 carries 2–4× more positive km² at every budget (e.g. k=50: 196.8 vs 68.8/90.2 km²) and cluster counts are unmatched by treatment design; the pooled holdout weights regions by its frozen layout, and the threshold-freeze val cell sits inside G01's frequent training ball.

**Verdict sentence:** no independent value of geographic diversity is demonstrated at the tested budgets; concentration's apparent win is a local-plus-support-density effect, and the diversity benefit at k=100 is directional evidence only.

### Q3 — Are multi-source labels a major bottleneck? → **SUPPORTED — the strongest bottleneck evidence of the phase**

- The two SILVER 2020 sources **contradict each other on 48.5% of all shared positive pixels (285.1 km²)**; pooled positive Jaccard is 0.515 (227-unit full census, 32,495,888 shared binary-valid px; `MULTISOURCE_LABEL_SCIENTIFIC_REPORT.md` §1.2). Per-unit median Jaccard is 0.304; in the South China Sea segment the contradiction reaches 74.7% of positive pixels.
- This disagreement **predicts holdout error for every supervision design tested** — per-cell IoU vs source Jaccard r = 0.409–0.804 across all 7 arms (A1 single-source, A2 dual-head, A3 observation-heads, A4 recalibrated-soft); 6 of 7 permutation p ≤ 0.0037 (A2 s42 p = 0.118) (§1.4, §3.4).
- The causal chain closes: the C2 soft-supervision collapse is now **verified exactly as a weighted-BCE calibration mismatch** (fixed point p* = 0.3204 at pw = 31.267, sitting at the very bottom edge of the frozen 0.30–0.70 threshold grid), and the single authorized fix — recalibrating pw to p* = 0.5 (A4, pool-exact pw_rec = 219.0) — lifts soft multi-source supervision from IoU ≤ 0.005 (all 3 C2 seeds) to **0.1162 / F1 0.2082, the best observed run of the phase** (~24×, same targets, same loss family, same schedule) (§2, §3.2). Caveat: A4 is one seed; its delta over the best binary run (0.0270) is within A1's own seed spread (0.0404).
- Removing the contradictory supervision by construction (A3) did **not** remove disagreement-driven error (r = 0.664–0.671 survives in A3) and A3 is not distinguishable from A2 at n = 2 (Wilcoxon p = 1.0) — the error lives in the EO→state mapping and unmodelled observation processes, not only in the loss.

**Verdict sentence:** label-source inconsistency is a measured, large, predictive, and partially actionable bottleneck — the phase's clearest candidate for where the next unit of effort should go. It is still bounded by no-GOLD identifiability: nothing here recovers a "true" distribution.

### Q4 — Do foundation models improve data efficiency? → **SUPPORTED (negative result), with a band-degradation caveat**

- **NO** under the tested conditions (`FOUNDATION_MODEL_DATA_EFFICIENCY_REPORT.md` §2–3): both official frozen backbones lose to every random-init scratch architecture at every (model, k): best FM at k=20 is Prithvi-EO-2.0-300M at 0.0024 ± 0.0024 vs best scratch 0.0594 ± 0.0686; best FM at k=100 is AnySat at 0.0103 ± 0.0028 vs scratch U-Net 0.0410 ± 0.0331. Read as data efficiency (does FM at k=20 reach scratch at k=100?): it does not (0.0024 / 0.0008 vs 0.0410).
- Weights are official and checksummed (Prithvi sha256 `faab2c8b…`, AnySat `ce124652…`), but inputs are **band-degraded** — Prithvi gets 4/6 S2 bands (SWIR mean-filled), AnySat 4/10 (zero-filled) — so **FM numbers are lower bounds**, and the verdict must carry that caveat in the same sentence.
- Adaptation-mode scope is honest: LoRA **NOT RUN** (peft absent), full fine-tuning **NOT RUN** (GPU budget), FM-level S1 fusion **NOT RUN** (dataset-checksum comparability). The negative verdict covers frozen-backbone + trainable-head only.

### Q5 — Are small patches resolution-limited (architectural)? → **SUPPORTED**

- Measured on the real 30 m grid (`SMALL_PATCH_RESOLUTION_ANALYSIS.md`): median patch area **0.27 ha** (p90 3.276 ha on holdout); **96.5% of 5,575 training components and 96.6% of 734 holdout components are smaller than one Prithvi token (480 m side, 23.04 ha)**; 19.2% (train) / 14.9% (holdout) of positive *pixels* live in sub-token components.
- A Prithvi-class token decision upsampled ×16 cannot give those patches a distinct prediction token — their IoU deficit is an **architectural resolution limit**, not a pretraining-quality deficit (and therefore also caps what Q4's FM comparison can show for Prithvi). AnySat's 30 m token matches the analysis pixel, so the ceiling is specific to large-token ViT patches, not to patch-based architectures as a class.

### Q6 — Is optical/SAR complementarity stable? → **SUPPORTED at the supervised U-Net level — the phase's clearest positive signal; FM level NOT RUN**

- T06 paired arms (identical unit selection, recipe, threshold protocol; k=100, seed 42): **S2+S1 fusion 0.0596 [0.0172, 0.0911] vs S2-only 0.0076 [0.0021, 0.0128]** — ~8×, CIs disjoint (`SPARTINASHIFT_V2_SCIENTIFIC_REPORT.md` T06).
- T07 modality-drop on the fusion checkpoint: **S1-zeroed 0.0098 (−76%) vs full 0.0405; S2-zeroed 0.0282 (−30%)** — SAR carries the fusion signal (dropped-modality variants are OOD by construction; sensitivity, never performance; the 0.0405-vs-0.0596 gap is a recorded padding-path artifact) (T07).
- Fragility must be stated in the same sentence: this is the exploratory evaluation on the frozen holdout, a single seed-42 pair, in the 0.01–0.12 absolute-IoU regime. FM-level SAR complementarity (AnySat S1 path is compatible) was **NOT RUN** to preserve dataset-checksum comparability (`FOUNDATION_MODEL_DATA_EFFICIENCY_REPORT.md` §5).

### Q7 — Does temporal sparsity limit performance? → **DIRECTIONAL (weak) only**

- All labels are 2020-only, so a supervised sparse-vs-full temporal training contrast **degenerates and was NOT RUN** (`SPARTINASHIFT_V2_SCIENTIFIC_REPORT.md` T08). The executable part — per-tertile stratification of existing k=200 predictions — shows a modest spread: pooled IoU EARLY 0.0471 / MID 0.0697 / LATE 0.0527 (n = 40/65/75 products). Directionally, mid-season observations score highest; nothing more is licensed.
- The cross-year track T04 executed label-free on 3 G2 cells and is **treatment-confounded** (Chongming treatment started 2024-12; M3 2024-autumn = PRE, M4 = MID, 2025 = post): predicted-area change mixes model behaviour with real vegetation change, and **no accuracy is computable or claimed** (no 2024/2025 labels). T04 is DATA_BOUND for any temporal-drift claim.

### Q8 — Does international cross-domain evaluation reveal new representation problems? → **SUPPORTED (as diagnostics); quantitative transfer DATA_BOUND**

- The 43-record reconciliation is exact: 29,250 raw → 29,207 coordinate-bearing → **27,540 independent occurrence records**; the gap is entirely ALA records with `LOCATION_NOT_SUPPLIED` (37 × townsendii herbarium specimens) (`INTERNATIONAL_OOD_SCIENTIFIC_REPORT.md` P6.1). Per-species: anglica 13,593 / alterniflora 5,855 / ×townsendii 3,679 / maritima 3,080 / foliosa 1,333 — taxa never mixed.
- Presence-only diagnostics of the frozen China checkpoint (`B_unet_k200_clu_s42`, whose own China holdout IoU is 0.079) reveal genuine representation problems: **native-range US S. alterniflora detection 0.034 within 150 m; UK S. anglica marshes 0.317; US Pacific native S. foliosa 0.000** — a Spartina-clade/generic-marsh conflation pattern, strongest on non-target UK marsh structure and near-zero on the native target (`INTERNATIONAL_PRESENCE_ONLY_RESULTS.csv`; P6.2). These are response diagnostics of a weak-transfer checkpoint, not benchmark-grade OOD numbers; no IoU/F1/accuracy exists anywhere in P6 (presence-only, no reliable negatives).
- **I1 (international species-level supervised transfer) is DATA_BOUND**: 0 international species-level segmentation labels exist; the single S2 asset (ISP Castro Cove) is single-site and hybrid-only. SF Bay peak-era (2004–2009) staging is metadata-level only (1,280 Landsat 5/7 scenes; usable-scene verification TODO_EXPERIMENT).

---

## 2. The SpartinaFM research decision

Given Q1–Q8, the evidence supports the following conclusions about a cross-sensor multimodal
temporal EO foundation-model program. Each conclusion is stated with its supporting evidence —
none is forced.

### What the evidence says

**(a) The binding bottleneck is LABEL QUALITY/CONSISTENCY, not architecture scale or pretraining.**
The single strongest causal result of the phase is P5: 48.5% contradiction between the two SILVER
sources (Q3), source disagreement predicts holdout error under every supervision design tested
(r = 0.41–0.80), and one calibration parameter (pw) moved soft multi-source supervision from
collapse (≤0.005) to the best run of the phase (0.1162). Meanwhile Q1 shows seed variance (67.6%)
dominates data-scale effects, and Q4 shows no pretraining gain. Any program that spends its next
unit of effort on a bigger backbone while training on contradictory SILVER supervision is spending
it where the evidence says the variance is not.

**(b) Patch-token resolution is architecturally mismatched to the target object.** Median patch
0.27 ha with 96.5% of components below one Prithvi token (Q5) means any SpartinaFM built on
480 m-class ViT tokens is structurally unable to resolve most of the positive mass. A SpartinaFM
must resolve sub-token patches — smaller token sides (e.g. patch 4–8 px at 30 m or native 10 m
tokens) or conv/hybrid decoders that preserve 30 m decision granularity.

**(c) Multimodality is justified — SAR fusion carries real signal.** T06's ~8× fusion gain and
T07's asymmetric modality drop (−76% when S1 is removed vs −30% when S2 is removed) are the
phase's clearest positive effect (Q6), obtained under a controlled paired design. A multimodal
(optical + SAR) SpartinaFM is evidence-aligned. Caveats travel with the claim: exploratory,
single seed-pair, supervised U-Net level; FM-level fusion NOT RUN.

**(d) Large-scale pretraining is NOT justified by current evidence.** Three independent lines:
(i) Q4's negative data-efficiency result under documented band degradation; (ii) Q1's finding that
seed variance (67.6%) and architecture × scale interaction dominate, with no identifiable scaling
law — so there is no established data foundation that pretraining would amplify; (iii) Q3's
bottleneck — the supervision being learned from is internally inconsistent, so scaling capacity
amplifies an inconsistent target. This is a decision to *defer*, not a claim that pretraining can
never help: it becomes testable only after (a)–(c) change the training substrate, and any future
FM attempt must resolve (b) architecturally.

**(e) Minimal targeted prototypes — exactly two, each fixing a documented method flaw:**
1. **pw-recalibrated soft multi-source supervision at scale, multi-seed** — extends A4
   (0.1162, one seed) to ≥5 seeds and larger k, with the pool-exact recalibration recorded per
   run. Fixes the documented calibration flaw (P5 §2) and the one-seed fragility (P5 §5).
2. **S2+S1 fusion at larger k with ≥5 seeds and matched item lineage** — extends T06/T07
   (single seed-pair) to a multi-seed paired design on a checksum-matched S1+S2 item set.
   Fixes the documented single-seed fragility of the phase's clearest positive signal.

**Everything else is NOT JUSTIFIED by current evidence**, including and not limited to: new
pretraining runs or larger backbones; new loss families beyond pw recalibration (Owner's
no-loss-zoo rule); more selection-mode variations (P2 confounds are intrinsic, not fixable by
another mode); scaling-law fitting on finer k grids (cluster saturation caps the x-support at
44); supervised international expansion (I1 DATA_BOUND — no labels exist); supervised
cross-sensor training (T05 DATA_BOUND — no labeled Landsat); temporal-sparse training contrasts
(T08 — all labels are 2020-only). No paper-driven problems are proposed; every candidate above
traces to a documented flaw or gap in the executed experiments.

### What SpartinaFM should be, per this evidence

A **sub-token-resolution, optical+SAR multimodal segmentation model trained on
calibration-corrected multi-source supervision, evaluated with multi-seed paired statistics on
the frozen spatial holdout** — and *not yet* a large pretrained temporal foundation model. The
temporal dimension remains untestable until label-bearing second-year or second-sensor data
exists (T04/T05/T08 all DATA_BOUND); the honest sequencing is label consistency → fusion at
scale → then, only if those hold, a pretrained backbone with tokens that resolve 0.27 ha patches.

---

## 3. Not-claimable list (binding)

1. **No GOLD labels exist anywhere in the phase** → no true-distribution, species-truth, or
   absolute-accuracy claim is permitted; all holdout metrics are against SILVER
   background-weak semantics (precision biased upward by definition; IoU not comparable to
   field-verified accuracy).
2. **I1 is DATA_BOUND** — 0 international species-level segmentation labels; no international
   IoU/F1/precision/recall/specificity/accuracy/FPR exists or may be inferred.
3. **T05 is DATA_BOUND** — no label-bearing second sensor (no Landsat with labels in any landed
   cohort); no supervised cross-sensor claim.
4. **FM numbers are lower bounds under documented band degradation** (Prithvi 4/6 S2 bands with
   SWIR mean-filled; AnySat 4/10 zero-filled); every FM number must carry the caveat.
5. **A4 is one seed** — the "best arm" is the best observed single run; its delta over A1 is
   within A1's seed spread. Not a proven ranking.
6. **All Phase V evaluations are exploratory.** The 26-unit stage_d_eval confirmation cohort was
   never read and is reserved for a single-shot, pre-specified, Owner-controlled confirmation;
   nothing in Phase V may be restated as confirmatory.
7. **T04 predicted-area change is treatment-confounded** (and phenology/tide-confounded) — never
   temporal drift; no accuracy for 2024/2025.
8. **P6 international responses are presence-only diagnostics of a weak-transfer checkpoint**
   (its own China holdout IoU 0.079); no "detects/misses S. alterniflora" claim from UK/AU cells
   (different species / clade conflation; OQ-3/OQ-4).
9. **SF Bay Landsat numbers are metadata-level availability counts** (no pixels, no GEE);
   usable-scene verification is TODO_EXPERIMENT.
10. **T02-centralseg and T03-provse identical pooled IoU (0.0096) is by-design cohort overlap**,
    not a bug — and neither fold is a generalization success (near-zero transfer).
11. **Occurrence points are never pixel labels or coverage evidence** (Calais cell: 1,901 points
    vs Worthington marsh fraction exactly 0.0000 — neither is species truth).
12. **Cross-seed bootstrap CIs do not substitute for multi-seed variance analysis**; at n = 5 the
    exact Wilcoxon floor is p = 0.0625, and no pairwise model ranking claim survives Holm.

---

## 4. Handoff to the next phase

The single highest-value next action is **not a model**: it is spending the frozen 26-unit
stage_d_eval confirmation cohort under a **pre-specified confirmatory protocol** (arms, seeds,
thresholds, and success criteria written and frozen before the first evaluation), so that the
phase's two live candidates — pw-recalibrated soft supervision and S2+S1 fusion — can be
confirmed or refuted at confirmation grade instead of remaining exploratory. Until that protocol
runs, every claim in the registry (`SCIENTIFIC_CLAIM_REGISTRY.csv`) carries its stated status and
no higher one.
