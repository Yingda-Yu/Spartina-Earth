#!/usr/bin/env python3
"""Stage D automated Drive storage rotation supervisor.

Owner requirement (Phase V P0, 2026-12-06): solve the recurring Drive
quota exhaustion (Pilot83 + Stage D) with an automated
EXPORT -> DOWNLOAD -> VERIFY -> BACKUP/RECOVERY CHECK -> CLEANUP -> RESUME
loop. The supervisor wraps the resumable Stage D export driver:

  1. drives the export driver to completion (waits for an already-running
     instance instead of starting a duplicate);
  2. classifies terminal product failures (QUOTA / NETWORK / AUTH /
     SOURCE_REJECTION / QA_FAILURE / other) -- storage quota errors are
     never interpreted as remote-sensing data-quality issues;
  3. VERIFY: independently recomputes sha256 + size of every landed file
     from the per-product manifests (each product verified once per
     campaign, recorded in a verify cache);
  4. CLEANUP: deletes ONLY Drive transfer files whose local canonical
     copy exists AND matches its manifest sha256 (never in-flight
     downloads, never failed-verification files, never sole copies,
     never other projects' files, never the v0.2 historical artifacts
     in other folders, never the trash);
  5. appends every deleted Drive file to DRIVE_CLEANUP_LEDGER.jsonl
     (Drive ID, name, local path, size, sha256, deletion time);
  6. re-queries the live quota after cleanup;
  7. resets exhausted task records to PENDING (attempts -> 0, result ->
     {}, errors history retained) and resumes the driver.

If free space is insufficient the loop still proceeds round by round:
each round lands what fits, then rotates. The loop terminates only when
every eligible product has a terminal state (LANDED, or a non-quota
failure that must be reported honestly) or when a non-quota failure
class blocks progress.

Outputs (Owner-required):
  work/spartinaset/stage_d/qa/GEE_STORAGE_ROTATION_REPORT.md
  work/spartinaset/stage_d/qa/DRIVE_CLEANUP_LEDGER.jsonl
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "src"))

from spartina.data.gee import driveio  # noqa: E402

DRIVER = (REPO_ROOT / "scripts/benchmarks/spartinashift"
          / "export_spartinaset_stage_d_products.py")
EXPORT_WORK = REPO_ROOT / "work/spartinaset/stage_d/export"
PRODUCT_DIR = EXPORT_WORK / "products"
MANIFEST_DIR = EXPORT_WORK / "manifests"
PROGRESS_JSON = EXPORT_WORK / "export_progress_stage_d.json"
TASK_STORE = EXPORT_WORK / "tasks/task_store.json"
QA_DIR = REPO_ROOT / "work/spartinaset/stage_d/qa"
LEDGER_JSONL = QA_DIR / "DRIVE_CLEANUP_LEDGER.jsonl"
VERIFY_CACHE = QA_DIR / "stage_d_verified_products.json"
ROTATION_REPORT = QA_DIR / "GEE_STORAGE_ROTATION_REPORT.md"

TOTAL_PRODUCTS = 813
SAFETY_MARGIN_GB = 0.30
FREE_TARGET_GB = 5.0       # resume export when at least this much is free
MAX_ROUNDS = 12
MAX_NONQUOTA_FAILURES_BLOCK = 30

PY = sys.executable


def utcnow() -> str:
    return datetime.now(UTC).isoformat()


def drive_quota() -> tuple[int, int]:
    service = driveio._service()
    res = service.about().get(fields="storageQuota").execute()
    q = res.get("storageQuota", {})
    return int(q.get("usage", 0)), int(q.get("limit", 0))


def progress() -> dict:
    return json.loads(PROGRESS_JSON.read_text("utf-8"))


def landed_pids(prog: dict) -> set[str]:
    products = prog.get("products", [])
    return {r["product_id"] for r in products
            if r.get("state") == "LANDED"}


def failure_class(detail: str) -> str:
    d = detail.lower()
    if "not enough space" in d or "storage quota" in d:
        return "QUOTA_FAILURE"
    if "no drive file matching" in d:
        # GEE task COMPLETED but transfer file absent (purged in an
        # earlier full-folder cleanup while the product was not yet
        # downloaded) -> recoverable: resubmit the deterministic export
        return "DOWNLOAD_MISSING_RECOVERABLE"
    if "deadline exceeded" in d or "timed out" in d or "timeout" in d \
            or "connection" in d or "unreachable" in d or "reset" in d:
        return "NETWORK_FAILURE"
    if "auth" in d or "credentials" in d or "401" in d or "403" in d:
        return "AUTH_FAILURE"
    if "rejection" in d or "rejected" in d:
        return "SOURCE_REJECTION"
    if "qa" in d or "grid" in d or "mask" in d:
        return "QA_FAILURE"
    return "OTHER"


def new_failures_since(prog: dict, since_utc: str) -> list[dict]:
    """Failures recorded after `since_utc` (campaign round scoped)."""
    out = []
    for f in prog.get("failures", []):
        if str(f.get("utc", "")) > since_utc:
            out.append(f)
    return out


# --------------------------------------------------------------- verify

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_landed(pids: set[str]) -> tuple[set[str], list[str]]:
    """Independently recompute sha256+size for every file of every
    product in `pids` not yet verified this campaign (cache-backed).
    Returns (verified_pids, failed_pids)."""
    cache: dict = {}
    if VERIFY_CACHE.exists():
        cache = json.loads(VERIFY_CACHE.read_text("utf-8"))
    verified, failed = set(), []
    for pid in sorted(pids):
        if cache.get(pid) == "OK":
            verified.add(pid)
            continue
        mf = MANIFEST_DIR / f"{pid}.json"
        if not mf.exists():
            failed.append(pid)
            continue
        try:
            doc = json.loads(mf.read_text("utf-8"))
            ok = True
            for f in doc.get("landed_files", []):
                local = Path(f["local_uri"])
                if f.get("drive_file_name") and (
                        not local.exists()
                        or local.stat().st_size != int(f["size_bytes"])
                        or sha256_file(local) != str(f["sha256"])):
                    ok = False
                    break
            if ok:
                cache[pid] = "OK"
                verified.add(pid)
            else:
                cache[pid] = "FAIL"
                failed.append(pid)
        except Exception:
            cache[pid] = "FAIL"
            failed.append(pid)
        VERIFY_CACHE.parent.mkdir(parents=True, exist_ok=True)
        VERIFY_CACHE.write_text(json.dumps(cache, indent=1, sort_keys=True),
                                "utf-8")
    return verified, failed


# --------------------------------------------------------------- cleanup

def local_landed_names(pids: set[str]) -> dict[str, dict]:
    """Map Drive file name -> {path, size, sha256} for verified products
    (only files actually transferred through Drive; locally derived
    components like dualpol_valid_v2 have drive_file_name None)."""
    out: dict[str, dict] = {}
    for pid in pids:
        mf = MANIFEST_DIR / f"{pid}.json"
        doc = json.loads(mf.read_text("utf-8"))
        for f in doc.get("landed_files", []):
            name = f.get("drive_file_name")
            if name:
                out[name] = {"path": str(f["local_uri"]),
                             "size": int(f["size_bytes"]),
                             "sha256": str(f["sha256"])}
    return out


def purge_verified(verified_pids: set[str]) -> tuple[int, int, int]:
    """Delete Drive transfer files with a verified local canonical copy.
    Never touches: files without local verified match (possible
    in-flight or not-yet-downloaded), other folders/projects, the
    v0.2 historical artifacts, or the trash. Appends each deletion to
    DRIVE_CLEANUP_LEDGER.jsonl. Returns (n_deleted, freed_bytes,
    n_kept_unverified)."""
    service = driveio._service()
    res = service.about().get(fields="storageQuota").execute()
    limit = int(res.get("storageQuota", {}).get("limit", 0))

    fres = service.files().list(
        q=("name = 'SpartinaSetStageD' and mimeType = "
           "'application/vnd.google-apps.folder' and trashed = false"),
        fields="files(id,name)", pageSize=5).execute()
    folders = fres.get("files", [])
    if not folders:
        return 0, 0, 0
    folder_id = folders[0]["id"]

    landed = local_landed_names(verified_pids)
    deleted, freed, kept = 0, 0, 0
    page_token = None
    LEDGER_JSONL.parent.mkdir(parents=True, exist_ok=True)
    while True:
        resp = service.files().list(
            q=f"'{folder_id}' in parents and trashed = false",
            fields="nextPageToken, files(id,name,size)",
            pageSize=200, pageToken=page_token).execute()
        for f in resp.get("files", []):
            name = f.get("name", "")
            if not name.startswith("spartinaset_staged_"):
                kept += 1
                continue  # foreign file: never touch
            match = landed.get(name)
            if match is None:
                kept += 1
                continue  # no verified local copy: never purge
            service.files().delete(fileId=f["id"]).execute()
            size = int(f.get("size", 0) or 0)
            freed += size
            deleted += 1
            with LEDGER_JSONL.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({
                    "deleted_utc": utcnow(),
                    "drive_file_id": f["id"],
                    "drive_name": name,
                    "local_path": match["path"],
                    "size_bytes": size,
                    "sha256": match["sha256"],
                    "folder": "SpartinaSetStageD",
                }) + "\n")
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    usage2, _ = drive_quota()
    print(f"[rotate] purged {deleted} files, freed {freed/1024**3:.2f} GB; "
          f"kept {kept} unverified/foreign; Drive free now "
          f"{(limit - usage2)/1024**3:.2f} GB", flush=True)
    return deleted, freed, kept


# ---------------------------------------------------------------- reset

def reset_orphan_completed_tasks() -> int:
    """Recover products whose GEE tasks completed but whose Drive
    transfer files no longer exist (purged in an earlier full-folder
    cleanup while the product was not yet downloaded). Such tasks are
    stuck: adoption re-checks the Drive file and fails again. Reset
    their records to PENDING (errors history retained) so the driver
    resubmits the deterministic export. A component whose LOCAL file
    already exists is left alone -- it will be re-verified at landing.
    Returns count."""
    from spartina.data.gee import driveio as _dio
    service = _dio._service()
    fres = service.files().list(
        q=("name = 'SpartinaSetStageD' and mimeType = "
           "'application/vnd.google-apps.folder' and trashed = false"),
        fields="files(id,name)", pageSize=5).execute()
    if not fres.get("files"):
        return 0
    folder_id = fres["files"][0]["id"]
    drive_names: set[str] = set()
    page_token = None
    while True:
        resp = service.files().list(
            q=f"'{folder_id}' in parents and trashed = false",
            fields="nextPageToken, files(name)", pageSize=200,
            pageToken=page_token).execute()
        for f in resp.get("files", []):
            drive_names.add(f["name"])
        page_token = resp.get("nextPageToken")
        if not page_token:
            break

    prog_doc = progress()
    failed = {r["product_id"] for r in prog_doc.get("products", [])
              if r.get("state") == "EXPORT_FAILED"}
    ts_doc = json.loads(TASK_STORE.read_text("utf-8"))
    tasks = ts_doc["tasks"]
    n = 0
    for rec in tasks.values():
        if rec.get("state") != "COMPLETED":
            continue
        rid = str(rec.get("request_id", ""))
        parts = rid.split(":")
        if len(parts) < 3 or parts[0] != "sd" or parts[1] not in failed:
            continue
        result = rec.get("result") or {}
        fname = str(result.get("description") or "")
        if not fname.startswith("spartinaset_staged_"):
            continue
        if fname in drive_names:
            continue  # file still on Drive: adoption can proceed
        local = PRODUCT_DIR / fname
        if local.exists():
            continue  # already downloaded locally: keep COMPLETED
        rec["errors"] = (rec.get("errors") or []) + [{
            "utc": utcnow(),
            "note": "reset to PENDING by rotation supervisor: task "
                    "COMPLETED but Drive file missing (recoverable "
                    "DOWNLOAD_MISSING; deterministic export, safe "
                    "resubmission)"}]
        rec["state"] = "PENDING"
        rec["attempts"] = 0
        rec["result"] = {}
        n += 1
    if n:
        ts_doc["updated_utc"] = utcnow()
        TASK_STORE.write_text(json.dumps(ts_doc, indent=1), "utf-8")
    print(f"[rotate] orphan recovery: reset {n} COMPLETED task record(s) "
          f"with missing Drive+local files to PENDING", flush=True)
    return n


def reset_exhausted_tasks() -> int:
    """Reset FAILED task records (quota-exhausted) to PENDING so the
    driver resubmits them; errors history is retained. Returns count."""
    ts_doc = json.loads(TASK_STORE.read_text("utf-8"))
    tasks = ts_doc["tasks"]
    n = 0
    for rec in tasks.values():
        if rec.get("state") == "FAILED":
            # RUNNING records are left alone: the driver adopts them via
            # their backend task id; only FAILED records are resubmitted.
            rec["errors"] = (rec.get("errors") or []) + [{
                "utc": utcnow(),
                "note": "reset to PENDING by rotation supervisor "
                        "(quota-round exhaustion)"}]
            rec["state"] = "PENDING"
            rec["attempts"] = 0
            rec["result"] = {}
            n += 1
    if n:
        ts_doc["updated_utc"] = utcnow()
        TASK_STORE.write_text(json.dumps(ts_doc, indent=1), "utf-8")
    print(f"[rotate] reset {n} task record(s) to PENDING", flush=True)
    return n


# ----------------------------------------------------------------- main

def driver_running() -> bool:
    out = subprocess.run(["pgrep", "-f",
                          "export_spartinaset_stage_d_products.py"],
                         capture_output=True, text=True)
    return out.returncode == 0


def run_driver(concurrency: int) -> int:
    env = dict(os.environ)
    env["SPARTINA_STAGE_D_EXPORT"] = "1"
    env.setdefault("SPARTINA_GEE_PROJECT",
                   "project-795fc21c-e217-47f3-adb")
    log = open("/tmp/stage_d_export_rotation.log", "a")
    proc = subprocess.run(
        [PY, str(DRIVER), "--concurrency", str(concurrency)],
        cwd=str(REPO_ROOT), env=env, stdout=log, stderr=log)
    log.close()
    return proc.returncode


def main() -> int:
    QA_DIR.mkdir(parents=True, exist_ok=True)
    usage, limit = drive_quota()
    print(f"[rotate] start {utcnow()}; Drive "
          f"{usage/1024**3:.2f}/{limit/1024**3:.2f} GB free "
          f"{(limit-usage)/1024**3:.2f} GB", flush=True)

    rounds: list[dict] = []
    for rnd in range(1, MAX_ROUNDS + 1):
        round_started = utcnow()
        if driver_running():
            print(f"[rotate] round {rnd}: waiting for running driver",
                  flush=True)
            while driver_running():
                time.sleep(60)
        else:
            usage, limit = drive_quota()
            free_gb = (limit - usage) / 1024**3
            if free_gb < SAFETY_MARGIN_GB:
                # purge BEFORE launching: never start a round without
                # enough Drive space for the first downloads
                prog_pre = progress()
                pre_landed = landed_pids(prog_pre)
                pre_verified, pre_vfail = verify_landed(pre_landed)
                print(f"[rotate] round {rnd}: pre-launch rotation "
                      f"(free {free_gb:.2f} GB; verified {len(pre_verified)},"
                      f" verify-fail {len(pre_vfail)})", flush=True)
                purge_verified(pre_verified)
                reset_exhausted_tasks()
                usage, limit = drive_quota()
                free_gb = (limit - usage) / 1024**3
                if free_gb < SAFETY_MARGIN_GB:
                    print("[rotate] insufficient free space even after "
                          "pre-launch purge; stopping for Owner decision",
                          flush=True)
                    break
            conc = 20 if free_gb >= 1.0 else 8
            print(f"[rotate] round {rnd}: launch driver (conc {conc}, "
                  f"free {free_gb:.2f} GB)", flush=True)
            run_driver(conc)

        prog = progress()
        landed = landed_pids(prog)
        states = prog.get("states", {})
        fails = new_failures_since(prog, round_started)
        classes = Counter(failure_class(str(f.get("detail", "")))
                          for f in fails)
        landed_bytes = int(prog.get("total_landed_bytes", 0))
        rounds.append({
            "round": rnd, "started_utc": round_started,
            "ended_utc": utcnow(), "landed_products": len(landed),
            "states": states, "landed_bytes": landed_bytes,
            "new_failure_classes": dict(classes)})

        # recovery/backup check: verify ALL landed products once
        verified, vfailed = verify_landed(landed)
        print(f"[rotate] round {rnd}: landed {len(landed)}, verified "
              f"{len(verified)}, verify-fail {len(vfailed)}", flush=True)

        usage, limit = drive_quota()
        free_gb = (limit - usage) / 1024**3
        remaining = TOTAL_PRODUCTS - len(landed)
        quota_blocked = classes.get("QUOTA_FAILURE", 0) > 0 or (
            remaining > 0 and free_gb < SAFETY_MARGIN_GB)

        if remaining == 0:
            print("[rotate] all products terminal", flush=True)
            break
        if vfailed:
            print(f"[rotate] WARNING: {len(vfailed)} landed products "
                  f"failed verification; not purging those Drive files",
                  flush=True)
        if quota_blocked:
            # BACKUP/RECOVERY CHECK already done (verify_landed): local
            # canonical copies exist and hash-match. Now cleanup+resume.
            purge_verified(verified)
            reset_exhausted_tasks()
            usage, limit = drive_quota()
            free_gb = (limit - usage) / 1024**3
            if free_gb < SAFETY_MARGIN_GB:
                print("[rotate] insufficient free space even after "
                      "purge; stopping for Owner decision", flush=True)
                break
        elif classes and classes.get("QUOTA_FAILURE", 0) == 0:
            if classes.get("DOWNLOAD_MISSING_RECOVERABLE", 0) > 0:
                # stuck orphaned tasks: recover and re-enter the loop
                reset_orphan_completed_tasks()
                continue
            nonquota = sum(v for k, v in classes.items()
                           if k not in ("QUOTA_FAILURE",
                                        "DOWNLOAD_MISSING_RECOVERABLE"))
            if nonquota >= MAX_NONQUOTA_FAILURES_BLOCK:
                print(f"[rotate] {nonquota} non-quota failures block "
                      f"progress; stopping", flush=True)
                break
        time.sleep(10)

    # ------------------------------------------------ write report
    final_prog = progress()
    final_states = final_prog.get("states", {})
    usage, limit = drive_quota()
    lines = [
        "# Stage D automated Drive storage rotation report", "",
        f"- generated: {utcnow()}",
        "- driver: export_spartinaset_stage_d_products.py "
        "(resumable, task-store adoption)",
        f"- final product states: {json.dumps(final_states)}",
        f"- landed bytes: {int(final_prog.get('total_landed_bytes', 0))/1024**3:.2f} GB",
        f"- Drive at report time: {usage/1024**3:.2f}/{limit/1024**3:.2f} GB",
        f"- rounds executed: {len(rounds)}", "",
        "| round | ended_utc | landed | landed GB | new failures (class) |",
        "|---|---|---|---|---|",
    ]
    for r in rounds:
        lines.append(
            f"| {r['round']} | {r['ended_utc'][:19]} | "
            f"{r['landed_products']} | {r['landed_bytes']/1024**3:.2f} | "
            f"{json.dumps(r['new_failure_classes'])} |")
    lines += ["", "## Safety rules honoured", "",
              "- only Stage D transfer files in folder SpartinaSetStageD "
              "purged; each purge requires a verified local canonical copy "
              "(sha256 recompute in-campaign);",
              "- never purged: unverified/in-flight files, other projects, "
              "v0.2 historical artifacts, trash;",
              "- every deletion logged to DRIVE_CLEANUP_LEDGER.jsonl;",
              "- quota errors classified QUOTA_FAILURE, never as data "
              "quality;", ""]
    ROTATION_REPORT.write_text("\n".join(lines), "utf-8")
    print(f"[rotate] report written: {ROTATION_REPORT}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
