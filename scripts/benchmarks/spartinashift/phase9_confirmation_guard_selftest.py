#!/usr/bin/env python3
"""Offline Phase IX self-test for the confirmation guard.

The default mode creates a temporary directory, writes synthetic checkpoint /
protocol / code files, exercises the state machine, and deletes the fixture.
It never accepts a cohort or raster path and never imports the Phase VI runner.
"""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from spartina.evaluation.confirmation_guard import (
    AttemptGuard,
    OwnerApproval,
    build_execution_bundle,
)


def run_selftest() -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="spartina-phase9-synthetic-") as raw:
        root = Path(raw)
        checkpoint = root / "synthetic.ckpt"
        checkpoint.write_bytes(b"synthetic-only")
        cohort = root / "synthetic-cohort.json"
        cohort.write_text('{"unit_ids": ["synthetic-unit"]}\n', encoding="utf-8")
        prereg = root / "SYNTHETIC_PREREG.md"
        prereg.write_text("# synthetic protocol\n", encoding="utf-8")
        code = root / "synthetic_runner.py"
        code.write_text("THRESHOLDS = (0.40, 0.50)\n", encoding="utf-8")
        bundle = build_execution_bundle(
            cohort_id="synthetic-development-fixture",
            protocol_version="synthetic-v1",
            checkpoint=checkpoint,
            cohort_definition=cohort,
            preregistration=prereg,
            code_files={"synthetic_runner": code},
            thresholds={"frozen": 0.40, "secondary": 0.50},
            environment={"scope": "synthetic-self-test"},
        )
        guard = AttemptGuard(
            root / "state",
            cohort_id="synthetic-development-fixture",
            protocol_version="synthetic-v1",
            checkpoint_sha256=bundle["files"]["checkpoint"]["sha256"],
            consumed_ledger_path=None,
        )
        attempt_id = guard.start(bundle)
        report = {
            "status": "PASS",
            "n_expected": 1,
            "n_checked": 1,
            "checked_item_ids": ["synthetic-item"],
            "failures": [],
            "declared_resampling": [],
        }
        guard.complete_preflight(
            report,
            expected_item_ids=["synthetic-item"],
            checks={name: True for name in ("F1", "F2", "F3", "F4", "F5")},
        )
        guard.lock_label_access(
            OwnerApproval(
                "synthetic-approval",
                protocol_version="synthetic-v1",
                bundle_sha256=bundle["bundle_sha256"],
            )
        )
        guard.inference_started()
        guard.aggregation_started()
        checkpoint_path = guard.write_first_aggregation_checkpoint(
            {"n_items": 0, "synthetic": True}, output_dir=root / "results"
        )
        result = guard.persist_results(
            {"RESULTS.json": '{"synthetic": true}\n'},
            output_dir=root / "results",
        )
        guard.close()
        return {
            "status": "PASS",
            "scope": "TEMPORARY_SYNTHETIC_FIXTURE_ONLY",
            "attempt_id": attempt_id,
            "grid_contract": "PREFLIGHT_REPORT_ACCEPTED",
            "aggregation_checkpoint": str(checkpoint_path),
            "persisted_files": sorted(result["files"]),
            "protected_cohort_access": False,
            "inference_on_real_data": False,
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--self-test-fixtures",
        action="store_true",
        required=True,
        help="run only the temporary synthetic fixture lifecycle",
    )
    parser.parse_args()
    print(json.dumps(run_selftest(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
