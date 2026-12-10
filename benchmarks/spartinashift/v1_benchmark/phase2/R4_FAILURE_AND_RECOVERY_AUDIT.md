# R4 FAILURE AND RECOVERY AUDIT — native 10 m optical+SAR C5/A4

**Audit date:** 2026-12-10 (UTC) · **Scope:** R4 seeds {42, 17, 2026, 7, 123}
· **Mode:** read-only forensic investigation; no deletion, rename, retraining,
runner edit or metric mutation by this audit.

**Machine-readable companion:**
`work/experiments_phase3/phase8_runs/R4_ARTIFACT_AUDIT.json` (v2; includes
per-file prediction SHA-256, raster statistics and full search limitations).

## 1. Bottom line / artifact-loss verdict

- **Attempt 1:** all five seeds completed the 40-epoch training loop (`ep0`
  through `ep39`) and then crashed before producing a `DONE` line during
  30 m-comparable scoring. Only the five preserved training logs were
  recovered. **No attempt-1 `ckpt.pt`, `predictions/` GeoTIFF, `metrics.json`
  or complete run directory survives anywhere in the repository `work/`
  tree.** This is **LOSS_CONFIRMED within the accessible experiment store**.
  For off-search/off-host copies, unexamined filesystems and undelete/recovery
  possibilities, the global verdict is **LOSS_UNKNOWN_BOUNDED**. The exact
  removal/move actor, time and mechanism are **UNKNOWN**. This report does
  **not** claim zero artifact loss.
- **Attempt 2:** all five seeds are **ACCEPT_ATTEMPT2 / evaluation complete**:
  `status=OK`, 40 history entries, loadable C5 6-channel checkpoints, 36/36
  expected prediction GeoTIFFs, and internally consistent 30 m metrics.
  These are fresh attempt-2 numbers only. No attempt-1 holdout result existed
  to copy, and no attempt-1 number was merged into attempt 2.
- **s42 is a special multi-attempt identity:** after the original
  scoring crash, it suffered two further CUDA OOMs (08:44Z and 14:13Z) before
  a successful 14:15Z manual retry. Its two config-only partial directories
  were preserved as `*.interrupted-20261210T141121Z` and
  `*.interrupted-20261210T141352Z`; **neither contains a checkpoint**. The
  final successful s42 artifacts are complete and must not be moved or rerun.

## 2. Exact attempt timeline (UTC)

Host shell displayed CST (UTC+8); all values below were normalized to UTC.
“Log birth” is filesystem birth time of the attempt log and approximates
process launch; for s42’s successful retry it is not the legacy `s42.log`.

### Attempt 1 — trained, crashed in 30 m scoring

| seed | log birth → last mtime | ep epochs printed | last train loss / printed val score* | terminal failure |
|---|---|---|---|---|
| 42 | 18:31:06 → **18:46:51** (Dec 9) | 0,5,…,35,39 | 0.3959 / 0.0678 | joined fusion id `KeyError` |
| 17 | 18:46:57 → **19:01:05** | same | 0.3401 / 0.0818 | same |
| 2026 | 19:01:47 → **19:26:08** | same | 0.9004 / 0.0531 | same |
| 7 | 19:26:18 → **19:40:42** | same | 0.5568 / 0.1227 | same |
| 123 | 19:40:48 → **19:53:17** | same | 0.6068 / 0.0290 | same |

\* These are **validation diagnostics printed during training**, never
holdout metrics. Every traceback is the same:
`score_holdout_30m` → `_ORIG_LOAD_ANY` → `B.load_any_sample` →
`pd_.load_pilot_sample` → `read_pilot_eo_on_grid` →
`pilot_index()[product_id]`, with

```text
KeyError: 'P83_R00223-C00047_S2_2020_E+P83_R00223-C00047_S1_2020_E'
```

No `DONE` line, holdout metric line or `metrics.json` from attempt 1 remains.
The stack location also proves that `P7.v7_deep_train` had already returned
when the scoring crash occurred: therefore an attempt-1 `ckpt.pt` and the
native prediction export had been written before the crash, while
`metrics.json` had not yet been written (it is written only after
`score_holdout_30m` returns). Their later absence is genuine artifact loss,
not “never produced.” Attempt-1 scheduler launch/exit records are absent;
exact exit codes are therefore **UNKNOWN**. The five log files
retain their original mtimes but share a batch **ctime 2026-12-10T07:22:36Z**,
consistent with a later batch rename/preservation action; that ctime does not
reveal the fate of the run directories.

### Attempt 2 — independent retraining, strictly separate artifacts

| seed | final config generated | ckpt mtime | predictions mtime range | metrics generated | legacy RUN_STATUS launch → finish / exit |
|---|---|---|---|---|---|
| 42 | **14:16:01** (Dec 10; final retry) | 14:32:31 | 14:33:11–14:33:16 | **14:33:56** | 08:42:28 → 08:45:18 / 1 (**stale for final retry**) |
| 17 | 08:48:11 | 09:01:05 | 09:01:39–09:01:43 | **09:02:20** | 08:48:00 → 09:02:30 / 0 |
| 2026 | 09:13:25 | 09:28:49 | 09:29:31–09:29:35 | **09:30:16** | 09:13:13 → 09:30:23 / 0 |
| 7 | 10:30:30 | 10:43:58 | 10:44:37–10:44:41 | **10:45:18** | 10:30:19 → 10:45:29 / 0 |
| 123 | 10:45:40 | 10:57:02 | 10:57:41–10:57:46 | **10:58:24** | 10:45:29 → 10:58:39 / 0 |

**s42 recovery chain:**

1. 2026-12-10T08:42:28Z: post-fix retry launched; config 08:42:45Z; CUDA OOM
   at 08:44:58Z (foreign process growth). Its config was preserved when the
   directory was renamed at 14:11:21Z to
   `R4_native6ch_a4_s42.interrupted-20261210T141121Z`.
2. 14:11:21Z: unified queue retry; config 14:11:33Z; another CUDA OOM at
   14:13:51Z. Directory preserved at 14:13:52Z as
   `R4_native6ch_a4_s42.interrupted-20261210T141352Z`.
3. 14:15:49Z: manual retry, final config 14:16:01Z; `DONE` and metrics at
   14:33:56Z. The successful output is in
   `work/experiments_phase3/phase8_queue/logs/native:R4_native6ch_a4_s42.attempt0.log`
   after the `===== 2026-12-10T14:15:49Z` separator; the old
   `R4_native6ch_a4_s42.log` ends at the first OOM and was not rewritten.
4. The queue ledger records `JOB_SUCCEEDED` at 14:34:20Z; a duplicate launch
   at 14:34:04Z exited 0 with `already completed`. The legacy
   `RUN_STATUS.json` was not updated for this manual success, so its s42
   `exit_code=1` is historically true only for the 08:45Z attempt.

## 3. Search for attempt-1 artifacts and loss determination

Completed searches:

1. **Full repository `work/` tree:** names matching `R4`, `incomplete`,
   `quarant*`, `attempt1`, `preserv*`; every R4 run sibling and
   `*.interrupted-*`; checkpoint enumeration by size/time; prediction
   GeoTIFF names, sizes and mtimes, including the unique
   `pred_P83_R00223-C00047_S2_2020_E+...S1...E.tif`.
2. **Directory identity:** birth/ctime/mtime/inode of all current R4 run
   directories. Every existing attempt-2 directory was born during its own
   later launch; none has an attempt-1 birth date. Therefore none is a
   renamed attempt-1 directory.
3. **Schedulers/state:** `RUN_STATUS.json`, `PROGRESS.json`,
   `PHASE8_SCHEDULER_STATE.json` (`quarantined=[]`), old
   `native_res_scheduler.log`, `phase8_queue/LEDGER.jsonl` and
   `QUEUE_STATE.json`. No attempt-1 R4 launch/rename/quarantine mapping exists.
   The unified queue starts after the attempt-1 window.
4. **Git:** `git log --all --diff-filter=DR`, all-ref object paths and
   `git ls-files` for `*R4_native6ch*`. `/work` is ignored and no R4 path
   ever entered reachable all-ref Git history, so Git neither proves nor
   disproves deletion of these untracked binaries.
5. **Other locations:** shallow `/tmp` and `/home/yingda` name searches,
   user Trash, `/proc/*/fd` for deleted open R4 files, and a bounded
   `/data/yingda` name/exact-size search. No extra copy was found.
6. **Runner behavior:** the current native runner has no `rmtree`, `unlink`
   or rename/quarantine operation on its run directory; its failure path
   simply raises. Thus the runner itself did **not** delete attempt-1
   artifacts. No evidence identifies an external removal command.

**Scope limits (why not global `LOSS_CONFIRMED`):** the `/data/yingda`
exact-size checkpoint scan timed out (65 complete records inspected, all in
known phase7/phase8 directories; final output record truncated), and the
wider prediction-file search was also timeout-bounded. No ext4 undelete,
journal/block carving, backup server, snapshot, other-user home or off-host
search was performed. Available TRAE command-execution metadata begins
2026-12-10T13:35Z, after the loss window; no reliable shell history covers
it. Consequently: **loss confirmed for the repository experiment store;
global/off-host loss unknown but bounded by the searches above.**

## 4. Attempt-2 artifact verification

All checkpoints were loaded on CPU with
`torch.load(..., map_location='cpu', weights_only=True)` and strict-loaded
into a freshly built `C5`, 6-channel model: **112 state tensors, 2,477,921
parameters, strict load OK**. Prediction counts were compared with the 36
product IDs in `holdout30m.thr_frozen_per_cell`; there are **zero missing and
zero unexpected files** per seed. All **180** GeoTIFFs opened with rasterio,
have finite pixels and probabilities within [0,1], and their CRS/transform/
shape exactly match `cell_native_grid` for the corresponding cell.

| seed | ckpt SHA-256 | epochs / best val IoU | thr | IoU30 / F1 30 | preds | metrics |
|---|---|---|---|---|---|---|
| 42 | `0fbe9fbce516dcdaea84084bbbfacdd7560dd2afd81168104bae9181c547f834` | 40 / 0.0604756841 | 0.45 | 0.1595323815 / 0.2751667552 | 36/36 | OK |
| 17 | `4a2fb2044ebadec4a49ca3c0b134c68f0c5bd39c78f0fc15f2c09702f40b8de1` | 40 / 0.0712721406 | 0.30 | 0.0377093716 / 0.0726780977 | 36/36 | OK |
| 2026 | `958e2eb3cfbeac147f757b2096cf2170559880ea171cf616144b0c0b23afedb2` | 40 / 0.0508385520 | 0.30 | 0.0928613781 / 0.1699417327 | 36/36 | OK |
| 7 | `18e6a58da808493ff6b07fe56e5ed93fdd804c3cfb7f280e2f4d10f7ea239f6f` | 40 / 0.0838416278 | 0.65 | 0.1027691108 / 0.1863837312 | 36/36 | OK |
| 123 | `c02deb89537d31ad755a79c4a27e09be057cdc6fdcb57803615db69836545da8` | 40 / 0.0430059059 | 0.35 | 0.1305148201 / 0.2308944877 | 36/36 | OK |

Additional consistency checks:

- Each `best_val_poscell_iou` exactly equals the maximum over its 40-entry
  history; final history loss differs from the attempt-1 log, as expected
  for a new run.
- Config and metrics `dataset_checksum` match per seed;
  `freeze_sha256=0a064242f1562381906566414ce0c725c3ce6a740bdf95038f8904765eb4773d`
  matches across all five. Different dataset checksums across seeds are
  expected because each seed selects a different training cohort.
- `holdout30m.n_items_scored=36`, `n_products=36`, `n_cells=16`, and
  `aggregation_gap_px=0` for every seed.
- Metrics mtimes are later than their checkpoint/prediction mtimes, and the
  values correspond to the new histories. There is no evidence of copied
  attempt-1 metrics; cryptographic proof of manual non-copying is not
  possible, but no attempt-1 holdout metric source exists.
- Full per-file SHA-256, byte sizes, dimensions and finite statistics are in
  the JSON (`attempt2[*].prediction_files`).

## 5. Attempt-1 vs attempt-2 comparison

**NOT_COMPARABLE.** Attempt 1 has no `DONE` line, no frozen-threshold
holdout result, no native/30 m pooled metrics, no predictions and no
checkpoint. Its `ep*` lines are validation diagnostics only and must not be
compared with attempt-2 holdout IoU as if they were the same quantity.

| seed | A1 max printed val score | A1 last train loss | A2 best val IoU | A2 last train loss | A2 holdout30 IoU |
|---|---|---|---|---|---|
| 42 | 0.0678 | 0.3959 | 0.060476 | 0.397792 | 0.159532 |
| 17 | 0.0818 | 0.3401 | 0.071272 | 0.357259 | 0.037709 |
| 2026 | 0.0531 | 0.9004 | 0.050839 | 0.907037 | 0.092861 |
| 7 | 0.1227 | 0.5568 | 0.083842 | 0.540054 | 0.102769 |
| 123 | 0.0290 | 0.6068 | 0.043006 | 0.669008 | 0.130515 |

Differences here are training/validation stochastic variation, not a
controlled attempt effect; no paired attempt-1 result exists.

## 6. Corrected 30 m evaluation path — code review

Reviewed file:
`scripts/benchmarks/spartinashift/run_phase8_native_resolution.py`.
The fix existed as an uncommitted diff at audit start (worktree SHA-256
`af3ac2a…`), and was committed concurrently during this audit as
`8030e12`; final reviewed blob `8b55ded…`. The scoring hunks are unchanged
between those versions. This auditor did not modify the runner.

What is correct in the final code:

- **Lines 371–386:** `_ORIG_LOAD_FUSION = P4.load_fusion_any` is captured
  before native monkey-patching. `_load30_sample` splits the joined
  `s2+s1` ID once and calls the **unpatched**
  `P4.load_fusion_any(cell_id, s2_pid, s1_pid, source_key, region)`.
  Non-fusion IDs still use `_ORIG_LOAD_ANY`.
- **Lines 502–523:** `_ensure_30m_geometry` rebuilds through
  `_load30_sample`; it prefers the full phase-7 fusion geometry cache, then
  the native-resolution-scoped 30 m cache. All five R4 item lists produce
  `products_sha=075635f8b1df1fa4`, exactly matching
  `phase7_runs/holdout_patch_geometry_fusion.json` (36 items). The stale
  four-item phase8 s2leg cache is explicitly not used for s2leg.
- **Lines 527–585:** native predictions are reloaded on the native grid
  (549–554), then average-reprojected to the **unpatched 30 m grid** from
  `_ORIG_GRID_OF_ANY` (566–580), with
  `p30[vf < ds.VALID_SUBPIXEL_FRACTION] = NaN` at line 581;
  `VALID_SUBPIXEL_FRACTION` is `5/9 = 0.555…`. Labels and eval masks come
  from the unchanged 30 m sample.
- **Runtime resolution check:** `P4.load_fusion_any` and
  `_ORIG_LOAD_FUSION` are the same function object; a real holdout item
  loaded as six `356×348` bands with a `356×348` 30 m label.
  `_ORIG_GRID_OF_ANY` succeeds for the joined ID because dispatch depends
  on the `P83_`/`SD_`/other prefix, and its result equals the s2-only grid.
  All 36 s17 prediction filenames resolved through the same joined ID.

**No remaining blocking R4 scoring bug was found.** In particular, no other
`grid_of_any` call in this scoring path passes the joined ID into
`pilot_index`; the native `B.grid_of_any` patched during training always
returns the cell-native grid and is not used for the 30 m destination here.

Remaining non-blocking issues / recovery gaps:

1. **MEDIUM — no native eval-only recovery entry point.** The CLI choices
   (lines 1568–1579) are only
   `plan/run/run-one/status/collect/analyze/report`;
   `score_holdout_30m` is called only from `run_one` at line 935.
   `phase8_scheduler.py` sets `eval_command` for geo jobs but **not** native
   jobs. A future scoring-only crash after checkpoint+prediction export
   therefore has no supported retrain-free recovery command. This does not
   affect any current R4 seed because all five have valid metrics.
2. **LOW — ID-shape fragility.** `_load30_sample` keys on any `"+"` in
   `product_id` rather than the explicit `s2_pid`/`s1_pid` fields already
   present in `P4.holdout_fusion_items`. Current IDs satisfy the assumption;
   a future optical ID containing `+`, or a mislabeled domain, could misroute
   loading. Domain-specific geometry paths plus product-ID SHA currently
   prevent an observed fusion/s2leg cache collision.
3. **LOW — checkpoint is not self-contained for eval-only reconstruction.**
   `ckpt.pt` contains only `{"state_dict": ...}`; normalization statistics,
   frozen threshold and epoch history are not embedded. Threshold/history
   are recoverable from a surviving `metrics.json`, but if metrics were
   absent, eval-only recovery would need to reproduce the validation sweep
   or recover those values from other preserved evidence.

## 7. Recovery recommendation matrix

| seed | verdict | action now |
|---|---|---|
| 42 | **ACCEPT_ATTEMPT2** | Use final 14:33:56Z artifacts; preserve both config-only `interrupted-*` dirs and all logs. Do **not** rerun or move the complete dir. |
| 17 | **ACCEPT_ATTEMPT2** | None; use existing attempt-2 metrics/ckpt/predictions. |
| 2026 | **ACCEPT_ATTEMPT2** | None. |
| 7 | **ACCEPT_ATTEMPT2** | None. |
| 123 | **ACCEPT_ATTEMPT2** | None. |

**No seed currently requires `RERUN_REQUIRED` or `EVAL_ONLY_RECOVERY_POSSIBLE`.**
Because native eval-only support is absent, a future seed with valid ckpt and
predictions but missing/corrupt metrics should first preserve the directory
and implement/use a reviewed eval-only entry point rather than retrain.

If and only if a future acceptance failure requires a clean rerun, preserve
the old directory before invoking `run_one` (its guard at lines 741–745
refuses a non-empty directory unless the sole entry is `train.log`).
Template for `<seed>` and a free allowed GPU 1–3:

```bash
cd /data/yingda/Spartina-Earth
TS=$(date -u +%Y%m%dT%H%M%SZ)
RID=R4_native6ch_a4_s<seed>
mv -n "work/experiments_phase3/phase8_runs/$RID" \
      "work/experiments_phase3/phase8_runs/$RID.interrupted-$TS"
CUDA_VISIBLE_DEVICES=<free-gpu-1-3> \
  /data/yingda/software/miniconda3/envs/spartina-earth/bin/python3.11 \
  scripts/benchmarks/spartinashift/run_phase8_native_resolution.py \
  --stage run-one --run-id "$RID" --max-epochs 40
```

Use `mv -n`; never overwrite an existing preservation destination. Keep the
matching `$RID.log` outside the run directory for history; if a new scheduler
appends to it, first copy it to an explicit `.attempt2`/`.attempt3` name so
attempt identities remain separable. For s42 specifically, **do not execute
this template**: its complete final directory is not blocking anything.

## 8. Mandatory future-matrix end-to-end smoke checklist

The following is **not executed** by this audit; the orchestrator should run
it before the next large matrix.

1. **Training:** tiny/limited cohort for ≥2 epochs under a clearly separate
   smoke run ID; preserve its config/log and exclude it from science tables.
2. **Checkpoint serialization:** save, `torch.load(weights_only=True,
   map_location="cpu")`, strict-load into the declared architecture, record
   SHA-256; verify restart/reload identity.
3. **Prediction export:** export at least one positive-bearing item; reopen
   GeoTIFF and verify CRS, transform, shape, dtype and finite probability
   range.
4. **Fusion pair-ID resolution:** exercise joined `s2+s1` IDs through native
   training/holdout loading, native `grid_of_any`, 30 m `_load30_sample`,
   unpatched 30 m grid lookup, geometry cache lookup and prediction filename
   construction. Cover P83 and any other leg family in the matrix.
5. **30 m evaluation:** verify unchanged 30 m labels/masks, geometry
   `products_sha`, `>=5/9` validity, `n_scored == n_eval_items`, explained
   aggregation gaps, and per-cell/pooled/small-patch/boundary/area rows.
6. **Scoring-only failure recovery:** inject a failure after ckpt and
   predictions; prove recovery from those artifacts **without retraining
   and without moving a complete directory**. Native eval-only support must
   be implemented and tested first; it does not exist now.
7. **Metrics/report:** `metrics.json status=OK`, epochs/history/threshold/
   provenance present; collect/analyze/report emits exactly one row per seed
   and does not duplicate stale attempts or reused baselines.
8. **Scheduler failure injection:** kill/restart during training and during
   scoring; verify lease ownership/PID-start identity, no duplicate live
   child, preservation by rename (never deletion), and
   ckpt-without-metrics classified as `EVAL_PENDING`, not “never trained.”
9. **Artifact lineage:** config and metrics dataset/freeze hashes match,
   code revision is recorded, prediction count equals `n_eval_items`, and
   checkpoint SHAs are distinct across seeds.

The unified scheduler’s recovery unit tests cover item 8’s state machine and
parts of item 6; dataset-specific items 1–7 and 9 remain required smoke gates.
