# MASTER_EXECUTION_STATUS — RESEARCH EXECUTION

## PHASE IX — FINAL SCIENTIFIC SYNTHESIS COMPLETE; ACCEPTANCE AUDIT PENDING (2026-12-13)

PR #22 OPEN/unmerged. Baseline `517009b`; Phase IX final report
`PHASE_IX_FINAL_SCIENTIFIC_REPORT.md`, registry V4, V8 scientific decision,
Atlas IX dashboard/casebook produced. No confirmation evaluation executed
(0 eligible new units; no Owner approval); no large-scale pretraining,
purchase, Reserve or consumed-cohort access.

**Headline terminal results:** GOLD=0 (15 packages document-ready, 0
spatial-annotation/reviewer-ready); unified evidence registry 43 rows (24
China + 19 intl; China 81 coordinate rows/5 source families); new cohort
eligible universe **0**, power need ~70–90 clusters minimum / 110–150 robust;
V8 routing 5/5 seeds (missing SAR QA 0.0488 vs fusion 0.0017; partial25
0.0598 vs 0.0246; partial50 0.0768 vs 0.0508; 75% only 2/5 wins; 2px shift
fallback −0.1264 => revise rule); temporal C1 305 2020 cell-years / 256
multi-obs but one label vintage; C2 amplitude null (AUC 0.400, 4/18 better
than best single); C3 trainable NOT_RUN (data layer only); geographic
support associations not causes. F5 UNKNOWN historically/F7 disclosed;
future guard 11/11 tests. Atlas IX no new inference; dashboard <1 MiB.

**Owner decisions requested:** new geography/acquisition and reviewer/GOLD
labels; whether to accept a smaller prospective cohort; approval for small
T1 multi-observation adapter and real-outage/registration validation;
revised routing policy before operational use.

---

## PHASE IX — EXECUTION IN PROGRESS (baseline accepted 2026-12-12T21:06Z)

PR #22 OPEN/unmerged; Phase VIII HEAD `517009b` verified and pushed at
baseline. Phase IX baseline acceptance:
`PHASE_IX_BASELINE_ACCEPTANCE.md`. All Phase VIII limitations carried
forward (GOLD=0, no V7 mean/scaling superiority, native fusion negative,
missing-SAR collapse, weak geography, UNKNOWN_BOUNDED confirmation exposure,
R4 attempt-1 loss unresolved globally, successor cohort blocked).

### Completed in Phase IX so far (actual artifacts)

- **Temporal C1** `TEMPORAL_SUPPORT_REGISTRY_V2.csv`: 374 S1/S2 cell-years;
  305 in 2020 (256 with ≥2 S2, 200 with 3), 54/12/3 in 2021/2024/2025 with
  NO matched species-label time. Multiple EO dates share ONE 2020 label
  construct — not a multi-year label series.
- **Phenology C2** `SPARTINA_PHENOLOGY_ANALYSIS.md`: 18 dev cells / 198
  records; NDVI AUC E/M/L 0.747/0.750/0.791, but amplitude AUC 0.400 and
  worse than best single date in 14/18 cells. No seasonal-amplitude increment
  demonstrated; generic greenness is not species evidence. Red-edge bands
  absent from this S2 leg.
- **Geographic mechanism** `SOUTH_CHINA_FAILURE_ANALYSIS.md` + tidy CSV:
  LOPO positive-item rank corr 0.85 but all-fold 0.286; training-unit count
  −0.667 within LOPO; S1−S2 offset ~−0.07; label-source mix collinear with
  province; threshold gains small. Associations, not causes.
  `REGIONAL_ADAPTATION_DECISION.md`: no 93-run repeat; deterministic QA
  failsafe; few-shot mixed; region balancing untested; deconfound labels.
- **C3 data layer** `phase9_temporal_stack.py`: T1 mean/max/min+count (19ch
  fusion) and T2 fixed E/M/L pool + slot masks; grid-mismatch rejection;
  synthetic tests pass. No temporal training launched because the source
  training loop reloads single-date holdout items; any trainable C3 arm
  needs a validated multi-observation adapter and ≥5 seeds.
- **Atlas governance** `ATLAS_PHASE_IX_SCIENTIFIC_LIMITATIONS.md` + honest
  artifact manifest builder (absent layers marked NOT_PRODUCED; no new
  inference or EO budget).

### In progress (background workstreams; do not quote until final)

China A1/A2 evidence (real GBIF/Dryad downloads observed; registry/report
pending); international A3 (US/Europe/Oceania sources being fetched); new
confirmation-cohort feasibility/power; F5/F7 guard + tests; bounded V8
routing/partial-SAR implementation. Their outputs are not accepted until
committed and checked.

### Resource status

Phase VIII unified queue terminal 31/31; Phase IX GPU jobs must use the
unified scheduler with a single detached daemon. GPU 0 prohibited, physical
1–3, ≥4096 MiB free, ≤3 concurrent, foreign jobs untouched. Baseline free:
GPU1 ~24 GiB, GPU2/3 ~4.7 GiB. No large-scale pretraining, no purchases, no
Reserve/consumed-cohort access.

---

## PHASE VIII — SCIENTIFIC WORKSTREAMS COMPLETE; FINAL ACCEPTANCE AUDIT PASS 16/16

PR #22 OPEN — never merged. Branch `reboot/spartina-earth-m2-7-repair`.
Head moves as final synthesis/audit commits land; use `git log -1`.

**Final deliverables:** `PHASE_VIII_FINAL_SCIENTIFIC_REPORT.md`,
`SCIENTIFIC_CLAIM_REGISTRY_V3.csv` (67 rows),
`SPARTINAFM_V8_ARCHITECTURE_DECISION.md` (FINAL),
`PHASE_IX_RESEARCH_ROADMAP.md`, plus the per-workstream reports in
`benchmarks/spartinashift/v1_benchmark/phase2/`.

### Terminal scientific counts (supersede the interim section below)

- **Scaling 86/86** evaluation-complete (71 new + 15 reused verified),
  independent IoU/prediction recomputation Δ=0; no scaling/mean/variance
  advantage established.
- **Native 15/15** (R2/R3/R4 × 5 seeds) + reused controls; report final.
  R3-vs-V7A +0.0357 IoU (5/5, p=0.0625) but smallest-patch recall null;
  R4-vs-V7B −0.0784 (0/5); 10 m evaluation remains weak against 30 m labels.
- **Geographic 93/93** evaluation-complete; transfer fold mean 0.0680,
  B−E +0.0323 paired (21/30) but inconsistent; few-shot mixed; threshold
  median gain 0.0041. Report final with scope/mechanism limits.
- **Temporal/missing-modality 35 runs** complete; no component justified
  for permanent V7; V7-B missing-SAR collapse 0.1830→0.0017; deterministic
  QA routing/optical/abstain policy decided; learned router not validated.
- **Temporal provenance recovered:** 2055/2055 products, actual sensing
  times; versioned extension, frozen registries untouched.
- **Confirmatory:** 0.0819 CI [0.0097,0.1347] preserved; addendum discloses
  UNKNOWN_BOUNDED exposure, F7 literal trigger and F5 grid-assertion gap.
  Cohort CONSUMED_CONFIRMATORY — never reused.
- **GOLD=0**, 15 packages. Cohort v1 BLOCKED (historical train/test/lineage);
  v2 only 3 units and all within v1; zero if v1-overlap prohibited. No
  25-unit independent successor exists in the current universe.
- **Scheduler:** 31/31 queued recovery jobs SUCCEEDED; 11/11 recovery tests
  PASS; production incidents disclosed. **R4 attempt-1 artifacts lost
  (accessible scope), attempt-2 5/5 hashed and accepted.**

### Before Phase VIII can be declared CLOSED

1. Final acceptance audit: verify all cited files exist, registry references
   resolve, no PENDING placeholders, git tree clean of unintended changes,
   commits pushed, PR #22 still OPEN/unmerged, no protected-set violations.
2. Atlas accepted-results overlay (annotation/report update only; no new
   inference) — if not completed before the audit, it is listed as a
   documented residual P2 item rather than silently dropped.
3. Owner decisions in the final report §15 (new geography/GOLD labels;
   smaller cohort acceptance; bounded V8/partial-SAR prototype approval).

---

## PHASE VIII FINAL CONSOLIDATION — INTERIM (last reconciled 2026-12-10T14:40Z; superseded by terminal section above)

PR #22 OPEN — never merged. Branch `reboot/spartina-earth-m2-7-repair`.
Head moves as workstream commits land; use `git log -1` for the live SHA.

### Actual artifact accounting (re-derived from run dirs, not stale PROGRESS numbers)

- **V7 scaling: COMPLETE.** Authoritative matrix 71 new runs + 15 REUSED
  Phase VII k=100 = **86/86 evaluation-complete**; 0 missing/failed/quarantined;
  all 86 IoUs rebuilt from per-product TP/FP/FN (Δ=0) and 23 prediction
  GeoTIFF sets independently recomputed (Δ=0). Final report committed by the
  scaling workstream; four claims (mean superiority / reduced variance /
  data efficiency / geographic generalization) are NOT SUPPORTED by this
  design. Headline: V7-B base-5 means k50 0.0948, k100 0.1830, k150 0.1094,
  k200 0.1043; k100 all-10 mean 0.1564. No scaling law.
- **Native resolution: training/eval artifacts 15/15 after R4_s42 completed**
  (R2×5 A1, R3×5 A4, R4×5 6ch fusion). Final report regeneration pending;
  do NOT quote mid-generation tables. R3-vs-V7A resolution-only contrast
  (4ch/A4, matched): +0.0357 mean 30 m-comparable IoU, 5/5, exact p=0.0625;
  smallest-patch object recall NOT improved (p=0.625) and 30 m reference
  labels cannot validate 10 m boundaries.
- **Geographic generalization: 70/93 matrix runs evaluation-complete at
  14:40Z**, remaining 23 few-shot/LOPO jobs owned by the unified queue.
  The 24 few-shot "empty training pool" failures were a real guard bug
  (adaptation pool vs scratch pool), fixed; one k=1 smoke completed
  end-to-end. N2S/S2N base checkpoints verified present and materialized as
  dependency jobs. No geographic final verdict yet.
- **Temporal/missing-modality: COMPLETE (35 runs).** V7-B missing-SAR
  collapse 0.1830→0.0017; dropout/availability flags do not solve it; no
  component justified for permanent V7. **T4 is no longer simply
  DATA_BOUND**: provenance recovery found actual `system:time_start` /
  scene-time fields in 414/414 manifests although the registry schema lacked
  them (2055/2055 products recovered; S1−S2 offset median 2.30 d, max 6.70 d
  dev). Irregular-interval prototypes are now feasible with 1–3 same-year
  observations; dense/multi-year remains DATA_BOUND.
- **SAR ablation: COMPLETE.** Spatially aligned SAR contribution directional
  vs permuted (+0.1344, 5/5, p=0.0625) and zeroed (+0.0607, 4/1).
- **Confirmatory evaluation: EXECuted; integrity addendum DISCLOSED.**
  IoU 0.0819 CI [0.0097,0.1347] preserved; cohort CONSUMED_CONFIRMATORY.
  Addendum: attempt 2 computed per-item AND pooled metrics before the
  bootstrap KeyError; raw terminal transcripts missing, so operator exposure
  is UNKNOWN_BOUNDED (DISCLOSURE_REQUIRED); F7 literally triggered (code
  changed after label access before results were written); F5 whole-cohort
  grid-equality assertion not implemented. Final numbers/checksums/CI
  reproduce exactly; the "single clean execution" wording is withdrawn.
- **GOLD = 0**; 15 packages preserved, reviewer fields UNKNOWN. Successor
  cohort v1 (25 units/16 clusters) **BLOCKED**: R00391-C00132 historically
  trained on, R00413-C00121 historically tested, plus lineage cells; it stays
  PROPOSED_FROZEN and is preserved, not silently replaced. A versioned v2
  built from previously unused clusters is in progress (metadata-only).
- **Atlas VIII**: committed bf77a0e; final accepted-results update pending.

### Scheduler reliability (P0)

Unified lease scheduler implemented (`src/spartina/orchestration/`,
adapter `scripts/benchmarks/spartinashift/phase8_scheduler.py`), **11/11
recovery tests PASS**, detached `setsid` daemon, persistent queue +
append-only ledger at `work/experiments_phase3/phase8_queue/`. GPU 0 never
used; physical GPUs 1–3 only, ≥4096 MiB free at launch, ≤3 GPU runs, foreign
jobs untouched. Production incidents (shell-death of first daemon, a
self-claim recovery race, unavailable start ticks causing one duplicate ZJ
launch, dependency deadlock) are disclosed and fixed in
`EXPERIMENT_SCHEDULER_RELIABILITY_REPORT.md` §4.1. Live queue:
`python scripts/benchmarks/spartinashift/phase8_scheduler.py status`.

### Still open before Phase VIII can close

1. Geo remaining few-shot runs + final report/mechanism analysis.
2. Native final consolidated report after R4 incorporation + R4 artifact
   forensic audit (attempt-1 loss statement).
3. Modality-aware deployment decision (CPU analysis in progress).
4. Cohort v2 verification; Atlas accepted-results update.
5. P3: claim registry V3, V8 architecture decision, final scientific report,
   Phase IX roadmap, final acceptance audit. No Phase IX execution starts.

---

## PHASE VI — COMPLETE (2026-12-08: ALL WORKSTREAMS DONE AND PUSHED; PR #22 OPEN, NEVER MERGE)

Branch `reboot/spartina-earth-m2-7-repair`, PR #22 OPEN (not merged, per Owner instruction).

### Phase VI Atlas — COMPLETE (2026-12-08, commit 6778f50, pushed) — PHASE VI FULLY CLOSED
- 8 regions mapped + 1 DATA_BOUND: Jiangsu, Shanghai, Zhejiang (NEW, verified on-disk products + both label supports), Fujian, Guangdong, Guangxi, Chongming M3 (2 cells), Jiuduansha M4, 2 US_PACIFIC zero-shot cells. **SF Bay = DATA_BOUND** honestly recorded: no on-disk 10 m S2 product covers its bbox; the on-disk US_PACIFIC intl_h cells are San Diego estuaries (−117.2/32.6), labeled NOT SF Bay; SF Bay evidence = Landsat 30 m trajectory only (no 10 m claims).
- Dual-checkpoint as mandated: Phase V frozen confirmatory B_unet_k200_clu_s7 (sha 50c18825…, thr 0.4) + Phase VI PC_C5_k100_s42 (sha 3f782ea7…, thr 0.7); both normalizations reproduced with dataset-checksum re-verification; HARD guard cell ∉ 26 stage_d_eval asserted before EVERY inference; post-hoc leak check CLEAN.
- Headline extents (V5 | PC_C5 | CMSA_2020 eval km²): Jiangsu 16.75|0.00|23.68; Shanghai 33.67|0.16|29.48; Zhejiang 5.70|0.20|0.80 (valid coverage 36.6%); Fujian 1.37|0.00|0.15; Guangdong 0.49|0.05|0.41; Guangxi 0.01|0.00|1.96. PC_C5 near-zero extents at its conservative 0.7 threshold drive the dual-checkpoint disagreement panels (means 0.09-0.22).
- Outputs: atlas_phase_vi/ (76 files: 60×300dpi panels + manifest VI + uncertainty report + SF Bay DATA_BOUND context figure; large combined panels out of git, paths in manifest) + docs/atlas/ATLAS_DASHBOARD_PHASE_VI.html (1.98 MB) + runners run_phase6_atlas.py + build_atlas_dashboard_phase_vi.py.

### Phase VI commit chain (all pushed): 3dcff51 (P0 audit) → 16a10de (prereg+GOLD) → a0eb75a (A) → 1118800 (intl) → 9f14fae (B) → c3f64fc (C) → 75d292b (P3 decision V7) → 6778f50 (Atlas VI) + MASTER updates. Phase VI added 58 new training/inference runs (A 4 + B 41 + C 13), 0 failures, all on physical GPU 1, GPU 0 zero touches with scheduler-level assertion.
- **Owner decisions requested**: (1) one-time confirmatory evaluation approval (protocol frozen, gate verified, 26-unit labels never read); (2) V7 minimum-architecture endorsement (C5-class hybrid + 6ch stem + A4 recipe; NO pretraining without separate approval).

## PHASE VI EXECUTION HISTORY (2026-12-08 — P0 INTEGRITY AUDIT COMPLETE; PROTOTYPES A/B/C + PREREGISTRATION/GOLD + INTERNATIONAL + ATLAS ALL DONE)

Branch `reboot/spartina-earth-m2-7-repair`, PR #22 OPEN (not merged, per Owner instruction). Phase V baseline: HEAD f1cb782 (all P0-P8 done, pushed).

### Phase VI P0 — final evidence and resource-policy audit — COMPLETE (2026-12-08, commit 3dcff51, pushed)
- Deliverable: `PHASE_V_FINAL_INTEGRITY_AUDIT.md` (repo root). Key resolutions:
- **"289 vs ~291" resolved exactly**: 289 newly trained runs (P1 180 + P2 90 + P3 8 FM + P4 8 training [T02×3, T03×3, T06×2] + P5 3 [A3×2, A4×1]) + 2 inference-only runs (P4 T04/T07) = 291 artifact dirs. The P8 report's "5 P5 arms" included 2 reused anchors — counting-convention difference, now exact. No missing/phantom runs; quarantines enumerated (134 incomplete + 3 smoke in P1; 1 orphan + 2 stale in P5).
- **Completeness**: 199/199 expected checkpoints (45 RF + 2 inference dirs correctly none); 290/291 predictions (sole gap = documented B_rf_k5_clu_s42 train.log loss).
- **Claim traceability 40/40**: 77 file refs in SCIENTIFIC_CLAIM_REGISTRY.csv all resolve; status labels on all rows.
- **GPU 0 audit — NO violation, labeling convention identified**: scheduler-level physical-GPU records (PROGRESS.json) show GPU 0 scheduled ZERO times (P1: 1→48, 2→43, 3→44, cpu→44; P2: 1/2/cpu; P3: 1/2; P4: 1/cpu; P5: 1). The "cuda:0" strings in 192 metrics files are PyTorch's renumbered first-visible device under CUDA_VISIBLE_DEVICES (= physical GPU 1/2/3; runner line 1142 sets CVD from the authorized set; line 130 labels it cuda:0). Applicable policy at execution time = Phase V P9 (GPU 0 forbidden, ≤3 GPUs). Verdict: no authorization or configuration discrepancy with data impact; historical logs untouched; Phase VI enforces GPU 0 prohibition with explicit scheduler-level assertion (cuda_id ∈ {1,2,3}).

### Phase VI P3 — architecture decision V7 + claim registry V2 + final report — COMPLETE (2026-12-08, commit 75d292b, pushed)
- Deliverables: SPARTINAFM_ARCHITECTURE_DECISION_V7.md (183 lines), SCIENTIFIC_CLAIM_REGISTRY_V2.csv (40 rows, V1 schema, all evidence refs resolve; records Phase V T06 CPU-execution discovery + threshold-lottery correction: P4-01/P8-Q6 REVISED, 0.0596→0.0149 @ thr 0.5), PHASE_VI_FINAL_SCIENTIFIC_REPORT.md (441 lines).
- **Six-dimension statuses**: (1) multi-source label uncertainty = strongest TRAINING requirement (A4 5-seed mean 0.0955±0.0263, p*=0.5 exact per seed; pairwise NOT_DISTINGUISHABLE) · (2) optical+SAR fusion = package-level SUPPORTED 5/5 (p=0.0625 floor) but SAR-content REJECTED (confound dz −3.992) · (3) sub-token patch representation = strongest ARCHITECTURE requirement, replicated ×5 (C4/C5 ×2.1-2.9; C1 token ceiling) · (4)+(5) irregular temporal encoding / missing modality = NOT_RUN at architecture level → design headroom only · (6) geographic generalization = weakest axis (T02/T03 negative transfer; intl AUC 0.445 vs 0.83-0.87); GOLD=0 is the binding constraint.
- **V7 recommendation**: minimum architecture = C5-class hybrid (~2.48M params, 1-px output, windowed attention at 1/8, skips to 1/1) + 6-ch input stem + A4 pool-exact pw-recalibrated multi-source objective as default recipe (adopted as recipe, NOT claimed superiority); temporal/missing-modality = headroom only; NO large-scale pretraining without separate Owner approval; explicitly NOT justified: token-ViT at 10 m, SAR-specific claims, the ~8× magnitude, C2/C3.

### Phase VI Prototype C — COMPLETE (2026-12-08, commit c3f64fc, pushed)
- 13 GPU runs on physical GPU 1 only (coexisting with Prototype B under ≤2-concurrent gate), 0 failures. Pre-registered 2-stage sequencing executed: screening C1-C5 × s42 → top-2 (C4, C5) × {17,2026,7,123}. Baselines reused from Phase V (verified; per-bin metrics recomputed from their exported GeoTIFFs). Patch-geometry cache reproduces the Phase V census exactly (734 components, 51,109 px).
- **Best small-patch configs vs U-Net (object-detection recall ≥50% pixels, mean 5 seeds)**: <0.1 ha bin 0.083→C4 0.205→C5 **0.244**; 0.1-0.5 ha → 0.247/0.244; 0.5-1 → 0.315/0.277; 1-5 → 0.324/0.272; >5 → 0.309/0.242. Boundary F1@1px C5 0.089 > C4 0.080 > U-Net 0.070. Pooled holdout IoU C5 **0.0570** > U-Net 0.0410 > C4 0.0361 (per-seed noise huge: U-Net 0.002-0.089). SegFormer matches small-bin recall but worse overall (0.0246).
- **Verdict: YES** — C4 (retained raw-input 1/1 skip + deep supervision) and C5 (2.48M-param conv+window-attention hybrid) improve small-patch recall ×2.1-2.9 over U-Net, replicated ×5; C5 cheapest and best overall. **C1 frozen-Prithvi clean negative**: 0.000 recall in all bins <1 ha, min detectable 1.0 ha — token-resolution ceiling (480 m tokens, ×16 upsample) confirmed architecturally under documented 4/6-band degradation.
- Scoping honesty: C2/C3 screening-only (1 seed, eliminated by the pre-registered rule, not replicated). Outputs: HIGH_RESOLUTION_REPRESENTATION_RESULTS.csv (23 rows) + SMALL_PATCH_SCIENTIFIC_REPORT.md + runner run_phase6_prototype_c.py.

### Phase VI Prototype B — COMPLETE (2026-12-08, commit 9f14fae, pushed)
- **41/41 runs, 0 failed** (tier 1 fusion/s2only/s1only ×5 seeds k=100; tier 2 ablations ×3 seeds; tier 3 k=150 primary arms ×5 seeds; tier 4 s2onlyfull reference ×5 seeds). All on physical GPU 1 (2/3 foreign-occupied throughout; GPU 0 untouched, asserts enforced). Discovery: Phase V T06 had silently executed on CPU (explaining its 1687 s wall); this session's GPU runs take ~3-5 min.
- **Verdict part 1 — persistence: YES directionally**: fusion−S2-only deltas positive 5/5 seeds (mean +0.0595, dz 0.81, exact Wilcoxon p=0.0625 = minimum attainable at n=5; one-sided 0.031); at thr 0.5: 5/5, +0.0518, dz 0.93. k=150: mixed 3/2. BUT effect size unstable (fusion IoU 0.009-0.203).
- **Verdict part 2 — SAR unique information: NOT DEMONSTRATED**: fusion vs s1zeroed 2/3 (p=0.5), vs s2zeroed 1/3; architecture confound DECISIVE — the same-information 6-ch arm (SAR zeroed) beats the dedicated 4-ch S2-only arm 3/3 (dz −3.99). Most of the fusion gap is ARCHITECTURE (6-ch input capacity), not SAR content.
- **Phase V's ~8× claim was a threshold lottery**: pipeline bit-exact (245 pairs, pos_weight 67.780721…); Phase V froze thr 0.3, Phase VI 0.5 — Phase V's own checkpoint at 0.5 scores 0.0149 ≈ Phase VI's 0.0137. The 0.0596-vs-0.0076 gap does not survive threshold standardization.
- Outputs: PHASE_VI_FUSION_RESULTS.csv (41 rows) + PHASE_VI_FUSION_SCIENTIFIC_REPORT.md + runner run_phase6_prototype_b_fusion.py.

### Phase VI international research — COMPLETE (2026-12-08, commit 1118800, pushed)
- Deliverable: PHASE_VI_INTERNATIONAL_SCIENTIFIC_REPORT.md (455 lines, 19 files). Only NOT_RUN = alterniflora native-vs-invaded contrast (no invaded-range cell exists) — item 15 of the updated 16-entry not-claimable list.
- **P1 species response depth** (CPU, saved Phase V prob maps; det-tol continuity check passed): presence-background AUC (labeled as such) 0.83-0.87 UK marshes, 0.92/0.77 foliosa, but **0.445 [0.365-0.532] on native-target SC/GA** — response localization dissociates from magnitude. Permutation tests: anglica≫alterniflora holds only cross-region (confounded, Δmean +0.061, p<1/10,000); controlled within-UK ordering maritima > anglica > ×townsendii (p<1/10,000; anglica-vs-maritima collapses to p=0.081 cell-controlled at Essex) — **checkpoint responds to clade marsh structure, not species (OQ-3 reinforced)**.
- **P2 native vs invaded** (descriptive): anglica introduced-AU greener than native-UK (ΔNDVI +0.197 [+0.178,+0.213]), EU-introduced intermediate (+0.122); hemisphere/platform/habitat confounds documented.
- **P3 SF Bay trajectory — RAN via GEE computations only** (auth live, no Drive export): 748 GS scenes, 573 cloud<20, L7 SLC-off gap-masked, per-year median composites over 224 sub-areas + 12 regions at native 30 m; veg-proxy fraction flat 2004→2009 (0.465→0.483) — **no resolvable treatment-era signal at region scale** (2025 ISP residue ≈81 Landsat pixels program-wide).
- **P4 management changes**: China M3/M4 manifest series verbatim (5.675→1.006→0.717; 8.403→2.643→0.788; 11.812→13.591→7.061 km²) linked to verified timelines, treatment-confound caveats verbatim; no new acquisition.
- **P5 cross-region marsh separability**: NDVI/NDWI are the transferable marsh discriminators (US d +0.99/−1.02, UK +0.68/−0.71, Pacific +2.11/−2.11), B4 weakest everywhere; AU sign reversal under point-stratum definition recorded; 4-feature region-pair overlap matrix 0.43-0.78.

### Phase VI Prototype A — COMPLETE (2026-12-08, commit a0eb75a, pushed)
- **A4 on 5 seeds** (holdout IoU @ frozen thr): s42=0.1162 (reused+re-verified), s17=0.0870, s2026=0.1285, s7=0.0822, s123=0.0637 — **mean 0.0955 ± 0.0263**; site-cluster bootstrap CI [0.0436, 0.1322]. Anchors (reused): A1 mean 0.0690, A2 mean 0.0214.
- **Verdict: NOT_DISTINGUISHABLE** (paired tests floor-limited at n=2 anchors by no-retrain rule; deltas positive both seeds: A4−A1 +0.027/+0.038, A4−A2 +0.109/+0.052, dz 4.09/1.98 — underpowered, NOT equivalent).
- **Mechanism**: advantage direction survives seeds — 4/5 A4 seeds exceed the A1 anchor mean; s42 ranks #2/5 within A4 (Phase V estimate mildly optimistic, not lucky-seed). No destabilization (A4 seed-std 0.0263 vs A1 0.0286). Pool-exact pw recalibration preserved bit-for-bit; fixed point p*=0.5 exact on every seed (pw_rec 219.0-559.5 per-seed pool).
- Compliance: 4 new runs on physical GPU 1 only (assertion + nvidia-smi per launch; 2/3 foreign-occupied; GPU 0 untouched); queue/freeze shas verified. Outputs: PHASE_VI_A4_RESULTS.csv (9×46) + PHASE_VI_A4_SCIENTIFIC_REPORT.md + runner run_phase6_prototype_a.py.
- Prototype C agent LAUNCHED (GPU 1 freed): C1 Prithvi+decoder / C2 multi-scale / C3 conv-refinement / C4 high-res skips / C5 lightweight hybrid vs U-Net/SegFormer baselines (reused from B-scaling); pre-registered 2-stage sequencing (5 configs × s42 screening → 2 best × 4 more seeds); real patch-geometry stratification (<0.1/0.1-0.5/0.5-1/1-5/>5 ha), boundary F1, object-level detection recall, min detectable area, effective feature resolution, memory/inference cost.

### Phase VI confirmatory preregistration + GOLD — COMPLETE (2026-12-08, commit 16a10de, pushed)
- **CONFIRMATORY_EVALUATION_PREREGISTRATION.md**: frozen model-selection rule selects `B_unet_k200_clu_s7_20261207` (unique winner k≥200 cohort, pooled 16-cell holdout IoU 0.13282 at own frozen thr; runner-up s17 0.10220; Phase VI branch inactive at freeze); ckpt sha256 `50c18825…86fda` (57,417,176 B) + metrics/config hashed; frozen threshold = checkpoint's own P2-val 0.40 (+ secondary 0.5). Gate script `run_phase6_confirmatory_eval.py` verified live: `--execute` without `SPARTINA_CONFIRMATORY_APPROVED=1` refuses (nothing read/inferred/written); `--dry-run` verified registry/queue checksums, 26 eval units disjoint from 16-holdout + 24 Reserve + 227 dev, 62 QA-passed S2 items over 25 units (1 unit pre-declared MISSING), train-pool stats reproduce 481/481 items, 30 m grids verified vs frozen label headers (no pixel reads), label-audit self-check 1,825 opens / 0 confirmation-label opens. One-shot gated run, CPU-only, honest-rejection F1-F7, site-cluster bootstrap (24 clusters, 10k resamples, seed 20261208). **Owner approval now requested for one-time evaluation.**
- **GOLD_PHASE_VI_ACQUISITION_REPORT.md**: GOLD=0, no promotion; 30 China candidates registered (min separation 9.867 km), 15 promoted to ANNOTATION_QUEUE on documentary evidence only; 3 CANDIDATE_NOT_GOLD packages built (YueqingBay, Xiangshui, CixiHangzhouBay); missing for promotion: imagery, dual annotations, named reviewers, adjudication, license verification.

### Phase VI workstreams LAUNCHED (2026-12-08)
- **Agent VA — Prototype A**: A4 pw-recalibrated soft supervision on ≥5 seeds (exact existing implementation, pw logic preserved; A1/A2 anchors reused + re-verified; paired exact-Wilcoxon stats, no best-seed selection). GPU 1 (cheap, ~3 min/run). Outputs: PHASE_VI_A4_RESULTS.csv + PHASE_VI_A4_SCIENTIFIC_REPORT.md.
- **Agent VB — Prototype B**: optical+SAR fusion replication, 5 arms (S2-only / S1-only / fusion / S1-zeroed / S2-zeroed) × seeds, matched-pair subset parity, unique-information vs distribution-shift analysis, regional heterogeneity. GPU-gated queue (2/3 carry foreign jobs). Outputs: PHASE_VI_FUSION_RESULTS.csv + PHASE_VI_FUSION_SCIENTIFIC_REPORT.md.
- **Agent VD — protocol**: CONFIRMATORY_EVALUATION_PREREGISTRATION.md (frozen model-selection rule + checkpoint sha256 + threshold + preprocessing + manifest + metrics + subgroups + cluster bootstrap + missing-data + honest-rejection policies; analysis script with SPARTINA_CONFIRMATORY_APPROVED=1 gate — 26-unit labels NEVER read) + GOLD_PHASE_VI_ACQUISITION_REPORT.md (20-30 site plan, CANDIDATE_NOT_GOLD packages, no auto-promotion). CPU only.
- **Agent VE — international**: 5 priority analyses (species-specific response depth with presence-background AUC-style separation per species; native-vs-invaded representation shift with CIs; SF Bay Landsat 5/7 2004-2009 trajectory via GEE compositing if auth live — metadata-level plan if not; management-change linkage; cross-region marsh separability). I1 stays DATA_BOUND; species never merged.
- Queued: Prototype C (high-resolution representation, 5 architectures + stratified real patch geometries) launches when GPU frees after A; Atlas Phase VI (9 regions incl. SF Bay) after validated checkpoints; P3 final architecture decision (V7 + claim registry V2 + PHASE_VI_FINAL_SCIENTIFIC_REPORT.md) after A/B/C.

## PHASE V EXECUTION — COMPLETE (2026-12-08: ALL WORKSTREAMS P0-P8 DONE AND PUSHED; PR #22 OPEN, NEVER MERGE)

Branch `reboot/spartina-earth-m2-7-repair`, PR #22 OPEN (not merged, per Owner instruction).

### P8 SpartinaFM decision + final scientific report — COMPLETE (2026-12-08, commit bed9fb3, pushed)
- Deliverables (phase2/, every number verified against P1-P7 files before citation): SPARTINAFM_EVIDENCE_BASED_DECISION_V6.md (197 lines), SCIENTIFIC_CLAIM_REGISTRY.csv (40 claims × 8 cols incl. forbidden_overreach), PHASE_V_FINAL_SCIENTIFIC_REPORT.md (368 lines: exec summary, methods/provenance, per-P sections, 8-answer table, decision, limitations, negative-results register, reproducibility index, budget accounting).
- **The 8 answers**: Q1 DIRECTIONAL (U-Net 0.011→0.083 k=20→200 but k ns, seed variance 67.6%, DualHead hurt) · Q2 REJECTED at k≤50 / ns reversal k=100 (locality mechanism, confounds unmatched) · Q3 SUPPORTED — 48.5% contradiction predicts error across ALL designs (r 0.41-0.80); A4 fix 0.0048→0.1162; the strongest bottleneck evidence · Q4 SUPPORTED (negative) — best FM 0.0024 vs scratch 0.0594; band-degradation lower bounds; LoRA/full-FT NOT RUN · Q5 SUPPORTED — median patch 0.27 ha, 96.5% < 1 Prithvi token (architectural) · Q6 SUPPORTED (supervised) — fusion ~8×, S1-drop −76%; FM level NOT RUN · Q7 DIRECTIONAL weak (tertiles; T04 treatment-confounded) · Q8 SUPPORTED (diagnostics)/DATA_BOUND — clade conflation; native-range detection 0.034.
- **SpartinaFM decision headline**: bottleneck is label quality/consistency, NOT scale or pretraining; SpartinaFM must resolve 0.27 ha sub-token patches + fuse optical+SAR (both justified); large pretraining NOT justified; exactly 2 targeted prototypes authorized (pw-recalibrated soft supervision at scale ≥5 seeds; S2+S1 fusion at larger k ≥5 seeds); everything else NOT JUSTIFIED; 26-unit stage_d_eval cohort reserved for a pre-specified confirmatory protocol as the next phase's first action.

### PHASE V BUDGET/INTEGRITY CLOSE-OUT
- New compute this phase: ~291 runs (180 B-scaling + 90 P2 + 8 P3 + 8 P4 + 5 P5 arms), 0 fabricated metrics, 0 result overwrites, sealed Reserve untouched, 26-unit confirmation cohort never read, all headline claims carry status labels (SUPPORTED/DIRECTIONAL/NOT_DISTINGUISHABLE/DATA_BOUND/NOT_RUN/REJECTED) in the claim registry.
- Cumulative acquisition unchanged: 1,298 products / 16.31 GB / 198 units vs caps 2,000 / 100 GB / 300 (NO new acquisition in Phase V).
- Commit chain (all pushed): 63f8388 (P0) → 4ad2fd9 (P1) → 67c3b04 (P6) → 7a72d03 (P2) → 92b1ac0 (P7) → 0d96285 (P3) → 6dd0638 (P4) → 4161dd5 (P5) → bed9fb3 (P8) + MASTER updates (6ca77d4, 08aa3ec, 66c3d00, 3ce8409, 5b6364e, 68ab430, bc9094d).

### P5 multi-source label science — COMPLETE (2026-12-08, commit 4161dd5, pushed)
- Source agreement (227-unit FULL census, shared 30 m grid): CMSA↔GEODATA positive Jaccard 0.515; contradiction = **48.5% of shared positive pixels** (285 km²); asymmetric precision (0.63/0.74) + one-sided coverage (GEODATA +46 km² where CMSA invalid); SCS worst (Jaccard 0.145). **Per-cell holdout IoU correlates with source Jaccard (r=0.66-0.80, perm-p≤0.002) for EVERY supervision design — source disagreement predicts error.**
- Collapse mechanism verified exactly (no GPU): C2_soft weighted-BCE fixed point p*=0.3204 with pw=31.267 = bottom edge of the frozen grid; pool-exact pw for p*=0.5 = 108.55 (C3's ≈104 = same formula, ratio 0.6567); C3 rescore IoU peaks BELOW the grid (thr 0.05-0.10).
- Arms (k=100, checksums verified vs reuse runs; holdout IoU @ frozen thr): A1 single-source 0.0892/0.0488 (s42/s17, reused+re-verified); A2 dual-head 0.0073/0.0355 (reused); **A3 observation heads 0.0174/0.0085 — honest negative**: vs A2 deltas +0.010/−0.027 flip signs (Wilcoxon p=1.0, not distinguishable at n=2); contradiction supervision removed by construction (183k+119k px) yet disagreement→error correlation survives (r≈0.67) → residual error is NOT loss-contradiction. **A4 pw-recalibrated soft 0.1162 / F1 0.2082 — best run in the matrix** (C2_soft ≤0.005 all seeds): recalibration fixes the collapse; pool-exact pw_rec=219 (p*=0.5000 achieved; ≈104 was the C3-pool value; clamp deviation documented); A4-vs-A1 rests on one seed (delta 0.027 < A1 spread 0.040).
- UNKNOWN sensitivity: all arms protocol-robust (|ΔIoU|≤0.0024). GPU contention handled by 900 s gating + GPU-attributed run counting (policy in PROGRESS.json); 1 orphaned + 2 stale dirs quarantined; C2's 12 runs + C3 artifacts untouched.
- Outputs: MULTISOURCE_LABEL_{RESULTS.csv, SCIENTIFIC_REPORT.md, LABEL_FIGURES/} + runner run_phase5_p5_multisource.py (imports B-scaling machinery, no forks).

### P4 SpartinaShift V2 — COMPLETE (2026-12-08, commit 6dd0638, pushed)
- Support matrix verdicts (SPARTINASHIFT_V2_SUPPORT_MATRIX.csv + cohort JSON with real unit IDs/clusters/km²/sensors/dates/provenance): T01/T02/T03/T06/T07 EXECUTABLE · T04 PARTIAL (label-free only) · T08 PARTIAL · **T05 DATA_BOUND** (dev EO = S1 520 + S2 526 QA-pass products, all 2020; labels exist only under ID_S2_CMSA2020; no Landsat with labels anywhere).
- Executed (all EXPLORATORY; 26-unit stage_d_eval confirmation cohort never read; 8-item not-claimable list in report): **T01** pooled IoU 0.083±0.044 over 5 seeds (seed 2026 collapsed to 0.0018 — real instability finding). **T02 cross-estuary LOO** (seed 42): northseg 0.0264, centralseg 0.0096, southseg 0.0322 — cross-sea transfer essentially negative. **T03 cross-province LOO**: Jiangsu 0.1057 (only transferring fold), provse 0.0096, provsouth 0.0477. **T04 cross-year**: 2020 ckpt (checksum-reverified) on 15 G2 S2 products, 3 cells, predicted 4.3-22.7 km² (2024 PRE) vs 3.2-20.1 km² (2025 POST) — treatment-confounded, never drift, no accuracy claimed. **T06 fusion k=100 s42**: S2+S1 6-ch 0.0596 [0.0172-0.0911] vs S2-only 0.0076 [0.0021-0.0128] — ~8× gain, the phase's main POSITIVE result. **T07 modality drop**: full 0.0405, S1-missing 0.0098 (−76%), S2-missing 0.0282 (−30%) — SAR carries most of the fusion signal (padding-artifact discrepancy vs T06 documented). **T08** per-tertile stratification only (EARLY 0.0471 / MID 0.0697 / LATE 0.0527); training contrast NOT RUN.
- GPU compliance: waited through P2; foreign DPO job occupied GPUs 1/2 → 7 runs via policy-compliant CPU fallback + 1 fold on policy GPU 1; GPUs 0/3/7 and foreign processes untouched. Outputs: SPARTINASHIFT_V2_FINAL_RESULTS.csv (41 evaluation rows), SUPPORT_MATRIX.csv, SCIENTIFIC_REPORT.md + cohort JSON.

### P3 foundation models — COMPLETE (2026-12-08, commit 0d96285, pushed)
- Official weights acquired + checksum-verified (work/external/foundation_weights/WEIGHT_PROVENANCE.json, not in git): Prithvi-EO-2.0-300M (HF ibm-nasa-geospatial, snapshot 9eb1b110, sha faab2c8b…, 1.33 GB, Apache-2.0, strict load 330,419,712 params 0 missing/unexpected — per D1 audit, NOT the brief's EO-1.0 guess); AnySat base (HF g-astruc/AnySat + torch.hub 5f6f475, sha ce124652…, 504 MB, MIT, pretrained=True enforced). Band-mapping caveats recorded (Prithvi 4/6 bands SWIR mean-filled; AnySat 4/10 zero-filled; S1 fully compatible) — FM numbers are lower bounds under documented degradation.
- 8/8 FM runs on GPUs 1-2 (frozen backbone + trainable conv head; k∈{20,100} × seeds{42,17} × {Prithvi, AnySat}; dataset_checksum asserted equal to scratch counterparts; frozen holdout + P2 val sweep). Scratch results REUSED from B-scaling, not retrained.
- **Headline (all honest negatives)**: Q1 sample efficiency NO — best FM k=20 IoU 0.0024 (Prithvi)/0.0008 (AnySat) vs best scratch dual-head 0.0594±0.069; k=100 AnySat 0.0103±0.0028 vs scratch U-Net 0.0410±0.033. Q2 cross-region no improvement (all deltas negative). Q3 SMALL PATCHES (real measurement, 5,575 components): median patch 0.27 ha, 96.5% of components < one Prithvi token (23.04 ha), 14.9-19.2% of positive pixels sub-token → patch-based ViT tokens architecturally unresolvable; AnySat 30 m tokens unbounded by this. Q4 SAR complementarity NOT RUN (S2-only lineage preserves checksum comparability) — recorded open. Q5 ranking flips with k (dual-head best k=20 → U-Net best k=100); FM never top-ranked. Q6 per-cell FM-vs-scratch table (145 rows) in report.
- Blocked/not run: LoRA (peft absent), full fine-tuning (out of budget, estimated in report). Outputs: FOUNDATION_MODEL_COMPARISON_FINAL.csv (188 rows), FOUNDATION_MODEL_DATA_EFFICIENCY_REPORT.md, SMALL_PATCH_RESOLUTION_ANALYSIS.md, FOUNDATION_MODEL_PUBLICATION_FIGURES/ (6).

### P7 Spartina Atlas real inference maps — COMPLETE (2026-12-08, commit 92b1ac0, pushed)
- Checkpoint `B_unet_k200_clu_s42_20261207` (frozen thr 0.30), uncertainty proxy vs seed-17 checkpoint; train-pool normalization reproduced via the exact run_phase5_b_scaling code path with dataset-checksum re-verification (True, 476 items) — the provenance anchor. CPU-only inference on the frozen 30 m analysis grid (10 m products aggregated down, never upsampled).
- 6 China regions (deterministic max-CMSA-positive selection), 8-panel figures + 48 stable-name panels with full cartography (NE 50m coastline/admin/ocean, graticule, scale bar, north arrow, China inset, legends, obs date/sensor/res/attribution, NO_VALID_OBSERVATION grey ≠ absence, "CMSA_2020-trained, NOT species truth" caveats). Predicted vs CMSA-evaluable km²: Shanghai/Yangtze 28.24 vs 29.48; Jiangsu 3.70 vs 23.68 (large FN 20.3 km² — model under-prediction); Shandong 0.51 vs 3.47; Fujian 2.11 vs 0.15 (FP-dominated, ref mostly in no-obs areas); Guangdong 0.40 vs 0.41; Guangxi 0.33 vs 1.96.
- Management cases (real dates; predicted km² 2020→2024→2025): Chongming M3 R00348-C00155 5.68→1.01→0.72, R00348-C00156 8.40→2.64→0.79; Jiuduansha M4 R00342-C00158 11.81→13.59→7.06 (decline after MID-treatment). Treatment-confound caveats throughout (M3 2024=PRE, M4 2024=MID, 2025=post; phenology/tide; 2020-vintage reference). Note: G2 plan had 5 event cells, only 3 S2-bearing cells landed products (honest rejects for the rest) — Atlas covers all 3.
- International exploratory: 10 cells zero-shot inference + PRESENCE_ONLY GBIF S3 point overlays (labeled as such; I1 DATA_BOUND). Low primary-checkpoint holdout IoU (0.079) means pred-vs-ref gaps are model+label error, never species change.
- Outputs: benchmarks/spartinashift/v1_benchmark/phase2/atlas_phase_v/ (70 files incl. REGIONAL_PREDICTION_MANIFEST.json with product/checkpoint sha256s + ATLAS_UNCERTAINTY_REPORT.md) + docs/atlas/ATLAS_DASHBOARD_PHASE_V_FINAL.html (4.4 MB self-contained). 9 combined figures >1 MB stay out of git; manifest records paths.

### P2 geographic diversity — COMPLETE (2026-12-08, commit 7a72d03, pushed)
- Full matrix executed: {G01 concentrated, G02 dispersed, G03 ecological} × k∈{20,50,100} × 5 seeds × {U-Net, RF} = **90/90 runs, 0 failures**, ~4h (GPUs 1/2 U-Net, CPU RF workers). Machinery reused via module import from run_phase5_b_scaling.py (no fork); same frozen 16-cell holdout + val threshold sweep. Runner: `scripts/benchmarks/spartinashift/run_phase5_p2_geographic_diversity.py`; run dirs work/experiments_phase3/p2_geographic_diversity/.
- **Headline (answers the P2 research question)**: naive "diversity wins" hypothesis REJECTED at small budgets, partially restored at k=100 — k=20 G01 (concentrated) IoU 0.0713 vs G02 0.0123 / G03 0.0132; k=50 G01 0.1015 vs G03 0.0115 (G03−G01 −0.090, paired-t p=.014, dz=−1.87); k=100 REVERSAL for U-Net only (G03 0.0718 / G02 0.0672 > G01 0.0499, n.s. at n=5); RF keeps G01 advantage at all budgets.
- **Mechanism**: G01's advantage is spatially LOCAL — per-cell IoU decays 0.130 (<200 km) → 0.010 (>1600 km) from its training centroid (r=−0.33); G01 pooled score dominated by 1–2 holdout regions adjacent to its seed-dependent training ball (seed 42 Jiangsu → Jiangsu/Yellow_Sea 0.27, South China Sea ~0.01). G02/G03 flat.
- **Matching audit (honest residuals)**: exact on k, unit universe, seeds, recipe, eval provenance, year, label-source union; approximate sensor mix (±10%), S2-bearing units (±2); UNMATCHED by design: cluster count (1–22 vs 20–44) and positive km² (G01 2–4× more, intrinsic to clumping) — these residuals BLOCK causal attribution of the k=20/50 G01 advantage (support-density + holdout-layout confounds); the k=100 diversity reversal is conservative w.r.t. support but directional only.
- Outputs: GEOGRAPHIC_DIVERSITY_RESULTS.csv (90 rows + covariates), GEOGRAPHIC_DIVERSITY_MATCHING_AUDIT.md, GEOGRAPHIC_DIVERSITY_SCIENTIFIC_REPORT.md.

### P6 international evidence & OOD science — COMPLETE (2026-12-08, commit 67c3b04, pushed)
- Deliverables (phase2/ + 4 scripts `scripts/benchmarks/spartinashift/run_phase6_intl_*.py`): GLOBAL_SPECIES_EVIDENCE_DEDUPLICATED.csv (27,583 rows), INTERNATIONAL_PRESENCE_ONLY_RESULTS.csv, INTERNATIONAL_REPRESENTATION_ANALYSIS.md, SF_BAY_MANAGEMENT_CASE_STUDY.md, INTERNATIONAL_OOD_SCIENTIFIC_REPORT.md (12-item explicit not-claimable list; HARD-3/OQ-3/OQ-4 semantics verbatim).
- **43-record discrepancy solved exactly**: raw 29,250 = GBIF 24,469 + iNat 4,659 + ALA 122; registered 29,207 = records with non-null coordinates. All 43 = ALA records with LOCATION_NOT_SUPPLIED assertion (37 ×townsendii AU/NZ herbarium, 5 alterniflora, 1 maritima); GBIF was pre-filtered server-side (`has_coordinate=true`), ALA dumps were not; dedup/taxon filters account for zero of the gap; no coordinate-uncertainty filter was applied upstream (finding recorded, uncertainty carried per record).
- **Per-species dedup counts (27,540 kept)**: anglica 13,593 · alterniflora 5,855 · ×townsendii 3,679 · maritima 3,080 · foliosa 1,333. Dedup: 1,593 GBIF↔iNat (GBIF copy kept), 34 GBIF↔ALA, 40 coord+date+taxon fallback.
- **I2 presence-only** (checkpoint B_unet_k200_clu_s42, frozen thr 0.30, no IoU/FPR anywhere): native US Atlantic/Gulf alterniflora detection 0.008 @0 px → 0.034 @150 m; UK anglica 0.087 → **0.317**; UK maritima 0.207; US Pacific foliosa **0.000**; AU 0.069. Interpreted ONLY as conflation diagnostics of a weak-transfer checkpoint (China holdout IoU 0.079), never as species detection. Best tertile E (Sep); cell-wide ≥0.30 tops 8.3%.
- **I3/I5 descriptive only**: marsh-strata NDVI medians US 0.21/0.26 vs UK 0.40 vs AU 0.56 (sampling artifact + vegetation mix); Worthington cell fractions 0.0000–0.19 (Calais 0 despite 1,901 points — points ≠ mapped extent); DEA saltmarsh 2.6%/0.6%; establishmentMeans unreliable (all 188 "introduced" US alterniflora records are Alaska). I1 remains DATA_BOUND.
- **I4 SF Bay**: ISP peak years 2004–2009 verified; 2025 residue 72,869 m² (853 m² hybrid); Landsat 5/7 metadata: 1,280 scenes 2004–2009 (path/row 44/34 = 257; growing-season 786, 418 <20% cloud) — peak era coverable; L7 SLC-off caveat; NO pixels downloaded, no GEE.

### P1 scaling scientific analysis — COMPLETE (2026-12-08, commit 4ad2fd9, pushed)
- Deliverables (all under `benchmarks/spartinashift/v1_benchmark/phase2/`, 27 files): `SPATIAL_SCALING_FINAL_RESULTS.csv` (180×38), `SCALING_VARIANCE_DECOMPOSITION.csv`, `SPATIAL_SCALING_SCIENTIFIC_REPORT.md`, `SCALING_PUBLICATION_FIGURES/` (7 figures, 300 dpi PNG+PDF), reproducible scripts `phase5_p1_scaling_analysis.py` + `phase5_p1_figures.py`, machine-readable summary JSON.
- Verification: 180/180 runs (config/seed/units==k/queue sha e6e336f6/freeze 0a064242/dataset checksums); 6480 prediction GeoTIFFs; 179/180 train.log (gap `B_rf_k5_clu_s42_20261207` documented); NO PR-AUC exists in metrics — stated, not fabricated; 10 runs lack thr05 block (listed).
- Headline findings (real numbers): (1) seed variance dominates — 67.6% of total SS at thr 0.30 (61.1% at 0.50), σ≈0.031 IoU; model 6.0% (p=0.022), k 6.6% (p=0.103, ns), model×k 19.8% (p=0.030). (2) No stable positive scaling law — U-Net rises ~monotonically k=20→200 (IoU 0.011→0.083±0.049) but other models non-monotone (RF peaks k=50). (3) No identifiable saturation — cluster count saturates at 44 for k≥50; power-law/saturating fits non-identifiable; only log fits identifiable, R²≤0.17. (4) More data HURTS one architecture — DualHead log slope +0.0118±0.0046, IoU 0.059 (k=20)→0.020 (k=200). (5) Architecture×scale interaction is the clearest signal — ranking reorders (DualHead best k≤20, U-Net best k≥100), ANOVA p=0.020–0.030. (6) Cluster-stratified (clu) never beats plain-random (sel) — 7/8 paired comparisons favor sel (sign p=0.07). (7) No model pair survives Holm across 42 tests (all p_Holm=1) — reported as "not distinguishable", never "equivalent"; 16-cell cluster-bootstrap CIs all overlap. (8) Seed variance does not shrink with k (SegFormer ρ=+0.71; only DualHead ρ=−0.79, p=0.036). (9) Regional heterogeneity strong but descriptive only (1–6 cells/region).

### P0 integrity verification — COMPLETE (2026-12-08)

### P0 integrity verification — COMPLETE (2026-12-08)
- **B-scaling reconciliation (Owner's "另外3个实验" question answered)**: `PROGRESS.json` counts = **180 completed / 0 failed / 0 running / 0 pending** (updated 2026-12-07T12:23 UTC); the earlier "170/180 + 7 pending + 3 running" figure was a stale mid-run snapshot. Disk holds 183 `B_*` dirs: 180 matrix runs + **3 quarantined smoke-test dirs** (`*.smoke-2epoch-quarantined`: rf/unet/segformer k5 s42 2-epoch smoke runs, superseded by full matrix runs, excluded from PROGRESS tracking, preserved in place — this is the honest reconciliation of the 3 "extra" runs). All 180 run dirs verified: config.json (seed, selection.units[].cell_id + queue_cluster_id, inputs.training_queue.sha256 = e6e336f6…, holdout_freeze sha = 0a064242…), metrics.json (dataset_checksum + freeze sha + wall_sec + device), predictions/ (180/180), ckpt.pt (135/135 = all deep runs; RF runs persist no checkpoint by design), train.log (179/180 — sole gap `B_rf_k5_clu_s42_20261207` lost its log in a campaign restart; metrics/predictions/config complete, status OK, recorded honestly, NOT retrained per no-duplicate-training rule). Results collected: `benchmarks/spartinashift/v1_benchmark/phase2/PHASE5_B_SCALING_RESULTS.csv` (180 rows).
- **Pre-deletion protection (7 failure classes audited in CODE, not just history)**: (1) Drive quota → supervisor pre-emptive verify→purge rotation before free < threshold + QUOTA_FAILURE classification; (2) incomplete download → per-file sha256+size recompute before LANDED/verified status; (3) COMPLETED-task-missing-file → `reset_orphan_completed_tasks` + recovery integrated (R4 lineage, commit 076bcaa); (4) fuzzy filename matching → exact-name single-match download (`intl_polled_download`, token-fuzzy `name contains` class documented in export+QA); (5) supervisor death → cache-backed idempotent resume + managed relaunch (R2); (6) role-content mismatch → role-content audits (Stage D 1626/1626, pilot83 828/828, commit 32cfc92) + QA `--drive-recheck`; (7) cleanup-before-persist → `purge_verified` deletes ONLY files with a verified local canonical sha256 copy, "no verified local copy: never purge" enforced in code. Guard code: `scripts/benchmarks/spartinashift/stage_d_rotation_supervisor.py` (verify_landed L138-177, purge_verified L199-256), `export_spartinaset_intl_h_products.py` L241, `qa_spartinaset_intl_h.py` L126/L459.
- **Unit accounting (Registry V3 A4_FROZEN, `SPARTINASET_REGISTRY_V3.json`)**: frozen candidates 185 → A1 isolation removed 2 Reserve-adjacent tiles (R00223-C00048/C00050) → **183 frozen units**; 172 submitted (11 cells zero eligible 2020-S2 slots, honest gate); QA-accepted/dev-eligible **157** (dev_train 130 + dev_val 27, 147 with landed 2020 EO, 10 zero-EO keep label-support candidacy) + **26 FROZEN stage_d_eval confirmation units** (157+26=183, role partition not stages). 223-orphan-product recovery lineage documented (R4, 446 task records, commit 076bcaa). Site clusters: 60 ecological site clusters (Registry), 44 independent train-eligible clusters (TRAINING_QUEUE_V3). Sealed Reserve untouched throughout.
- **A3 FINAL / A4**: previously QA_PASS / A4_FROZEN_2026-12-07 — evidence verified, not re-executed (per Owner: no re-running of completed work).

### Parallel science agents LAUNCHED (2026-12-08, per P9)
- **Agent A (P1.1-P1.3 scaling science)**: analysis of 180 completed runs → SPATIAL_SCALING_FINAL_RESULTS.csv, SCALING_VARIANCE_DECOMPOSITION.csv, SPATIAL_SCALING_SCIENTIFIC_REPORT.md, SCALING_PUBLICATION_FIGURES/. CPU-only.
- **Agent B (P2 geographic diversity)**: G01 concentrated / G02 dispersed / G03 ecologically-diverse training sets at k=20/100 (+50 if budget allows), U-Net primary + RF secondary, 5 seeds, same frozen holdout — GPUs 1/2 only (GPU 3 occupied by foreign job; 0/7 forbidden). Outputs: GEOGRAPHIC_DIVERSITY_{RESULTS.csv, MATCHING_AUDIT.md, SCIENTIFIC_REPORT.md}.
- **Agent E (P6 international OOD)**: occurrence dedup audit (29,250 vs 29,207 = 43-record reconciliation), I2 presence-only eval on 10 international cells with trained U-Net, I3 representation, I4 SF Bay management case, I5 native-vs-invaded (descriptive). Outputs: GLOBAL_SPECIES_EVIDENCE_DEDUPLICATED.csv, INTERNATIONAL_PRESENCE_ONLY_RESULTS.csv, INTERNATIONAL_REPRESENTATION_ANALYSIS.md, SF_BAY_MANAGEMENT_CASE_STUDY.md, INTERNATIONAL_OOD_SCIENTIFIC_REPORT.md.
- Pending queue: Agent C (P3 foundation models) LAUNCHED 2026-12-08 — phase C-1 CPU (official Prithvi/AnySat weight acquisition + checksums + scratch data-efficiency from existing results), phase C-2 GPU queued behind Agent B (poll rule: GPU used <4 GB + P2 PROGRESS running==0); Agent D (P4 SpartinaShift V2 tracks) launches when B completes; Agent F (P7 atlas inference maps) sequences after checkpoints identified; P5 C-extension and P8 decision follow.

## PHASE V EXECUTION HISTORY (updated 2026-12-07 — STAGE D COMPLETE 813/813; A3 FINAL PASS; A4 DONE; G2 LANDED 20/20, FINAL QA_PASS; H INTERNATIONAL OOD BATCH LANDED 51/51, QA_PASS)

Branch `reboot/spartina-earth-m2-7-repair`, PR #22 OPEN (not merged, per Owner instruction).

### H international OOD acquisition batch — SUBMITTED → LANDED → ACCEPTED (2026-12-07, FINAL QA_PASS)
- **Inputs + authorization**: H3 frozen design (`docs/data/H3_INTERNATIONAL_OOD_EVAL_DESIGN.json`, sha `c05f3e70…`) + H5 species evidence (S3 registry = 146 rows / 29,207 occurrence points; I2 support matrix). Owner Phase V addendum 2026-12-07 recorded verbatim in every product provenance block (submission authorized after Stage D 813/813 + G2 20/20; no overlapping GEE sessions).
- **Selection frozen** (`build_spartinaset_intl_h_plan.py`, Stage D builder conventions, SPARTINA_INTL_H_SELECT=1): 12 S3-anchored candidate cells on per-region UTM 10 km lattices (H3 grid_convention + OQ-7 resolved per cell; IDs `IH10K-Z{zone}{N|S}-R{row}-C{col}`, export grid = exact cell, 1000×1000 px @10 m) — US_ATLANTIC_GULF 4 / UK_NW_EUROPE 4 / US_PACIFIC 2 / AUSTRALIA 2; NEW_ZEALAND deferred (H5 EXECUTABLE_NOW, H3 assigns no NZ region). Predeclared rules: S3 point-density rank, 8-neighbour exclusion, region caps. Honest rejects: 5 candidates (2 REGION_CAP_REACHED, 3 EIGHT_NEIGHBOUR_EXCLUSION); US points outside H3 zones excluded (e.g. USFWS Alaska survey records, 69 zone-excluded). Per-cell species attribution = presence-only S3 points (alterniflora/anglica/x townsendii/foliosa + counts by source), AU "alterniflorus" records carry the H1 misidentification caveat; species labels are PRESENCE-ONLY, never pixel truth (H3 HARD-3).
- **Live gates (census before submission, nothing estimated)**: years scanned 2024→2020, autumn DOY 260–320, cloud ≤0.30, one tertile slot max (E/M/L), S2 actual-mask ≥0.95 on the locked export grid via live reduceRegion; S1 IW VV+VH pairs ≤7 d with dualpol ≥0.95 + literal >-70 dB cross-check. Outcome: **10/12 cells with an acquisition year** (2024 for 9 cells, 2021 for AU R00572-C00039 after honest 2024 failure) → **26 S2 eligible slots (min fraction 0.978) + 25 S1 pairs (gaps 0–4 d, fractions 1.0) = 51 products / 77 GEE tasks**. **Honest rejects: 2 US_ATLANTIC_GULF cells (IH10K-Z18N-R00451/R00449-C00059, NY/NJ Long-Island-side marshes) failed every candidate in all 5 years at a date-invariant fraction ≈0.896** — diagnosed live: a ~1.2 km S2 swath-seam strip (easting ≈598.8–600 km, all candidates one relative orbit) is never imaged; gate unchanged, cells recorded with per-year ledgers. 2 US_PACIFIC cells pass only E+M tertiles (2 slots); AU R00542 passes 3.
- **Export** (`export_spartinaset_intl_h_products.py`, pilot19 driver redirected at module boundaries: Drive folder `SpartinaSetIntlH`, prefix `spartinaset_intlh_*`, request ids `ih:…`, revision `ihr1`, work dir `work/spartinaset/intl_h/export/`, caps = Phase V ceilings minus pilot83+Stage D+G2): **51/51 LANDED, 0 open failures, 0.483 GB (518,124,754 bytes)**, ~35 min wall clock.
- **Incident (Drive download binding, fixed same day)**: 3 AU S2 products failed landing with "S2 SR must be 4x float32" — root cause: Drive `name contains` is token-fuzzy on underscore-compound names, so the `…_sr_…` prefix also matched the same product's `…_valid_…` file and newest-modified ordering landed mask bytes under the sr name (race that Stage D/G2 timing happened to avoid; GEE tasks themselves COMPLETED correctly). Fix is campaign-scoped: `intl_polled_download` downloads by EXACT file name (single-match enforced); 3 products re-landed by task adoption (zero duplicate GEE tasks). QA adds an independent `--drive-recheck` gate (re-download every primary raster by exact name, sha256 vs manifest).
- **Acceptance QA** (`qa_spartinaset_intl_h.py --drive-recheck` → `phase2/H_INTERNATIONAL_ACQUISITION_QA.json`): **QA_PASS, 0 issues** — 51/51 landed; per-manifest gates: required role files, sha256+size recompute, rasterio header re-read (CRS EPSG:32611/32617/32618/32631/32755 per-region UTM, transform/width/height vs manifest grid), actual-mask ≥0.95 (min landed fraction 0.99981, plan-agreement tol 2e-3, LIVE_GEE evidence), S1 identity blocks; provenance complete per product (H3 sha + H5 registry sha + owner authorization + INTERNATIONAL_OOD_EVAL namespace isolation + presence-only species-semantics block + plan checksums); Drive exact-name recheck 51/51 sha256 OK; retry lineage 77 task records / 51 products / 26 multi-task (per-role, no double-count); purge ledger empty (no rotation needed, Drive free ≥3 GB throughout). Phase V cumulative: **1,298 products / 16.31 GB / 198 units** vs 2,000 / 100 GB / 300 caps.
- **Evaluation semantics (explicit)**: this batch provides **I2 (occurrence-detection) and I3 (environmental-characterization) support only; I1 remains DATA_BOUND** — no S1/S2 species-level segmentation labels exist internationally; species labels are presence-only S3 points, so model outputs over these cells are evaluable for detection (point-in-polygon recall style) but NEVER as segmentation truth; generic marsh is NEVER species truth; S. anglica is a different species from the training target S. alterniflora (H3 OQ-3: no soft positive); US Pacific cells serve I2 only with the S. foliosa vs invasive-hybrid confounder recorded (C-CAP class 18 excluded per OQ-4); AU cells keep negative-control semantics with the GBIF alterniflorus misidentification caveat.

### G2 management observation batch — SUBMITTED → LANDED → ACCEPTED (2026-12-07, FINAL QA_PASS)
- Submission gate satisfied: Stage D campaign COMPLETE (813/813, A3 FINAL PASS) before any G2 GEE session; Owner authorization Phase V addendum 2026-12-06/07 recorded verbatim in every product provenance block. Plan `datasets/spartinaset/G2_MANAGEMENT_OBSERVATION_PLAN.json` status advanced PREPARED_NOT_SUBMITTED (checksum `36fcb13e…`, pinned by the frozen selection artifacts) → SUBMITTED (`8c51b923…`) → LANDED (`994e9966…`) → ACCEPTED (`2afbd0ae…`); checksums regenerated via the canonical `A.document_checksum` scheme (status is checksum-covered — never hand-edited), all transitions logged in `work/spartinaset/g2/qa/G2_CAMPAIGN_LOG.jsonl`.
- **Pre-flight Drive rotation**: free 0.831 GB < 1.5 GB threshold → all 813 Stage D landed products sha256-verified locally (813/813 OK) → 490 verified Stage D transfer files purged from folder `SpartinaSetStageD` (3.83 GB freed) via the Stage D supervisor's `purge_verified` re-used by import; deletions appended to the same `DRIVE_CLEANUP_LEDGER.jsonl`; post-purge free 4.65 GB. **Zero quota incidents during the campaign.**
- **Selection frozen** (`build_spartinaset_g2_plan.py`, Stage D builder pattern, census checksums asserted, SPARTINA_G2_SELECT=1): 5 cells × 2024/2025 autumn, v0.2 Phase D/G rule set verbatim, thresholds never widened → **15 S2 eligible slots** (EARLY 3 / MID 6 / LATE 6; 10 NO_ELIGIBLE + 5 NO_SCENE honestly rejected by the 0.95 actual-mask gate) + **5 S1 pairs ≤7 d** (gaps 1–5 d, ASC, fractions 1.0) = **20 products / 35 GEE tasks**. Honest modality note: R00348-C00155/C00156 had full S1 pairs in 2020 (pilot83) but 2024/2025 ASC frames cover only ~0.57/~0.87 of the cell (swath-edge shift, no DESC candidates) → MODALITY_SLOT_UNAVAILABLE, recorded with per-candidate fractions in `work/spartinaset/g2/plan/G2_S1_PAIRING_LEDGER.json`.
- **Export** (`export_spartinaset_g2_products.py`, pilot19 driver redirected at module boundaries exactly as Stage D: Drive folder `SpartinaSetG2`, task prefix `spartinaset_g2_*`, request ids `g2:…`, revision `g2r1`, work dir `work/spartinaset/g2/export/`, caps = Phase V ceilings minus pilot83+Stage D landed): **20/20 LANDED, 0 open failures, 0.293 GB (314,962,055 bytes)**, ~35 min wall clock.
- **Acceptance QA** (`qa_spartinaset_g2.py --final` → `phase2/G2_ACCEPTANCE_QA.json`, checksum-signed): **QA_PASS** — 20/20 landed, 40/40 files sha256+size recomputed OK, independent rasterio re-read 40/40 OK, embedded QA blocks 0 failures, min landed actual-mask fraction 0.99995, provenance complete (owner authorization + management event + interpretation caveat + submitted-plan checksum cross-check per product), retry lineage: 35 task records / 20 distinct products / 15 multi-task (per-role, no double-count), purge-ledger reconciliation 0 products. Phase V cumulative: **1,247 products / 15.83 GB** vs 2,000 / 100 GB caps.
- **Interpretation caveats (G1 deep-dive; windows unchanged)**: M3 2024-autumn = immediate PRE-treatment (treatment started 2024-12); M4 2024-autumn = MID-treatment (herbicide active); 2025-autumn = post-treatment for both. Embedded per-product in `event_selection.interpretation_caveat`. Before/after comparison baselines = pilot83 2020 products (QA PASS) for all 5 cells; acquisition is label-independent.

### A2 Stage D export — COMPLETE (2026-12-07): 813/813 LANDED, 10.45 GB
- Automated rotation loop completed the campaign. Final states: LANDED 813 / EXPORT_FAILED 0; **813/813 products sha256+size verified, 0 failures** (campaign verify cache).
- **Four live recovery events** documented in `work/spartinaset/stage_d/qa/STAGE_D_RECOVERY_TEST_REPORT.md` (force-added to git): R1 resume idempotency (1004 COMPLETED tasks adopted, zero duplicate submission), R2 supervisor process-loss + managed relaunch, R3 pre-launch purge fix (commit 652ab1c) + manual rotation cycle (547 verified → 177 verified files purged 1.95 GB → 178 unverified KEPT → 89 FAILED reset), R4 orphaned-COMPLETED-task recovery (223 products whose Drive transfer files were purged pre-download; 446 task records reset; recoverable DOWNLOAD_MISSING class integrated; commit 076bcaa).
- Deliverables: `work/spartinaset/stage_d/qa/GEE_STORAGE_ROTATION_REPORT.md` + `DRIVE_CLEANUP_LEDGER.jsonl` (every deletion: Drive ID/name/local path/size/sha256/time; v0.2 historical artifacts and trash untouched; quota errors classified QUOTA_FAILURE, never data quality).

### A3 FINAL acceptance — **QA_PASS** (2026-12-07, FINAL mode)
- `qa_spartinaset_stage_d.py --final` over the full 813 scope: **813/813 landed, 0 unlanded, 0 open failures**; **1626/1626 files sha256+size recomputed OK**; **independent rasterio re-read 1626/1626 OK (CRS + affine transform + width/height vs manifest grid, 0 failures)**; embedded QA blocks (actual-mask 0.95 gate, min landed fraction 0.9675 / physical audit / S1 server-identity dB) 0 failures; component roles complete per sensor; provenance complete; **retry lineage: 1,223 task records (all COMPLETED), 813 distinct products, 410 multi-task products = per-role tasks, NO product double-count**; purge-ledger reconciliation: 177 deleted transfer files counted as **0 products**; 172/172 in-scope cells with all products landed; 11 zero-eligible cells honestly recorded; Phase V cumulative: 1,227 products / 15.53 GB vs 2,000 / 100 GB caps.
- Outputs: `benchmarks/spartinashift/v1_benchmark/phase2/STAGE_D_FINAL_ACQUISITION_REPORT.md`, `STAGE_D_FINAL_QA_REPORT.json`, `STAGE_D_EXPORT_INDEX.json` (committed).

### A4 Registry V3 — DONE (2026-12-07, no further Owner gate required)
- `scripts/data/spartinaset/build_spartinaset_registry_v3.py` → `datasets/spartinaset/SPARTINASET_REGISTRY_V3.{json,csv}` (self-checksumming, document checksum `e351270e…`) + `datasets/spartinaset/SPARTINASET_V3_DATASET_CARD.md`. All frozen inputs checksum-asserted at build (manifest `02f166d9…`, S2 plan `9c970c8a…`, S1 ledger `95bcafcd…`, FINAL QA `998f84ca…`, G2 `36fcb13e…`); every headline number recomputed from artifacts, self-verified after write.
- **Unit funnel explicit, never conflated**: 185 candidates → 183 frozen (−2 Reserve-adjacent tiles R00223-C00048/C00050) → 172 submitted (−11 zero-eligible: 10 dev_train + 1 stage_d_eval, honest live-gate NO_ELIGIBLE/NO_SCENE outcomes) → 172 landed (813/813) → **172 QA-accepted (computed from FINAL QA, not assumed)** → train_eligible **157** (dev_train 130 + dev_val 27, role-based partition of the 183 frozen units — NOT a funnel stage) + confirmation_eval **26** (stage_d_eval); 157+26=183 vs landed 172 distinguished by design.
- **60 ecological-site clusters** (2 km union-find, sizes 1×22…13×3; cells ≠ sites everywhere — every cell count paired with cluster count, e.g. EAST_CHINA_SEA 80 cells / 22 clusters); cluster-disjoint split re-asserted: 0 clusters mix roles (36 dev / 24 eval clusters).
- Coverage matrices: sensor (S2+S1 119/27/24 by role, S2-only 1/0/1, no-EO 10/0/1), tertiles LATE 316 / MID 292 / EARLY 205, segments + provinces; label-source coverage: Stage D per-unit raster supports **NOT_YET_DERIVED** (scouting positives only, 236.99 km² total, EXTERNAL_REFERENCE_ONLY); pilot83 per-source support panel (CMSA×5, CM-SSM 10 m+30 m, GEODATA×4) embedded with positive/background/UNKNOWN binary_label semantics (no verified negatives; GEODATA background = WEAK; gridcode-0 = UNKNOWN) + C1 disagreement (same-res median ratio 1.19 vs cross-res 1.39, recomputed from strata tags, matches stratum_summary).
- **stage_d_eval FROZEN at A4** as the confirmation cohort (never for model/threshold/hyperparameter selection); Reserve statement: 24-cell sealed, 0 cells listed, min distance 0.0524 km; G2 recorded as PLANNED_NOT_ACQUIRED; namespace = positive-enriched batch, not a representative population benchmark; I1 international claims DATA_BOUND per `INTERNATIONAL_BENCHMARK_SUPPORT_MATRIX.csv`.

### Automated Drive storage rotation — ONLINE (2026-12-06, Owner P0) — superseded by A2 COMPLETE above
- Supervisor `scripts/benchmarks/spartinashift/stage_d_rotation_supervisor.py` running in background: loops EXPORT → DOWNLOAD → VERIFY → BACKUP/RECOVERY CHECK → CLEANUP → RESUME around the resumable export driver. Live Drive quota queries; adaptive concurrency (20 when free ≥ 1 GB, 8 below); per-campaign VERIFY cache recomputes sha256+size of every landed file; CLEANUP deletes ONLY Drive transfer files with a sha256-verified canonical local copy (never in-flight downloads, failed-verification files, sole copies, other projects, v0.2 historical artifacts, or trash); every deletion appended to `work/spartinaset/stage_d/qa/DRIVE_CLEANUP_LEDGER.jsonl` (Drive ID/name/local path/size/sha256/time); FAILED task records reset to PENDING with errors history retained; quota re-queried after each purge; report → `GEE_STORAGE_ROTATION_REPORT.md`. Quota errors classified QUOTA_FAILURE, never as data quality. Recovery test = round-2 resume already demonstrated idempotency (task store adopted 1004 COMPLETED tasks, zero duplicate submission).
- Round 2 progress at last check: 482/813 LANDED (5.91 GB), 320 EXPORT_FAILED (quota-round collateral), 11 SUBMITTED; Drive free 1.49 GB — supervisor will rotate on driver exit.

### A3 FINAL acceptance harness — READY (2026-12-06)
- `qa_spartinaset_stage_d.py --final` extends the preview harness with Owner's FINAL checklist: independent rasterio re-read of every landed file (CRS / affine transform / width/height vs manifest grid), retry lineage from the task store (1,223 tasks + retries reported WITHOUT product double-count — products counted from landed manifests only), Drive cleanup-ledger reconciliation (purged temp files explicitly counted as 0 products), sensor identity re-read (S1 server-identity dB block per manifest; S2 scene_ids + build_revision contract). Outputs: `STAGE_D_FINAL_ACQUISITION_REPORT.md`, `STAGE_D_FINAL_QA_REPORT.json`, `STAGE_D_EXPORT_INDEX.json`. Runs as soon as all 813 products reach terminal state; any unexplained missing eligible slot blocks FINAL PASS.

### C3 soft-supervision verification-first investigation — DONE (2026-12-06, commit 3cde7a8)
- **Implementation verified CORRECT** (no bug): soft target construction (9 modern sources, geodata-1990 excluded), loss masking/denominator, UNKNOWN/MIXED exclusion all match design; train loss converged. **"soft positive mass 0.029" = mean positive fraction of the 9-source soft target over ALL supervised pixels** (consensus background included; domain exactly = n_train_pos + n_train_neg = 21,058,795 px; independent area-proxy recomputation 0.0311 consistent).
- **Collapse mechanism established**: the hypothesized 30× gradient swamping is REFUTED (pw multiplies t per-pixel). Real discount is quadratic: E[t²]/E[t]≈0.65 → weighted-BCE fixed point p*≈0.32, below the frozen 0.30–0.70 eval grid; plus train target (9-source consensus) vs eval label (CMSA_2020) differ by an amount comparable to positive area. Design flaws recorded (not collapse causes): pw not recalibrated on soft mass; threshold grid not soft-calibrated; 5 near-duplicate CMSA years hold 5/9 vote + era-mismatched geodata-2000 counted "modern" (source double-counting, by design).
- **Inference-only re-scoring** (no training, GPU 4, pipeline bit-exact 0.0 diff vs recorded values): extended threshold grid confirms directional calibration mismatch — IoU peaks at thr 0.05–0.10 for all 3 seeds, predicted-positive-fraction rises monotonically as threshold drops — BUT even at best thresholds soft runs are genuinely weak (IoU 0.009–0.016, precision 2–3%), not a hidden win; consensus-target diagnostic Δ ≤ +0.0005 (not an eval-label artifact). **Soft supervision is NOT declared invalid**: the result confounds target definition with supervision design; the one justified minimal retrain (pw recalibrated to p*=0.5, pw≈104, high sensitivity — needs full-pool computation) is recorded as a C3 follow-up candidate, distinct from the preserved 12 C2 runs.
- Artifacts: `scripts/benchmarks/spartinashift/rescore_c2_soft_c3.py` + `phase2/C3_SOFT_RESCORE_SUMMARY.{csv,json}` (committed); run outputs under unique non-overwritable `work/experiments_phase3/c2_supervision_c3_rescore/` run IDs with checkpoint sha256 + git commit recorded. Original 12 C2 runs untouched.

### H international species-label verification — DONE (2026-12-06, commit 327ab18)
- `docs/data/H_INTERNATIONAL_SPECIES_LABEL_VERIFICATION.json` (sha `73c67713…`): **0/4 datasets species-level or genus-level**. noaa_ccap_30m = MARSH_GENERIC_REGION_PLAUSIBLE (Estuarine Emergent Wetland = class 18 both epochs, file-verified; US Atlantic/Gulf positive-lean only, Pacific excluded — S. foliosa; never pixel-level species truth); worthington_2020 = MARSH_GENERIC_REGION_PLAUSIBLE (binary 0/1 tidal-marsh mask, EPSG:4326 file-verified; no inheritance in EU/AU); mcowen_2017 = MARSH_GENERIC_NOT_SPECIES_TRUTH (3/2469 polygons mention Spartina, genus-level habitat 1320; coarse cross-check only); DEA = MARSH_GENERIC_NOT_SPECIES_TRUTH (class 4 saltmarsh file-verified with prob census; **negative control use stands**, zero Spartina inheritance). All soft OOD tracks remain DATA_BOUND to generic-marsh semantics; species/genus-level metrics FORBIDDEN. H3 design updated additively (pre/post sha recorded; pre-existing keys unchanged).

### H international OOD acquisition batch — DONE (2026-12-07, commit c5a997b/e4396cb)
- 12 candidates from S3-density anchors (per-region UTM 10 km lattices, 8-neighbour exclusion) → **10 cells acquired** across 4 regions: US Atlantic/Gulf 2 (NY/NJ honestly rejected — all 5 years date-invariant 0.896 vs 0.95 gate, live-diagnosed ~1.2 km S2 swath-seam strip, gate unchanged), UK/NW-Europe 4 (Rhine delta ×2, The Wash, SW delta; anglica/×townsendii), US-Pacific 2 (San Diego, native foliosa), Australia 2 (Tasmania, Corner Inlet). **51/51 products landed** (26 S2 + 25 S1 pairs ≤7 d), 0.483 GB, 77 tasks, QA_PASS (per-region UTM EPSG:32611/32617/32618/32631/32755, sha256+rasterio, actual-mask ≥0.95, presence-only provenance). **Incident fixed**: Drive `name contains` token-fuzzy matching landed 3 AU products with cross-role bytes → campaign-scoped exact-name download override + `--drive-recheck` QA gate; task-adoption re-landed with zero duplicate GEE tasks. **Stage D audited for the same bug class: 1626/1626 files role-content consistent** (STAGE_D_ROLE_CONTENT_AUDIT.json). Caps after: 1,298/2,000 products, 16.31/100 GB, 198/300 units. Semantics: I2/I3 support only; **I1 stays DATA_BOUND**; S. anglica ≠ training target (OQ-3).

### F China coastal atlas — DONE (2026-12-07, commit 437a459)
- Real-data regional atlas: 266 landed 10-km cells (pilot83 83 + Stage D 183, disjoint) / 60 site clusters; products 414+813+20 (G2) = 1,247, 17.00 GB. CM-SSM-2020 dual-window MAX Σ = 706.07 km² full-window (513.54 km² cell-attributed). Top regions: Jiangsu 232.9 km²/50 cells/12 clusters; Shanghai 186.1/33/4; Zhejiang 155.3/49/9; Fujian 88.7/50/13; Yangtze estuary 181.5 km²/27 cells. Honest coverage gaps: Liaoning/Hainan/Yalu/Liaohe = 0 cells. Deliverables: F_ATLAS_REGIONAL_STATISTICS.csv (21 rows), F_CHINA_COASTAL_ATLAS.md (incl. C1 disagreement structure + M3/M4 treatment caveats), national map + 16 regional panels with real CM-SSM 2020 0.9 m positive-extent raster overlays (266/266 rasters local), build log with 16 sha256s, rerunnable generator. Label sources labeled RS-derived EXTERNAL_REFERENCE_ONLY throughout.

### H5 species-specific global evidence acquisition — DONE (2026-12-06, commit 93f08e4)
- 6 deliverables committed (registry CSV / acquisition JSON / taxonomy audit / evidence map PNG / benchmark support matrix / H5 report). **179 registry rows: S1=0, S2=1 (ISP Castro Cove hybrid S. alterniflora×foliosa polygons, 31 patches), S3=146 (29,207 occurrence points), S4=5 (SF Bay ISP infestation sub-areas + reporting regions), S5=5 (H2 background re-registered), S6=22.** 152 files / 15.06 MB downloaded, sha256-recorded, under work/external/international_species/.
- Highest-value find: **SF Bay ISP portal (portal.spartina.org)** — 514 features incl. species-resolved net-m² attributes (axf/dxf/den/ang) and decline-since-peak/peak-year 2004–2009 stats. GBIF 24,469 records (43,288 server-side; 3 documented caps) via verified Sporobolus taxon keys; iNaturalist 4,659 obs (1,921 research-grade); ALA 3 dumps OK (anglica dump FAILED 503 persistent). OBIS honest zeros (marine scope). Zenodo/ScienceBase/NBN UNREACHABLE, EDI FAILED_AUTH, data.ca.gov NO_MATCH, WA DNR/WDFW 0 datasets (keyword census) — all honest statuses.
- Taxonomy: 5 taxa resolved to accepted Sporobolus names (GBIF keys verified live); establishmentMeans on 1,280 records corroborates nativity (714 native / 492 introduced / 74 uncertain).
- Track support: **I1 stays DATA_BOUND** (0 S1, single-site S2 — Owner rule holds); I2 executable (US Atlantic/Gulf, UK/NW Europe, US Pacific, AU, NZ); I3 executable; I4 design-executable for SF Bay, DATA_BOUND on peak-era imagery; I5 supported. Dashboard international panel refreshed with the S-graded evidence layer (H5 placeholder replaced).
- Recommended next (S6→S3 promotion): Zenodo retry, ALA anglica dump retry, ScienceBase manual download route, EDI registration.

### A2 Stage D export — SUBMITTED; Drive-quota incident ROUND 2 handled per Phase IV playbook (2026-12-06)
- Selection COMPLETE and FROZEN (checksums `9c970c8a…` S2 plan / `95bcafcda…` S1 ledger, committed): **410 S2 eligible slots** (183 cells: 103 full-3, 11 with 0 — the ≥0.95 actual-mask gate honestly rejects) + **403 S1 pairings ≤7 d** (33 same-day; max gap 7; 4 sensitivity-tier, 3 modality-unavailable) = **813 products across 172 units** (1,223 GEE tasks). Reconciliation of 183→172 units and 947 planning estimate→813 actual: `phase2/STAGE_D_UNIT_RECONCILIATION.md` (11 zero-eligible cells listed per-tertile with live-gate evidence).
- **Incident (Drive quota, same mode as Phase IV)**: campaign round 1 ended 370 landed / 443 failed — consumer Drive 15 GB shared quota exhausted ("Not enough space in Google Drive"). Handling: ① all 370 landed products verified locally (740/740 files sha256+size OK, QA gates pass, min fraction 0.9675); ② Drive folder `SpartinaSetStageD` purged — 778 files, 4.66 GB freed (local copies canonical; purge log `work/spartinaset/stage_d/qa/drive_purge_log.json`; historical v0.2 artifacts in other folders untouched); ③ 443 exhausted FAILED task records reset to PENDING with errors history retained; ④ export resumed (task store adopts COMPLETED tasks — zero duplicate submission). Iterating land→verify→purge→resume until 813/813. Free space after round 1: 4.58 GB vs ~5.5 GB needed — one more purge cycle expected; if still insufficient, Owner decision requested on historical v0.2 Drive artifacts (10.4 GB).
- Early QA: every landed product clean (A3 preview `QA_PASS_PREVIEW`; label alignment N/A until Registry V3).

### H2 international downloads — DONE
- `docs/data/INTERNATIONAL_DATASET_DOWNLOADS_H2.json` + `work/external/international/` (~2.39 GiB, not in git): Worthington 2020 (192 MB zip + tile index, MD5 = Zenodo release, CC-BY), NOAA C-CAP 1996+2016 CONUS 30 m (844 MB, public domain), McOwen 2017 (2,469 polygons via Ocean+ REST, gzipped 735 MB), DEA Coastal Ecosystems AU (748 MB, CC-BY) — DOWNLOADED with checksums. ORNL DAAC 2348 FAILED_AUTH (NASA Earthdata registration required, not bypassed); USGS CMU / Isacch METADATA_ONLY; UK NCEA / Copernicus CZ / USFWS NWI UNREACHABLE (429/503/DNS); NZ LCDB FAILED_AUTH. No fabricated statuses.

### C1 disagreement decomposition — DONE (commit)
- `phase2/LABEL_DISAGREEMENT_DECOMPOSITION_V1.json` + LABEL_DISAGREEMENT_REPORT.md §6: disagreement is structured, not noise — same-resolution pairs median ratio 1.19 vs cross-resolution 1.39; at matched year 2020, 30 m GEODATA under-measures 20.5% vs 0.9 m CM-SSM (10 m CMSA only −2.7%); CMSA within-family 2017→2021 = +12.3% (upper bound incl. possible per-year transfer drift); geodata-2015↔2020 confounded (family+year). CM-SSM dual windows aggregated by per-cell MAX (no double count). Implication recorded for C2 supervision design: do not naively mix 30 m and ≤10 m positives into one binary target without tier weights.

### D2 AnySat audit — DONE (TECHNICALLY_COMPATIBLE_DATA_BOUND)
- `docs/data/D2_anysat_audit.json` + `D2_ANY_SAT_AUDIT.md`: official torch.hub gastruc/AnySat (MIT), weights sha `ce124652…` strict load (418 tensors, 125.9M params, 768-d); input contract COMPATIBLE with 2 GAPs (S2 4/10 bands zero-padded, single-date T=1 vs temporal LTAE); GPU4 sanity finite [768,383,394] fp16 (no collapse); Phase III negative result (pretrained ≈ random ≈ base rate) stands; re-evaluation deferred until Stage D expansion lands.

### G1 deep-dive — DONE (commit)
- Registry addendum + `G1_DEEP_DIVE_SOURCES.json` (32 URLs, honest statuses): **M3 Chongming N-coast treatment actually STARTED 2024-12** (approval scheduled 2024-07; delayed by 用岛/用海/flood-control/redline permits); 2025 self-eval reports 4,408 ha completed (cofferdam 150 km, 6-month inundation). **M4 Jiuduansha**: contractor decided 2024-08; 2024 herbicide treatment 3,159.48 ha (44.12%); 2025 self-eval 7,834 ha treated > 7,161 approved (strict APPROVED/REPORTED separation; approval includes "actual spread area" clause). Treatment polygons remain unpublished.
- **G2 timing implication**: M3 2024-autumn observations = immediate PRE-treatment state (treatment started 2024-12); M4 2024-autumn = MID-treatment (herbicide active); 2025-autumn = post-treatment for both. Recorded for G2/G3 interpretation; G2 plan unchanged (its window design captures both).

### G2 management observation plan — DONE (commit)
- `datasets/spartinaset/G2_MANAGEMENT_OBSERVATION_PLAN.{json,csv}` (checksum `36fcb13e…` self-verified): 5 pilot cells × 2024/2025 autumn, pilot83 conventions verbatim, ~52 products / 0.67 GB central. Combined with Stage D: 188/300 units, 999/2000 products, 12.9/100 GB — within cumulative caps. Status PREPARED_NOT_SUBMITTED; submission waits for Stage D completion (no overlapping GEE sessions).

### A1 Stage D batch FROZEN (commit, manifest checksum `02f166d9…`)
- `datasets/spartinaset/STAGE_D_ACQUISITION_MANIFEST.{json,csv}` + builder `scripts/data/spartinaset/build_stage_d_freeze.py`, frozen BEFORE any GEE submission.
- **183 units** (Owner approved 185; 2 dropped by the A1 isolation gate — grid tiles touching the sealed P4 Reserve footprint: R00223-C00048, R00223-C00050; recorded in manifest `a1_eligibility_verification.removed_cells`).
- Checks: CM-SSM 2020 positive support re-verified per cell (exact UTM 50N intersection, max drift < 0.05 km²); zero overlap with P1/P2/P3/P5/P7/holdout; Reserve zero overlap AND zero adjacency; 60 ecological-site clusters (2 km union-find); **cluster-disjoint** dev/eval split seed 2026 → dev_train 130 / dev_val 27 / stage_d_eval 26 (confirmation-cohort candidates, frozen at A4, never used for model selection); acquisition year 2020 autumn doy 260–320 (pilot83 conventions, thresholds unchanged); census-based S2/S1 availability on all 183 cells; budget 947 products central / 12.2 GB → 47.4% / 12.2% of Phase V cumulative ceiling.
- Namespace semantics recorded: positive-enriched acquisition batch, NOT a representative population benchmark; per-cell grid-adjacency flags to holdout16/P3/P7 recorded for coupling analysis.

### A2 GEE acquisition — IN PROGRESS
- GEE auth restored 2026-12-06 (Owner provided OAuth authorization code after refresh-token expiry).
- Selection running in background (`build_spartinaset_stage_d_plan.py`, SPARTINA_STAGE_D_SELECT=1): 183 cells, live reduceRegion actual-mask gates on locked export grids (v0.2 rule set verbatim; nothing forked, thresholds never widened), resumable per-cell progress + coverage cache. Progress: see `work/spartinaset/stage_d/derived/stage_d_acquisition_progress.json`. After freeze (S2 plan + S1 pairing ledger with checksums) → export driver submission (pilot83 conventions: task store, adoption, dup detection, quota-aware, atomic landing, sha256, per-product provenance).
- Early signal: eligible-slot histogram on first ~18 cells = {0:1, 1:1, 3:16}; gate honestly rejecting sub-0.95 actual_observed_fraction candidates.

### C1 disagreement decomposition — DONE (commit)
- `phase2/LABEL_DISAGREEMENT_DECOMPOSITION_V1.json` + LABEL_DISAGREEMENT_REPORT.md §6: disagreement is structured, not noise — same-resolution pairs median ratio 1.19 vs cross-resolution 1.39; at matched year 2020, 30 m GEODATA under-measures 20.5% vs 0.9 m CM-SSM (10 m CMSA only −2.7%); CMSA within-family 2017→2021 = +12.3% (upper bound incl. possible per-year transfer drift); geodata-2015↔2020 confounded (family+year). CM-SSM dual windows aggregated by per-cell MAX (no double count). Implication recorded for C2 supervision design: do not naively mix 30 m and ≤10 m positives into one binary target without tier weights.

### In flight
- Phase V A-block complete: A1 frozen → A2 813/813 landed → A3 FINAL QA_PASS → A4 Registry V3 DONE (see top section).

## PHASE V P0 — verification + bounded corrections (2026-12-05)

Branch `reboot/spartina-earth-m2-7-repair`, PR #22 OPEN (not merged, per Owner instruction). HEAD at Phase V start: `e4e8baf`. Owner has APPROVED the 185-cell Stage D acquisition proposal (≈957 products), supplementary acquisition within cumulative 300-unit / 2,000-product / 100-GB limits, and continuous execution of workstreams A–I.

### Phase V P0 — verification + bounded corrections (2026-12-05)
- Verified: HEAD `e4e8baf` matches task document; PR #22 state OPEN; Phase IV artifacts read (verified baseline JSON, integrity report, V3 shortlist, scaling V2, V2 baseline 16-row CSV, D1 Prithvi audit, management registry, international dataset registry, SpartinaFM gap docs).
- Six Owner-required corrections applied (bounded, non-blocking):
  1. "12.6 GB / 100 GB = 12.6%, not 1.3%" — no occurrence of "1.3%" found anywhere in the repo; all committed artifacts (shortlist JSON `ceiling_utilization_pct`, dashboard) already state 12.6%. The 1.3% figure existed only in chat-level prose, never in committed files. No file change needed.
  2. Equal 5-seed means ≠ statistical equivalence — corrected in CLASS_IMBALANCE_ANALYSIS.md (B3 findings) and in the Phase IV block below; n=5 with 3–5× spread is unpowered for equivalence.
  3. High CKA ≠ representation sufficiency — caveat added to PHASE_III_FINAL_SCIENTIFIC_REPORT.md headline (the verified-baseline JSON already carried it).
  4. Evidence supports prioritizing data expansion, not "data is the only mechanism" — corrected in CLASS_IMBALANCE_ANALYSIS.md finding 4 and MASTER line; recipe/resolution levers merely undetectable at pilot scale.
  5. Spatial cells ≠ independent ecological sites — caveat added to DATASET_SCALING_ANALYSIS.md §4.1 (isolation semantics); Phase V scaling will report cell counts AND ecological-site-cluster counts.
  6. Management project area ≠ treated Spartina area — semantic caveat added to MANAGEMENT_INTERNATIONAL_REGISTRY.md (approval areas bound footprint only; approval date ≠ treatment date).

## PHASE IV EXECUTION (updated 2026-12-04 — P0 audit PASS; C1/D1/A1/G1/F4 executed; B3 running)

Branch `reboot/spartina-earth-m2-7-repair`, PR #22 OPEN (not merged). Baseline verified at `df10ddc`; Phase IV commits `417296c`, `a1aef24`, `2bc955b`.

### P0 integrity audit — PASS (commit `417296c`)
- Independent re-verification of the entire pilot83 baseline: 414/414 landed QA PASS (5.46 GB / 100 GB), 621 GEE tasks all COMPLETED (18 historical error records = documented Drive-quota incident), 828 manifest-referenced files all present with grid_verified, sha256 spot-check 24/24 PASS, Registry V2 sha re-verified, v1 registry 4-file shas untouched, Reserve 24 cells zero overlap, scaling V2 + V2 baseline tables re-derived from manifests and match published numbers.
- Deliverables: `phase2/PILOT83_FINAL_INTEGRITY_REPORT.md` + `phase2/PHASE_IV_VERIFIED_BASELINE.json`.
- **83↔82 reconciled exactly**: 3 cells with no landed products (R00292-C00147, R00363-C00145, R00406-C00127) + 7 zero-CMSA-2020-positivity cells excluded; universe = 9 panel + 73 pilot. Harness eligibility uses cell-level positivity; 2 included cells carry tiny window-level positives (0.139 / 0.0195 km²) — recorded, not silently absorbed.
- **Corrections**: prior docs' "821 files" is a miscount → actual 828 (414×2); working-tree deletion of the committed V2-baseline section in CLASS_IMBALANCE_ANALYSIS.md restored from HEAD.

### Workstreams executed (commits `a1aef24`, `2bc955b`)
- **C1 multi-source disagreement (pilot83 × 10 sources)**: consensus core 68/83 cells positive in ≥8 sources (19 unanimous); geodata-1990 = era outlier (negatively correlated with all modern sources); area-magnitude disagreement up to 194× max/min even in 10-source cells. Matrix `phase2/PILOT83_LABEL_DISAGREEMENT_V1.json`, analysis §5 in LABEL_DISAGREEMENT_REPORT.md.
- **D1 Prithvi audit**: official ckpt verified (sha faab2c8b, load_exact, 330M params, Apache-2.0); Landsat L30 6-band schema FULL fit; FM02C frozen-encoder transfer ≈0 (val poscell IoU 0.001) → TECHNICALLY_COMPATIBLE_DATA_BOUND. Evidence `docs/data/D1_prithvi_audit.json`.
- **A1/A2 V3 candidate discovery (PREPARED_NOT_SUBMITTED)**: national CM-SSM 2020 scouting (EXTERNAL_REFERENCE_ONLY usage — never a training label) × CNA10K grid: 3,153 cells scanned, 276 positive-bearing unassigned; stratified shortlist **185 units** (cap 40/province), est. 957 products / 12.6 GB — comfortably within the 300-unit / 2000-product / 100 GB ceiling. `docs/data/PHASE_IV_V3_CANDIDATE_SHORTLIST.json`. **No GEE task created — A3 gate needs Owner approval.**
- **G1 management events VERIFIED from primary sources**: M3 Chongming N-coast = 沪绿容〔2024〕149号, approval 2024-04-11, 4,408 ha (exact match); M4 Jiuduansha = 沪绿容〔2024〕117号, approval 2024-03-19, 7,161 ha (exact match incl. 1,508 ha replanting). Pilot83 2020 landed products provide pre-treatment baseline for both (R00348-C00155/56/57; R00341/342-C00158).
- **F4 atlas dashboard**: self-contained `docs/atlas/ATLAS_DASHBOARD_PHASE_IV.html` (coverage, label disagreement, scaling, baselines, verified events, V3 proposal, guardrails).
- **H1 international dataset survey**: delegated background agent, in progress.

### B3 5-seed stability COMPLETE (2026-12-04, GPU 4)
- Seeds 7/123 added to dualhead + tversky (16 rows in `V2_BASELINE_RESULTS.csv`, same frozen dataset/split checksums). **At n=5 the variant effect no longer stands out: both variants converge to mean 0.147** (dualhead 0.074–0.240; tversky 0.056–0.277). Equal means ≠ statistical equivalence (n=5, spread 3–5×; unpowered). The 3-seed dualhead advantage was seed luck; recipe levers are not distinguishable at pilot scale → evidence supports **prioritizing** data (Stage D/P6) as the binding investment, without claiming data is the only possible improvement mechanism. Analysis appended to CLASS_IMBALANCE_ANALYSIS.md.

### H1 international dataset survey COMPLETE
- 11 public datasets catalogued (`docs/data/INTERNATIONAL_SALTMARSH_DATASETS_H1.json`); top candidates for independent out-of-China eval: Worthington 2020 global 10 m tidal marsh (CC-BY), NOAA C-CAP 30 m multi-epoch (public domain), ORNL CONUS 2020 10 m. All generic saltmarsh/tidal-marsh (no species-level Spartina attribute); US Atlantic/Gulf most S. alterniflora-specific; McOwen 2017 non-commercial; "Tuanvu OOD" reference unverifiable — recorded as such.

### Hard constraints unchanged
GPU 0 disabled; ≤3 GPUs; PR #22 OPEN; Reserve never read; QA thresholds unchanged; no national export / no pretraining without Owner approval.

---

## PILOT-83 EXECUTION (updated 2026-12-03, scaling V2 + V2 baseline matrix COMPLETE)

Branch `reboot/spartina-earth-m2-7-repair`, PR #22 OPEN (not merged).

### V2 baseline matrix COMPLETE (commits `e2064fc`..`4ae2be4`)
- 2×2×3 (bce_w/Tversky × single/dual-head × seeds) on the SAME frozen 16-cell holdout as the scaling round; thresholds frozen per run on P2 val sweep; results `phase2/V2_BASELINE_RESULTS.csv`, analysis appended to `CLASS_IMBALANCE_ANALYSIS.md`.
- **Results** (pooled holdout IoU mean±spread): bce_w 0.120 [0.03–0.17]; tversky 0.155 [0.06–0.28]; **dualhead 0.167 [0.10–0.24, tightest band]**; dualhead+tversky 0.143 [0.08–0.21]. **No variant effect survives seed noise**; dual-head is the steadiest; the combination is not additive. Threshold freezing ≈ no-op (≤0.02 delta in 11/12); Spearman(val,holdout)=0.43 — selection still unreliable.
- **Pool expansion lifted every variant ~3–4× vs the B-series 24-unit pool best (0.063)** — data, not recipe, moves transfer; absolute level ~0.15±0.07 still far below deployment → binding constraint remains data support (Stage D / P6).

### Fixed-holdout scaling V2 COMPLETE (commits `bc0bddf`, `c05307a`)
- §4 design realized: universe = 82 positive-bearing cells (9 panel P1 + 73 pilot, CMSA_2020, byte-checked; 208 items / 709,100 positive px); **holdout FROZEN before training** = 16 cells, seed 2026, `freeze_sha256 0a064242…` (archived in repo: `phase2/DATASET_SCALING_V2_HOLDOUT_FREEZE.json`); thr 0.5; unet/bce_w/balanced; seeds 42/17/2026.
- **Results**: pooled holdout IoU means k=5/10/20/50 = 0.053 / 0.123 / 0.085 / 0.117 (seed ranges up to 4.6×) — **no in-range scaling signal; seed instability dominates**. Val/holdout ratio 5.4× at k=5 but ~1.0× at k≥10 (P2 val optimism disappears once training spans ≥10 cells/provinces). k=100/200 DATA_BOUND_NOT_RUN (66 train-eligible) — scaling above k=50 requires Stage D expansion or P6 pretrain pool.
- Harness extensions: `pilot_data.py` (landed P83 bytes ↔ frozen supports, shared `binary_label` semantics; unified panel↔pilot dispatcher) + `train_balanced` positivity fix (pilot positives were being sampled as negatives under the panel-only lookup).
- Analysis: `DATASET_SCALING_ANALYSIS.md` §4.1 (freeze record) + §4.2 (results/findings); table `phase2/DATASET_SCALING_V2_RESULTS.csv`.

### V2 baseline matrix RUNNING (harness commit `e2064fc`)
- (executed; see top section)

### Registry V2 COMPLETE (commit `fd0f677`)
- `SPARTINASET_REGISTRY_V2.csv` (3,319 rows, sha256 `74e1294d…`): 83 pilot rows promoted — label_tier SILVER, qa PASS_GRID_ALIGNED, dev/eval YES/YES_DEV_VAL, positive_area = max in-cell over 10 landed sources, isolation from acquisition-manifest shortlist; all other rows byte-identical to v1 (builder-asserted). **Registry v1 untouched** (4 files sha-verified f49de5a6/b7b5d0a2/40f99f6a/bc40972e).
- `POOL_MANIFEST_V2`: P6 2933→2850, new **P7_PILOT83_LANDED = 83**. `LEAKAGE_AUDIT_V2`: pairwise disjoint TRUE (7 pools); P7 min inter-pool center distances 9.84–10.11 km.
- Schema doc: V2 addendum (pilot-row field semantics; unknown-area = max over landed 30 m sources × 900 m², source-window basis; source_disagreement = NOT_COMPUTED honest).

### Export COMPLETE — 414/414 products LANDED, QA PASS (2026-12-03)
- `pilot83_export_index.json`: n_scope=414, n_landed=414, open_failures=0, 5.46 GB landed (cap 100 GB). 621 GEE tasks across 80 units (207 S2 sr+valid, 207 S1 vvvh + locally derived dualpol_valid_v2).
- **QA gate PASS (all 414)**: v0.2 driver QA blocks unchanged — `actual_observed_fraction >= 0.95` min 0.9634 / median 1.0; S2 band observed_fraction 1.0; grid_verified + sha256 present on all 821 landed files; physical_audit + server_identity_check per product.
- **Label supports FROZEN**: `datasets/spartinaset/spartinaset_pilot83_label_supports_v1.{csv,json}` (checksum `0fefc0bb…`, commit `1ac4abd`) — 83 cells × 11 sources = 913 rows; positive areas consistent across sources (CM-SSM 2020 371.5 km² / CMSA 2020 361.6 km² / GEODATA 2015 345.3 km² / GEODATA 2020 295.4 km²).
- **Incidents (both fixed, documented honestly)**:
  1. Panel-metadata KeyError (7 products) — V2 manifest builder needs `region_province`/`coastal_segment`; pilot panel enriched from the frozen Stage A registry (commit `c8ca09e`); task store adopted prior tasks, zero quota waste.
  2. Google Drive quota exhaustion (18 products) — consumer Drive 15 GB shared quota filled mid-export; 396 landed products deleted from Drive after local-integrity spot-check (8/8 sha256 pass; local copies canonical, 4.87 GB freed). GEE-side stale quota view caused 2 wasted resubmission rounds; attempt counters then blocked retry — 18 FAILED records reset to PENDING + 9 completed-but-deleted valid records reset, final pass landed everything (task store history retains all error records).
- Manifest status → `LANDED_414_OF_414_QA_PASS_OWNER_APPROVED_2026-12-03`.

### Next (execution order)
1. Re-open SpartinaFM gap decision (V3 §5 gates), informed by scaling §4.2 + V2 baseline (data lever = Stage D / P6, not recipe).
2. V2 experiment series closure: propagate findings into PHASE_III_FINAL_SCIENTIFIC_REPORT addendum.

### Resource state
GEE queue: 0 pending pilot tasks (all terminal). GPU 4 idle (V2 matrix done). Drive 10.16/15 GB (v0.2 artifacts untouched on Drive). No Reserve access. No test-cell contact.

---

## PHASE III STATUS (updated 2026-11-30, execution hour ~6 — CLOSING)

Branch `reboot/spartina-earth-m2-7-repair`, PR #22 OPEN (not merged).

### Phase III COMPLETE (deliverable status in PHASE_III_FINAL_SCIENTIFIC_REPORT.md §4)
All P0/P1 executed and analyzed; P2 executed bounded; P3 reports written.
- L01–L06 (dual-head best; consensus catastrophic; tolerance transfers best) + LABEL_UNCERTAINTY_REPORT.md.
- Scaling k=2/4/8 ×3 seeds (no in-range gain; val overestimates ≤15×; k≥10 DATA_BOUND) + analysis; pre-registered fixed-holdout design.
- Imbalance B01–B06 (Tversky FN0.7/FP0.3 best val 0.080 + holdout 0.063; pw500 retired; hard-mining contraindicated) + analysis; V2 readiness READY_FOR_DESIGN.
- Representation RQ-A bounded (CKA 0.95–0.97; sensor identity ≈ chance; label AP 2–3.6× base rate → alignment NOT the failure point) + RQ-D synthesis (no FM robustness advantage under disagreement).
- Management/international registry (13 real-source entries; Chongming 4,408 ha + Jiuduansha 7,161 ha = first spatial-event candidates).
- SPARTINAFM_GAP_ANALYSIS_V3.md (C primary + B co-limiting; SpartinaFM gate unmet; retraction of random-encoder "recall 83%") + PHASE_III_FINAL_SCIENTIFIC_REPORT.md.
- Atlas: Phase I pilot retained, Hainan 6.2271 km² explicitly UNVERIFIED; improved-recipe re-map NOT_RUN (recipe + ckpts ready).

### Sole blocker
Owner approval of the 83-unit pilot export (PREPARED_NOT_SUBMITTED) — unblocks k≥20 scaling, V2 execution, RQ-B/D at scale, Atlas re-map, SpartinaFM re-evaluation.

### Resource state
GPU 4 idle (B-series done, ~7 min/variant). GPU 0 unused. No new GEE exports. No Reserve access. No test-cell contact in any Phase III run.

---

# PHASE I STATUS (2026-11-29, retained)

Date: 2026-11-29. Branch: `reboot/spartina-earth-m2-7-repair`. PR #22: **OPEN, not merged** (per Owner mandate).
Mandate: SPARTINA EARTH — RESEARCH EXECUTION PHASE I (protocol activation, dataset freeze, real benchmark training, foundation-model preparation, failure science).
Acceptance basis: real, reproducible model-experiment results and scientific findings — NOT document count.

## 1. P0 — Protocol activation and governance (COMPLETE)

| Item | Status | Evidence |
|---|---|---|
| v0.2.2 activated | **EFFECTIVE** | `docs/roadmap/V022_PROTOCOL_ACTIVATION_RECORD.md`, `docs/roadmap/V022_PROTOCOL_CHECKSUM.json` (document_checksum `f056294f5a82e926…`), decision `docs/roadmap/V0_2_2_READINESS_DECISION.json`, recomputed by `docs/roadmap/reevaluate_readiness_v022.py`. Verdict: READY_FOR_SPARTINASHIFT_V0_2_2_PROTOCOL — computed, not forced; 151,285/151,285 QA_RADSAT pixel-agreement evidence verified before activation |
| Label governance conflict resolved | **DONE** | `docs/data/LABEL_USAGE_POLICY_V1.md`: three result classes (SILVER-SUPERVISED / REFERENCE-PRODUCT AGREEMENT / INDEPENDENT GOLD VALIDATION). GOLD stays 0 (Class 3 BLOCKED). History-frozen protocols untouched. CM-SSM_2020 = EXTERNAL_REFERENCE_ONLY → never trained on |
| Benchmark datasets frozen | **DONE** | `benchmarks/spartinashift/v1_benchmark/`: BENCHMARK_V1_DATASET_CARD.md (+§7 addendum: L8 7-band SR harmonized to frozen 6-band schema), BENCHMARK_V1_SUPPORT_MATRIX.csv, BENCHMARK_V1_LABEL_COVERAGE.csv, BENCHMARK_V1_SPLIT_MANIFEST.json (sha `3f0f51a98f510f02…`), BENCHMARK_V1_DATASET_CHECKSUM.json, BENCHMARK_V1_CELL_GEOMETRY.geojson, BENCHMARK_V1_RESERVE_CELLS.txt. Freeze built by REAL reads of all 757 landed products (722 panel + 35 repair, 0 errors); honest-rejection products excluded from denominators |
| Leakage audit | **PASS** | A1/A2/A3/A5 checks (250 m buffer, 29 spatial units) inside freeze; 24-cell Reserve sealed, labels never read |
| Track readiness (individual, not inherited) | A READY · B READY · C READY · D READY (classical; deep NOT_SUPPORTED) · E READY · F PARTIAL (n=1,2,3) · G READY-optical-only-recorded · **H BLOCKED** | `BENCHMARK_V1_READINESS_REPORT.md` |

## 2. P1 — Training system, smoke tests, and executed runs (COMPLETE)

### Training system
`train.py` (deep), `train_classical.py` (RF/XGB), `dataset.py`, `tasks.py`, `features.py`, `evaluate.py` — real local-bytes training only, no GEE at any point. Config-driven; seeded (42/17/2026); train-pool-only normalization (`train_band_stats.json` per run) and train-pool-only pos_weight (recorded per run, e.g. 348–500 for LORO pools); validation-only threshold freezing; resumable checkpoints; run provenance (git SHA, config sha256, GPU snapshot). Track support added this phase: `cells_train/cells_test` overrides (Track C), `--obs-limit` (Track F), `train_task` resolution for cross-year tasks (Track B), optical+SAR fusion pairing (same cell/year/tertile; `load_fusion_sample`), cross-sensor common schema (Track D; SWIR-dropped, identical feature names across sensors, **no zero-fill**).

### Smoke tests
`SMOKE_TEST_REPORT.json`: **5/5 model families × 8 checks PASS** (re-run after all dataset-layer changes: fusion dispatch, L8 band harmonization, common schema). Real data loading, spatial alignment, finite loss/grads, tiny-batch overfit, checkpoint roundtrip, metrics, GeoTIFF export. Smoke metrics never reported as results. Engineering suite: **32/32 pass**.

### Executed formal runs (43 real runs, all frozen data, all seeds recorded)

**Track A (in-domain, ID_S2_CMSA2020)** — 24 runs (E01 RF raw/indices/both × s42/17/2026; E02 XGB × 3; E03 U-Net / E04 DeepLabV3+ / E05 SegFormer-B0 / E06 SegFormer-B2 × 3). Aggregate: BASELINE_RESULTS.csv 84 rows (42 run-splits + 1 non-evaluable test), PER_*.csv per run × stratum (395 test observations).

**Track C (leave-one-province-out, seed 42)** — 8 runs:

| Province | RF val→test IoU | U-Net val→test IoU |
|---|---|---|
| Zhejiang | 0.0019 → 0.0009 | 0.0514 → 0.0000 |
| Fujian | 0.0030 → 0.0007 | 0.0521 → 0.0013 |
| Jiangsu | 0.0048 → 0.0000 | 0.0293 → 0.0014 |
| Shandong | 0.0000 → 0.0006 | 0.0440 → 0.0188 |

**Track B (cross-year, seed 42)** — S2 CMSA 2020→2021: RF test 0.0, U-Net test 0.0018 (val 0.048). L8 GEODATA 2015→2020: RF val 0.0, **test NOT_EVALUABLE** (test-year GEODATA support has no evaluable pixels on the test cells — honest None, recorded).

**Track D (cross-sensor L8→S2, common schema, seed 42)** — RF test 0.0000 (val no evaluable pixels: GEODATA task val cells lack 2020 Landsat products — threshold defaulted 0.5, recorded). **Deep cross-sensor = NOT_SUPPORTED** (band-schema mismatch; zero-fill prohibited).

**Track E (modality, seed 42)** — SAR-only: RF test 0.0 / **U-Net val 0.0998 (highest validation IoU of ANY configuration) but test 0.0008**; Optical+SAR fusion: RF test 0.0 / U-Net val 0.0813, test 0.0008. Modality signal exists in-domain but does not survive cross-cell transfer.

**Track F (sparse temporal, seed 42)** — n=1: val 0.0/test 0.0; n=2: 0.0032/0.0; n=3: 0.0024/0.0. Observation count 1→3 does NOT improve transfer — collapse is domain shift, not sampling. n≥4 NOT_RUN (recorded, no fabricated runs).

**Track G** — controlled-dropout NOT_RUN this phase; natural missing modality covered by Track E pairing (tertile-matched).
**Track H** — BLOCKED (0 verified governance events; ledger scaffold: `docs/governance/MANAGEMENT_EVENTS_LEDGER_V1.csv`, admission rules in-file, zero VERIFIED_EVENT rows).

## 3. P2 — Failure science, Atlas pilot, foundation models, independent validation

### Failure analysis (CORE deliverable)
`FAILURE_CASE_REGISTRY.csv` — **64 rows** mined from real runs, stratified by the pre-declared 10-class taxonomy: LORO collapse per province × model, cross-year collapse, missing-observations invariance, modality comparison, complete-miss per run, small-fragmented-patches, label-source disagreement. Key findings (all recomputable):
1. **Cross-region/sensor collapse is the dominant failure** — reproduced by RF AND U-Net across all 4 holdout provinces (LORO) and across years; RF in-cell 0.9996 → cross-cell ≤0.01.
2. **SAR-only U-Net has the best validation IoU (0.0998) of any configuration** — yet test ≈0: modality value exists but does not transfer across cells.
3. **Observation count (n=1→3) does not matter** — the collapse is domain shift, not sampling.
4. **Seeds agree with each other and can be wrong together** (Atlas pilot disagreement 0.056 with 6.23 km² predicted against a zero-positive reference).
5. Positive evidence recorded honestly: S2-2020 test pool holds only ~118 positive px — all Track A test IoU≈0 is a support limitation, reported, not hidden.

### Regional Atlas pilot (COMPLETE — 1 cell, real predictions)
`benchmarks/spartinashift/v1_benchmark/REGIONAL_ATLAS_PILOT_REPORT.md` + `work/atlas_pilot/`: 8-band layer GeoTIFF (prob/binary/uncertainty/disagreement/valid/FP/FN/reference-label), RGB reference, cartographic map (real Natural Earth context, graticule, scale bar, north arrow, legend, source line), area-stats CSV. Pilot cell **CNA10K-R00223-C00051 (Hainan)** chosen by coverage-first rule (never performance): ensemble predicts **6.2271 km² Spartina where CMSA-2020 reference has 0 positives** → honest finding F1: either confounder over-prediction (pond/flats edges in RGB) or label-source disagreement; GOLD required to arbitrate. NO_VALID_OBSERVATION flag implemented (not triggered in pilot cell). REGIONAL PILOT ONLY — explicitly not a national Atlas.

### Foundation models (compatibility VERIFIED; experiments honestly NOT_RUN)
`docs/models/FOUNDATION_MODEL_COMPATIBILITY_MATRIX.csv` + `FOUNDATION_MODEL_VERIFICATION_LOG.md` (commit 03ee08b): Prithvi-EO-2.0 (Apache-2.0, native 30 m 6-band HLS — HIGH L8 compat, no SAR), SatMAE/SatMAE++ (mixed licenses; Zenodo 7369796 UNVERIFIED — flagged), **AnySat (MIT, native S1 — best match for Track E)**.
`docs/models/FOUNDATION_MODEL_RESULTS.csv`: all E07–E09 probe modes **NOT_RUN** (adapters not implemented; no fabricated rows); deep cross-sensor inference **NOT_SUPPORTED** (zero-fill prohibited). Per mandate, adapter verification on landed imagery is the next concrete step (AnySat first).

### SPARTINAFM gate decision
`docs/research/SPARTINAFM_GAP_ANALYSIS.md` — verdict **AMBIGUOUS → escalated to Owner** per pre-registered plan §4: candidate gaps G1 (radiometric/sensor identity unmodelled; conditions a/b/d met, strengthened by formal LORO results) and G2 (SILVER label-source disagreement caps every upper bound) satisfy measurable recurrence, but condition (c) "persists for the best foundation-model run" is NOT EVALUABLE while E07–E09 are NOT_RUN. No build decision made. Cheap discriminator identified: Prithvi-EO-2.0 adapter (E07) tests whether harmonized-input FMs close part of the cross-cell gap before any SpartinaFM work.

### Independent validation acquisition
- **GOLD**: 4 Tier-1 candidate sites audited for spatial isolation → **all CONFLICT_WITH_DEV_SPLIT** (`docs/roadmap/v0_2/V02_GOLD_TIER1_ISOLATION_AUDIT.json`); GOLD stays 0. No purchases/flights/external contact (per mandate).
- **Management**: ledger scaffold with admission rules; 0 verified events; candidates explicitly CANDIDATE_UNVERIFIED.
- **International**: `docs/atlas/GLOBAL_TRANSFER_DATA_INVENTORY_V2.md` (commit 7f10915) — resolved beyond UNKNOWN: UK EA Saltmarsh Species (OGL, directly usable), AU Victoria VBAFLORA25 (CC-BY 4.0), NL RWS VEGWAD (CC-0); SF Bay ISP partially verified; NZ BLOCKED.

## 4. Resource compliance

GPU 0 disabled; ≤3 GPUs policy respected (single GPU 4 used for all deep training, shared with a resident llama-server; checked idle before each launch); resumable checkpoints; no re-download of existing weights; no overwriting of historical run dirs; storage used ≈ run dirs only. No new external spend, no permissions changes, no Reserve unsealing.

## 5. Deliverable index (mandate's 18 items)

| # | Deliverable | Status / path |
|---|---|---|
| 1 | V022_PROTOCOL_ACTIVATION_RECORD.md | DONE — docs/roadmap/ |
| 2 | BENCHMARK_V1_READINESS_REPORT.md | DONE — benchmarks/spartinashift/v1_benchmark/ |
| 3 | LABEL_USAGE_POLICY_V1.md | DONE — docs/data/ |
| 4 | BENCHMARK_V1_DATASET_CARD.md | DONE (+§7 addendum) |
| 5 | BENCHMARK_V1_SUPPORT_MATRIX.csv | DONE |
| 6 | Training code & configs | DONE — benchmarks/spartinashift/v1_benchmark/ (train.py, train_classical.py, dataset.py, tasks.py, features.py, evaluate.py, models.py, configs/, run_*.sh) |
| 7 | Smoke test report | DONE — SMOKE_TEST_REPORT.json (5/5×8, re-passed after changes) |
| 8 | BASELINE_RESULTS.csv | DONE — 84 rows (43 real runs) |
| 9 | PER_REGION_RESULTS.csv | DONE — 109 rows |
| 10 | PER_SENSOR_RESULTS.csv | DONE — 42 rows |
| 11 | PER_YEAR_RESULTS.csv | DONE — 42 rows |
| 12 | FOUNDATION_MODEL_COMPATIBILITY_MATRIX.csv | DONE — docs/models/ |
| 13 | FOUNDATION_MODEL_RESULTS.csv | DONE (honest NOT_RUN/NOT_SUPPORTED) — docs/models/ |
| 14 | FAILURE_CASE_REGISTRY.csv | DONE — 64 rows |
| 15 | SPARTINAFM_GAP_ANALYSIS.md | DONE — docs/research/ (verdict AMBIGUOUS→Owner) |
| 16 | REGIONAL_ATLAS_PILOT_REPORT.md | DONE — benchmarks/spartinashift/v1_benchmark/ |
| 17 | Scientific maps + prediction GeoTIFFs | DONE — work/atlas_pilot/ + work/experiments/*/predictions/ |
| 18 | MASTER_EXECUTION_STATUS.md | THIS FILE |

NOT_RUN / BLOCKED register (no estimates filled): E07–E09 adapters & probes; Track G controlled dropout; Track F n≥4; Track H (BLOCKED); GOLD validation (BLOCKED, GOLD=0); Track D deep (NOT_SUPPORTED); CY_L8 GEODATA test-side evaluation (no evaluable support pixels).

## 6. Key commits

- `03ee08b` FM compatibility verification (web-verified)
- `7f10915` global transfer data inventory V2
- `763da95` Tracks B/C/D/E/F execution + Atlas pilot + gap analysis (this phase core)
- (final) results aggregation fix + registry + MASTER status (this commit)

PR #22 remains OPEN. No paper submission, no national export, Reserve untouched.

---

# PHASE II — RESEARCH EXECUTION PHASE II (LIVE STATUS)

Date: 2026-11-30. Branch `reboot/spartina-earth-m2-7-repair` (PR #22 OPEN). Phase I artifacts untouched; Phase II outputs in `benchmarks/spartinashift/v1_benchmark/phase2/` + `work/experiments_phase2/`.

## Completed (evidence on disk, rerunnable scripts)

| Work | Verdict | Artifacts |
|---|---|---|
| P0-A Phase I integrity audit (Owner Q1–Q8) | PASS — 19/19 deep ckpts real; 84/84 run-splits independently recomputed; no pre-fix L8 runs; no old/new prediction mixing; 3 pre-freeze RF runs byte-equivalent | `PHASE_I_RESULT_INTEGRITY_AUDIT.md`, `PHASE_I_RUN_INTEGRITY.csv`, `PHASE_I_INDEPENDENT_RECOMPUTE.csv` |
| H-DATA-01..05, H-EVAL-01 | Misalignment/schema/evaluation ruled out; label semantics matrix (145 rows): only 10/29 dev cells have any CMSA positives; val cell R00198 = 0 positives in every source; test = 120 positive px total | `LABEL_SEMANTICS_MATRIX.csv`, `SPATIAL_ALIGNMENT_CHECK.json`, `SPECTRAL_SCHEMA_VERIFICATION.md` |
| H-DATA-03/04 | L0→L4 pooled positive retention 76.5%; 40/61 observations have ZERO positives; pooled train positive rate 0.249% | `POSITIVE_PIXEL_RETENTION.csv`, `TRAINING_BATCH_DISTRIBUTION.csv` |
| H-EVAL-01 | Independent evaluator reproduces Phase I TP/FP/FN/TN exactly (36/39; 3 TN-only deltas benign); Track A test pixel-pooled IoU 6.6e-05 is a real measurement | `INDEPENDENT_METRIC_VERIFICATION.md` |
| ROOT CAUSE | Near-zero IoU = RC-1 structural test-support collapse (2/3 test cells zero positives) + RC-2 positive starvation (0.249%) + RC-3 in-domain imbalance learning failure; domain shift NOT the default explanation | `ZERO_IOU_ROOT_CAUSE_REPORT.md` |
| R00 oracle / R01 single-obs overfit / R06 spectral separability | oracle IoU=1 on positive obs; single obs overfit to IoU 0.897 (pipeline learns); held-out AP=0.065 (base rate 3.1%), AUC=0.629, NDVI shift 1.17 — signal real but weak | `work/experiments_phase2/R00..R06/` |
| P2-B label disagreement | Cross-source Jaccard 0.27–0.29 vs CMSA self-drift 0.714; Atlas Hainan "disagreement" is label-source disagreement | `LABEL_DISAGREEMENT_REPORT.md` |
| P2-A GOLD | 30/30 old candidates conflicted (17 dev + 13 Reserve); 30 new candidates selected (min 4.9 km from any panel footprint); promotion gate unchanged | `GOLD_SPATIAL_CONFLICT_AUDIT.md`, `GOLD_NEW_CANDIDATE_REGISTRY.csv`, `GOLD_ACQUISITION_FEASIBILITY.md` |

## In flight → COMPLETED (Phase II full execution)

- **R-series complete** (12 runs): oracle 1.0; single-obs overfit 0.897; single-cell 0.94; multi-cell in-pool ~0.52, holdout positive cells 0.0004–0.019 → `CONTROLLED_LEARNING_RESULTS.csv`
- **FM01 AnySat complete** (official torch.hub, MIT): probe recall up to 83% on the positive val cell, but probe IoU ≤ 0.032 / AP ≈ base rate; seg heads collapsed → `FOUNDATION_MODEL_RESULTS.csv`, `FOUNDATION_MODEL_COMPATIBILITY_MATRIX.csv` (Prithvi Landsat-path FULL-compat recorded for next step; SatMAE lowest fit)
- **P1-A ablations complete** (12 runs, dev-only): weighted BCE necessary (unweighted collapses); balanced sampling + bce_w → val positive-cell IoU **0.190** (Phase I ~0.05); SegFormer-B0 0.146; PR-AUC ~0.22–0.24 ceiling → `BASELINE_RECOVERY_RESULTS.csv`
- **P2 complete**: label disagreement (cross-source Jaccard 0.27–0.29), GOLD audit (30/30 conflicted; 30 new candidates ≥4.9 km from panel), 4 diagnostic maps + 6 alignment maps
- **P3 complete**: `SPARTINAFM_GAP_ANALYSIS_V2.md` — **decision C (INSUFFICIENT_TRAINING_SUPPORT) + B co-limiter; E NOT met; SpartinaFM 架构立项不启动**; `PHASE_II_FINAL_SCIENTIFIC_REPORT.md` finalized

## Next-phase recommendations (evidence-bound)

1. Label support expansion via GOLD new candidates (independent evidence, no purchase) — the identifiable bottleneck.
2. FM02 Prithvi-EO-2.0 on the Landsat 6-band path (full schema match) once support expands.
3. Re-run gap analysis after ≥30 positive-bearing dev cells exist; only then revisit option E.
4. Any future confirmatory evaluation requires a new sealed split (Owner approval).
