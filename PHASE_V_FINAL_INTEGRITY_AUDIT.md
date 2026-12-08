# PHASE V FINAL INTEGRITY AUDIT (2026-12-08, Phase VI P0)

Branch `reboot/spartina-earth-m2-7-repair`, audited at HEAD `f1cb782` (Phase V COMPLETE chain). Historical logs and artifacts NOT modified. All checks below were executed live against the repository state; nothing restarted.

## 1. Run accounting — "289 vs ~291" RESOLVED EXACTLY

Total run dirs with metrics.json across the five experiment roots: **291**.
- P1 B-scaling (`work/experiments_phase3/b_scaling_v3/`): **180/180 completed, 0 failed** (PROGRESS.json; results CSV 180 rows).
- P2 geographic diversity (`work/experiments_phase3/p2_geographic_diversity/`): **90/90 completed, 0 failed**.
- P3 foundation models (`work/experiments_phase3/p3_foundation_models/`): **8 FM runs** (scratch baselines REUSED from P1, not retrained).
- P4 SpartinaShift V2 (`work/experiments_phase3/p4_spartinashift_v2/`): **10 dirs = 8 new training runs** (T02×3, T03×3, T06×2: fusion + S2-only; epochs 40 each) **+ 2 inference-only runs** (T04 cross-year label-free, wall 310 s; T07 modality-drop, wall 30.5 s — no training).
- P5 multi-source (`work/experiments_phase3/p5_multisource/`): **3 new training runs** (A3 observation-heads s42/s17, A4 pw-recalibrated s42); A1/A2 anchors REUSED from P1 (checksum-reverified, not retrained).

**The reconciliation**: 289 NEWLY TRAINED runs (180+90+8+8+3) + 2 inference-only evaluations = 291 artifact dirs. The P8 report's per-phase arm phrasing ("180+90+8+8+5") counted P5's 5 arms, 2 of which were reused — i.e. the 2-run delta is a counting-convention difference between arms-referenced and runs-executed, now stated exactly. No missing runs, no phantom runs.

Quarantined/superseded (never counted, preserved in place): P1 134 `*.incomplete-*` + 3 `*.smoke-2epoch-quarantined`; P5 1 orphaned + 2 stale dirs (quarantined by the P5 scheduler).

## 2. Checkpoint and prediction completeness

Across all 291 verified dirs: **199/199 expected checkpoints present** (135 P1 deep + 45 P2 U-Net + 8 P3 + 8 P4 training + 3 P5; the 45 P1 RF runs and 2 P4 inference-only dirs correctly have none) and **290/291 with non-empty predictions/** (the single exception is the documented `B_rf_k5_clu_s42_20261207` provenance gap: train.log missing, metrics/predictions/config complete, status OK — recorded honestly in P1, not retrained per no-duplicate-training rule).

## 3. Claim-to-evidence traceability — 40/40 PASS

`SCIENTIFIC_CLAIM_REGISTRY.csv`: 40 claims × 8 columns. 77 file references extracted from all rows; every reference resolves to an existing repository file (basename-level lookup; 0 unresolved). Status labels (SUPPORTED/DIRECTIONAL/NOT_DISTINGUISHABLE/DATA_BOUND/NOT_RUN/REJECTED) present on all rows.

## 4. GPU 0 usage audit — NO POLICY VIOLATION; labeling convention identified

Owner's question: "135 historical deep runs recorded on cuda:0 — authorization or configuration discrepancy?"

**Finding: configuration/labeling convention, not unauthorized GPU 0 use.** Evidence chain (no logs modified):

1. Scheduler-level physical-GPU records (PROGRESS.json `runs[rid].gpu`, written by the parent scheduler at launch):
   - P1 B-scaling: GPU 1→48, GPU 2→43, GPU 3→44, cpu→44, None→1 (the log-gap run)
   - P2: GPU 1→23, GPU 2→22, cpu→45
   - P3: GPU 1→6, GPU 2→2
   - P4: GPU 1→1, cpu→8, None→6 (inference/scheduler records)
   - P5: GPU 1→3
   - **Physical GPU 0 appears ZERO times across all scheduler records.**
2. Mechanism (`scripts/benchmarks/spartinashift/run_phase5_b_scaling.py`): the parent launches every GPU child with `env["CUDA_VISIBLE_DEVICES"] = cuda` (line 1142), where `cuda` is a physical id from the authorized set (default `--gpus 1,2,3`; GPU 0/7 forbidden in the runner's own header). Inside the child, `DEVICE = "cuda:0"` (line 130) is PyTorch's **renumbered first-visible device** — the alias of physical GPU 1/2/3, not physical GPU 0.
3. Applicable policy at execution time: Phase V P9 standing rule — GPU 0 forbidden, ≤3 GPUs (1/2/3), GPU 7 shared/heavy avoid. All scheduler records are consistent with this policy.
4. Verdict: the "cuda:0" strings in 192 metrics.json files are a device-string indexing artifact of `CUDA_VISIBLE_DEVICES` renumbering. **No authorization discrepancy, no configuration error with data impact.** Historical logs left untouched; future Phase VI experiments enforce GPU 0 prohibition at the scheduler level (CUDA_VISIBLE_DEVICES only ever set to non-zero physical ids; explicit assertion added in Phase VI runners).

## 5. Phase VI enforcement

- GPU 0 prohibited for every Phase VI experiment (scheduler-level assertion, not convention).
- ≤3 authorized GPUs; shared-server check before every launch; foreign workloads never displaced.
- Reserve sealed; 26-unit stage_d_eval cohort remains unread until the Owner approves the pre-registered confirmatory protocol.
- No historical artifact overwrite; no duplicate training; no QA relaxation.
