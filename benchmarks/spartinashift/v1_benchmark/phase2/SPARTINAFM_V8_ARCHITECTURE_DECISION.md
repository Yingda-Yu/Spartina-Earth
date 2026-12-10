# SPARTINAFM V8 ARCHITECTURE DECISION — Phase VIII

**Status: FINAL (2026-12-10).** No large-scale foundation-model pretraining
is approved or initiated. PR #22 stays OPEN and unmerged. This decision is a
research-direction decision, not a deployment authorization.

## 1. Decision in one paragraph

**Authorize V8 as a native-resolution, label-limited research line — not as a
bigger foundation model and not as a replacement that can be deployed
today.** The defensible V8 direction is a **dual-expert / dual-grid inference
design** (30 m optical+SAR fusion as the geographic-context expert; native
10 m optical as a fine-patch expert) **only behind a quality gate and an
abstention policy**, because (i) native optical resolution improved the
matched 4ch/A4 contrast (+0.0357 IoU, 5/5, p=0.0625) but did **not** improve
smallest-patch recall and native **fusion** was worse than 30 m fusion
(−0.0784, 0/5); (ii) V7-B's apparent advantage is stability of one seed set,
not a reproducible mean or scaling advantage; (iii) SAR is both a
contributing aligned-information channel and a **hard operational dependency
of the current checkpoint** (missing-SAR IoU 0.0017), which V8 must handle by
routing/abstention rather than by pretending dropout fixed it; and (iv) no
valid native-resolution species ground truth exists, so any V8 patch/boundary
claim remains unvalidated until GOLD-grade 10 m labels are acquired.

## 2. Evidence that constrains the architecture

| Question | Phase VIII evidence | Consequence for V8 |
|---|---|---|
| Does V7-B improve mean performance? | B−E k100 n=10 +0.0199, 4/6, p=1.0; B−D k200 −0.1610, 1/4 | Do not scale V7-B as "the winner"; keep C4/U-Net baselines in every gate |
| Does V7-B reduce variance? | base-5 SD 0.0237 → all-10 0.0639; init dominates descriptive shares (76.4%) | Seed/cohort variance must be a first-class reported metric; ensembling/ckpt selection research allowed, no superiority claim |
| Does performance scale with k? | B 0.0948/0.1830/0.1094/0.1043 at k50/100/150/200; no monotonic arm trend | No scaling-law assumption; data quality/domain coverage > raw unit count |
| Does aligned SAR contribute? | actual vs permuted +0.1344, 5/5, p=0.0625; vs zeroed +0.0607, 4/5 | Keep SAR as an information source, but not as an unconditional single-input dependency |
| Is SAR a hard dependency now? | test-time missing SAR 0.1830→0.0017, 5/5 | Deployment must detect invalid SAR and route/abstain; V8 training should include modality-quality handling only if a controlled arm justifies it |
| Did dropout/availability flags solve missing SAR? | recovery only ~0.02–0.03 IoU; full-input slightly worse | Do NOT permanently add T1/T2 to V7/V8 on this evidence |
| Does native 10 m optical help? | R3 vs V7A +0.0357 IoU, 5/5, p=0.0625; <0.1 ha recall +0.0031 p=1.0 | Native optical is worth a bounded V8 prototype, but small-patch benefit is unproven |
| Does native 10 m fusion help? | R4 vs V7B −0.0784, 0/5, p=0.0625 | Do not assume "native everything"; keep 30 m fusion expert and investigate reprojection/registration interaction |
| Are 10 m labels valid? | nearest-lifted 30 m references only; GOLD=0; no 10 m A4 | V8 training can use weak supervision; V8 **evaluation** of boundaries/objects cannot be certified without new labels |
| How bad is geographic transfer? | confirmed 26-unit IoU 0.0819 CI [0.0097,0.1347]; controlled folds mean 0.0680; LOPO B 0.0896 vs E 0.0494; B−E paired +0.0323 (21/30) but S2N −0.0355; threshold sweep median gain 0.0041 | Geographic domain robustness, not parameter count, is the primary V8 risk; V7-B has a modest, inconsistent transfer edge over U-Net, not a solution |
| Can temporal dates be recovered? | yes: 2055/2055 products; S1−S2 median 2.30 d; 1–3 same-year observations feasible | A date-aware observation encoder is a permissible small V8 research branch; dense/multi-year temporal FM is not justified |

## 3. Recommended V8 architecture (decision, not implementation approval for a big matrix)

### 3.1 Two experts, one quality gate — justified as a research hypothesis

1. **Context expert (30 m).** C5/C4-class encoder with the existing 6-channel
   optical+SAR stem and A4 supervision; preserves the only configuration
   with both aligned-SAR evidence and broad geographic context. Inputs and
   normalization must remain reproducible from the frozen training pool.
2. **Fine-patch expert (native 10 m optical).** C5-class 4-channel optical
   stem; trained with **explicitly weak** nearest-lifted 30 m/A4 targets.
   Its purpose is to test whether native texture improves object-level
   detection, not to claim 10 m boundary truth.
3. **Quality gate / router.** Uses only operationally available metadata:
   SAR validity fraction, co-registration/QA status, optical validity,
   observation date offset, and region/domain-support flags. It chooses
   `FUSION`, `OPTICAL_ONLY`, or `ABSTAIN`. It must be evaluated with
   selective-risk/coverage curves on dev data; no learned router is approved
   until partial-coverage evidence exists.
4. **No automatic fusion of the two experts' logits** until a matched
   experiment shows a gain over the better single expert; naive averaging
   across grids would repeat the native-fusion failure mode.

### 3.2 What V8 must NOT be

- Not a Prithvi-scale/foundation-model pretraining program (no authorization;
  Phase VI token-ceiling evidence and current data scale do not justify it).
- Not a single "unified" model that silently treats missing SAR as zeros.
- Not an upsampled-30m-label benchmark claiming 10 m ecological accuracy.
- Not a temporal transformer over years: multi-year labels and dense
  observations do not exist.
- Not an ensemble selected on the consumed confirmation cohort or the
  blocked proposed cohorts.

## 4. Evaluation contract for any V8 prototype

- **Development only:** 16-cell exploratory holdout + explicitly dev-derived
  geographic folds; thresholds frozen on P2-val or inherited with recorded
  provenance; no threshold sweep on eval regions.
- **Protected:** consumed 26 units never reused; Reserve sealed; successor
  confirmation requires a genuinely independent cohort (see §6).
- **Three evaluation layers, reported separately:**
  1. agreement with the 30 m reference product (valid within that contract);
  2. weak native-grid diagnostics (lifted labels; no truth claim);
  3. GOLD-grade native object/boundary accuracy — **blocked on new labels**.
- **Required endpoints:** mean/median/SD over ≥5 seeds, paired effects with
  exact tests and attainable floors, site/region-cluster bootstrap, positive
  prediction fraction, per-region support, object recall by physical area
  (m²/ha), boundary F1 at **metric tolerances** (±10/20/30/60 m), calibration,
  selective risk/coverage, VRAM and throughput at both grids.
- **Acceptance rule:** an expert advances only if it beats the corresponding
  simple control on a predeclared primary endpoint without degrading
  calibration/abstention risk; n=5 directional p=0.0625 is not sufficient for
  a deployment claim.

## 5. Geographic failure mechanism — what can and cannot be claimed

The confirmatory result establishes a large geographic gap, and the support
stratification (Q4 performs, Q1–Q3 near zero) is consistent with positive-
support scarcity and small-patch collapse. The 93-run controlled study
reproduced the magnitude (fold mean 0.0680), showed the worst performance in
some southern/small-support folds but also near-zero Hebei and strong
Shandong, and found little rescue from threshold sweeps (median +0.0041) or
few-shot adaptation (mixed; only S2N-V7B improved at k=5). Candidate
mechanisms — domain shift in phenology/tide, sensor/observation conditions,
label-source differences, positive support, resolution, calibration — remain
**hypotheses**. Correlation between region and any of these variables is
confounded; no causal mechanism claim is licensed. The next defensible step
is a preregistered covariate/stratified analysis using recovered acquisition
dates and per-fold support/QA metadata, followed by adaptation on independent
units.

## 6. Confirmation-cohort constraint on V8

The original 25-unit successor is blocked by historical train/test use;
strict transitive cluster exclusion leaves only **3 eligible units**.
Therefore V8 cannot currently be promised an independent 25-unit
confirmation from the existing scouting universe. Options for the Owner:
(a) acquire/register genuinely new geography (new EO budget requires separate
approval); (b) accept a smaller prospective cohort with explicitly reduced
power; (c) commission independent GOLD labels at new sites, which can serve
both evaluation and native-resolution validation. Do not relax the 2 km /
lineage rules silently.

## 7. Decision gates and asks

1. **Proceed (bounded):** native optical expert + 30 m fusion expert +
   rule-based quality gate/abstention, small seeds, dev only.
2. **Do not proceed yet:** large-scale pretraining, multi-year temporal FM,
   learned router, operational replacement of V7.
3. **Owner decision needed:** new-site acquisition for an independent
   confirmation cohort and GOLD-grade 10 m labels; any new EO spend beyond
   authorized cumulative budgets.
4. **Re-review trigger:** geographic final results and the modality routing
   decision may change the priority ordering between the two experts.

## 8. R4 artifact provenance

All five R4 attempt-1 checkpoints/predictions were not recoverable in the
accessible scope (LOSS_CONFIRMED_WITH_LIMITS; removal mechanism unknown);
only scoring-crash logs survive. The five attempt-2 runs are complete and
hash-recorded (`R4_FAILURE_AND_RECOVERY_AUDIT.md`,
`R4_ARTIFACT_AUDIT.json`). Attempt-2 IoU30 values used here: s42 0.15953,
s17 0.03771, s2026 0.09286, s7 0.10277, s123 0.13051. No attempt-1 number
was merged into these results. Future matrices must pass the end-to-end
smoke gate (training → ckpt → prediction → fusion-id resolution → eval →
report) and eval-only recovery before launch.

## 9. Direct answer: is a dual-expert architecture scientifically justified?

**As a bounded, falsifiable research hypothesis: YES — but not yet as an
accepted production architecture.** The justification is the observed
complementarity of failure modes (native optical improved matched 4ch/A4
IoU; 30 m fusion remains much stronger overall; missing-SAR destroys the
fusion checkpoint while an optical model remains non-degenerate), not a
demonstrated synergy. Current evidence does **not** show that combining
experts beats the best single model: no matched gated-combination experiment
has run, and confidence-based routing was not validated. Therefore V8's
first milestone is a predeclared comparison of (i) 30 m fusion, (ii) native
optical, and (iii) the deterministic quality-gated selection, with an
abstention option. If the gated combination fails to beat the better single
expert on held-out geography, the dual-expert direction should be dropped
rather than elaborated.
