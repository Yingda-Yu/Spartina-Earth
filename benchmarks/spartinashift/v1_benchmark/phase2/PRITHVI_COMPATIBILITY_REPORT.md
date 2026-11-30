# PRITHVI-EO-2.0-300M COMPATIBILITY REPORT (FM02-A/B)

Date: 2026-11-30. Evidence: `work/experiments_phase3/FM02_prithvi/evidence/FM02AB_compatibility_verification.json`. Script: `benchmarks/spartinashift/v1_benchmark/phase3_fm02_prithvi.py`. Status: **FM02-A COMPATIBLE (with documented band-schema caveat) · FM02-B PASS · FM02-C READY (GPU-bound, queued after FM01 rerun)**.

## 1. FM02-A — mandated compatibility checklist

| Check | Result | Evidence |
|---|---|---|
| Official variant & checkpoint | `ibm-nasa-geospatial/Prithvi-EO-2.0-300M`, `Prithvi_EO_V2_300M.pt`, 1,326,658,396 B, **sha256 `faab2c8b776f0723f93431747603a7ec586a54fc45473613b4322c29752486e7`** | HF snapshot 9eb1b110; downloaded via `huggingface_hub` (no new spend) |
| License | Apache-2.0 (repo) + IBM/NASA model license on weights; research use permitted | HF model card |
| Exact state-dict load | **load_exact=True** (0 missing / 0 unexpected keys, strict-load verified in a separate probe); 330,419,712 params; depth 24 × embed 1024 × heads 16 | `load_state_dict(sd, strict=True)` in probe |
| Pretraining domain | HLS L30 (Landsat), 30 m, 6 bands `B02..B07` = blue/green/red/NIR/SWIR-1/SWIR-2, DN scale ÷10⁴ | config `pretrained_cfg.bands`, mean [1087,1342,1433,2734,1958,1363] |
| **Six-band identity vs our data** | **Our landed L8 SR files carry all 7 SR bands (SR_B1..SR_B7).** The FM02 path maps HLS B02..B07 → SR_B2..SR_B7 **exactly** (blue/green/red/NIR/SWIR-1/SWIR-2, native 30 m, same ×10⁴ reflectance scale). The frozen benchmark's 6-band schema (SR_B1..B5,B7) **dropped SWIR-1** — so the Phase II note "schema matches exactly" was wrong for the *frozen schema* and is corrected here: exact HLS identity holds only on the **landed-bytes path**, outside the frozen schema (documented; benchmark tracks are unaffected) | landed product band list in evidence JSON |
| Reflectance scale | Our SR tifs store reflectance in [0,1.4]; multiplied by 10⁴ to HLS DN scale → per-band p50 [336, 529, 422, 2250, 1259, 581] — inside Prithvi's HLS prior range | `input_example.per_band_p50` |
| Normalization | Official per-band mean/std from config applied on channel axis (a first run accidentally broadcast the channel stats over a replicated temporal axis — detected via token-count anomaly 2905 = 1+6×484 and corrected to (1,6,1,1,1)) | script + evidence JSON |
| Patch size | 16 × 16 px (temporal patch 1); 352×352 input → 22×22 = 484 spatial tokens + 1 CLS = **485 tokens**, interpolated pos-embed verified | probe: `patch_embed` [1,484,1024], latent [1,485,1024] |
| Temporal input | `num_frames=4` pretrained; T=1 input accepted (pos-embed interpolation), 6 identical frames would be a silent input bug — guarded by the token-count check above | config `num_frames=4` |
| Positional encoding | spatial sincos only (`coords_encoding=[]`, no temporal/location encoders active) | config |
| Missing observations | single-date T=1 — no temporal imputation needed for this variant; the 600M-temporal variant is NOT used | config |

## 2. FM02-B — real-data forward checks (PASS)

On real landed L8-2020 observation `V02_R00292-C00144_L8_2020_L_sr_20201111_v02r1` (sha256 `bea860d1…`):

- latent `[1, 485, 1024]`, all finite;
- latent std 0.858; mean token-level std 0.317 (no representation collapse);
- inter-observation latent cosine 0.749 — different observations produce distinct representations;
- CPU runtime 2.1 s per 352² tile (GPU extraction ≪1 s expected).

## 3. FM02-C — controlled experiment plan (next, GPU-queued)

Same protocol as FM01 but on the Landsat cohort: frozen Prithvi features → linear probe + segmentation head, task `ID_L8_GEODATA_2015to2020`-equivalent (GEODATA-2015/2020 supports on dev cells), threshold selection on dev-val only, results into `PRITHVI_EXPERIMENT_RESULTS.csv`. This is the pre-registered "cheap discriminator" for the SpartinaFM gap analysis: whether a harmonized-Landsat FM closes part of the cross-cell gap that AnySat could not. Also runs the direct comparison vs the scratch U-Net baseline (Phase II best) on identical splits.

## 4. Honest limitations recorded up front

1. Input path is outside the frozen benchmark band schema (SWIR-1 present) — FM02 numbers are comparable to FM01 (which also used full native band sets per modality) but NOT to the frozen-schema Track D numbers.
2. Prithvi pretraining is global HLS; our SR comes from Landsat Collection-2 Level-2 surface reflectance (not HLS) — seasonal/processing differences exist (Phase I L8 harmonization addendum).
3. Tile-edge effects: 352² tiles on a 333×333 cell window (padded from 333 → 352 with zeros at the bottom/right edge); documented as eval-frame convention.
