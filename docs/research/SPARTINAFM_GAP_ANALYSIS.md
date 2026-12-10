# SPARTINAFM_GAP_ANALYSIS — Stage E (SPARTINAFM_RESEARCH_GAP_ANALYSIS_PLAN v1.0)

Version: v1.0 (2026-11-29). Produced after Benchmark Stages A–D
(Track A formal runs complete; Tracks B/C/D/E/F runs executed in this
phase; Tracks G partial, H BLOCKED). This document applies the
pre-registered decision rules in
`docs/research/SPARTINAFM_RESEARCH_GAP_ANALYSIS_PLAN.md` §4 to the
evidence in `benchmarks/spartinashift/v1_benchmark/FAILURE_CASE_REGISTRY.csv`,
`BASELINE_RESULTS.csv`, `PER_REGION_RESULTS.csv`, and
`REGIONAL_ATLAS_PILOT_REPORT.md`.

## 0. Verdict (pre-registered rule outcome)

**AMBIGUOUS → escalated to Owner. No SpartinaFM build decision is made
here.**

Gap candidates G1 and G2 below satisfy conditions (a) quantitatively
measured, (b) recurrence across independent spatial units, and (d)
mapping to ≥2 primary tracks — but condition (c) ("persists for the
best foundation-model run") is **unevaluable**, because the foundation
model experiments E07–E09 are NOT_RUN in this phase (adapter
verification pending; see `docs/models/FOUNDATION_MODEL_RESULTS.csv`).
Per plan §4, gaps satisfying (a)–(c) but blocked on one condition are
escalated with evidence; they are neither declared build-justifying nor
dismissed.

## 1. Evidence base (all recomputable from committed registries)

| Evidence | Source | Values |
|---|---|---|
| RF in-cell vs cross-cell collapse | single-cell transfer diagnostic (dataset card §5) | in-cell IoU 0.9996 → cross-cell 0.01 / 0.0 (tp=0 both directions); per-observation IQR renormalization tested and made it WORSE (all-negative) |
| RF feature importance | same diagnostic | raw bands dominate (B2+B3+B4 = 0.645); indices add little |
| Track A validation IoU (both-variant, seed 42) | BASELINE_RESULTS.csv | rf 0.0024, xgb 0.0, unet 0.0483 (only 1/5 val observations non-zero: 0.2415), deeplabv3plus / segformer_b0 / segformer_b2 in registry |
| Track A test IoU | BASELINE_RESULTS.csv | ≈0 for all 5 model families × 3 seeds (test pool holds only ~118 label-positive px) |
| Track C leave-one-province-out (RF both / U-Net, seed 42) | run dirs `*_trackC_{Zhejiang,Fujian,Jiangsu,Shandong}` | RF: val 0.000–0.005, test 0.0006–0.0009 (all 4 provinces); U-Net: val 0.029–0.052, test 0.0 / 0.0013 / 0.0014 / 0.0188 (Shandong weakly non-zero) — cross-region collapse reproduced by two independent model families across 4 provinces |
| Small-patch recall (≤9 px) | summaries | 0.0 across rf and unet val/test observations sampled |
| Calibration | summaries | deep ECE 0.09–0.18; RF ECE ≤0.009 (consistent with all-negative collapse: low ECE on background-dominated pixels ≠ good detection) |
| Atlas pilot over-prediction | REGIONAL_ATLAS_PILOT_REPORT.md | ensemble predicts 6.2271 km² Spartina in a cell where the CMSA-2020 reference has 0 positives; seed disagreement only 0.056 (seeds agree, may all be wrong together) |
| Complete misses on positive cells | FAILURE_CASE_REGISTRY.csv | 3–4 of 13–14 eval observations with label positives predicted zero-positive, per seed, for deeplabv3plus; same class across RF and deep |

## 2. Candidate gaps

### G1 — Radiometric / sensor-domain identity is unmodelled (STRONGEST)

- **(a) Effect size + CI:** RF IoU drop 0.9996 → ≤0.01 on transfer
  (deterministic diagnostic, both directions); deep val IoU 0.05–0.24
  vs in-domain training behavior.
- **(b) Recurrence:** all cross-cell transfers collapse; Track C LORO
  (executed, seed 42) reproduces the collapse for BOTH RF and U-Net
  across all 4 holdout provinces (test IoU 0.0006–0.0188); failure is
  spatially general (≥3 cells, ≥2 provinces).
- **(c) FM persistence:** NOT EVALUABLE (E07–E09 NOT_RUN).
- **(d) Tracks:** A (in-domain), C (cross-region), D (cross-sensor).
- **Hypothesis:** Spartina alterniflora signatures are dominated by
  sensor- and scene-specific radiometry rather than sensor-invariant
  phenology; a representation with **identity-tagged radiometric
  normalization + explicit sensor/time tokens** is the first candidate
  component. Note this matches Prithvi-EO-2.0's design space (HLS
  harmonized 6-band 30 m schema with temporal + location coords).

### G2 — SILVER label-source disagreement caps every upper bound

- **(a):** complete-miss rate 3–4/13–14 positive observations per seed
  (deeplabv3plus); Atlas pilot +6.23 km² against a zero-positive
  reference cell.
- **(b):** recurs across models (RF + deep), cells (≥3), and two
  independent evidence channels (benchmark eval + Atlas pilot).
- **(c):** NOT EVALUABLE.
- **(d):** Track A + Regional Atlas pilot.
- **Implication:** until INDEPENDENT GOLD VALIDATION is unblocked
  (GOLD=0 today), no architecture — including SpartinaFM — can be
  validated to beat label-source noise. GOLD acquisition (Tier-1
  stations) is on the critical path for ANY architecture claim, not
  just SpartinaFM.

### G3 — Small fragmented patches are entirely missed (SUPPORTING)

- spr9 = 0.0 across sampled rf/unet observations; boundary_f1 failures
  in the registry; consistent with ~0.287% positive rate and ≤9 px
  patch scale below the 30 m grid's effective resolution.
- Lower confidence: measured, but few positive-containing observations
  exist (supports (b) weakly).

### G4 — Phenology/temporal sparsity (INSUFFICIENT EVIDENCE)

- Track F (n=1/2/3) runs executed in this phase; analysis pending in
  PER_SENSOR/PER_YEAR tables. Recorded as an open measurement, not a
  gap claim (plan §5: negative findings are recorded, not dropped).

## 3. What SpartinaFM must (hypothetically) address — pending Owner decision

1. Sensor-identity-aware radiometric harmonization (G1) — testable
   CHEAPLY via Prithvi-EO-2.0 adapter (E07) BEFORE building anything:
   if a harmonized-input FM closes part of the cross-cell gap, G1 is
   confirmed as architecture-addressable; if not, the gap is likely
   label-limited (G2 dominates) and SpartinaFM should NOT be built.
2. GOLD-validated evaluation harness (G2) — independent of any model.
3. Sub-pixel / small-patch handling (G3) — requires 10 m native
   evaluation grid, contradicting the 30 m honest grid; needs a
   separate protocol decision.

## 4. Negative findings (recorded per plan §5)

- Per-observation IQR renormalization did NOT fix cross-cell collapse
  (made it worse): normalization alone is insufficient; identity
  conditioning is the differentiator.
- XGBoost collapsed harder than RF (val IoU 0.0): more capacity on
  radiometry-dominated features generalized worse — consistent with G1.
- Deep ECE (0.09–0.18) is an order of magnitude worse than RF's
  (≤0.009), yet RF is the worse detector: calibration metrics on
  background-dominated pixels must not be read as detection quality.
- Seed-ensemble agreement (Atlas pilot std 0.056) does not imply
  correctness — seeds share the same systematic errors.

## 5. Anti-fabrication statement

Every number above is recomputable from files committed in this
repository (registries, summaries, CSVs listed in §1). No gap claim
relies on unexecuted experiments; unevaluable conditions are marked
NOT EVALUABLE, and NOT_RUN experiments are enumerated in
`docs/models/FOUNDATION_MODEL_RESULTS.csv`.
