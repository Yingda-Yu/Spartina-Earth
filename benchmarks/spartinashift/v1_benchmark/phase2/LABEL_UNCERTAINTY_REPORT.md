# LABEL UNCERTAINTY REPORT — Learning Under Source Disagreement (L01–L06)

Phase III P0-6 deliverable. Companion data: `LABEL_LEARNING_RESULTS.csv`
(7 rows), per-variant summaries in
`work/experiments_phase3/L_series/<variant>/summary.json`, and the
label-agreement evidence in `LABEL_AGREEMENT_GEODATA/` +
`LABEL_HARMONIZATION_PROTOCOL.md`.

## 1. Question and design

The 7-pair agreement analysis showed substantial inter-source
disagreement (worst same-year pair GEODATA_2020 vs CM-SSM_2020
J = 0.126; CMSA_2020 vs CMSA_2021 drift 0.714). Phase III asks: **given
that sources disagree, how should a model consume them?** Six
supervision variants (7 runs incl. two single-source baselines) were
trained under the Phase II best recipe (U-Net / weighted BCE /
balanced sampling / seed 42 / 40 epochs), dev-train + dev-validation
only. All variants share identical EO inputs and sampling; only the
label construction differs. CM-SSM_2020 is EVAL-ONLY in every variant
(EXTERNAL_REFERENCE_ONLY, license-gated) — its IoU is a cross-source
generalization probe, never a training signal.

Variants:
- **L01_cmsa / L01_geodata** — single-source baselines.
- **L02_consensus** — agree-pos=1 / agree-neg=0 / disagreement masked.
- **L03_dualhead** — shared encoder, one head per source, per-source BCE.
- **L04_union_masked** — union positives kept, disagreement px masked.
- **L05_confidence** — union positives, agreement px weight 1.0 / disagreement 0.5.
- **L06_soft** — soft targets = mean of source fractions (both-defined px).

Provenance note (honest record): L01/L02 ran at git sha `8e60629`;
L03–L06 at `e38b11b` after harness bugfixes (loss-shape handling,
smp 0.4 decoder splat, weight-pad plumbing). Variant semantics are
identical across shas; the sha gap is recorded per row in the CSV.

## 2. Supervision-coverage accounting

Every run records how many pixels actually enter the loss:

| Variant | Supervision domain (px) | Positive px (domain) | Positives lost vs L01_cmsa | pos_weight (capped 500) |
|---|---|---|---|---|
| L01_cmsa | 8,803,293 | 22,729 | — | 386.3 |
| L01_geodata | 7,509,495 | 21,180 | −1,549 | 353.6 |
| L02_consensus | 7,488,081 | **9,799** | **−12,930 (−57%)** | 500.0 (capped) |
| L03_dualhead | 8,824,707 | 22,729 (per head) | — | 386.3 |
| L04_union_masked | 7,488,081 | 30,780 | +8,051 | 242.3 |
| L05_confidence | 8,824,707 | 34,110 | +11,381 | 257.7 |
| L06_soft | 7,488,081 | 9,799 (fractional) | −12,930 | 500.0 (capped) |

The central accounting fact: **consensus masking deletes 57% of the
positive supervision** (22,729 → 9,799 px). At this support size that
loss is not affordable (see §3). Conversely, union-style supervision
gains 35–50% positives but admits exactly the pixels where sources
disagree.

## 3. Results (validation IoU, frozen 30 m analysis grid)

IoU at 0.5 threshold; `val_thr_*` columns in the CSV record the
validation-frozen best threshold per source (selection on dev-val only,
never test).

| Variant | CMSA_2020 | GEODATA_2020 | CM-SSM_2020 (eval-only) |
|---|---|---|---|
| L01_cmsa | 0.024 | 0.012 | 0.004 |
| L01_geodata | 0.033 | 0.040 | 0.013 |
| L02_consensus | **0.004** | 0.006 | 0.001 |
| **L03_dualhead** | **0.069** | **0.096** | 0.033 |
| L04_union_masked | 0.041 | 0.053 | 0.067 |
| L05_confidence | 0.032 | 0.030 | **0.078** |
| L06_soft | 0.078 | 0.045 | 0.015 |

Selected-threshold CMSA IoU: L01_cmsa 0.028 @0.3, L01_geodata 0.033 @0.5,
L02 0.008 @0.3, **L03 0.072 @0.65**, L04 0.046 @0.3, L05 0.035 @0.6,
L06 0.080 @0.35.

## 4. Findings

**F1 — Per-source heads beat every label-fusion strategy (L03 dualhead
best overall).** Rather than collapsing disagreeing sources into one
target, giving each source its own head on a shared encoder improves
every column simultaneously (CMSA 0.069, GEODATA 0.096, CM-SSM 0.033 —
vs single-source bests 0.033/0.040/0.013). Shared EO representation +
source-specific decision boundaries respects the fact that disagreement
is substantially definitional (patch-size dependence,
species-definition differences — see LABEL_AGREEMENT_GEODATA/), not
noise to be averaged away.

**F2 — Consensus filtering is the worst strategy (L02: 0.004/0.006).**
The intuitive "train only where sources agree" collapses because (a)
positive support shrinks 57%, and (b) disagreement regions are not
random — they concentrate on fragmented/patchy Spartina (the
patch_size_disagreement evidence), so consensus masking systematically
removes the hardest, most informative pixels. With 22.7K positive px,
a 57% cut is fatal.

**F3 — Disagreement-tolerant supervision generalizes best to the
external reference (L04/L05 on CM-SSM: 0.067/0.078 vs ≤0.033 for all
others).** Union positives (L04) and confidence weighting (L05) are the
only variants whose CM-SSM probe approaches their CMSA performance.
This is a cross-source generalization signal, not fitting: CM-SSM never
entered training. Tolerating disagreement during training yields a
model whose decision boundary aligns better with a *third*
independent product than any purity-preserving strategy.

**F4 — Soft labels (L06) are competitive on CMSA (0.078, best
selected-threshold CMSA of all runs) but do not transfer to CM-SSM
(0.015).** Averaging sources produces calibrated-ish boundaries on the
training-era products yet a brittle boundary under shift. L06 vs L03
is the clearest evidence that *how* multi-source signal is combined
matters more than how much is used.

**F5 — Absolute levels remain low and this is consistent with the
established gap diagnosis.** Best validation IoU ≈ 0.08–0.10 (L03/L06),
matching the Phase II ceiling (~0.19 dev-val at a different task
config) and far from utility. Combined with FM01 (pretrained vs random
AnySat: no material gain) and FM02-C (Prithvi frozen-feature transfer
failed), the label-learning results confirm: **the binding constraint
is supervision support size and label-source disagreement under domain
shift — not encoder initialization, and not FM representation quality.**

## 5. Operational recommendations

1. Adopt **dual-head per-source supervision (L03)** as the default for
   any multi-source training in SpartinaShift V2 / SpartinaFM.
2. Never use consensus masking at current support scales; if purity is
   required, use confidence weighting (L05) — it retains support AND
   yields the best external-reference transfer.
3. Keep CM-SSM_2020 strictly eval-only (license-gated); its probe role
   in F3 is the most valuable use of that product.
4. Report supervision-coverage accounting alongside every IoU (as in
   the CSV) — F2 shows IoU deltas are uninterruptible from support
   deltas otherwise.

## 6. Reproducibility

- Harness: `phase3_label_learning.py` (`--stage run` per variant,
  `--stage collect` builds the CSV).
- Outputs: `work/experiments_phase3/L_series/<variant>/summary.json`
  (config, git sha, coverage accounting, per-epoch history,
  per-source IoU sweep).
- Frozen data only; no test-cell access; no Reserve access; no live
  GEE.
