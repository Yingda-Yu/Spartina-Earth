# REGIONAL ADAPTATION DECISION — Phase IX

**Scope:** development-data evidence only; no consumed confirmation cohort,
Reserve or proposed-cohort labels. "Adaptation" below means model/data/routing
decisions for the next bounded experiment, not deployment authorization.

## 1. Decisions now active

1. **Do not launch another 93-run geographic matrix.** Phase VIII already
   covers LOPO/LOEO/N2S/S2N/few-shot; remaining questions are mechanisms and
   targeted contrasts, not more of the same.
2. **Use deterministic modality QA before region adaptation.** If SAR is
   invalid/missing/poorly registered, do not serve zeroed-SAR V7-B: select
   the dedicated optical expert or abstain. Region name alone is not a
   validated router.
3. **Do not claim few-shot adaptation works.** Evidence is mixed and the
   evaluation sets shrink with k. A corrected adaptation experiment must
   hold the evaluation units fixed across k and use independent adaptation
   support.
4. **Prioritize label-source/region deconfounding.** Because source family
   and region are nearly collinear, any apparent "southern environment
   effect" could be a reference-product semantics effect. New independent
   species evidence is the highest-value intervention.
5. **Test region-balanced sampling only as a small matched experiment.**
   Existing negative training-support association is not evidence that
   balancing helps; it is confounded by which region is held out.
6. **Allow simple seasonal pooling before temporal encoders.** C2 supports
   single-date vegetation separability but not seasonal-amplitude increment;
   T1 mean/max/late-summary is the next allowed low-complexity test, with
   ≥5 seeds if trainable.

## 2. Region-specific posture (descriptive, not causal)

| region/group | observed posture | decision |
|---|---|---|
| Shandong / Bohai | strongest LOPO response; high NDVI separability | use as a positive-control region for diagnostics, not as evidence that northern performance generalizes south |
| Fujian | relatively better southern LOPO (0.171), CMSA-heavy metadata | candidate for matched label-source/phenology study; do not infer causal reason |
| Guangdong / Guangxi | low LOPO IoU, low item support in GD; GX also low despite more support | priority for independent field/expert evidence and support/patch audit; no threshold-only rescue |
| Zhejiang | low-mid LOPO IoU despite large eval support | priority for label-source and observation-condition audit; "few positives" is not a sufficient explanation |
| Hebei / Tianjin | worst/near-zero LOPO; small support, geodata/CMSSM-heavy | include in label-ancestry analysis; do not attribute solely to south/north climate |
| N2S / S2N | both weak; U-Net better S2N | compare experts under identical QA; no directional transfer claim |
| LOEO segments | large seed variability; no unique southern worst | report cluster/seed uncertainty; do not rank estuaries definitively with n=2 seeds |

## 3. Required evaluation contract for any future adaptation test

- Fixed evaluation units across all k/adaptation levels; report excluded
  adaptation units separately and never remove difficult eval regions
  silently.
- Joint reporting of coverage, abstention rate, IoU/F1/precision/recall and
  positive prediction fraction per region; overall metric plus macro-region
  mean.
- Frozen threshold inherited from source val or fixed before evaluation;
  no sweep on transfer eval for model selection.
- Matched training support, observation pairs, label semantics and seeds;
- ecological cluster-level uncertainty, not item/pixel count as independent n.
- Record actual acquisition-date offsets and validity masks; synthetic
  missingness explicitly labelled.

## 4. Gates

- **Before any region-balanced retraining:** preregister sampling weights,
  fixed folds, primary endpoint and seed count; use the unified scheduler.
- **Before few-shot claims:** fixed eval set + ≥5 paired seeds + independent
  adaptation units; otherwise exploratory only.
- **Before deployment in a new region:** independent reference/species
  evaluation and an explicit abstention policy; current dev evidence is
  insufficient.
- **Before new EO acquisition:** reconcile cumulative budget (300 units /
  2,000 products / 100 GB maxima; no expansion without Owner approval) and
  tie acquisition to accepted ecological evidence.
