# Small-Patch Resolution Analysis (Phase V P3, research Q3)

Generated 2026-12-08T00:46:52.869384+00:00. Real measurements: connected components (8-connectivity) of positive S. alterniflora label regions on the 30 m analysis grid, over the actual P3 training items (k=100 cluster-stratified s42 selection, 249 items) and the 16 frozen holdout cells. Source: `work/experiments_phase3/p3_foundation_models/small_patch_stats.json`.

## Token footprints

- **prithvi_eo_2_0_300m**: 16 px x 30 m = 480 m token side (23.04 ha). Prithvi token decisions are upsampled x16 bilinear to the 30 m grid in the P3 harness; any positive region smaller than one token cannot occupy a distinct prediction token
- **anysat_base**: 1 px x 30 m = 30 m token side (0.09 ha). patch_size=30 m maps one token to one 30 m analysis pixel (D2 audit convention)

## Training items (k=100_s42)

- components: 5575 over 89 positive-bearing items; positive px: 444,626
- patch area (ha): p50 0.27, p90 5.544, p95 16.11, max 2346.39
- fraction of components smaller than one Prithvi token (<256 px / 23.04 ha): 96.5%
- fraction of POSITIVE PIXELS living in components smaller than one Prithvi token: 19.2%

## Frozen holdout 16 cells

- components: 734 over 16 positive-bearing items; positive px: 51,109
- patch area (ha): p50 0.27, p90 3.276, p95 10.773, max 1269.81
- fraction of components smaller than one Prithvi token (<256 px / 23.04 ha): 96.6%
- fraction of POSITIVE PIXELS living in components smaller than one Prithvi token: 14.9%

## Implications

1. Prithvi token decisions (480 m footprint, upsampled x16) cannot resolve the 96% of training patches and the 19% of positive pixels that live below one token; these pixels are predicted only as mixtures of token-level probabilities. Any Prithvi IoU deficit on small marsh patches is therefore an ARCHITECTURAL resolution limit, not a pretraining-quality deficit.
2. AnySat's 30 m token grid (patch_size=30 m) matches the analysis pixel exactly: no token-resolution ceiling applies; its deficits are attributable to the degraded 4/10-band S2 input and single-date usage instead.
3. Median patches on the holdout are 0.27 ha (p90 3.276 ha) — for 10 m-class monitoring products, patch-based ViT backbones need token sides well below 480 m (e.g. patch 4-8 px at 30 m or native 10 m tokens).
