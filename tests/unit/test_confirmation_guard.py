"""Synthetic tests for future-confirmation protocol hardening.

These tests create rasters only under pytest temporary directories.  They never
open Stage D labels, run inference, or invoke the historical Phase VI runner.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from spartina.evaluation import confirmation_guard as cg


def _grid(crs: str = "EPSG:32633", *, dx: float = 30.0, dy: float = 30.0) -> cg.GridSpec:
    return cg.GridSpec(
        crs=crs,
        transform=(dx, 0.0, 500000.0, 0.0, -dy, 4000000.0),
        height=4,
        width=5,
        pixel_size=(dx, dy),
    )


def _write_raster(path: Path, grid: cg.GridSpec, *, value: int = 1) -> Path:
    rasterio = pytest.importorskip("rasterio")
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=grid.height,
        width=grid.width,
        count=1,
        dtype="uint8",
        crs=grid.crs,
        transform=grid.transform,
    ) as dst:
        dst.write(np.full((grid.height, grid.width), value, dtype=np.uint8), 1)
    return path


def _header_item(
    root: Path, item_id: str, *, label: cg.GridSpec, pred: cg.GridSpec
) -> cg.GridContractItem:
    label_path = _write_raster(root / f"{item_id}_label.tif", label, value=3)
    pred_path = _write_raster(root / f"{item_id}_pred.tif", pred, value=1)
    return cg.GridContractItem(
        item_id=item_id,
        reference=_grid(),
        label=cg.GridSpec.from_raster_header(label_path),
        prediction=cg.GridSpec.from_raster_header(pred_path),
    )


def _preflight_checks() -> dict[str, bool]:
    """Synthetic state-machine inputs, not evidence about a real cohort."""

    return {name: True for name in ("F1", "F2", "F3", "F4", "F5")}


def _pass_report(item_ids: list[str]) -> dict[str, Any]:
    return {
        "status": "PASS",
        "n_expected": len(item_ids),
        "n_checked": len(item_ids),
        "checked_item_ids": item_ids,
        "failures": [],
        "declared_resampling": [],
    }


def _bundle(
    tmp_path: Path,
    *,
    protocol: str = "protocol-v1",
    checkpoint_content: bytes = b"synthetic-checkpoint-not-a-model",
) -> dict[str, Any]:
    ckpt = tmp_path / "synthetic.ckpt"
    ckpt.write_bytes(checkpoint_content)
    cohort = tmp_path / "cohort.json"
    cohort.write_text('{"units": ["synthetic-unit"]}\n', encoding="utf-8")
    prereg = tmp_path / "PREREG.md"
    prereg.write_text("# synthetic preregistration\n", encoding="utf-8")
    code = tmp_path / "future_runner.py"
    code.write_text("THRESHOLD = 0.40\n", encoding="utf-8")
    return cg.build_execution_bundle(
        cohort_id="synthetic-cohort",
        protocol_version=protocol,
        checkpoint=ckpt,
        cohort_definition=cohort,
        preregistration=prereg,
        code_files={"future_runner": code},
        thresholds={"frozen": 0.40, "secondary": 0.50},
        environment={"python": "synthetic-test"},
    )


def _guard(tmp_path: Path, bundle: dict[str, Any], **kwargs: Any) -> cg.AttemptGuard:
    return cg.AttemptGuard(
        tmp_path / "guard-state",
        cohort_id=bundle["cohort_id"],
        protocol_version=bundle["protocol_version"],
        checkpoint_sha256=bundle["files"]["checkpoint"]["sha256"],
        consumed_ledger_path=None,
        **kwargs,
    )


def _locked_guard(tmp_path: Path, bundle: dict[str, Any]) -> cg.AttemptGuard:
    guard = _guard(tmp_path, bundle)
    guard.start(bundle)
    guard.complete_preflight(
        _pass_report(["synthetic-item"]),
        expected_item_ids=["synthetic-item"],
        checks=_preflight_checks(),
    )
    guard.lock_label_access(
        cg.OwnerApproval(
            approval_id="owner-test-approval",
            protocol_version=bundle["protocol_version"],
            bundle_sha256=bundle["bundle_sha256"],
        )
    )
    return guard


def test_grid_headers_detect_shape_transform_and_crs_across_all_items(tmp_path: Path) -> None:
    items = [
        _header_item(tmp_path, "item-0", label=_grid("EPSG:4326"), pred=_grid()),
        _header_item(
            tmp_path,
            "item-1",
            label=_grid(),
            pred=cg.GridSpec(
                crs=_grid().crs,
                transform=(30.0, 0.0, 500030.0, 0.0, -30.0, 4000000.0),
                height=4,
                width=5,
            ),
        ),
        _header_item(
            tmp_path,
            "item-2",
            label=cg.GridSpec(
                crs=_grid().crs,
                transform=_grid().transform,
                height=3,
                width=5,
            ),
            pred=_grid(),
        ),
    ]
    report = cg.audit_grid_contract(items, [f"item-{i}" for i in range(3)])
    assert report["status"] == "FAIL"
    assert report["n_expected"] == report["n_checked"] == 3
    assert report["checked_item_ids"] == ["item-0", "item-1", "item-2"]
    failures = {(f["item_id"], f["role"]): set(f["differences"]) for f in report["failures"]}
    assert failures[("item-0", "label")] == {"crs"}
    assert failures[("item-1", "prediction")] == {"transform"}
    assert failures[("item-2", "label")] == {"shape"}
    with pytest.raises(cg.GridContractError) as caught:
        cg.verify_grid_contract(items, ["item-0", "item-1", "item-2"])
    assert len(caught.value.report["checked_item_ids"]) == 3


def test_grid_pixel_size_and_missing_item_are_hard_failures(tmp_path: Path) -> None:
    mismatch = cg.GridSpec(
        crs=_grid().crs,
        transform=(20.0, 0.0, 500000.0, 0.0, -20.0, 4000000.0),
        height=4,
        width=5,
        pixel_size=(20.0, 20.0),
    )
    item = _header_item(tmp_path, "item-0", label=_grid(), pred=mismatch)
    report = cg.audit_grid_contract([item], ["item-0", "item-1"])
    roles = {(f["item_id"], f["role"]) for f in report["failures"]}
    assert ("item-0", "prediction") in roles
    assert ("item-1", "item") in roles
    prediction_failure = next(
        f for f in report["failures"] if f["item_id"] == "item-0" and f["role"] == "prediction"
    )
    assert "pixel_size" in prediction_failure["differences"]


def test_explicit_resampling_is_recorded_not_silent(tmp_path: Path) -> None:
    source = cg.GridSpec(
        crs=_grid().crs,
        transform=(10.0, 0.0, 500000.0, 0.0, -10.0, 4000000.0),
        height=12,
        width=15,
    )
    item = cg.GridContractItem("item-0", reference=_grid(), label=_grid(), prediction=source)
    declaration = cg.ResamplingDeclaration(
        item_id="item-0",
        role="prediction",
        method="average_to_reference_grid",
        reason="declared native-resolution secondary input",
        protocol_version="protocol-v1",
    )
    report = cg.verify_grid_contract(
        [item],
        ["item-0"],
        declarations=[declaration],
        protocol_version="protocol-v1",
    )
    assert report["status"] == "PASS"
    assert report["declared_resampling"][0]["method"] == "average_to_reference_grid"
    with pytest.raises(cg.GridContractError):
        cg.verify_grid_contract([item], ["item-0"], protocol_version="protocol-v1")


def test_successful_lifecycle_atomic_results_and_one_shot(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path)
    guard = _guard(tmp_path, bundle)
    attempt_id = guard.start(bundle)
    assert guard.state == "PREFLIGHT"
    with pytest.raises(cg.InvalidTransitionError):
        guard.lock_label_access(
            cg.OwnerApproval(
                "approval",
                protocol_version="protocol-v1",
                bundle_sha256=bundle["bundle_sha256"],
            )
        )
    guard.complete_preflight(
        _pass_report(["item-0"]),
        expected_item_ids=["item-0"],
        checks=_preflight_checks(),
    )
    with guard.record_transcripts() as paths:
        print("synthetic raw transcript line", flush=True)
        guard.lock_label_access(
            cg.OwnerApproval(
                "owner-1",
                protocol_version="protocol-v1",
                bundle_sha256=bundle["bundle_sha256"],
            )
        )
        guard.inference_started()
        guard.aggregation_started()
        with pytest.raises(cg.InvalidTransitionError):
            guard.persist_results({"RESULTS.json": "{}"}, output_dir=tmp_path / "results")
        checkpoint = guard.write_first_aggregation_checkpoint(
            {"pooled": {"iou": None}, "n_items": 0}, output_dir=tmp_path / "results"
        )
        manifest = guard.persist_results(
            {"RESULTS.json": '{"verdict": "SYNTHETIC"}\n', "RESULTS.csv": "item\n"},
            output_dir=tmp_path / "results",
        )
    assert checkpoint.is_file()
    assert (tmp_path / "results/RESULTS.json").is_file()
    assert not list((tmp_path / "results").glob("*.tmp"))
    assert manifest["attempt_id"] == attempt_id
    assert "synthetic raw transcript line" in paths["stdout"].read_text(encoding="utf-8")
    assert guard.state == "PERSISTED"
    states = [r["to_state"] for r in guard.journal_records()]
    assert states == [
        "PREFLIGHT",
        "PREFLIGHT",
        "LOCKED_LABEL_ACCESS",
        "INFERENCE",
        "AGGREGATION",
        "AGGREGATION",
        "AGGREGATION",
        "PERSISTED",
    ]
    guard.close()

    replay = _guard(tmp_path, bundle)
    with pytest.raises(cg.OneShotError):
        replay.start(bundle)
    replay.close()

    bumped = cg.AttemptGuard(
        tmp_path / "guard-state",
        cohort_id="synthetic-cohort",
        protocol_version="protocol-v2",
        checkpoint_sha256=bundle["files"]["checkpoint"]["sha256"],
        consumed_ledger_path=None,
    )
    bumped_bundle = {**bundle, "protocol_version": "protocol-v2"}
    bumped_bundle["bundle_sha256"] = cg.bundle_digest(bumped_bundle)
    with pytest.raises(cg.OneShotError, match="already has persisted results"):
        bumped.start(bumped_bundle)
    bumped.close()


def test_approval_must_match_exact_bundle_and_preflight_must_be_complete(
    tmp_path: Path,
) -> None:
    bundle = _bundle(tmp_path)
    guard = _guard(tmp_path, bundle)
    guard.start(bundle)
    with pytest.raises(cg.GridContractError):
        guard.complete_preflight(
            _pass_report(["item-0"]),
            expected_item_ids=["item-0", "item-1"],
            checks=_preflight_checks(),
        )
    with pytest.raises(cg.ConfirmationGuardError, match="missing required preflight"):
        guard.complete_preflight(
            _pass_report(["item-0"]), expected_item_ids=["item-0"], checks={}
        )
    guard.complete_preflight(
        _pass_report(["item-0"]),
        expected_item_ids=["item-0"],
        checks=_preflight_checks(),
    )
    with pytest.raises(cg.ApprovalError, match="exact frozen execution bundle"):
        guard.lock_label_access(
            cg.OwnerApproval(
                "wrong-bundle",
                protocol_version="protocol-v1",
                bundle_sha256="0" * 64,
            )
        )
    assert guard.state == "PREFLIGHT"
    guard.close()


def test_same_protocol_cannot_switch_checkpoint_after_lock(tmp_path: Path) -> None:
    first_bundle = _bundle(tmp_path)
    first = _locked_guard(tmp_path, first_bundle)
    first.close()
    second_bundle = _bundle(
        tmp_path, checkpoint_content=b"different-synthetic-checkpoint"
    )
    assert second_bundle["files"]["checkpoint"]["sha256"] != first_bundle["files"]["checkpoint"][
        "sha256"
    ]
    second = _guard(tmp_path, second_bundle)
    with pytest.raises(cg.OneShotError, match="different checkpoint"):
        second.start(second_bundle)
    second.close()


def test_code_mutation_after_label_lock_is_detected(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path)
    guard = _locked_guard(tmp_path, bundle)
    code_path = Path(bundle["files"]["code:future_runner"]["path"])
    code_path.write_text("THRESHOLD = 0.99  # post-lock mutation\n", encoding="utf-8")
    with pytest.raises(cg.ProtocolMutationError) as caught:
        guard.inference_started()
    assert any("code:future_runner" in str(change) for change in caught.value.changes)
    assert guard.state == "FAILED"
    guard.close()

    replay = _guard(tmp_path, bundle)
    with pytest.raises(cg.OneShotError):
        replay.start(bundle)
    replay.close()


def test_duplicate_process_lock_refuses_second_live_process(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path)
    first = _guard(tmp_path, bundle)
    first.start(bundle)
    second = _guard(tmp_path, bundle)
    with pytest.raises(cg.DuplicateProcessLockError):
        second.start(bundle)
    first.close()
    second.close()


def test_crash_before_persist_is_journaled_and_blocks_restart(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path)
    bundle_path = tmp_path / "frozen-bundle.json"
    bundle_path.write_text(json.dumps(bundle), encoding="utf-8")
    state_dir = tmp_path / "guard-state"
    child_code = r"""
import json, os, sys
from pathlib import Path
from spartina.evaluation.confirmation_guard import AttemptGuard, OwnerApproval
root = Path(sys.argv[1])
bundle = json.loads((root / "frozen-bundle.json").read_text())
guard = AttemptGuard(
    root / "guard-state", cohort_id=bundle["cohort_id"],
    protocol_version=bundle["protocol_version"],
    checkpoint_sha256=bundle["files"]["checkpoint"]["sha256"],
    consumed_ledger_path=None,
)
guard.start(bundle)
guard.complete_preflight({"status": "PASS", "n_expected": 1,
                          "n_checked": 1, "checked_item_ids": ["i"],
                          "failures": []},
                         expected_item_ids=["i"],
                         checks={k: True for k in ("F1", "F2", "F3", "F4", "F5")})
guard.lock_label_access(OwnerApproval(
    "crash-test", protocol_version="protocol-v1",
    bundle_sha256=bundle["bundle_sha256"]))
os._exit(97)
"""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2] / "src")
    completed = subprocess.run(
        [sys.executable, "-c", child_code, str(tmp_path)],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert completed.returncode == 97, completed.stderr

    replay = _guard(tmp_path, bundle)
    with pytest.raises(cg.OneShotError, match="crash"):
        replay.start(bundle)
    replay.close()
    journal = next(state_dir.glob("synthetic-cohort--*/journal.jsonl"))
    records = [json.loads(line) for line in journal.read_text(encoding="utf-8").splitlines()]
    assert records[-1]["to_state"] == "LOCKED_LABEL_ACCESS"
    assert not list(state_dir.glob("synthetic-cohort--*/persisted.json"))


def test_journal_tampering_is_detected(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path)
    guard = _guard(tmp_path, bundle)
    guard.start(bundle)
    guard.close()
    lines = guard.journal_path.read_text(encoding="utf-8").splitlines()
    record = json.loads(lines[0])
    record["payload"]["tampered"] = True
    lines[0] = json.dumps(record, sort_keys=True)
    guard.journal_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    reopened = _guard(tmp_path, bundle)
    with pytest.raises(cg.JournalError):
        reopened.start(bundle)
    reopened.close()


def test_real_consumed_ledger_refuses_stage_d_id_and_all_26_units() -> None:
    ledger = cg.DEFAULT_CONSUMED_LEDGER
    assert ledger.is_file()
    prereg = ledger.parent / "CONFIRMATORY_EVALUATION_PREREGISTRATION.md"
    prereg_ids = set(re.findall(r"`(CNA10K-R\d{5}-C\d{5})`", prereg.read_text(encoding="utf-8")))
    assert prereg_ids == cg.STAGE_D_EVAL_UNIT_IDS
    cg.assert_cohort_unconsumed("unrelated-synthetic-cohort", ledger_path=ledger)
    with pytest.raises(cg.CohortConsumedError):
        cg.assert_cohort_unconsumed("stage_d_eval", ledger_path=ledger)
    assert len(cg.STAGE_D_EVAL_UNIT_IDS) == 26
    for unit_id in cg.STAGE_D_EVAL_UNIT_IDS:
        with pytest.raises(cg.CohortConsumedError):
            cg.assert_cohort_unconsumed(
                "renamed-future-cohort", unit_ids=[unit_id], ledger_path=ledger
            )
        with pytest.raises(cg.CohortConsumedError):
            cg.assert_cohort_unconsumed(unit_id, ledger_path=ledger)

    guard = cg.AttemptGuard(
        Path("/definitely/not/used"),
        cohort_id="stage_d_eval",
        protocol_version="any-future-version",
        checkpoint_sha256="0" * 64,
        consumed_ledger_path=ledger,
    )
    with pytest.raises(cg.CohortConsumedError):
        guard.start({})
