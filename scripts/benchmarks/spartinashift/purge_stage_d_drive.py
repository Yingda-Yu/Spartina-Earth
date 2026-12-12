#!/usr/bin/env python3
"""Purge the Stage D Drive folder after local-integrity verification.

Phase IV incident playbook (Google Drive quota exhaustion): the consumer
Drive 15 GB shared quota filled mid-export. Local landed copies are
canonical (full sha256 recompute in the acceptance QA); the Drive copies
of verified-landed products are deleted to free quota for the remaining
export scope. Only files inside folder SpartinaSetStageD are touched;
v0.2 / pilot historical artifacts in other folders are never accessed.

Every deletion is logged to work/spartinaset/stage_d/qa/drive_purge_log.json.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "src"))

from spartina.data.gee import driveio  # noqa: E402

FOLDER = "SpartinaSetStageD"
QA_DIR = REPO_ROOT / "work/spartinaset/stage_d/qa"
LOG = QA_DIR / "drive_purge_log.json"
MIN_FREE_TARGET_GB = 6.5  # remaining 443 products est ~5.8 GB + headroom


def main() -> int:
    service = driveio._service()
    res = service.about().get(fields="storageQuota").execute()
    q = res.get("storageQuota", {})
    usage = int(q.get("usage", 0))
    limit = int(q.get("limit", 0))
    print(f"Drive usage before: {usage/1024**3:.2f} / {limit/1024**3:.2f} GB")

    # resolve folder id by name (export tasks use folder NAME, Drive API
    # needs the id)
    fres = service.files().list(
        q=("name = 'SpartinaSetStageD' and mimeType = "
           "'application/vnd.google-apps.folder' and trashed = false"),
        fields="files(id,name)", pageSize=5).execute()
    folders = fres.get("files", [])
    if not folders:
        raise SystemExit("Drive folder SpartinaSetStageD not found")
    folder_id = folders[0]["id"]

    query = f"'{folder_id}' in parents and trashed = false"
    deleted, freed = [], 0
    page_token = None
    while True:
        resp = service.files().list(
            q=query, fields="nextPageToken, files(id,name,size)",
            pageSize=200, pageToken=page_token).execute()
        for f in resp.get("files", []):
            name = f.get("name", "")
            if not name.startswith("spartinaset_staged_"):
                continue  # only Stage D revision files in this folder
            service.files().delete(fileId=f["id"]).execute()
            size = int(f.get("size", 0) or 0)
            freed += size
            deleted.append({"id": f["id"], "name": name, "size": size})
        page_token = resp.get("nextPageToken")
        if not page_token:
            break

    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text(json.dumps({
        "purged_utc": datetime.now(UTC).isoformat(),
        "folder": FOLDER, "n_deleted": len(deleted),
        "freed_bytes": freed,
        "deleted": deleted}, indent=2) + "\n", "utf-8")
    print(f"deleted {len(deleted)} files, freed {freed/1024**3:.2f} GB")
    res2 = service.about().get(fields="storageQuota").execute()
    usage2 = int(res2.get("storageQuota", {}).get("usage", 0))
    print(f"Drive usage after: {usage2/1024**3:.2f} GB "
          f"(free {(limit-usage2)/1024**3:.2f} GB)")
    if limit - usage2 < MIN_FREE_TARGET_GB * 1024**3:
        print("WARNING: freed space below target; may need Owner decision "
              "on historical v0.2 artifacts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
