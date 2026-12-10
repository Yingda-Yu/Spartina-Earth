# TEMPORAL_MODALITY_RESEARCH_PLAN — P2-b PREPARATION ONLY

Workstream: Phase VII P2-b (future temporal / missing-modality research **preparation**).
Generated: 2026-12-09. Branch: `reboot/spartina-earth-m2-7-repair` (PR #22 OPEN — never merge).

**STATUS: PREPARATION / DESIGN ONLY. Nothing in this file is a result. All three
directions below are NOT-YET-VALIDATED. No implementation, no training, no inference,
no GPU work was performed for this document.** Each direction requires its own valid
supervised experiment before any capability claim may be made (SPARTINAFM V7 D4/D5
both stand at **NOT_RUN at the architecture level** — design headroom only, per
`SPARTINAFM_ARCHITECTURE_DECISION_V7.md` §1 D4/D5 and §2 "explicitly NOT justified").

The only new computation behind this file is **metadata arithmetic** on the frozen dev
queue (`work/spartinaset/stage_d/derived/TRAINING_QUEUE_V3.json`): product
`product_id / sensor / year / tertile` lists were counted. **No label raster was read;
no stage_d_eval unit was touched** (the file's own scope field: "dev cohort only
(pilot83_dev 70 + stage_d_dev 157); 26 units listed separately, EXCLUDED").

---

## 1. Data facts the designs must respect (verified, not assumed)

1. **Grid**: every product is read onto the per-cell 30 m analysis grid
   (`benchmarks/spartinashift/v1_benchmark/dataset.py`: 10 m S2 aggregated DOWN to
   30 m, never upsampled — AGENTS rule 7). A CNA10K cell is ≈333×333 px at 30 m
   (10 km cell); per-cell H×W varies slightly and is padded to multiples of 32 at
   batching (`run_phase5_b_scaling.py`).
2. **Current input contract**: single (year, tertile) product per training item —
   6 channels `X ∈ R^(6×H×W)` (S2 B2/B3/B4/B8 + S1 VV/VH) in the Prototype-B fusion
   package; C5-class hybrid = conv encoder 32/64/128/256 @ 1/1–1/8 + windowed 8×8
   (4-head) attention + 2× FFN at the 1/8 bottleneck + conv decoder with skips to 1/1,
   ≈2.48 M params, 1-px output.
3. **Label constraint**: all supervision is 2020-vintage SILVER products
   (`ID_S2_CMSA2020` task convention). G2 2024/2025 observations are label-free.
   **Multi-year temporal training therefore has no labels; the only temporal variation
   that can be supervised today is within-year (tertile EARLY/MID/LATE of 2020).**
   This is the T08 blocker, verbatim.
4. **Queue modality statistics** (computed 2026-12-09 from TRAINING_QUEUE_V3.json
   metadata only; dev cohort, n = 227 units):
   - products: 520 S1 + 526 S2 = 1,046; `qa_gate_pass` True on all.
   - product slots keyed by (cell, year, tertile): 526 S2 slots, 520 S1 slots,
     **520 paired slots → S1 coverage of S2 slots = 520/526 = 98.86 %**
     (S1 missingness ≈ **1.14 %** of paired slots).
   - per cohort leg: pilot83_dev **178/178 = 100 %**; stage_d_dev **342/348 = 98.28 %**.
   - the 6 unpaired S2 slots are all year-2020 stage_d_dev (5 EARLY, 1 MID tertile).
   - unit level: 213/227 units carry ≥1 S1 product; 214/227 carry ≥1 S2 product.
   - Caveat inherited from Prototype B: S1-bearing arms were restricted to units WITH
     a same-tertile S1+S2 pair, so the *trained* arms saw an effectively 100 %-paired
     subset. The 1.14 % queue-level missingness is the honest dev-queue statistic,
     and deployment missingness (G2 2024/2025 acquisition and any future campaign)
     can only be higher — the queue-matched rate is a **lower bound** on deployment
     missingness, never an estimate of it.

---

## 2. (a) Irregular temporal encoder design — DATE-CONDITIONED C5 EXTENSION

**Scope honestly stated.** With 2020-only labels, a temporal encoder can only be
trained on the ≤3 within-2020 tertile observations of each unit. *Multi-year*
irregular temporal encoding (the flagship "cross-decade" question) remains **NOT_RUN
and NOT_RUNNABLE today** — it requires multi-year labels that do not exist (T08). The
design below is therefore a within-year irregular-observation encoder; its architecture
is exactly what would be reused if multi-year labels ever arrive.

**Design A — date-conditioned FiLM at the bottleneck (preferred).**

- Input stack per unit: `X ∈ R^(B×T×6×H×W)`, T = 1–3 (2020 tertiles; absent tertiles
  are simply absent — no fill), `H×W ≈ 333×333`.
- Date features per observation: `d_t ∈ R^4 =
  [sin(2π·doy/365.25), cos(2π·doy/365.25), Δdays(t → 2020-01-01)/365.25, year_t − 2020]`
  → `D ∈ R^(B×T×4)`. For cross-year use, `year_t − 2020` carries the era signal; for
  within-2020 use it is constant 0 (harmless).
- Shared C5 trunk processes each t independently up to the 1/8 bottleneck:
  `F ∈ R^(B×T×256×H/8×W/8)` (H/8×W/8 ≈ 42×42).
- FiLM: `γ_t, δ_t = split(MLP_φ(d_t))`, `MLP_φ: R^4 → R^512` (2 hidden layers);
  `F̃_t = (1 + γ_t) ⊙ F_t + δ_t` broadcast over the bottleneck spatial dims.
  Parameter overhead ≈ 5.6 k + the aggregator below — negligible vs 2.48 M.
- Temporal aggregation → one bottleneck for the unchanged decoder:
  per-pixel attention pooling `a = softmax_t( w_q · F̃_t / √256 )` with a learned
  query `w_q ∈ R^256` (or a gated mean `g = σ(conv_1×1([mean F̃, max F̃]))`);
  output `F̄ ∈ R^(B×256×H/8×W/8)`; decoder and 1-px head unchanged.
- T = 1 degenerates exactly to the current C5 (FiLM acts as a (constant) affine
  recalibration — must be verified empirically to not degrade the T=1 anchor).

**Design B — time-since-observation input channels (cheaper, weaker).**

- Keep the trunk single-pass over stacked observations OR concatenate per-timestep
  metadata as extra channels: `c_t ∈ R^(3×H×W) = [Δdays_norm, sin·doy, cos·doy]`
  (scalar fields broadcast over H×W) → stem becomes 9-ch (`R^(B×T×9×H×W)`), plus one
  shared validity channel `v_t ∈ R^(1×H×W)` (1 = observation valid at that pixel,
  0 = NO_VALID_OBSERVATION at t) → **10-ch stem** with validity, 9-ch without.
- Fusion only via early concat; no cross-timestep interaction except the shared
  decoder — strictly weaker than A for heterogeneous observation timing, retained as
  the ablation arm that isolates "does the network need the date, or just more pixels".

Both designs are **supervised-training experiments on the dev cohort**, not inference
tricks. Neither exists in code today.

### (a) Required experiment design (NOT-YET-VALIDATED)

- **Arms** (all C5-class, parameter-matched where possible; the comparison must not
  be confounded by capacity): A1 single-date C5 baseline (T=1, current recipe) ·
  A2 naive T=3 stack, no date conditioning (mean-of-bottlenecks) · A3 T=3 + Design-B
  9/10-ch time channels · A4 T=3 + Design-A FiLM + attention pooling.
- **Seeds**: the established 5-seed set {42, 17, 2026, 7, 123} (Phase VI practice;
  n=5 is the exact Wilcoxon floor — claims may only be directional at 5/5).
- **Cohorts**: TRAINING_QUEUE_V3 dev cohort only (227 units, cluster-grouped by
  `queue_cluster_id`, 2 km ecological coupling); frozen 16-cell holdout for eval;
  stage_d_eval 26 units and the sealed Reserve remain untouched; confirmatory
  checkpoint guard unchanged. Splits spatially disjoint (leakage check mandatory).
- **Eval**: frozen-threshold pooled holdout IoU (the A4/B/C convention), per-cell
  metrics, small-patch bins (object recall / bin-local IoU per `SMALL_PATCH_SCIENTIFIC_
  REPORT.md` geometry), PLUS a tertile-stratified breakdown (EARLY/MID/LATE) — the
  only executed temporal evidence today is inference-level tertile stratification
  (0.0471 / 0.0697 / 0.0527), which the T>1 arms must beat, not restate.
- **Expected failure modes**:
  1. Tertile identity is a phenology proxy — a date-conditioned model may learn
     "which tertile" rather than "what date means biologically"; with ≤3 distinct
     date values per unit the conditioning can degenerate to tertile memorisation.
  2. Label vintage vs imagery vintage mismatch: all supervision 2020 → any benefit is
     within-2020 only; zero evidence about cross-year behaviour (must not be claimed).
  3. valid_frac heterogeneity across tertiles: T>1 arms see more NO_VALID_OBSERVATION
     pixels; naive pooling can inflate apparent coverage change as "change".
  4. Capacity confound: T>1 arms have more input; without the A2 control the date
     mechanism cannot be credited.
  5. T=1 degradation: FiLM may shift the T=1 anchor; the A1 arm is the guard.
- **Status: NOT-YET-VALIDATED.** No arm has been trained; no temporal-architecture
  evidence exists (D4 NOT_RUN). No capability claim is licensed by this document.

---

## 3. (b) Stochastic modality dropout design — RATES FROM QUEUE STATISTICS

**Rate matching (the numbers in §1.4 are the contract).** Deployment-matched rates:
- `p_drop_S1 = 1 − 520/526 = 0.0114` (pooled dev queue); per-leg honest variant:
  0.0 for pilot83_dev items, 0.0172 for stage_d_dev items (implemented as leg-conditional
  Bernoulli so the training distribution equals the queue distribution exactly).
- `p_drop_S2 = 0.0` (no S2-missing slot exists in the dev queue) — S2 dropout has no
  data-matched justification; any S2-dropout arm is a stress arm, clearly labelled.
- Because queue missingness under-estimates deployment missingness (§1.4 caveat),
  stress arms at p_S1 ∈ {0.10, 0.25} are part of the design **as stress tests only**;
  their numbers must never be quoted as expected deployment performance.

**Mechanism.** Per training item, draw `m ~ Bernoulli(p_drop_S1)`; if m = 1:
zero-fill the S1 channels (`x[4:6] := 0`) and set the S1 validity channel to 0; the
model consumes the validity channel (from Design-B's 10-ch stem, or a 7-ch variant of
the current 6-ch stem + 1 validity channel) so zeroed inputs are IN-distribution
training inputs, not T07-style OOD zeros. Eval-time missingness uses the same
zero+flag encoding. Mixing with the A4 pool-exact pw-recalibrated soft objective needs
an explicit check: dropout variance under soft targets has not been characterised.

### (b) Required experiment design (NOT-YET-VALIDATED)

- **Arms**: B0 fusion baseline (no dropout, Prototype-B recipe) · B1 queue-matched
  dropout (p_S1 = 0.0114 pooled; leg-conditional variant reported separately) ·
  B2 stress 0.10 · B3 stress 0.25 · B4 zeroed-input trained control (p = 1.0 S1,
  i.e. the existing ablation made into a robustness arm) — B1 is the only arm whose
  rate is evidence-matched; B2–B4 are stress/ablation arms.
- **Seeds**: {42, 17, 2026, 7, 123}; same cohort/split/guard rules as (a).
- **Eval**: two eval conditions reported SEPARATELY and never averaged:
  (i) full-modality frozen-holdout eval (does matched dropout cost anything?),
  (ii) simulated missing-S1 eval (zero+flag) on the same holdout (does dropout help
  under missingness?). Small-patch bins alongside pooled IoU, both conditions.
- **Expected failure modes**:
  1. Power failure: at p = 0.0114 only ~1.1 % of training items are ever dropped —
     the B1-vs-B0 delta may be unmeasurable at n = 5 seeds (the honest outcome is
     "no detectable effect at queue-matched rate", NOT "robustness achieved").
  2. Rate mismatch: deployment missingness is unknown (no missingness census of
     G2 2024/2025 products exists in this file's evidence); stress-arm results are
     not deployment predictions.
  3. Soft-objective interaction: dropout under the A4 soft objective is untested.
  4. Validity-channel shortcut: the model could learn to ignore S1 entirely if the
     validity channel is noisy; B4 (always-missing) bounds this.
- **Status: NOT-YET-VALIDATED.** No dropout arm has ever been trained (D5 NOT_RUN);
  T07 remains an inference-time sensitivity on OOD-by-construction inputs.

---

## 4. (c) Missing-observation-aware inference design — PROTOCOL LAYER

This is not a trained arm; it is the inference/protocol contract that (a)/(b) outputs
must honour, kept consistent with the shipped Atlas uncertainty panels
(`ATLAS_VI_UNCERTAINTY_REPORT.md`):

1. **Per-pixel validity-mask-aware normalization**: the existing per-checkpoint
   train-pool normalization applies only where the pixel is a valid observation
   (`valid ≥ 5/9` sub-pixel rule); invalid pixels stay NaN and are rendered as
   **grey NO_VALID_OBSERVATION — missing observation ≠ species absence** (Atlas
   standing caveat, verbatim). New: when a modality is missing but optical data is
   present, normalization must use the *available* channels only (never fill S1
   statistics from S2), and the fill value must be the zero+flag encoding of §3, so
   dropout-trained models see their training distribution.
2. **Uncertainty flagging consistent with the Atlas panels**: the Atlas uncertainty
   proxy is dual-checkpoint disagreement |P(V5) − P(PC_C5)| (NOT calibrated confidence —
   carried verbatim). The missing-modality extension adds a **MODALITY_DEGRADED flag**
   per pixel (S1 absent or valid_frac below a pre-declared threshold), rendered as a
   hatched overlay on the P5 uncertainty panel, never merged into the probability
   itself. Flags are recorded in the manifest alongside `valid_frac`.
3. **Aggregation discipline**: predicted-extent km² are computed over valid pixels
   only, and every extent number carries its `valid_frac`; where valid_frac drops
   between two stages (e.g. management case C156 2025 valid 21.5 %), the extent
   *change* is explicitly annotated as coverage-confounded.
4. **What may NOT be inferred**: absence from missingness; area correction factors
   for missing pixels; species state from grey pixels; any calibrated confidence from
   the disagreement proxy.

### (c) Required validation design (NOT-YET-VALIDATED)

- Validated only through (b)'s arms: run the (c) protocol on the B0/B1/B4 checkpoints
  under the two eval conditions; acceptance = protocol changes no full-modality number
  (identity check) and produces correctly-flagged outputs on simulated-missing evals.
- Expected failure modes: normalization drift (train-stats computed on different
  valid subsets between checkpoints); flag over-triggering on legitimately valid-but-
  low-quality pixels; disagreement proxy miscalibration carried into the new flag.
- **Status: NOT-YET-VALIDATED** — the protocol is specified, unimplemented, and its
  acceptance criteria unexecuted.

---

## 5. Discipline (applies to every future implementation of this plan)

- No stage_d_eval (26 units), no sealed Reserve, PR #22 never merged; GPU work only
  under the Phase VI launch-gate rules (<4 GiB check, physical-GPU discipline).
- Every arm records git commit, queue sha256, dataset checksum, seed, config
  (`docs/experiments/EXPERIMENT_STANDARD.md`); thresholds frozen before eval; no
  threshold re-tuning on holdout or eval cohorts.
- Any positive result is first a 5-seed directional result (n=5 Wilcoxon floor) and
  becomes a capability claim only after a pre-registered protocol — mirroring how
  Prototype C earned D3 but D4/D5 never did.

## Provenance

- Queue statistics: TRAINING_QUEUE_V3.json (sha256 recorded in the file itself;
  document checksum field present) dev_queue metadata — counted 2026-12-09, CPU,
  metadata-only. Script logic: count (cell_id, year, tertile) slots per sensor; no
  raster I/O of any kind.
- Architecture facts: `SPARTINAFM_ARCHITECTURE_DECISION_V7.md`,
  `SMALL_PATCH_SCIENTIFIC_REPORT.md` (C5 definition),
  `PHASE_VI_FUSION_SCIENTIFIC_REPORT.md` (6-ch package, same-tertile pairing rule),
  `run_phase5_b_scaling.py` / `benchmarks/spartinashift/v1_benchmark/dataset.py`
  (grid + padding semantics).
- Atlas uncertainty semantics: `atlas_phase_vi/ATLAS_VI_UNCERTAINTY_REPORT.md`.
