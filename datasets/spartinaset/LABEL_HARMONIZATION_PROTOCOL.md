# LABEL HARMONIZATION PROTOCOL (Phase III P0)

Date: 2026-11-30. Tooling: `benchmarks/spartinashift/v1_benchmark/phase3_label_agreement.py` (metrics), `scripts/data/spartinaset/build_label_source_registry.py` (source registry). Evidence: `phase2/LABEL_AGREEMENT_GEODATA/` (per-pair CSVs, `AGGREGATE.json`, patch-size bins), `datasets/spartinaset/LABEL_SOURCE_REGISTRY.csv`.

## 1. Purpose and principles

Phase II showed cross-source Jaccard 0.27–0.29 and identified that which source "wins" changes label-support conclusions. This protocol governs how reference products may be compared, combined, and used for supervision. No reference product is treated as ground truth anywhere.

## 2. Source registry (deliverable: LABEL_SOURCE_REGISTRY.csv)

10 audited source rows (GEODATA 1990/2000/2015/2020-declared, CMSA 2017–2021, CM-SSM 2020) with original publication, DOI, official download location, license + license gate, spatial resolution, mapping methodology, species definition (Spartina alterniflora only for all three families), reference year, positive/negative/NoData semantics, known limitations, validation methodology, usage class (SILVER-SUPERVISED vs EXTERNAL_REFERENCE_ONLY vs NOT_ACQUIRED), and per-row checksums. Key license gates carried from `LABEL_USAGE_POLICY_V1.md`: CM-SSM = EXTERNAL_REFERENCE_ONLY (Zenodo/NESDC license conflict); CMSA national = purpose-registered download required (local copy is a Taizhou demo subset only); GEODATA = portal terms, read-only strata use established.

## 3. Harmonization gates (a comparison is valid only if ALL pass)

| Gate | Control used in this study |
|---|---|
| Geographic extent | common valid domain = pixels where BOTH sources define a valid binary value, on the frozen 30 m analysis grid (alignment independently verified in Phase II P0) |
| Acquisition/reference year | cross-source comparisons restricted to same-year pairs; year-mismatched pairs (GEODATA_2015 vs CMSA_2020) computed but flagged `YEAR_MISMATCHED` and excluded from any agreement claim |
| Species definition | recorded per source (all S. alterniflora); definitional differences documented, NOT harmonized away; within-source drift pairs hold definition fixed (see §5c) |
| Valid label coverage | mixed/unknown pixels excluded from the pair's denominator; per-pair domain sizes reported (6 of 29 cells drop out of GEODATA pairs — all-unknown there) |
| Common analysis grid | all supports read on the frozen cell-local 30 m grid via `dataset.read_label_on_grid` + frozen `binary_label` semantics |

Native-resolution comparisons: per-cell supports are the frozen 30 m reduction; native positive areas are recorded per source in `benchmark_v1_label_supports_v1.csv` (e.g. CM-SSM native polygon areas) and are reported separately in `SPATIAL_SUPPORT_REPORT`; no agreement metric below mixes native and reduced supports.

## 4. Metrics (all computed on the common domain)

Jaccard, **Dice** (2TP/(2TP+FP+FN)), precision, recall, specificity, NPV, Fleiss positive agreement (= Dice) and negative agreement (2TN/(2TN+FP+FN)), boundary disagreement (fraction of disagreement px within 1 px of either positive boundary), area disagreement ratio (|A−B|/(A+B)), patch-size-dependent disagreement (source-A patch bins <10 / 10-100 / 100-1000 / >1000 px), and provincial (regional) disagreement.

## 5. Results (29 development cells; Reserve never read)

| Pair | Class | cells w/ pos | Jaccard | Dice | Precision | Recall | Boundary frac | Area dis. |
|---|---|---|---|---|---|---|---|---|
| CMSA_2020 vs GEODATA_2020 | same-yr cross | 12 | 0.287 | 0.446 | 0.302 | 0.502 | 0.52 | 0.27 |
| CMSA_2020 vs CM-SSM_2020 | same-yr cross | 13 | 0.274 | 0.430 | 0.697 | 0.619 | 0.41 | 0.22 |
| GEODATA_2020 vs CM-SSM_2020 | same-yr cross | 13 | **0.126** | 0.224 | 0.447 | 0.283 | 0.57 | 0.34 |
| GEODATA_2015 vs CM-SSM_2020 | year-mismatch* | 12 | 0.152 | 0.264 | 0.503 | 0.389 | 0.52 | 0.30 |
| GEODATA_2015 vs CMSA_2020 | year-mismatch* | 11 | 0.336 | 0.502 | 0.572 | 0.547 | 0.48 | 0.23 |
| CMSA_2020 vs CMSA_2021 | within-source drift | 12 | 0.714 | 0.833 | 0.701 | 0.797 | 0.41 | 0.13 |
| GEODATA_2015 vs GEODATA_2020 | within-source drift | 11 | 0.275 | 0.432 | 0.329 | 0.409 | 0.50 | 0.17 |

\* reported for completeness; **never** cited as agreement evidence.

(a) **Same year does not imply agreement**: the worst same-year pair (GEODATA_2020 vs CM-SSM_2020, J=0.126) is worse than the year-mismatched GEODATA_2015 vs CMSA_2020 (J=0.336). Method/definition differences dominate temporal differences.
(b) **Asymmetry**: CMSA_2020 vs GEODATA_2020 has precision 0.302 vs recall 0.502 — GEODATA-2020 positives are largely NOT in CMSA; agreement is directional, not symmetric. Any "consensus" built by intersection silently picks GEODATA's geometry; union silently picks CMSA's.
(c) **Within-source drift pins the species-definition bound**: GEODATA 2015 vs 2020 (definition fixed, method fixed, only year changes) still disagrees at J=0.275 — definitional differences between families cannot alone explain cross-family disagreement magnitude, but the GEODATA self-drift is itself a data-quality warning for using GEODATA as a temporal reference.
(d) **Patch-size dependence**: for CMSA_2020 vs GEODATA_2020, disagreement fraction falls from 0.91 (<10 px patches) to 0.57 (>1000 px) — small patches are essentially uncontested noise between sources; supervision on small patches must be treated as soft/uncertain.
(e) **Negative agreement is uniformly high (specificity ≥ 0.998)** because the domain is dominated by shared background; agreement statistics must always be reported jointly with positive support counts, never alone.

## 6. Multi-source label representation (supervision contract)

Five separate masks are maintained per spatial unit (never collapsed by default):

1. `pos_source_<name>` — source-specific positive
2. `neg_source_<name>` — source-specific negative (only where the source defines background semantics: CMSA/CM-SSM finite fraction≤0; GEODATA occ==3)
3. `unknown` — not-finite, nodata, gridcode-0, or no-polygon-for-positive-only-sources
4. `agreement` — sources agree on positive OR negative **within the same-year, definition-compatible pair set only**
5. `disagreement` — same-year, definition-compatible sources disagree

Multi-source agreement is **not** automatically GOLD: the Atlas Hainan case (GEODATA-positive / CMSA-zero) shows one source can be simply absent from a region. Agreement-as-GOLD requires an explicit compatibility gate (same year + compatible species definition + both sources defining valid labels in that cell).

## 7. Disagreement-masked supervision & coverage accounting (L01–L06 hook)

The L01–L06 experiments (LABEL_LEARNING_RESULTS.csv, Phase III) use matched spatial splits and must report, for every run: the fraction of training pixels entering the loss, the disagreement-masked-out fraction, and per-source-positive support. Excluding disagreement pixels shrinks positive training support (measured: 10 274 disagreement px vs 9 595 CMSA_2020 positives in the same 29 cells — masking disagreement can remove the majority of positive supervision on affected cells); this coverage cost is reported alongside any performance change. Difficult evaluation pixels are never discarded to improve reported performance.
