# CONFIRMATORY PROTOCOL HARDENING REPORT — Phase IX P0

**Date:** 2026-12-13

**Scope:** read-only F5/F7 forensic reconciliation and reusable protection for
**FUTURE NEW** confirmation evaluations.

**Protected-cohort constraint honored:** the consumed 26-unit cohort was not
re-run; its labels were not opened and no inference was performed on it.  No
historical result, CSV, consumption-ledger entry, preregistration, addendum,
timeline, or Phase VIII report was modified.  `PHASE_IX_BASELINE_ACCEPTANCE.md`
was not written.

This report does **not** create a new confirmation cohort or Owner approval.
The successor-cohort availability limitations in Phase VIII remain unchanged.

---

## 1. Exact F5 finding

### 1.1 What was implemented

The preregistration §4.2/§10-F5 required equality between the manifest-derived
30 m analysis grid and the frozen label-support header grid on **every unit**.
The executed A3 script did not implement that comparison:

- `manifest_grid()` (current comment-shifted file, lines 370–380) reads only a
  product-manifest JSON and derives origin/width/height/CRS.
- `verify_manifests()` (lines 383–403) loops over all expected items, checks
  product membership/path existence, and checks that manifest-derived grids
  agree **with other products of the same cell**.  It never opens a label
  support header and never compares those grids with the manifest reference.
- The only recorded label-header comparisons at protocol preparation were for
  four sample cells (preregistration lines 155–160), not all 25 usable units.
- No assertion compared actual model output/probability shape/transform with
  the reference grid before scoring.

Thus the preregistered **all-unit F5 equality assertion is UNKNOWN / not
evidenced as PASS**, not a demonstrated grid mismatch and not a failed numeric
result.

### 1.2 What the loader actually did

There was a separate, weaker co-registration mechanism:

- `run_phase5_b_scaling.py::staged_analysis_grid_for_cell()` (lines 197–205)
  opened the first sorted `*_30m.tif` support for a cell and used its header as
  the destination grid.
- `read_staged_label_on_grid()` (lines 245–267) reprojected label band 1 with
  average resampling and band 2 with nearest resampling onto that grid.
- `read_staged_eo_on_grid()` and `load_staged_sample()` (lines 208–242,
  270–279) reprojected EO and labels onto the same per-cell destination.

Therefore EO and labels were internally warped to a common grid during every
load, and prediction arrays were cropped to `y.shape` in the historical runner.
That reduces the risk of array-shape mismatch but does **not** prove that the
destination header equalled the independently frozen manifest grid, that all
units agreed with their declared references, or that every prediction retained
the intended geotransform.  These statements must not be conflated.

### 1.3 Missing future control

`src/spartina/evaluation/confirmation_guard.py` now requires the complete
expected-item set and checks **both label and prediction/output grids for every
item**.  It compares CRS, height/width, pixel size and all six affine
transform coefficients; aggregates every failure instead of stopping at the
first item; and treats missing, unexpected or duplicate item IDs as failures.
Only explicitly declared item/role/method/protocol resampling is accepted, and
the report records it.  Header extraction uses `rasterio.open` metadata only;
it does not call `read()` on label pixels.

---

## 2. Exact F7 finding and code-change chronology

The literal F7 condition was triggered twice: evaluation-script changes
occurred after confirmation-label access and before result persistence.

| Version | SHA-256 / evidence | Label access before edit | Change |
|---|---|---|---|
| A0 | `4c76398fef4d971c073e2bbec2188739c2226835ec20c9f97a904681ee7a82ff`; used by attempts 1–2 before fixes | Attempt 1 opened at least the first item's label support; attempt 2 subsequently loaded all 62 items | Original normalization/bootstrap defects |
| A1 | `1761413d2260dc6add4338a9a3fa611e6f7da954addad2cadf5d286353abbdf5`; editor snapshot 2026-12-09 16:30:59 +08 | Yes, attempt 1 | Pass `stats["band_stats"]` instead of the wrapper `stats` to `apply_normalization` |
| A2→A3 | A2 suffix intermediate at 16:38:13; A3 final at 16:38:26; `fc218a4`; A3 hash `953e26f0e2771de8dc9701573468478124116bebdbfb2559aa908636fcddf824` | Yes, attempt 2 had loaded all labels, completed 62 inferences/per-item rows and both pooled metric dictionaries | Add `suffix` to `cluster_bootstrap`; use `r[k+suffix]` and `suffix=f"_{tag}"` for frozen/threshold-0.50 calls |

The first edit was before attempt 2; the second was before attempt 3.  No
result file existed at either edit.  The historical one-shot check at A3
`run_gated_evaluation()` (current comment-shifted lines 494–497) only tested
whether `RESULTS.json` already existed.  It did not lock code bytes, prevent a retry after an aborted
pre-result attempt, or preserve attempts 1–2 journals/transcripts.  Result and
label-audit writes were direct, non-atomic writes at current lines 650–657 and
happened only after bootstrap/subgroups/unit aggregation.

### Could either fix alter scientific semantics?

**Observed diff: no frozen numerical definition was deliberately changed; both
were exception-driven plumbing repairs restoring the intended semantics.**
Evidence:

1. Git diff `c323bcf..fc218a4` for the runner contains only those two repairs,
   their comments, and suffix propagation.  Checkpoint, thresholds, pad,
   cohort/items, exclusions, quartiles, metric formulas, cluster construction,
   bootstrap `B=10,000`, seed and RNG sequence are untouched.
2. Fix 1 changes the argument container to the exact per-band dictionary
   expected by `dataset.apply_normalization(sample, stats)` at dataset.py
   lines 340–347.  It supplies the values reproduced by the frozen dev-only
   training-pool path; it does not recompute, re-fit or alter mean/std values.
3. Fix 2 selects the already-computed `tp_frozen/fp_frozen/fn_frozen` and
   `tp_thr05/fp_thr05/fn_thr05` row fields.  It does not alter confusion counts,
   clusters, resampling draws, percentile definitions or point estimates.
4. The existing integrity addendum records that checkpoint/metrics/config
   hashes, thresholds, cohort accounting and published result hashes reconcile;
   independent recomputation from the published per-item CSV reproduced every
   bootstrap CI exactly.  Published `RESULTS.json` remains
   `3c43ec56334c0c07a647a4e77856e51a17bc159afda10cedcbe5942bb83af146`; this
   Phase IX audit rechecked that hash without rerunning evaluation.

**Limits of that conclusion.**  The edits necessarily changed runtime behavior
from exceptions to completed computation, and aborted attempts left no outputs
for counterfactual numeric comparison.  Therefore “semantic-preserving” is a
source-level and reproducibility conclusion, not proof that no operator saw an
in-memory value or that every possible implementation of those repairs would
have been harmless.  Raw attempt-1/2 stdout/stderr is missing; exposure remains
`UNKNOWN_BOUNDED`.  The historical verdict stays **disclosed protocol
deviation**, not retroactively “single clean execution”.

---

## 3. Future protocol state machine

All transitions are persisted as append-only, SHA-256-chained JSONL records with
sequence, previous-record hash, attempt id, PID, UTC timestamp and payload.

```text
PREFLIGHT ──> LOCKED_LABEL_ACCESS ──> INFERENCE ──> AGGREGATION ──> PERSISTED
    │                 │                    │              │
    └─────────────────┴────────────────────┴──────────────┴──> FAILED
PERSISTED and FAILED are terminal for that attempt id.
```

Required future sequence:

1. **Cohort admission before any bundle/label-path work.**  Read the consumed
   ledger and refuse a consumed cohort or any intersecting protected unit.
   The default ledger recognizes `stage_d_eval` and all 26 frozen unit IDs, so
   renaming the cohort does not unlock it.  A protocol-version bump cannot
   override this block.
2. **PREFLIGHT.**  One cohort-wide process lock plus one
   `cohort + protocol_version + checkpoint_sha256` attempt lock prevents
   duplicate live processes.  Create one UUID attempt id and its attempt
   directory.  Verify registry/queue/disjointness/cohort, checkpoint and
   metrics/config hashes, thresholds/pad, item completeness, train-only
   preprocessing reproduction, and **all-item grid contracts**.  Read no
   confirmation label pixels.
3. **Immutable execution bundle.**  Hash the frozen checkpoint, cohort
   definition, preregistration, future runner, data/grid loader, metrics,
   bootstrap/model code, thresholds and environment.  Record git commit and
   package/Python/platform versions; do not capture wholesale environment
   variables because they may contain secrets.  Re-hash at the label gate and
   every later transition.  Mutation marks FAILED and stops execution.
4. **LOCKED_LABEL_ACCESS.**  Only after every preflight check passes and the
   Owner approval id matches the frozen protocol version may the runner open
   label pixels.  A changed bundle or protocol requires a new version and new
   Owner approval; it never silently continues the locked attempt.
5. **INFERENCE.**  Record the transition and keep the same attempt id.  Verify
   each prediction grid before metric computation.
6. **AGGREGATION and first checkpoint.**  Immediately after per-item rows and
   the first pooled confusion/metric dictionaries exist, atomically write
   `AGGREGATION_CHECKPOINT.json` **before bootstrap CI, subgroup or unit
   aggregation**.  This is mandatory before final publication.
7. **PERSISTED.**  Write each result through fsynced temporary bytes and an
   exclusive hard-link/no-clobber commit; fsync the directory; record a result
   manifest and only then the terminal journal transition.  A persisted
   cohort cannot be published again under a bumped protocol version when all
   versions share the same state root.

### Crash semantics and raw transcripts

- A caught exception records `FAILED`; the context manager records it when
  possible.
- `SIGKILL`, power loss or a hard process crash cannot fabricate a `FAILED`
  record.  The last durable state remains e.g. `LOCKED_LABEL_ACCESS` or
  `INFERENCE`, with its attempt directory and hash chain.  Any later start for
  the same key is refused because a gated attempt already exists—even when no
  result file was produced.  This deliberately prevents the historical
  failed-attempt retry loophole.
- `record_transcripts()` tees current-process stdout/stderr into the attempt
  directory.  For complete hard-kill and shell-level fidelity, the future
  launcher should also redirect its outer stdout/stderr to those paths (or
  equivalent files) with `> raw_stdout.log 2> raw_stderr.log`.  Python teeing
  alone cannot preserve output from a killed process's parent shell.
- Persistence intent is journaled before files become visible.  Individual
  result files are atomically and exclusively published; a multi-file set is
  not a directory-wide transaction.  A crash midway leaves the intent and
  partial files, blocks restart, and requires forensic reconciliation rather
  than silent overwrite or reuse.

---

## 4. Delivered API and integration status

New module: `src/spartina/evaluation/confirmation_guard.py`.

Key entry points:

- `GridSpec.from_raster_header`, `grid_differences`, `audit_grid_contract`,
  `verify_grid_contract`, `verify_prediction_grid`;
- `ResamplingDeclaration`;
- `build_execution_bundle`, `bundle_digest`, `bundle_mutations`;
- `assert_cohort_unconsumed`, `STAGE_D_EVAL_UNIT_IDS`;
- `AttemptGuard.start/complete_preflight/lock_label_access/
  inference_started/aggregation_started/
  write_first_aggregation_checkpoint/persist_results/fail`;
- `OwnerApproval`, `atomic_write_json`, transcript recording.

The historical Phase VI runner was **not rewritten**.  Its module docstring
now contains explicit future-copy integration points and a warning not to run
it again against `stage_d_eval`.  Its executable AST excluding the module
docstring is identical to A3; the historical A3 file hash remains the audited
`953e26f0…ddf824`.  The first Phase IX comment-only version was
`bd072313760b0248391c0ca599ce5c3708faf0237bbe8f465b23e34504d7522e`; the final
docstring clarification is hashed separately in the commit record and also
has identical executable AST.
No `--dry-run` or `--execute` invocation was made: the historical dry-run is
not a synthetic isolated mode and reads development samples.

A future **new-cohort adapter** must call the API at the marked points.  Merely
adding this module does not retroactively create F5 evidence for the 26 units,
nor does it protect a separately written runner that bypasses it.

Optional offline smoke command (temporary synthetic files only):

```bash
PYTHONPATH=src python scripts/benchmarks/spartinashift/phase9_confirmation_guard_selftest.py
```

---

## 5. Verification and residual limitations

Tests: `tests/unit/test_confirmation_guard.py`; all rasters are generated under
pytest temporary directories.  Coverage includes shape/transform/CRS and pixel
size detection, all-item rather than first-only checking, omitted items,
explicit resampling, one-shot refusal, cross-version persisted-result refusal,
post-lock code mutation, duplicate live lock, journal tampering, a real
subprocess `os._exit(97)` crash before persistence, and refusal for
`stage_d_eval` plus each of the 26 protected IDs through the real read-only
consumed ledger.

Actual test/static results and commit identity are recorded in the final
handoff rather than pre-written here.

Residual limitations:

- Owner approval IDs are records of a decision, not cryptographic proof of
  authenticity; the future orchestrator must bind them to a real Owner action.
- `fcntl` locks are for a shared POSIX filesystem and cooperative callers.
  They do not stop a modified external script from reading data directly.
- Hash freezing detects changed bytes; it does not prove that a new protocol
  version's scientific reasoning is correct.  New versions still require
  independent Owner review.
- The guard's consumed-cohort knowledge is only as complete as its supplied
  ledger plus the embedded historical 26 IDs.  Future consumed cohorts should
  append machine-readable entries/unit IDs to that ledger under Owner control.
