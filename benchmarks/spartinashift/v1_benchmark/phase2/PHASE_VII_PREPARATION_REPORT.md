# PHASE VII PREPARATION REPORT

**Status:** PREPARATION COMPLETE — confirmatory evaluation GATED (awaiting Owner approval).
Written 2026-12-09. Branch `reboot/spartina-earth-m2-7-repair` (PR #22 OPEN — never merge).
Python: `/data/yingda/software/miniconda3/envs/spartina-earth/bin/python3.11`, `PYTHONPATH=src`.

**Phase VII scope.** Confirmatory-validation preparation, SpartinaFM V7 prototype
implementation, joint V7 ablation, GOLD annotation execution, model comparison,
ecological research continuation, and temporal/missing-modality research
preparation. All work executed EXCEPT the one-time confirmatory evaluation,
which pauses at the Owner gate by design.

---

## 0. Phase VI acceptance (carried forward, limitations intact)

The following are accepted as research findings WITH their stated limitations
and are not restated beyond what the Phase VI evidence supports:

- A4 five-seed mean IoU **0.0955 ± 0.0263**; pairwise superiority vs anchors
  remains **NOT_DISTINGUISHABLE** at the achievable power (n=2 anchor lower bound).
- Six-channel fusion package directionally improves **5/5 seeds** at k=100
  (exact paired p=0.0625 lower bound); **SAR-specific unique information is NOT
  demonstrated** — the Phase VI architecture-capacity confound stands.
- C4/C5 improve small-patch object detection (<0.1 ha bin recall 0.083 → 0.244,
  replicated ×2.1–2.9 across Stage-2 seeds); C5 five-seed mean IoU **0.0570**.
- **GOLD remains zero** — no candidate has passed actual expert review.
- Global species segmentation remains **DATA_BOUND**.

No Phase VII result may be used to overstate any of these.

---

## 1. P0-a — Confirmatory evaluation re-verification (COMPLETE, GATED)

`scripts/benchmarks/spartinashift/run_phase6_confirmatory_eval.py --dry-run`
re-executed 2026-12-09 under the frozen protocol
(`CONFIRMATORY_EVALUATION_PREREGISTRATION.md`, sha-frozen in Phase VI).
All frozen elements re-verified WITHOUT reading any 26-unit label raster
and WITHOUT running inference:

| element | frozen value | re-verification result |
|---|---|---|
| Registry manifest | `SPARTINASET_REGISTRY_V3.json`, doc checksum `e351270e…` | recomputed and EQUAL |
| Cohort disjointness | 26 eval units ∉ {24 Reserve cells, 16 holdout cells, 227 dev units} | `all_disjoint: true` |
| Frozen selection rule | lexicographic holdout-IoU rule, cohort k≥200 | re-applied: unique pick `B_unet_k200_clu_s7_20261207` (holdout IoU 0.13282, branch PHASE_V_ONLY) |
| Frozen checkpoint | SHA-256 `50c18825e4a1773cce1aaaf5990a670ea3d267d8060d73531c2b244c47786fda` | VERIFIED |
| Frozen threshold | `val_thr_frozen = 0.40` (checkpoint's own P2-val threshold) | verified from frozen metrics.json |
| Secondary threshold | 0.50 | pre-registered, computed alongside at gate time only |
| Pad convention | `pad_hw = [416, 416]` | verified |
| Preprocessing | train-pool-only band stats via frozen code path | reproduced: 481 samples / 0 skipped; B2 mean 0.0717, B8 mean 0.1555 — byte-equal to frozen record |
| Data support | 62 S2 QA-passed items over 25/26 units | `CNA10K-R00227-C00072` has no 2020 EO data → reported `MISSING_NO_2020_EO` per frozen missing-data policy (never silently dropped) |
| Label isolation | process-wide rasterio audit hook | 1,825 raster opens logged; **0 opens of 26-unit label rasters** outside the gated path |
| Output directory | `work/experiments_phase3/phase6_confirmatory_eval/` | created only at gate time; dry-run wrote no performance numbers |

### Final one-time execution command (NOT executed; requires Owner approval)

```bash
SPARTINA_CONFIRMATORY_APPROVED=1 PYTHONPATH=src \
  /data/yingda/software/miniconda3/envs/spartina-earth/bin/python3.11 \
  scripts/benchmarks/spartinashift/run_phase6_confirmatory_eval.py --execute
```

Constraints that remain in force until the gate is approved:

1. `SPARTINA_CONFIRMATORY_APPROVED` has NOT been set by any agent or script.
2. The 26 units' labels are never read and no inference runs on them.
3. A checkpoint checksum mismatch at execution time is a **FAILED (F3)**
   honest-rejection condition — no substitution from another seed is permitted.
4. The execution is one-shot: the script refuses to re-run after success.
5. The sealed Reserve stays sealed; the 16-cell holdout stays exploratory.

---

## 2. P0-b — SpartinaFM V7 prototype implementation

See `SPARTINAFM_V7_IMPLEMENTATION.md` (same directory) for the full
architecture spec, reuse map, cohort/matching audit and limitations.
Summary:

- V7 = C5-class lightweight hybrid encoder (32/64/128/256 conv stages) +
  six-channel input stem (4 S2 + 2 S1 bands) + 1/8 windowed multi-head
  self-attention + full-resolution convolutional decoder with skip
  connections to 1/1 + A4 pool-exact pw-recalibrated soft supervision
  (`p*=0.5` exact recalibration; pool-infeasibility is a hard error).
- Implemented as a **separate versioned experiment** under
  `work/experiments_phase3/phase7_runs/` with a new runner
  `scripts/benchmarks/spartinashift/run_phase7_v7_prototype.py` (commit
  `feadba4`) that import-reuses (never forks) the Phase V/VI training
  machinery — new code is orchestration only.
- No C5, C4 or Phase VI checkpoint was overwritten; no run directory of a
  prior phase was written into.

## 3. P1-a — Joint V7 ablation

Results in `V7_ABLATION_RESULTS.csv` (same directory). Design:

- V7-A: C5 + S2-only (4ch) + A4 · V7-B: C5 + 6ch + A4 · V7-C: C5 + 6ch + A1 ·
  V7-D: C4 + 6ch + A4 · V7-E: U-Net + 6ch + A4.
- 5 independent seeds {42, 17, 2026, 7, 123}; identical matched S1/S2
  development cohort (k=100 cluster-stratified, units restricted to valid
  matched sensor support); identical evaluation rules
  (exploratory 16-cell holdout; pooled IoU/F1/precision/recall @thr_frozen
  + 0.50 secondary; boundary F1; small-patch object-detection recall;
  calibration; GPU memory; latency; params; seed variance).
- The 26-unit confirmation cohort was NOT used for selection or evaluation;
  the sealed Reserve was not accessed.
- Paired seed-level contrasts (exact Wilcoxon, n=5 — p<0.05 unattainable,
  minimum attainable p=0.0625; verdicts stated accordingly):

  | contrast | mean Δ pooled IoU | seed direction | p | verdict |
  |---|---|---|---|---|
  | V7-B vs V7-A (six-channel package) | **+0.134** | 5/0 | 0.0625 | directional, all seeds |
  | V7-B vs V7-C (A4 vs A1 supervision) | **+0.126** | 5/0 | 0.0625 | A4 is a major stabilizing ingredient |
  | V7-B vs V7-D (C5 vs C4) | +0.049 | 5/0 | 0.0625 | directional, all seeds |
  | V7-B vs V7-E (C5 vs U-Net) | +0.020 | 2/3 | 1.0 | **NOT_DISTINGUISHABLE** on mean; C5's advantage is variance reduction |

- Per-arm pooled holdout IoU @thr_frozen (mean ± sd over 5 seeds):
  **V7-B 0.183 ± 0.024** (best mean, lowest variance) · V7-E 0.163 ± 0.110
  (seed range 0.02–0.32) · V7-D 0.134 ± 0.030 · V7-C 0.057 ± 0.059 ·
  V7-A 0.049 ± 0.032.
- Cohort audit: 98/100 matched S1/S2 units per seed; 2 units excluded per
  seed for missing same-tertile S1 pairing; **identical matched cohort
  across all 5 arms** (V7-A trains on the S2 legs of the same 245 pairs).
- Every ingredient of the V7 combination is supported directionally (5/5
  seeds each). The 6ch gain is framed as the six-channel **package** (Phase
  VI architecture-confound caveat preserved) — no SAR-specific benefit is
  inferred.
- Honest limitations: SILVER labels + exploratory holdout only (26-unit
  stage_d_eval and Reserve asserted disjoint, never read); n=5 caps
  attainable significance at p=0.0625; reused baselines (U-Net/SegFormer/
  C4/C5 rows) are on the full k=100 clu cohorts, not the matched subset
  (marked in the CSV); thr05 column empty where the val threshold froze
  exactly at 0.5 (collapsed entry; PBF fallback in the stats).

## 4. P1-b — GOLD annotation execution

Results in `GOLD_ANNOTATION_PROGRESS.csv` (15 sites × 16 columns) and
`GOLD_PHASE_VII_PROGRESS.md` (same directory). Commit `cb55756`.

- Queue = the 15 `PROMOTE_TO_ANNOTATION_QUEUE` slots of the append-only
  registries (N2-2/3/8/9/10/14/15/16/20/23/24/25/26/29/30). A discrepancy
  with the Phase VI report §2.2 table (which listed N2-27) was found and
  documented: the append-only record shows N2-26 as the sole AMBIGUOUS
  promotion and N2-27 as KEEP — **the append-only record governs**.
- **15/15 packages now exist, all validated 8/8 checklist elements**
  (imagery, species evidence, observation date, spatial geometry, labeling
  instructions, double review, adjudication, reviewer agreement):
  the 3 Phase VI packages (N2-9, N2-10, N2-24) were gap-filled via an
  appended `phase_vii_annotation_evidence_checklist` (original content
  untouched; original content was elements 1–4 partial, 5–8 missing);
  12 candidate stubs (N2-2/3/8/14/15/16/20/23/25/26/29/30) were created
  from registry/evidence-pack metadata.
- Statuses: 3 × `PACKAGE_COMPLETE`, 12 × `CANDIDATE_PENDING_EXPERT_REVIEW`;
  all `gold_verified=FALSE`. Imagery scene IDs/dates are recorded as
  MISSING (NOT_LANDED) where the source scene is not yet landed rather
  than guessed; species evidence is S. alterniflora-specific (generic-marsh
  rule S5 attached; the N2-26 congener conflict is flagged).
- **No candidate was promoted; GOLD remains 0.** Reviewer_1/reviewer_2/
  adjudicator/reviewer-agreement fields are explicitly EMPTY in all 15 rows
  pending actual expert review. Completed-GOLD (0) and candidate sites (15)
  are reported separately.

## 5. P1-c — Model comparison

Compiled into `V7_ABLATION_RESULTS.csv` (REUSED baseline rows, clearly
marked): U-Net, SegFormer, C4, C5 on the same k=100 clu development
cohorts, plus the new V7 arms. Same development cohorts throughout; no
confirmation-cohort or Reserve data touched.

## 6. P2 — Ecological research continuation

`PHASE_VII_ECO_NOTES.md` (same directory):

- **Chongming/Jiuduansha management monitoring**: M3 predicted extent
  declines monotonically (C155 5.68→0.72 km², C156 8.40→0.79 km²,
  Δ2020→2025 −4.96/−7.62 km²); M4 rises at the 2024 MID-treatment
  observation (13.59) then declines (7.06). C156 2025 `valid_frac 0.22`
  flags a coverage confound. Species-evidence vs generic-marsh distinction
  kept explicit (CMSA/GEODATA are species-targeted SILVER products, not
  GOLD); no 2024/25 labels → no accuracy computable.
- **SF Bay historical trajectory**: Phase VI GEE pass (748 scenes,
  vegetation proxy 0.463–0.493, Δ+0.018) stands; the existing script is
  hardcoded to LT05/LE07 2004–2009, so an L8/9 extension requires the six
  documented update steps before any new claim.
- **Native/invaded representation**: 27,540 kept records — anglica 13,593 /
  alterniflora 5,855 / ×townsendii 3,679 / maritima 3,080 / foliosa 1,333;
  **zero China records for the target species** (ASIA_NE = 35: KR/JP only).
  Species are never merged across the S. alterniflora / S. foliosa /
  S. anglica / hybrid boundary without explicit justification.
- **China coastal Atlas**: not regenerated (Phase VI Atlas is current);
  Phase VII delta plan records per-region refresh triggers, frozen
  V5+PC_C5 checkpoints, V7 as an added column only, and the
  predicted-area-is-never-confirmed-area rule verbatim.

## 7. P2-b — Temporal / missing-modality research (PREPARED, NOT CLAIMED)

`TEMPORAL_MODALITY_RESEARCH_PLAN.md` (same directory). Three designs are
specified — irregular temporal encoder (date-conditioned FiLM, tensor shapes
given), stochastic modality dropout (rates matched to the measured queue S1
slot coverage 520/526 = 98.86%), missing-observation-aware inference
(validity-mask-aware normalization + uncertainty flagging) — each with its
own required supervised experiment design (arms, seeds, cohorts), expected
failure modes, and an explicit **NOT-YET-VALIDATED** status. No capability
is claimed.

---

## 8. Execution discipline compliance

- GPU 0 prohibited throughout; all V7 training restricted to GPUs 1/2/3
  with the <4 GiB free-memory admission check and one-run-per-GPU policy.
- ≤3 authorized GPUs at any moment; foreign GPU jobs never touched.
- No full foundation-model pretraining; no Reserve access; no QA relaxation;
  no historical artifact overwrite; no external purchases; no PR merge;
  no paper submission.
- PR #22 remains OPEN.

## 9. Owner decision requested

The single remaining Phase VII action is the one-time confirmatory
evaluation. The protocol, checkpoint, thresholds, manifest, preprocessing,
missing-data policy and isolation were re-verified today (Section 1). To
execute, run the gated command in Section 1 with
`SPARTINA_CONFIRMATORY_APPROVED=1`, or state the approval in the session and
the executor will set it for the one-shot run. Everything else in Phase VII
is complete.
