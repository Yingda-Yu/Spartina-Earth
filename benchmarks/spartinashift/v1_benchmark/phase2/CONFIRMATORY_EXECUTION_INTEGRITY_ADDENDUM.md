# CONFIRMATORY EXECUTION INTEGRITY ADDENDUM — three recorded attempts

**Date:** 2026-12-10
**Scope:** read-only forensic audit of the three execution attempts of the
26-unit confirmatory evaluation of `B_unet_k200_clu_s7_20261207`.
**Audit constraints honored:** no confirmatory evaluation was executed or
re-run; no confirmation-cohort label raster was opened; no new inference was
performed on the 26 units. Only existing code, metadata, published results,
logs, timestamps, Git objects and editor-snapshot objects were inspected.
**Historical artifacts preserved:** the final report, preregistration and
consumption ledger are **not modified** by this addendum. This document is
the correction vehicle for their wording.

---

## 1. Verdicts at a glance

- **EXPOSURE_VERDICT: `UNKNOWN_BOUNDED`.**
  - Attempt 2 certainly **read confirmation labels**, certainly computed all
    62 per-item metric rows and **certainly computed both pooled
    confusion/metric dictionaries before crashing** in the first cluster
    bootstrap call.
  - The program had **not printed or persisted any aggregate or per-item
    metric value** when the crash occurred. The only flushed progress output
    was the product id (`evaluated <product_id>`), and neither
    `evaluate.per_cell_metrics` nor the confusion/metric helpers print.
  - Raw stdout/stderr/terminal records for attempts 1–2 were not found.
    Therefore the stronger affirmative claim that **no confirmatory number
    was observed by the operator through any channel** is not auditable.
    `NO_EXPOSURE` is not supported. There is also **no positive evidence of
    exposure** (`EXPOSED` not established): no metric value appears in the
    fix diffs, comments, snapshot history, Git history or later reports
    before the completed run, and both edits are exception-driven plumbing
    repairs.
  - **DISCLOSURE_REQUIRED: YES** — the execution-history wording in the final
    report and ledger must be qualified, and the preregistered "single clean
    execution / no researcher degrees of freedom" framing must be narrowed.
    This is a disclosure/cleanliness qualification, not evidence that a
    number was used to tune the result.

- **NUMERIC_RESULT_VERDICT: `CONSISTENT_WITH_PUBLISHED_RESULTS`.**
  Checkpoint/metrics/config SHA-256, thresholds 0.40/0.50, pad 416,
  26 registered / 25 usable / 1 pre-declared missing / 0 exclusions / 62 of
  62 items, bootstrap 10,000 resamples seed 20261208, headline IoU and CI,
  regional results and the 0.50 collapse all reconcile. The published
  `RESULTS.json` SHA-256 exactly matches the ledger. Independent recomputation
  from the published `RESULTS.csv` reproduced every recorded bootstrap CI
  exactly (including all four frozen-threshold metrics).

- **PROTOCOL_CLEANLINESS_VERDICT: `EXECUTED_WITH_DISCLOSED_DEVIATIONS`.**
  1. **F7 literal trigger:** the evaluation script was modified after
     confirmation-label access and before results were written (twice). The
     changes restore the frozen preprocessing contract and repair threshold
     key lookup; they do **not** alter checkpoint, threshold, cohort
     membership, exclusions, metric definitions, bootstrap design or any
     reported number. Under a strict literal reading, F7 ("any post-gate
     modification of … metric code before results are written") was triggered
     and the final report's "None triggered" is too categorical.
  2. **F5 all-unit grid assertion not implemented:** the script verifies
     manifest-derived grid consistency and reproduces 481 training samples,
     but it never compares the manifest-derived grid with the label-support
     header grid for all 25 units. Thus the preregistered all-unit F5 grid
     equality check is **UNKNOWN**, not PASS, on surviving machine evidence.
     EO and labels were nevertheless reprojected onto the same label-header
     grid during every load, so scoring was internally co-registered.
  3. **"single pass" is true only of the published result:** there was one
     completed reporting pass after two aborted gated passes, including two
     full 62-item inference/metric-computation passes (attempts 2 and 3).

---

## 2. Evidence sources and recoverability

### Primary records read

- `CONFIRMATORY_EVALUATION_FINAL_REPORT.md` (unchanged since `fc218a4`;
  blob `0b345dd7…`)
- `CONFIRMATORY_COHORT_CONSUMPTION_LEDGER.json` (unchanged since `fc218a4`;
  blob `d79da135…`)
- `CONFIRMATORY_EVALUATION_PREREGISTRATION.md`
  (sha256 `4e2b25f49c492f291a33034d5d25694423de60479f74455c6a1848dc77d540b4`,
  exactly the value recorded in `RESULTS.json`)
- `work/experiments_phase3/phase6_confirmatory_eval/RESULTS.json`,
  `RESULTS.csv`, `LABEL_ACCESS_AUDIT.json`
- `scripts/benchmarks/spartinashift/run_phase6_confirmatory_eval.py`
- `scripts/benchmarks/spartinashift/run_phase5_b_scaling.py`,
  `benchmarks/spartinashift/v1_benchmark/dataset.py`,
  `benchmarks/spartinashift/v1_benchmark/evaluate.py`
- Git history, reflog and `fc218a4^..fc218a4` diff
- Editor local-history/snapshot object store for the same session. This is
  outside the Git work tree but on the same server; it preserved the exact
  intermediate script blobs and their snapshot times. It is the evidence
  that makes the attempt-1 → attempt-2 → attempt-3 code sequence recoverable.

### Script versions established

| Version | Identity | Bytes | SHA-256 / blob |
|---|---|---:|---|
| A0: preregistered/original, used by attempts 1 and 2 before fixes | `16a10de` = `c323bcf` version | 29,730 | sha256 `4c76398fef4d971c073e2bbec2188739c2226835ec20c9f97a904681ee7a82ff` |
| A1: after normalization fix, before attempt 2 | editor snapshot `fc85739a…`, 2026-12-09 16:30:59 +08 | 30,054 | sha256 `1761413d2260dc6add4338a9a3fa611e6f7da954addad2cadf5d286353abbdf5` |
| A2: suffix parameter added | snapshot `d35ba357…`, 16:38:13 +08 | 30,094 | intermediate |
| A3: suffix passed by tag (= final) | snapshot `52c99992…`, 16:38:26 +08; `fc218a4`; current work tree | 30,456 | sha256 `953e26f0e2771de8dc9701573468478124116bebdbfb2559aa908636fcddf824` |

Between the A1 and A3 snapshots, `evaluate.py`, `dataset.py`,
`run_phase5_b_scaling.py`, `src/spartina/evaluation/metrics.py` and the
preregistration are byte-identical. The only changes to the evaluation script
are the two repairs and their comments.

### What is NOT recoverable

- No dedicated stdout/stderr log, `nohup.out`, shell transcript or traceback
  file for attempts 1–2 was found under `work/`, the repository root, the
  user home or the surviving IDE command-execution store. Those command
  execution directories currently survive only for 2026-12-10; no
  2026-12-09 records remained there.
- Consequently exact start times, exact process exit times, exit codes and
  the raw traceback text for attempts 1–2 are **UNKNOWN**. Exception type and
  location below come from the ledger, the in-code fix comments and exact
  code-path reconstruction; they are consistent with all surviving evidence
  but are not a recovered raw traceback.
- `LABEL_ACCESS_AUDIT.json` is written only at the very end of a successful
  process. It therefore belongs **only to attempt 3**; attempts 1–2 left no
  persisted audit.

---

## 3. Nine-field attempt table

Times below are Asia/Shanghai (+08:00), the filesystem/Git local zone, unless
marked UTC. Bounds are evidence bounds, not guessed runtimes.

| # | Field | Attempt 1 | Attempt 2 | Attempt 3 |
|---:|---|---|---|---|
| 1 | **Start time** | **UNKNOWN**; ledger gives only 2026-12-09 | **UNKNOWN**; must be after fix-1 edit at 16:30:59 | **UNKNOWN**; final code existed from 16:38:26.690; started before 16:41:13 |
| 2 | **End time** | **UNKNOWN**, but before fix-1 snapshot at 16:30:59.201 | **UNKNOWN**, but before suffix edit dispatched at 16:38:13.872 | artifacts born 16:41:13.945–13.954 (= 08:41:13.945–954 UTC); process exit **UNKNOWN**, later than 16:41:13.954 |
| 3 | **Checkpoint verified** | `50c18825…86fda`; **VERIFIED BY CONTROL FLOW**: `main()` calls `verify_checkpoint()` before evaluation and the run reached first-item normalization | Same; **VERIFIED BY CONTROL FLOW**, reached item loop/bootstrap | `50c18825e4a1773c…47786fda`; **VERIFIED AND RECORDED** in `RESULTS.json`; metrics/config hashes also checked |
| 4 | **Confirmation labels accessed** | **YES — at least the first sorted item**: `load_staged_sample` completed, opening one CM-SSM support header and reading CMSA label pixels; inferred 2 opens / 1 cell. Exact count not logged | **YES — all 62 item loads**; code-path inference: 124 opens over 25 cells (62 CMSA pixel reads + 62 CM-SSM header opens). No persisted audit | **YES — LOGGED**: 124 confirmation-unit records over 25 cells; 2,073 total opens; all `gated=true`; 0 violations |
| 5 | **Predictions generated / persisted** | None generated (crash before forward pass); none persisted | 62 probability arrays generated and immediately consumed by metrics; **memory only**, no GeoTIFF/NPY/CSV prediction artifact, lost at exit | Same in-memory probability arrays; **no prediction raster persisted**; only scalar per-item metrics in `RESULTS.csv` |
| 6 | **Metrics: computed / printed / persisted / visible** | None computed. No metric print; no file | Per-item IoU/F1/P/R + TP/FP/FN at both thresholds computed for 62 rows; pooled frozen **and** thr05 dictionaries computed; bootstrap failed before any CI; subgroup/per-unit aggregation not reached. **No metric value printed** (only 62 product-id progress lines), nothing persisted. Operator visibility beyond normal stdout **UNKNOWN** | All metrics, CIs, subgroups and unit tables computed; final JSON summary printed only after all writes (stdout not preserved); all values persisted and published |
| 7 | **Termination** | Uncaught `KeyError: 'B2'` at `dataset.py:343` (`st = stats[name]`) via `run_gated_evaluation` line 460, `main` line 651. Raw traceback **UNKNOWN** | Uncaught `KeyError: 'tp'` at `cluster_bootstrap`, original line 386 (`c[k] += r[k]`), called from the frozen-tag call at line 501 during dict comprehension; `main` line 651. Raw traceback **UNKNOWN** | **COMPLETED**, exit code not directly recorded; `verdict=CONFIRMATION_EXECUTED` inferred from written results and final report/commit |
| 8 | **Code changed before next attempt** | Fix 1: pass `stats["band_stats"]` instead of the wrapper `stats` at normalization | Fix 2: add `suffix=""` to `cluster_bootstrap`, use `r[k+suffix]`, and pass `suffix=f"_{tag}"` for frozen/thr05; explanatory comments only | No further evaluation-script change. Report/ledger finalized ~18:11–18:12; published JSON/CSV bytes unchanged |
| 9 | **Semantic class** | **Plumbing / contract repair.** Restores exactly the per-band dictionary required by prereg §4 and `dataset.apply_normalization`; no numeric preprocessing change | **Plumbing / key lookup repair.** Makes the preregistered cluster sums address `tp_frozen`/`tp_thr05`; no change to clusters, counts, B, seed, RNG, percentiles or point estimates | N/A — completed run. No threshold, checkpoint, cohort, exclusion, metric or bootstrap semantic change in either fix |

**Time clarification.** Ledger field `consumed_at_utc = 2026-12-09T10:11:32Z`
(18:11:32 +08) is **not** the attempt-3 execution time. It is approximately
the cohort-ledger/finalization time. The result files were written at
**2026-12-09 08:41:13–08:41:14 UTC (16:41 +08)**. The report/copies/marker
were committed at 18:12:26 +08. The attempt-3 entry's use of
`2026-12-09T10:11:32Z` as its `date_utc` should therefore also be read as
finalization time, not run start/end.

---

## 4. Code-order proof for the critical attempt-2 question

The following order is from the pre-fix A0 script (line numbers in
`c323bcf`; A1 shifts some lines by +5):

1. `main()` performs registry/queue/disjointness/manifest/checkpoint checks,
   then calls `reproduce_train_pool_stats()` on **dev only** (line 650), then
   `run_gated_evaluation()` (line 651).
2. For each of the 62 items, `rb.load_staged_sample()`
   (`run_phase5_b_scaling.py:270–279`) first obtains the label-header grid,
   reads EO, then calls `read_staged_label_on_grid()` and
   `ds.binary_label(...)`. Thus the label read occurs **before**
   normalization, inference and metric computation.
3. After inference, `ev.per_cell_metrics()` is called for both thresholds
   (lines 477–492). It returns confusion counts and rates and contains no
   print/log statement. Rows are appended to `per_item`.
4. Line 494: `print(f"evaluated {it['product_id']}", flush=True)`. This is
   the only per-item output; it contains no metric values.
5. Lines 496–505: usable-unit counts and verdict are computed. No print.
6. Lines 507–510:
   ```python
   pooled = {tag: pooled_metrics(sum(r[f"tp_{tag}"] for r in per_item),
                                 sum(r[f"fp_{tag}"] for r in per_item),
                                 sum(r[f"fn_{tag}"] for r in per_item))
             for tag in ("frozen", "thr05")}
   ```
   **Both pooled results are fully computed before the next statement.**
   This is aggregation at the pooled level, including the headline IoU, F1,
   precision, recall and TP/FP/FN for each threshold, in local memory.
7. Lines 511–513:
   ```python
   boot = {tag: cluster_bootstrap(per_item, key="cluster_id")
           for tag in ("frozen", "thr05")}
   ```
   Python evaluates the `frozen` tag first. Inside
   `cluster_bootstrap`, line 386 `c[k] += r[k]` requests plain `r["tp"]`
   while rows contain only `tp_frozen`, `fp_frozen`, `fn_frozen`, etc. The
   first row raises `KeyError: 'tp'` **before** cluster arrays, RNG draws or
   any CI exist. The `thr05` bootstrap is never reached.
8. Subgroup aggregation (lines 515–527), per-unit aggregation (529–539),
   results-dict construction (541–579), `RESULTS_DIR.mkdir` (580), all three
   file writes (581–588) and the final summary print (589–590) occur later
   and were **not reached**.

Therefore the report phrase "before aggregation" is accurate only for
**cluster-bootstrap, subgroup and per-unit aggregation**. It is inaccurate
if read as "before any aggregation": per-item metric computation and pooled
aggregation had already happened.

**Persistence corroboration.** `RESULTS_DIR` has filesystem birth time
**2026-12-09 16:41:13.945 +08**, with `RESULTS.json` born .945,
`RESULTS.csv` .946 and `LABEL_ACCESS_AUDIT.json` .947. No earlier result,
prediction or audit file was found. This strongly supports "nothing
persisted" for attempts 1–2; deletion and recreation of an earlier directory
cannot be excluded from timestamps alone, but no evidence of such deletion
was found.

---

## 5. Exposure assessment, bounded impact

### What can be asserted

- Attempt 2 was not a label-free or inference-free smoke test. It performed
  the full gated data load and all 62 inferences and per-item metric
  calculations.
- Pooled headline-level values existed in process memory before the
  `KeyError`. This is the narrow but material correction to the earlier
  "before any aggregation" account.
- No program statement printed those pooled values before the crash, and no
  metric-bearing file was written. Under an ordinary foreground shell, the
  visible record would have been checkpoint/item preamble, 62
  `evaluated <product_id>` lines, and a traceback showing source lines and
  `KeyError: 'tp'`, not numeric confirmation metrics. A normal Python
  traceback does not print local variable values.

### What cannot be asserted

- Because the terminal/IDE output for attempts 1–2 is missing, it is not
  possible to prove that the operator did not inspect an in-memory object,
  use a debugger, evaluate a partial snippet, or otherwise recover a value
  after the traceback.
- No surviving evidence shows that this happened. In particular, the
  attempt-2 fix only adds a suffix lookup; it could not have been selected
  differently based on an IoU, and no threshold, checkpoint, cohort,
  exclusion, subgroup or metric change followed.

### Impact if bounded exposure nevertheless occurred

The two post-gate edits have **zero numeric tuning content**:

- Fix 1 makes the call match the frozen training-statistics container and
  the preregistered preprocessing. It changes no mean/std value.
- Fix 2 makes bootstrap read the already-computed threshold-suffixed counts.
  It changes no count, resample or estimator.

Thus even if a pooled number had been visible, there is no evidence it
influenced any subsequent choice. The damage is to the **"single clean
execution / no researcher degrees of freedom" claim**, not to the numerical
provenance of the published estimate. The cohort should still be treated as
consumed, and no additional confirmation pass is authorized by this
addendum.

---

## 6. Final-run protocol reconciliation

| Check | Evidence | Verdict |
|---|---|---|
| Preregistration identity | recorded sha256 `4e2b25f4…d540b4`; current file rehashes identical | **PASS** |
| Checkpoint | `50c18825e4a1773cce1aaaf5990a670ea3d267d8060d73531c2b244c47786fda`, 57,417,176 B; current rehash identical; mtime 2026-12-07 | **PASS** |
| metrics/config hashes | `6537461d…786fc`, `eeaffac0…f84e`; current rehashes identical | **PASS** |
| Thresholds / pad | 0.40 primary, 0.50 secondary, pad [416,416] in code and `RESULTS.json` | **PASS** |
| Cohort | 26 registered; 25 usable; 1 missing `CNA10K-R00227-C00072` (`MISSING_NO_2020_EO`); `exclusions=[]` | **PASS** |
| Items | 62 expected / 62 evaluated; CSV 62 rows over 25 units; no positive-only filtering | **PASS** |
| Training-pool reproduction | 481 usable / 0 skipped; B2 mean 0.0717297, B8 0.1555335 | **PASS** |
| Bootstrap design | 10,000 resamples, seed 20261208, 23 clusters, cluster-level counts; independent recomputation from CSV matched every recorded CI exactly | **PASS** |
| Why 23 clusters, not 24 | the pre-declared missing unit `R00227-C00072` was a singleton; the two 2-unit clusters remain intact, leaving 21 singletons + 2 pairs = 23 | **PASS / explained** |
| Headline @0.40 | IoU `0.08189559798826689`, CI `[0.009702951948641294, 0.13470129366556244]`; F1 `0.1513927926882184`; TP/FP/FN 27,389 / 264,750 / 42,299 | **PASS** |
| Secondary @0.50 | IoU/F1/P/R 0; TP 0, FP 5, FN 69,688 | **PASS / collapse reproduced** |
| Regional results | province/segment/quartile values in the report match `RESULTS.json` (Jiangsu 0.165701; Shandong 0.019017; Zhejiang 0.012508; Hebei 0.008235; Fujian 0.039600; Guangdong 0.000287; Guangxi/Tianjin 0; segments YELLOW_SEA 0.165701, EAST_CHINA_SEA 0.020888, BOHAI_YELLOW 0.015660, SOUTH_CHINA_SEA 0.000274; Q4/top quartile 0.109370, recall 0.432531) | **PASS** |
| No post-result exclusion | `exclusions=[]`; all 62 expected rows present; no later result edit | **PASS** |
| Published JSON integrity | `3c43ec56334c0c07a647a4e77856e51a17bc159afda10cedcbe5942bb83af146` for both work and phase2 copies; exactly matches ledger | **PASS** |
| Label audit (final process) | 2,073 opens; 124 confirmation records / 25 cells; 62 CMSA + 62 CM-SSM; all `gated=true`; 0 violations | **PASS for attempt 3 only** |
| F3/F4/F6 | checksum, threshold/pad and ≤2 unusable conditions satisfied | **PASS** |
| F1/F2 | registry 26 and queue/disjointness assertions completed before evaluation; no mismatch aborted the run | **PASS by control flow** |
| **F5** | 481-item reproduction passed; **all-unit manifest-grid vs label-header equality was not coded/asserted**; only 4 cells were manually checked at freeze | **PARTIAL / GRID EQUALITY UNKNOWN** |
| **F7** | script changed after gated label reads and before result writes, twice; changes were semantic-preserving defect repairs | **LITERAL TRIGGER; DISCLOSED** |

Additional audit limitation: `gated=true` in the audit means the process was
running under `--execute`; it is not a per-open proof that the open occurred
inside `run_gated_evaluation`. The outside-gate hard failure and code order
nevertheless show that confirmation labels are opened by the staged-sample
loader in the evaluation path, not by selection or dev statistics.

---

## 7. Required corrections to historical wording

The original files should remain untouched. The following exact corrections
should be quoted in any errata, PR description or manuscript provenance
note.

### 7.1 Final report, "Execution integrity", bullets 1–2 (lines 14–20)

**Original:**

> attempts 1-2 crashed on implementation (plumbing) bugs BEFORE any result
> was persisted or any confirmatory metric was observed — attempt 1 before
> inference, attempt 2 after all 62 deterministic CPU inferences but before
> aggregation.

**Required replacement/qualification:**

> attempts 1-2 aborted on implementation defects before any result was
> persisted. Attempt 1 aborted at first-item normalization after that
> item's label support had been read and before model inference. Attempt 2
> completed all 62 deterministic CPU inferences and per-item metric
> calculations and had computed both pooled threshold-level confusion/metric
> dictionaries in memory when it aborted in the first cluster-bootstrap
> aggregation; subgroup, per-unit and bootstrap-CI aggregation were not
> reached. No aggregate or per-item metric value was printed by the program
> or written to disk, and the final summary print was not reached. Raw
> terminal output for attempts 1-2 was not preserved, so operator visibility
> of in-memory values cannot be affirmatively excluded (UNKNOWN_BOUNDED).
> Both fixes were exception-driven plumbing repairs and did not change any
> frozen numerical semantic.

Also replace:

> Attempt 3 completed and is the single preregistered result.

with:

> Attempt 3 completed and is the **single published result**; it followed
> two failed gated passes, one of which had already completed all 62
> inferences and pooled metric computation.

### 7.2 Final report, label-audit bullet (lines 21–22)

**Original:**

> Label audit: 2,073 raster opens logged; 124 confirmation-unit label opens,
> ALL inside the gated path; zero outside-gate access.

**Required qualification:**

> The **successful attempt-3 process** logged 2,073 raster opens, including
> 124 confirmation-unit label opens (25 cells), all marked gated, with zero
> outside-gate violations. Audits for attempts 1-2 were not persisted; code
> order implies approximately 2 confirmation-label opens in attempt 1 and
> 124 in attempt 2, all after the Owner-gated `--execute` path had begun.

### 7.3 Final report, honest-rejection section (lines 77–82)

**Original:**

> None triggered: registry/queue/checksum verified, grid equality asserted
> on all evaluated units, 62/62 items evaluated, …

**Required correction:**

> F1–F4 and F6 were satisfied. **F7 was literally triggered**: the evaluation
> script was repaired twice after gated label access and before results were
> written, although both edits restored the frozen semantics and did not
> touch checkpoint, threshold, cohort membership, exclusions, metric
> definitions or bootstrap design. **F5 is only partially evidenced**: the
> 481-item training reproduction passed, but the all-unit manifest-grid vs
> label-header equality assertion was not implemented; the separate grid
> equality remains UNKNOWN. EO and labels were nevertheless reprojected onto
> the same per-unit label grid during scoring. Accordingly the verdict is
> **CONFIRMATION_EXECUTED — NUMERICALLY CONSISTENT, WITH DISCLOSED
> EXECUTION/PROTOCOL DEVIATIONS**, not an unqualified "none triggered / single
> clean execution".

### 7.4 Final report, interpretation 1 (lines 48–54)

The phrase

> with no researcher degree of freedom

must be qualified, because post-gate code edits occurred and the raw failed-run
transcripts are missing. Recommended wording:

> no result-dependent researcher degree of freedom is evidenced: the only
> post-gate edits were forced by exceptions and did not tune or redefine any
> reported quantity; however, the preregistered one-pass/F7 cleanliness was
> not literally preserved, and operator visibility of in-memory intermediate
> values during attempt 2 cannot be independently excluded.

### 7.5 Consumption ledger, attempt 2 `detail`

**Original fragment:**

> … crashed in cluster_bootstrap (KeyError 'tp': per-item rows carry
> threshold-suffixed keys tp_<tag>) BEFORE any aggregation or write.

**Required replacement:**

> … crashed in the first cluster_bootstrap call (KeyError 'tp': per-item
> rows carry threshold-suffixed keys tp_<tag>) AFTER all 62 per-item metric
> rows and both pooled threshold-level metric dictionaries had been computed
> in memory, but BEFORE bootstrap CIs, subgroup/per-unit aggregation, any
> result print, or any write. No file was written.

### 7.6 Consumption ledger, attempt 1 `detail`

Append:

> The first sorted item's staged sample had already loaded, including one
> CMSA label read and one CM-SSM support-header open; no inference or metric
> computation had occurred. The attempt-1 audit was not persisted.

### 7.7 Consumption ledger, `consumed_at_utc` and attempt-3 `date_utc`

Clarify that `2026-12-09T10:11:32Z` records ledger finalization, while the
published result files were born at `2026-12-09T08:41:13.945–.954Z`.
Attempt-3 start/end should remain **UNKNOWN** apart from those artifact
timestamps.

### 7.8 Preregistration §6/§11 ("computes and writes results once", "single pass")

Add an erratum note (do not edit the frozen preregistration): the completed
**published** pass wrote results once, but there were two earlier aborted
gated passes and therefore repeated label reads/inferences. The one-shot
guard prevented reruns only after `RESULTS.json` existed; it did not prevent
post-failure reruns before any file existed.

---

## 8. Recommended disposition

1. Keep the published numbers and the `CONSUMED_CONFIRMATORY` status; nothing
   in this audit justifies a second confirmation or any re-analysis that
   reads the cohort again.
2. Attach this addendum and `CONFIRMATORY_ATTEMPT_TIMELINE.json` to the same
   evidence bundle as the final report and ledger; reference them from the
   PR/errata rather than rewriting `fc218a4`.
3. In any manuscript or claim registry, replace "single clean execution with
   no researcher degrees of freedom" with the narrower statement in §7.4.
4. If F7 is interpreted literally by the Owner or a journal auditor, label
   the confirmation as **completed with a disclosed post-gate implementation
   repair**, not as a protocol-perfect one-shot execution. The scientific
   estimate itself remains exactly the frozen-threshold, frozen-checkpoint
   result and is fully reproducible from the published per-item CSV.
5. Preserve any newly discovered terminal/IDE evidence; if an attempt-1/2
   transcript later surfaces, upgrade/downgrade `UNKNOWN_BOUNDED` based on
   what it actually shows.
