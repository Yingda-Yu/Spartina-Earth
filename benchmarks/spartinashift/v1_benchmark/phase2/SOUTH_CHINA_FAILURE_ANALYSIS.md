# SOUTH CHINA FAILURE ANALYSIS — Phase IX

**Method:** reuse of all 93 Phase VIII geographic runs and their saved
per-fold metrics; metadata joins to training-queue label support and
recovered acquisition dates. **No retraining, no new inference, no consumed
confirmation labels.** Associations below are descriptive across a small
number of folds; they are NOT causal mechanism estimates.

## 1. Failure geography must be defined precisely

- **Province folds (LOPO):** Guangdong 0.026, Guangxi 0.067, Zhejiang 0.082,
  Fujian 0.171 mean V7-B IoU. The worst two LOPO folds are actually Hebei
  0.001 and Guangdong 0.026; "southern failure" is real but not a clean
  north–south ordering: Shandong is best (0.271), while Tianjin 0.028 and
  Shanghai 0.064 are also weak.
- **Coastal-segment folds (LOEO):** SOUTH_CHINA_SEA 0.086, EAST_CHINA_SEA
  0.078, YELLOW_SEA 0.063, BOHAI_YELLOW_SEA 0.117 (V7-B means; seed
  variability is large). Segment-level results do not single out the south
  as uniquely worst.
- **Directional transfers:** N2S 0.057 (B) vs 0.024 (E); S2N 0.053 (B) vs
  0.089 (U-Net), so the reverse direction is not solved either.
- **Confirmatory context (published only):** South China Sea segment
  ~0.0003 and Guangdong ~0.0003 on the consumed cohort. Those are separate
  units and must not be pooled numerically with dev folds.

The defensible statement is **heterogeneous geographic transfer failure**,
with severe southern cases, not "the South fails because of one cause".

## 2. What the existing records actually support

### 2.1 Positive-support / dataset size: strong within LOPO, weak across fold types

Across nine LOPO folds, fold-mean IoU has rank correlation **0.85** with the
number of positive-bearing eval items and **0.85** with total eval items
(identical ordering in these data). Low-support Hebei (9 positive items),
Guangdong (18), Tianjin (15) perform worst; high-support Shandong (58)
performs best.

But across all regional folds (LOPO+LOEO+N2S+S2N) the correlation drops to
**0.286** for positive-bearing items and **0.236** for total items. Some
LOEO folds have 145–151 positive-bearing items and IoU only ~0.04–0.08.
Training-unit count is negatively associated with IoU within LOPO
(**−0.667**) and weakly negative overall (−0.246), largely because holding
out a large province leaves fewer training units while changing region mix.
Thus **"insufficient positive support" is at most a fold-level amplifier,
not a universal explanation and not a causal estimate.**

### 2.2 Threshold miscalibration: minor explanatory role

Best threshold in the exploratory 0.30–0.70 sweep improves LOPO fold IoU by
only modest amounts (overall 69-run median gain 0.0041). In the fold-level
association, gain vs IoU is +0.233 within LOPO and +0.268 overall: weaker
folds have somewhat more headroom, but re-thresholding does not restore
in-domain performance. The confirmatory 0.50 collapse remains a real
calibration warning for unseen geography, but threshold choice alone does
not explain transfer failure.

### 2.3 S1/S2 pairing offset: no detectable fold-level association

Recovered median S1−S2 offsets in eval cells show rank correlation **−0.067**
with LOPO IoU and **−0.025** overall. Offsets are ~2 days almost everywhere
(max ~7 d), so there is little cross-fold variation and little power. This
does **not** rule out pair-date effects within tiles or at phenological
transitions.

### 2.4 Reference-product ancestry is confounded with region

The queue's `defining_modern_sources` mix differs sharply by province:
Fujian/Zhejiang/Guangxi are CMSA-family dominated in the metadata;
Shandong/Hebei/Tianjin include `geodata-2015/2020` + `cmssm-2020`; Jiangsu
and Shanghai mix CMSSM/geodata/CMSA. Because source family and region are
nearly collinear, a reference-semantics explanation cannot be separated
from environmental domain shift with these folds. A filename/publisher
difference alone does not establish label independence.

### 2.5 Phenology and native resolution

Phase IX C2 (18 dev cells) finds late-season NDVI separability highest in
Bohai (0.965) and lower in East/South China Sea (0.696/0.686), but seasonal
amplitude is usually worse than the best single-date index. This supports
further testing of simple seasonal pooling, not a claim that phenology
caused the geographic gap. Native-resolution results show grid effects are
pipeline-dependent: native optical helps matched 4ch/A4 aggregate IoU,
native fusion hurts; neither supplies valid 10 m species-boundary evidence.

### 2.6 Mechanisms still DATA_BOUND

No local covariates were found for tidal stage/water level, cloud/shadow
history beyond QA, actual vegetation phenology at species level, soil/
salinity, or independent label-source accuracy. Therefore tidal/hydrological
and species-phenology causal hypotheses remain untested. Positive-pixel
support and patch geometry need pixel-level re-measurement by region before
a stronger claim; item counts are only a coarse proxy.

## 3. Intervention decisions

| intervention | decision from current evidence | rationale / required next test |
|---|---|---|
| Phenological features | **DIRECTIONAL — test simple T1 seasonal summaries** | single-date NDVI/EVI separation exists; amplitude alone did not add. Test mean/max/late-min pooling as extra channels under matched seeds before any temporal encoder. |
| Optical/fusion expert selection | **DIRECTIONAL — deterministic QA gate, not learned regional routing** | fusion wins overall but missing-SAR is catastrophic; no evidence that region alone is a reliable router. Use actual modality validity and abstention. |
| Region-balanced sampling | **NOT_TESTED as an intervention; composition signal is confounded** | Training-unit count associations do not estimate the effect of balancing. Requires a preregistered matched sampling experiment with equal support and identical eval folds; do not retrain the full matrix. |
| Few-shot regional adaptation | **MIXED / NOT_RELIABLE** | Only S2N-V7B improves at k=5; N2S does not; eval sets change with k. Any further test needs fixed evaluation units across k and independent adaptation support. |
| Quality-aware abstention | **SUPPORTED AS FAILSAFE, NOT AS ACCURACY GAIN** | Prevents serving broken missing-modality predictions; confidence-only selection did not give monotone risk-coverage. Report coverage jointly with regional IoU. |
| New independent ecological labels | **BINDING PRIORITY** | Without them, environmental vs reference-semantics confounding cannot be resolved and species accuracy remains unknown. |

See `REGIONAL_ADAPTATION_DECISION.md` for the operational decision rules.

## 4. Residual confounding and design requirements

Any future matched comparison must control: fold training support and
positive pixels, label-source family, observation tertile/date offset,
sensor validity, patch-size distribution, region, and threshold provenance.
A small number of independent ecological clusters limits power; unit/item
counts must not be presented as independent sample size. No causal claim is
licensed by the correlations above.

## 5. Artifacts

- `GEOGRAPHIC_GENERALIZATION_PHASE_IX_RESULTS.csv` — fold-level tidy
  covariates and means.
- `work/experiments_phase3/phase9/GEO_MECHANISM_SUMMARY.json` — rank
  associations and fold counts.
- `scripts/benchmarks/spartinashift/phase9_geo_mechanism.py` — reproducible
  metadata join (read-only).
- Source metrics: `V7_GEOGRAPHIC_GENERALIZATION_RESULTS.csv`; dates:
  `TEMPORAL_PROVENANCE_EXTENSION_V1.csv` / support V2.
