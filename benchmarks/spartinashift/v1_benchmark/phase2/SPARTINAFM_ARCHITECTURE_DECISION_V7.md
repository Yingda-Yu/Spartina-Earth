# SpartinaFM Architecture Decision (V7) — Phase VI P3 Final Synthesis

**Date:** 2026-12-08 · **Branch:** `reboot/spartina-earth-m2-7-repair` (PR #22 OPEN — NEVER merge)
**Scope:** the Owner's architecture decision (P3), derived ONLY from the completed Phase VI
evidence base, updating `SPARTINAFM_EVIDENCE_BASED_DECISION_V6.md` (Phase V P8). Every number
below was verified against the cited deliverable files before being written here; nothing is
projected, extrapolated, or imported from legacy records. No new experiments were run for this
document; no Owner approval is presumed beyond what is recorded in the files themselves.

**Evidence base (all completed 2026-12-08, this directory unless noted):**

| Workstream | Deliverables | Scale |
|---|---|---|
| P0 final integrity audit | `PHASE_V_FINAL_INTEGRITY_AUDIT.md` (repo root) | 291 run dirs resolved (289 trained + 2 inference); 40/40 V1 claims traceable; GPU 0 audit |
| Prototype A (A4 seeds) | `PHASE_VI_A4_SCIENTIFIC_REPORT.md`, `PHASE_VI_A4_RESULTS.csv` | 4 new runs + reused s42/anchors; A4 on 5 seeds |
| Prototype B (fusion) | `PHASE_VI_FUSION_SCIENTIFIC_REPORT.md`, `PHASE_VI_FUSION_RESULTS.csv` | 41/41 runs (tiered matrix, 5 seeds primary) |
| Prototype C (small patch) | `SMALL_PATCH_SCIENTIFIC_REPORT.md`, `HIGH_RESOLUTION_REPRESENTATION_RESULTS.csv` | 13 GPU runs + 10 reused baselines (23-row CSV) |
| Confirmatory preregistration | `CONFIRMATORY_EVALUATION_PREREGISTRATION.md`; `scripts/benchmarks/spartinashift/run_phase6_confirmatory_eval.py` | Frozen protocol; gate verified; approval REQUESTED, not granted |
| GOLD acquisition | `GOLD_PHASE_VI_ACQUISITION_REPORT.md`, `GOLD_NEW_CANDIDATE_REGISTRY.csv`, `GOLD_EVIDENCE_REGISTRY.csv`, `GOLD_PHASE_VI_ANNOTATION_PACKAGES/` | GOLD = 0; 15 at ANNOTATION_QUEUE; 3 CANDIDATE packages |
| International research | `PHASE_VI_INTERNATIONAL_SCIENTIFIC_REPORT.md` + 14 `PHASE_VI_INTL_*` CSVs | CPU reuse + GEE computations; zero new GPU inference |
| Atlas | `atlas_phase_v/` + `docs/atlas/ATLAS_DASHBOARD_PHASE_V_FINAL.html` (Phase V baseline); Phase VI atlas produced in parallel (see MASTER report) | reference baseline |

Confidence labels (inherited from V6): **SUPPORTED** (established by executed experiments, with
stated fragility), **DIRECTIONAL**, **NOT_DISTINGUISHABLE** (no power to decide), **DATA_BOUND**
(blocked by missing data), **NOT_RUN** (open with named blockers), **REJECTED** (refuted).

---

## 1. The six SpartinaFM dimensions, each tied to its experiments

### D1 — Multi-source label uncertainty (training requirement) → **the strongest TRAINING requirement**

- Phase V established the bottleneck (`MULTISOURCE_LABEL_SCIENTIFIC_REPORT.md`): 48.5% positive-pixel
  contradiction between the two SILVER 2020 sources; disagreement predicts holdout error under every
  supervision design tested (r = 0.409–0.804).
- Phase VI Prototype A replicated the fix on **5 independent seeds**
  (`PHASE_VI_A4_SCIENTIFIC_REPORT.md`): the pool-exact pw-recalibrated soft objective achieves its
  fixed point **p\* = 0.5000 exactly on every seed** (pw_rec 219.0–559.5, seed-dependent by design),
  with A4 mean holdout IoU **0.0955 ± 0.0263** (site-cluster CI [0.0436, 0.1322]) vs A1 anchor mean
  0.0690 and A2 anchor mean 0.0214; **no destabilization** (seed std 0.0263 vs A1's 0.0286) and no
  source polarization (non-collapsed source agreement 0.887–0.986).
- Status of the pairwise claim: **NOT_DISTINGUISHABLE** — anchors exist only at seeds {42, 17} and
  retraining them is prohibited, so the paired tests sit at their exact n=2 floor (p = 0.5000) and
  cannot reach significance by construction. The cross-seed evidence is descriptive.

### D2 — Optical+SAR fusion (input-channel width) → **width justified; SAR-specific claims NOT justified**

- Phase VI Prototype B (`PHASE_VI_FUSION_SCIENTIFIC_REPORT.md`): the 6-ch fusion **package** beats the
  date-matched 4-ch S2-only package in **5/5 seeds** (mean delta +0.0595 IoU, dz 0.81, exact Wilcoxon
  p = 0.0625 — the n=5 floor; at the fixed-0.5 threshold 5/5 again, +0.0518). Directionally robust.
- The pre-registered unique-information signature **fails**: fusion vs s1zeroed (SAR removed, identical
  architecture) is 2/3 seeds, +0.0248, p = 0.5; fusion vs s2zeroed is 1/3, +0.0082. The
  **architecture confound is decisive**: the same optical information through the 6-ch architecture
  (s1zeroed) beats the dedicated 4-ch arm (s2only) in **3/3 seeds** (mean −0.0151, dz −3.992).
- Phase V's ~8× headline (P4-01 / P8-Q6) is **REVISED**: it was dominated by which threshold the
  3-item val sweep froze — Phase V's own checkpoint scores **0.0149 at the protocol's fixed 0.5**,
  ≈ Phase VI seed-42 fusion's 0.0137. Phase V T06 had also **silently executed on CPU**
  (`device: 'cpu'`, wall 1686.9 s in its metrics.json). The k=150 tier is mixed (3/2, p = 0.3125) —
  the effect-size magnitude is unstable even where the direction holds.

### D3 — Sub-token patch representation → **the strongest ARCHITECTURE requirement (replicated)**

- Phase V measured the problem (`SMALL_PATCH_RESOLUTION_ANALYSIS.md`): median patch 0.27 ha;
  96.5%/96.6% of train/holdout components smaller than one Prithvi token.
- Phase VI Prototype C (`SMALL_PATCH_SCIENTIFIC_REPORT.md`, 5-seed replication) delivers the fix:
  **C4** (retained 1/1 raw-input skip + deep supervision) and **C5** (2.48M-param conv + windowed
  8×8 attention hybrid) improve object-detection recall over the scratch U-Net by **×2.1–2.9**
  across bins ≤5 ha; the best <0.1 ha bin rises **0.083 → 0.244** (C5); C5 also posts the best
  5-seed pooled holdout IoU (**0.0570** vs U-Net 0.0410) and the best boundary F1 (0.089/0.113),
  at 6× fewer parameters than U-Net.
- The token ceiling is **confirmed by a clean negative**: C1 (frozen Prithvi-EO-2.0-300M, official
  weights) has 0.000 recall in every bin <1 ha, minimum detectable area **1.0 ha**, pooled holdout
  IoU 0.0004 — decisions at the 480 m token grid cannot resolve the patches (with the documented
  4/6-band input degradation making it a lower bound).

### D4 — Irregular temporal encoding → **NOT_RUN at the architecture level → design headroom only**

- All labels are 2020-only; the Phase V T08 sparse-vs-full temporal **training** contrast was not run
  and remains impossible without multi-year labels (`SPARTINASHIFT_V2_SCIENTIFIC_REPORT.md` T08).
- The only executed temporal evidence is inference-level stratification (tertiles EARLY 0.0471 /
  MID 0.0697 / LATE 0.0527) and the treatment-confounded T04 label-free G2 pass — neither tests an
  architecture. Phase VI added **no temporal-architecture arm**.

### D5 — Missing-modality robustness → **NOT_RUN at the architecture level → design headroom only**

- Phase V T07 is an **inference-time** intervention on one fusion checkpoint (S1-zeroed 0.0098 vs
  full 0.0405; S2-zeroed 0.0282), on dropped-modality inputs that are out-of-distribution by
  construction — a sensitivity, not a missing-modality architecture.
- Prototype B's zeroed arms differ from T07 in being **trained** with zeroed channels, but they were
  designed as ablation controls, not as robustness arms; no arm was trained with stochastic
  modality dropout, and no deployment-grade missing-modality protocol was evaluated.

### D6 — Geographic generalization → **the weakest axis; architecture alone will not fix it**

- Phase V negative transfer stands (`SPARTINASHIFT_V2_SCIENTIFIC_REPORT.md` T02/T03): cross-estuary
  folds 0.0096/0.0264/0.0322; cross-province folds 0.0096/0.0477/0.1057 vs in-domain T01 mean 0.0831 —
  no fold reached in-domain level.
- Phase VI international evidence extends the gap across regions: on the native-target US Atlantic
  cells the frozen checkpoint's presence-background AUC is **0.445** (CI [0.365, 0.532] —
  indistinguishable from within-cell background) vs **0.83–0.87** on different-species UK marshes;
  within-cell permutations show the response orders Spartina-clade **marsh structure**, not species
  identity (`PHASE_VI_INTERNATIONAL_SCIENTIFIC_REPORT.md` §P1).
- The binding constraint is **labels, not architecture**: GOLD = 0 (`GOLD_PHASE_VI_ACQUISITION_REPORT.md`);
  the 26-unit confirmatory cohort is frozen but unspent pending Owner approval; the China candidate
  pipeline has 15 sites at ANNOTATION_QUEUE and nothing promoted.

---

## 2. The decision

### V7 recommendation — the MINIMUM architecture addressing demonstrated bottlenecks

> **V7 = C5-class hybrid backbone (≈2.5M params, 1-px output: conv encoder 32/64/128/256 @ 1/1–1/8 +
> windowed 8×8 attention at the 1/8 bottleneck + conv decoder with skips to 1/1), extended with a
> 6-channel input stem (S2 B2/B3/B4/B8 + S1 VV/VH), trained with the A4 pool-exact pw-recalibrated
> multi-source soft objective as the DEFAULT recipe, with design headroom (not implemented blocks)
> for irregular temporal inputs and missing-modality operation.**
>
> **No large-scale pretraining is authorized or proposed** — any FM-scale pretraining requires a
> separate, explicit Owner decision; Phase VI evidence gives none of it support.

Three lines:

1. **Sub-token representation is the one architecture change the data demand** — C4/C5-class 1-px
   decoding replicates ×2.1–2.9 small-patch recall gains across 5 seeds, and the C1 negative confirms
   large-token ViTs are architecturally mismatched at 30 m.
2. **Make the input stem 6-ch and the objective A4-calibrated** — the 6-ch package wins 5/5 seeds (an
   input-width effect, not a demonstrated SAR-content effect), and the pool-exact pw-recalibrated soft
   objective survives 5 seeds without destabilization; both are cheap, reversible recipe choices.
3. **Everything else is headroom, not commitment** — temporal and missing-modality modules stay
   unimplemented until a T08-style training contrast or a modality-dropout arm can be run on GOLD
   -anchored labels; geographic generalization is bounded by label acquisition (GOLD = 0), not by
   architecture.

### What is explicitly NOT justified by Phase VI evidence

- **Token-patch ViTs at 10 m/30 m for small Spartina patches** — C1 (frozen Prithvi, 480 m tokens):
  0.000 recall <1 ha, min detectable 1.0 ha; Phase V P3 negative at k=20/100. Any future Prithvi-class
  use requires native/10 m-equivalent tokens and real SWIR inputs, and is a separate proposal.
- **SAR-specific capability claims** — unique SAR information is NOT demonstrated (fusion vs s1zeroed
  2/3, p = 0.5; same-information architecture control reproduces most of the gap, dz −3.992). The
  6-ch stem is justified as a package choice, never as "SAR improves detection".
- **The Phase V ~8× fusion magnitude** — REVISED: threshold-lottery artifact; Phase V's own checkpoint
  scores 0.0149 at fixed 0.5 ≈ Phase VI's 0.0137; k=150 tier mixed. Magnitude claims are forbidden
  until a multi-threshold, multi-seed protocol with a defensible val threshold exists.
- **>5-seed-unproven additions** — C2 (FPN) and C3 (conv-refine) are screening-only (1 seed, eliminated
  by the pre-registered Stage-1 rule); their numbers must not justify components.
- **Temporal modules without a T08 training contrast** — D4 evidence is inference-level only; no
  temporal encoder/decoder block is licensed.
- **Missing-modality robustness claims** — T07-style zeroed inputs are OOD by construction; no
  dropout-trained arm exists; D5 stays headroom.
- **Architecture fixes for geographic transfer** — T02/T03 negative transfer and the international
  localization-magnitude dissociation are label/representation problems; no Phase VI evidence supports
  an architecture that closes them.
- **Anything requiring the 26-unit confirmatory cohort** — the frozen preregistration
  (`CONFIRMATORY_EVALUATION_PREREGISTRATION.md`) selects `B_unet_k200_clu_s7_20261207`
  (ckpt sha 50c18825…, val_thr_frozen 0.40) and the gate refuses without
  `SPARTINA_CONFIRMATORY_APPROVED=1`; Owner approval is REQUESTED and NOT yet granted. V7 adopts
  nothing from that cohort.

### Relation to V6

V6 (Phase V) concluded that the binding bottleneck was label quality/consistency and that small
patches are resolution-limited; V7 keeps both conclusions and adds Phase VI's replication layer:
the A4 objective is now a 5-seed recipe default (still NOT_DISTINGUISHABLE pairwise — adopted as
default practice, not as claimed superiority); the fusion result survives directionally 5/5 but
loses its magnitude and its SAR-content interpretation; and the small-patch fix is now a concrete,
costed, replicated architecture (C4/C5) rather than a measurement. V6's Q1/Q2/Q7 conclusions
(scaling, geographic diversity, temporal) are unchanged by Phase VI.

---

## 3. Provenance and discipline

- All Phase VI training runs: 4 (Prototype A) + 41 (Prototype B) + 13 (Prototype C) = 58 new GPU
  runs, every one on physical GPU 1 under the <4 GiB launch gate; **physical GPU 0 appears zero
  times** in all Phase VI scheduler records (`PROGRESS.json` gpu fields verified 2026-12-08).
  International + preregistration work: CPU-only reuse of saved Phase V artifacts; the SF Bay pass
  used light GEE computations only (no Drive export, no downloads).
- Reserve sealed; `stage_d_eval` 26-unit labels never read; PR #22 OPEN (never merge); no
  submission, no test-cohort tuning, no historical artifact modified.
- Companion documents: `PHASE_VI_FINAL_SCIENTIFIC_REPORT.md` (master report),
  `SCIENTIFIC_CLAIM_REGISTRY_V2.csv` (41 claims, supersedes V1 for Phase VI additions and revisions).
