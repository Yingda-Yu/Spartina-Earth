# LABEL_USAGE_POLICY_V1

Version: v1.0. Date: 2026-11-28. Authorized by Owner command "SPARTINA
EARTH — RESEARCH EXECUTION PHASE I", section "P0 — Resolve label
governance conflict". This is a NEW versioned policy file; it does not
modify, overwrite, or re-label any frozen historical protocol or artifact
(v0.2 QA contract, V022 artifacts, panel label families all preserved).

## 1. Conflict resolved

Historical documents disagreed on SILVER usage:
- SPARTINA_GOLDSET_PROTOCOL.md / GOLDSET_ACQUISITION_PLAN.md: SILVER is
  agreement evidence, never accuracy; GOLD is the only independent truth.
- BENCHMARK_NEXT_STAGE_PLAN.md: conventional ladder must run on landed
  data now (which is SILVER-supervised).

Resolution (Owner authorization): an explicit, separate
**SILVER-supervised research track** is permitted, with the three-tier
result taxonomy below. Every published number must state its tier.

## 2. Three result classes (mandatory labeling)

| Class | Definition | Permitted claims |
|---|---|---|
| 1. SILVER-SUPERVISED | Model trained on SILVER labels; evaluated on spatially held-out SILVER test cells | "agreement with SILVER reference on held-out cells" — NEVER "accuracy" |
| 2. REFERENCE-PRODUCT AGREEMENT | Cross-source comparison between SILVER products (GEODATA vs CMSA vs CM-SSM) on shared cells | "inter-product agreement/difference"; usable to bound SILVER quality, never as ground truth |
| 3. INDEPENDENT GOLD VALIDATION | Evaluation against GOLD labels (field/UAV/expert evidence chain) | the only class that supports accuracy claims |

Current state: Class 3 = **BLOCKED, GOLD = 0**. Any accuracy language
used while Class 3 is empty is a policy violation.

## 3. Permitted uses of SILVER

- Training supervision with license explicitly permitting research/training use.
- Consistency evaluation on spatially isolated SILVER reference products.
- Studying differences between SILVER sources (Class 2 results).
- Self-supervised pretraining on real UNLABELED data.

## 4. Prohibited (hard rules)

1. No automatic SILVER→GOLD promotion (SPARTINA_GOLDSET_PROTOCOL §5
   human-executed protocol only).
2. Never calling SILVER agreement independent accuracy.
3. No test-region cells of the same reference product in training
   (spatial isolation per split manifest is mandatory and audited).
4. No training on data whose license is unknown or disallows training.
5. No use of model predictions as independent truth (including for
   Atlas claims or recurrence confirmation).

## 5. License gate (added requirement)

Before a label family enters training, its license status must be
recorded in the label manifest: `license_id`, `license_ref`,
`training_use_permitted ∈ {yes, no, unknown}`. Families with `unknown`
or `no` are excluded from training (may still be used for Class 2
agreement analysis if the license permits analysis). This gate is
enforced in the dataset freeze (P0-3) — any family not passing the gate
is marked TRAINING_BLOCKED in the support matrix.

## 6. Interaction with splits and Reserve

- Spatial isolation rules unchanged (SPLIT_DESIGN_AND_LEAKAGE_AUDIT.md).
- 24-cell sealed Reserve: labels unread, excluded from all roles, no
  model selection contact.
- GOLD sites (when they materialize) inherit cell-level isolation and
  are reported as Class 3 separately from Class 1 numbers.

## 7. Enforcement

- Dataset freeze script refuses label families without a recorded license gate.
- Run manifests record `result_class` per experiment; results CSVs carry
  a `result_class` column.
- Failure analysis and Atlas pilots using SILVER-trained models must
  present outputs as Class 1/2 evidence with uncertainty, never as
  authoritative presence/absence.
