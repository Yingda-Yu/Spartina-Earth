# SPARTINASET STORAGE BUDGET

Date: 2026-11-30. Caps per Phase III mandate: pilot ≤100 spatial units, ≤500 observation products, ≤100 GB estimated landed storage; no nationwide bulk export.

## 1. Current landed footprint (existing, no new download)

| Item | Size | Location |
|---|---|---|
| v0.2 EO products (722 panel + 35 repair obs; sr+qapixel+valid) | 7.6 GB | `work/issue21/export/products` (1,607 tifs) |
| Label supports (29 dev cells × 10 sources, 319 supports) | 5.5 MB | `work/issue21/labels_v1` |
| GEODATA-SPARTINA-2015 national raster (pre-existing local copy, read-only) | 6.1 GB | `old datasets/30mSpartinaChina/…2015…/…tif` |
| CM-SSM-2020 verified archive (pre-existing) | 77 MB zip / ~250 MB extracted | `old datasets/30mSpartinaChina/2020/CM-SSM` |
| Foundation-model checkpoints (AnySat official + torch hub misc) | ≈0.6 GB | `~/.cache/torch/hub/checkpoints` |
| Experiment checkpoints (Phase I+II, 69 runs) | ≈4 GB (est. deep ckpts) | `work/experiments*` |

## 2. Pilot budget (prepared, pending Owner approval)

| Item | Estimate |
|---|---|
| 498 observation products × 10.8 MB (S2 sr+qa+valid, S1 sr+qa+valid) | ≈5.3 GB |
| Label supports for 83 units (83 × 10 sources × ~17 KB) | <0.02 GB |
| QA + manifests + logs | <0.2 GB |
| **Pilot total** | **≈5.5–7 GB** (94% headroom under 100 GB cap) |

## 3. Projected full-development-acquisition envelope (Stage D, NOT scheduled)

500-unit shortlist × 6 products ≈ 3,000 products ≈ 32 GB — exceeds the 500-product pilot cap by design and is therefore **not part of the pilot**; it proceeds only after pilot QA and an explicit resource review, and its storage projection is recorded here solely for that review.

## 4. Enforcement rules

- Export job checks remaining budget before each batch submission; stops at any cap breach (units, products, GB).
- Checkpoints reused; no re-download of existing weights or EO products.
- Registry/manifest growth (CSV/JSON) is negligible (<10 MB).
