# FOUNDATION_MODEL_VERIFICATION_LOG — E07/E08/E09 web verification

Date of verification: **2026-11-28** (all fetches on this date unless noted).
Verifier: research agent (web-only; no code executed, no weights downloaded).
Scope: E07 Prithvi-EO-2.0, E08 SatMAE/SatMAE++, E09 AnySat — for the
Spartina alterniflora benchmark on coastal-China test cells
(L8/L7 SR 30 m 6 bands; S2 L2A 10 m B2/B3/B4/B8; S1 GRD dual-pol 10 m).

Status vocabulary: VERIFIED (observed on official page/source), ESTIMATE
(reasoned from parameter/token counts, not measured), UNVERIFIED (could
not be confirmed from official sources — do not treat as fact).

This log complements `FOUNDATION_MODEL_COMPATIBILITY_MATRIX.csv` (same
directory). Predicted rows in `FOUNDATION_MODEL_COMPARISON.md` §1 that
this verification **corrects**: Prithvi-EO-2.0 has **no S1 variant**
(published 2.0 family is HLS 6-band optical only); SatMAE++ is **not**
"Stanford" (authors: Mubashir Noman et al., repo `techmn/satmae_pp`,
Apache-2.0); AnySat weights live at HF `g-astruc/AnySat` under **MIT**.

---

## 1. Prithvi-EO-2.0 (E07)

### What was checked and found

| Item | Result | Status | Source (access 2026-11-28) |
|---|---|---|---|
| Paper | "Prithvi-EO-2.0: A Versatile Multi-Temporal Foundation Model for Earth Observation Applications", arXiv:2412.02732 (v2, 2025-02-03); IBM + NASA + Jülich Supercomputing Centre | VERIFIED | https://arxiv.org/abs/2412.02732 ; https://arxiv.org/html/2412.02732v2 |
| Official code | https://github.com/NASA-IMPACT/Prithvi-EO-2.0 (release details, examples, notebooks, MIT license); reference implementation in TerraTorch https://github.com/IBM/terratorch (`prithvi_eo_v2_*` backbones); older v1 finetuning repo https://github.com/NASA-IMPACT/hls-foundation-os | VERIFIED | GitHub API repo records + https://ibm.github.io/terratorch/stable/guide/prithvi_eo/ |
| Weights | HF `ibm-nasa-geospatial/Prithvi-EO-2.0-{tiny-TL,100M-TL,300M,300M-TL,600M,600M-TL}`; e.g. 300M-TL repo contains `Prithvi_EO_V2_300M_TL.pt`, `config.json`, `prithvi_mae.py`, `inference.py` (usedStorage ≈1.35 GB incl. example GeoTIFFs) | VERIFIED | https://huggingface.co/ibm-nasa-geospatial/Prithvi-EO-2.0-300M-TL and https://huggingface.co/api/models/ibm-nasa-geospatial/Prithvi-EO-2.0-300M-TL |
| Checksums | No `.md5`/`.sha256` files and no sha256 table on the model card; only the HF git commit sha (63adbd39c271da4c42f447e69b1a7c91a338cdc9). Download-time SHA-256 by us is mandatory (repo download policy §4). | VERIFIED (absence) | HF model repo files listing (API `siblings`) |
| License | HF license tag **apache-2.0** (weights); NASA-IMPACT/Prithvi-EO-2.0 GitHub repo **MIT**. Research + fine-tuning permitted. | VERIFIED | HF card; GitHub API license field |
| Pretraining data | 4.2M train + 46k val samples; NASA HLS V2 (Landsat 8/9 + Sentinel-2A/B harmonized SR) at 30 m; global sampling stratified by Copernicus LULC 100 m + RESOLVE ecoregions (846 ecoregions; 712 represented in ≥3 tiles; 68 excluded for size); 4-timestamp sequences, 1–6 month gaps, HLS 2014–2023; 256×256 patches; cloud/missing filters via Fmask; sea/desert downsampled; Greenland quality tiles dropped | VERIFIED | arXiv:2412.02732v2 §2 |
| China overlap | Global land-tile sampling ⇒ China land tiles very likely present. Tile-level presence in **coastal China test cells** is not documented in paper or card. | UNVERIFIED (probable overlap; audit Figure 2 tile list / pretraining dataset manifest if released) | arXiv:2412.02732v2 §2 |
| Input bands / order | 6 bands, fixed order **BLUE, GREEN, RED, NIR_NARROW, SWIR_1, SWIR_2** (`in_chans=6`); no S1 or S2-only variant published in the 2.0 family | VERIFIED | HF model card ("six bands in the following order"); TerraTorch `PRETRAINED_BANDS` |
| Normalization stats | `PRITHVI_V2_MEAN = [1087.0, 1342.0, 1433.0, 2734.0, 1958.0, 1363.0]`, `PRITHVI_V2_STD = [2248.0, 2179.0, 2178.0, 1850.0, 1242.0, 1049.0]` defined in IBM/terratorch `terratorch/models/backbones/prithvi_vit.py` (V1 values also present) | VERIFIED | https://raw.githubusercontent.com/IBM/terratorch/main/terratorch/models/backbones/prithvi_vit.py |
| Resolution / patching | 30 m native (HLS); pretraining samples 256×256 px, 4 frames; TerraTorch default `patch_size=[1,16,16]`, `img_size=224`, `num_frames=4` | VERIFIED | arXiv §2/§3; TerraTorch prithvi_vit.py |
| Temporal support | 3D patch + positional embeddings; `num_frames` parameter; `_tl` variants accept `temporal_coords` (year, day-of-year 0–364) and `location_coords` (lon/lat); metadata dropped in 10% of pretraining samples ⇒ robust to missing metadata | VERIFIED | HF card; TerraTorch Prithvi docs |
| SAR support | **None.** 2.0 family is HLS 6-band optical; no S1 input path in released checkpoints/docs. (Downstream "multi-modal" in paper = ecosystem regression tasks, not SAR inputs.) | VERIFIED (absence) | arXiv §2–§3; TerraTorch docs; HF card |
| VRAM @512×512 | No official number published anywhere checked. ESTIMATE: inference fp32, T=4, 512×512 → ~1024 spatial tokens/frame ≈ 4096 tokens ⇒ ~2.5–4 GB on RTX 3090; full fine-tune (batch ≤4) ~14–24 GB; 600M ≈ 2×. | ESTIMATE (measure at adapter time) | derived from TerraTorch config token counts |
| Checksums published | No | VERIFIED (absence) | HF API siblings list |

### Remains UNVERIFIED for E07
- Tile-level pretraining presence in coastal China (needs the released pretraining-dataset manifest, if any).
- Exact fine-tuning VRAM on our 24 GB RTX 3090 (estimate only).
- Per-file SHA-256 of `Prithvi_EO_V2_300M_TL.pt` (must be computed on download).

---

## 2. SatMAE / SatMAE++ (E08)

### What was checked and found

| Item | Result | Status | Source (access 2026-11-28) |
|---|---|---|---|
| Paper (SatMAE) | "SatMAE: Pre-training Transformers for Temporal and Multi-Spectral Satellite Imagery", NeurIPS 2022, arXiv:2207.08051, Stanford (Cong, Khanna, et al.) | VERIFIED | https://arxiv.org/abs/2207.08051 ; https://sustainlab-group.github.io/SatMAE/ |
| Paper (SatMAE++) | "Rethinking Transformers Pre-training for Multi-Spectral Satellite Imagery" (SatMAE++), CVPR 2024, arXiv:2403.05419, Noman et al. (not Stanford) | VERIFIED | https://arxiv.org/abs/2403.05419 |
| Official code | SatMAE: https://github.com/sustainlab-group/SatMAE ; SatMAE++: https://github.com/techmn/satmae_pp | VERIFIED | GitHub API repo records |
| Weights | SatMAE temporal/fMoW: Zenodo DOI 10.5281/zenodo.7369796 (record 7369797; fmow_pretrain.pth 4.0 GB, pretrain_fmow_temporal.pth 4.0 GB, finetunes 3.7 GB each); SatMAE multi-spectral: Zenodo DOI 10.5281/zenodo.7338613 (ViT-B/L pretrain+finetune, 10.0 GB); SatMAE++: HF `mubashir04/checkpoint_ViT-L_{pretrain,finetune}_fmow_sentinel` and `..._fmow_rgb` | VERIFIED | Zenodo records; HF model page; GitHub READMEs |
| Checksums | Zenodo publishes per-file **md5** (e.g. `pretrain-vit-large-e199.pth` md5 436bcd815194afdae38f3e023c74e9cd; `pretrain_fmow_temporal.pth` md5 4051f3f306be697e33faf0b999309546). HF SatMAE++ weights: no checksums published. | VERIFIED (Zenodo) / VERIFIED absence (HF) | Zenodo records 7338613, 7369797; HF page |
| License — **critical** | SatMAE code repo LICENSE = **CC BY-NC 4.0** (Attribution-NonCommercial). SatMAE++ code = **Apache-2.0** (GitHub API license field). SatMAE Zenodo 7338613 checkpoints = **CC BY 4.0**. | VERIFIED | https://raw.githubusercontent.com/sustainlab-group/SatMAE/main/LICENSE ; GitHub API techmn/satmae_pp ; Zenodo 7338613 "Rights" |
| Research use | Non-commercial research/fine-tuning OK under CC BY-NC 4.0 (academic use qualifies); no commercial redistribution of SatMAE code. SatMAE++ unrestricted (Apache-2.0). | VERIFIED (license text) | LICENSE files |
| Zenodo 7369796 (temporal ckpt) license | Record page fetched did not display a Rights/license field. | **UNVERIFIED** — check record metadata before any redistribution; internal research use presumed fine | https://zenodo.org/records/7369796 |
| Pretraining data | Temporal: fMoW-Temporal (RGB crops from Google-Earth-derived fMoW). Multi-spectral: fMoW-Sentinel — S2 imagery (L1C) at fMoW locations, 10 bands (13-band S2 minus B1/B9/B10), grouped [B2 B3 B4 B8][B5 B6 B7 B8a][B11 B12], 96×96 px, patch 8. SatMAE++: multi-scale pretraining on the same data. | VERIFIED | SatMAE README training commands; SatMAE++ README |
| China overlap | fMoW is global with strong US bias; China samples possible but extent undocumented. | UNVERIFIED (audit fMoW metadata lat/lon at adapter time) | fMoW/SatMAE docs |
| Input bands | MS: fixed 10-band S2 group_c schema (see above). Temporal: RGB 3-band. **No 6-band Landsat schema.** | VERIFIED | READMEs (`--grouped_bands`, `--dropped_bands`) |
| Resolution | fMoW-Sentinel 96×96 px @ patch 8 (10/20 m mixed native); fMoW RGB 224×224 patch 16 (VHR). No fixed GSD contract in the pipeline. | VERIFIED | READMEs |
| Temporal support | Yes — `model_type temporal` groups multi-date imagery per location (SatMAE); SatMAE++ adds multi-scale spatial pretraining. | VERIFIED | READMEs |
| SAR support | None. | VERIFIED (absence) | READMEs/papers |
| VRAM @512×512 | No official inference number; README warns pretraining is "MEMORY-HEAVY" (authors: 8× V100). ESTIMATE: ViT-L/16 @512×512 (1024 tokens) inference ~2–3 GB fp32; fine-tune ~10–16 GB; native 96×96 usage <1 GB. | ESTIMATE | derived; README note |
| Order caveat | SatMAE++ fMoW-RGB weights expect **BGR** channel order (repo issue #2). fMoW-Sentinel is S2 **L1C**; our S2 is **L2A** → calibration offset must be checked. | VERIFIED (README/issue) | https://github.com/techmn/satmae_pp README |

### Remains UNVERIFIED for E08
- License of Zenodo 7369796 checkpoint record (fetch did not render Rights field).
- China (coastal) presence inside fMoW / fMoW-Sentinel pretraining tiles.
- SatMAE++ HF weight file checksums (not published; compute at download).

---

## 3. AnySat (E09)

### What was checked and found

| Item | Result | Status | Source (access 2026-11-28) |
|---|---|---|---|
| Paper | "AnySat: An Earth Observation Model for Any Resolutions, Scales, and Modalities" / "One Earth Observation Model for Many Resolutions, Scales, and Modalities", arXiv:2412.14123, CVPR 2025 Highlight (Astruc, Gonthier, Mallet, Landrieu) | VERIFIED | https://arxiv.org/abs/2412.14123 ; GitHub README title |
| Official code | https://github.com/gastruc/AnySat (GitHub API: license **MIT**, default branch main) | VERIFIED | GitHub API repo record |
| Weights | HF https://huggingface.co/g-astruc/AnySat — `models/AnySat.pth`, `models/AnySat_full.pth` (usedStorage ≈1.63 GB); loadable via `torch.hub.load('gastruc/anysat','anysat',pretrained=True)` or `AnySat.from_pretrained('base')`; sizes tiny/small/base (base default; "For now, only base is available") | VERIFIED | HF API model record; hubconf.py |
| Checksums | None published (no md5/sha256 on HF repo or GitHub release). | VERIFIED (absence) | HF API siblings |
| License | **MIT** (HF license tag + GitHub API license). Research/fine-tuning/redistribution permitted. | VERIFIED | HF card; GitHub API |
| Pretraining data | GeoPlex = 5 datasets: TreeSatAI-TS (Germany, 180 km²), PASTIS-HD (France, 3986 km²), FLAIR (France, 815 km²), PLANTED (global forest, 33,120 km², 1.35M tiles, modalities S2/L7/MODIS/S1/ALOS-2), S2NAIP-URBAN (USA, 211,063 km², pretraining only) — 11 sensors, scale-adaptive JEPA | VERIFIED | GitHub/HF README "GeoPlex Datasets" |
| China overlap | No China-specific dataset among the five. PLANTED is global forest monitoring — China forest tiles possible; coastal-marsh overlap unlikely. Tile-level presence in coastal China: **UNVERIFIED**. | UNVERIFIED | README dataset extents |
| Input bands | Per-modality schemas: `s2` B×T×10 (B2,B3,B4,B5,B6,B7,B8,B8a,B11,B12); `s1-asc` B×T×2 (VV,VH); `s1` B×T×3 (VV,VH,ratio); `l7` B×T×6 (B1,B2,B3,B4,B5,B7); `l8` B×T×11 (B8,B1,…,B11); `alos` B×T×3 (HH,HV,ratio); `modis` B×T×7; VHR `aerial/spot/naip`. Time series require a `_dates` tensor (day-of-year, 0–364). | VERIFIED | GitHub README modality table; hubconf.py `res` dict |
| Resolution / patching | Per-modality GSD: s2 10 m; s1 10 m; l7 30 m; **l8 listed 10 m in README+hubconf (physically 30 m — treat as caveat)**; alos 30 m; modis 250 m. `patch_size` in meters (multiple of 10); guidance ≤1024 patches/tile; output `tile/patch/dense/all`. | VERIFIED (as published) | README; hubconf.py |
| Temporal support | Native multi-temporal: B×T×C×H×W + per-modality date encodings. | VERIFIED | README |
| SAR support | **Yes** — native S1 GRD schemas (`s1-asc` VV/VH; `s1` adds ratio); ALOS HH/HV also supported. | VERIFIED | README table |
| Normalization | README: "The data also needs to be normalized (data-mean)/std as input to our model" — **user-side**. No canonical per-modality mean/std stats file located in the repo (dataset configs such as `configs/dataset/GeoPlex.yaml` / `test_transform/*` define sizes/transforms, not stats). | VERIFIED (requirement) / UNVERIFIED (canonical values) | README; configs in repo tree |
| VRAM @512×512 | No official number. ESTIMATE: base size, ≤1024 patches/tile ⇒ ~2–4 GB fp32 on RTX 3090; note for a 512×512 S2 tile (5120 m extent) staying ≤1024 patches needs `patch_size ≥160 m` (coarse grid) or tiling. | ESTIMATE | derived from README patch-count guidance |

### Remains UNVERIFIED for E09
- Any official per-modality normalization statistics (none found; we will define our own and document them in the adapter manifest).
- PLANTED tile-level coverage of coastal China.
- Whether an official GitHub Release offers checksums (none found; releases API shows none attached to README).

---

## 4. Cross-cutting items for the adapter phase (all ESTIMATE / to-be-measured)

1. **Checksums:** none of the three publishes verifiable per-file SHA-256 for the exact artifacts we will download (SatMAE Zenodo gives md5). Per AGENTS.md §4.8 and `FOUNDATION_MODEL_COMPARISON.md` §4, we record our own SHA-256 in the dataset/experiment manifest after download.
2. **VRAM:** all 512×512 figures are derived estimates, not measurements; validate on a 24 GB RTX 3090 before committing to a regime (≤3 GPUs, never GPU 0).
3. **China overlap:** for all three models, tile-level pretraining presence in our coastal-China test cells is UNVERIFIED. Record as a potential (indirect) leakage/contamination note in the benchmark card; none of the models is known to be trained on Spartina-specific labels.
4. **Band-gap adapters:** Prithvi is the only model whose 6-band schema matches our L8/L7 SR export 1:1; SatMAE(-++) and AnySat S2 schemas need partial-channel policies (zero-fill / band-subset / group-embed surgery) — decide and document per adapter before any run.
5. **S2 L1C vs L2A:** SatMAE(-++) fMoW-Sentinel is L1C; AnySat S2 schema is (per paper) S2 L2A-family band set; our export is L2A — offsets documented per adapter.

## 5. Source list (all accessed 2026-11-28)

- https://arxiv.org/abs/2412.02732 (Prithvi-EO-2.0 paper) / https://arxiv.org/html/2412.02732v2
- https://huggingface.co/ibm-nasa-geospatial/Prithvi-EO-2.0-300M-TL (+ `/api/models/...`)
- https://github.com/NASA-IMPACT/Prithvi-EO-2.0 (+ GitHub API)
- https://github.com/NASA-IMPACT/hls-foundation-os
- https://github.com/IBM/terratorch — `terratorch/models/backbones/prithvi_vit.py` (raw)
- https://ibm.github.io/terratorch/stable/guide/prithvi_eo/
- https://arxiv.org/abs/2207.08051 (SatMAE) ; https://sustainlab-group.github.io/SatMAE/
- https://github.com/sustainlab-group/SatMAE (+ LICENSE raw + GitHub API)
- https://zenodo.org/records/7338613 ; https://zenodo.org/records/7369796
- https://arxiv.org/abs/2403.05419 (SatMAE++) ; https://github.com/techmn/satmae_pp (+ GitHub API) ; https://huggingface.co/mubashir04/checkpoint_ViT-L_pretrain_fmow_sentinel
- https://arxiv.org/abs/2412.14123 (AnySat) ; https://github.com/gastruc/AnySat (+ GitHub API, git tree, hubconf.py raw)
- https://huggingface.co/g-astruc/AnySat (+ `/api/models/...`)
