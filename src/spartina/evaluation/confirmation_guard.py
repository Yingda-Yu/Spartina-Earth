"""Protocol hardening for future confirmatory evaluations.

This module is deliberately independent of the historical Phase VI runner and
never opens label pixels.  Its grid helper reads raster *headers only* during
preflight.  A future runner must not call ``rasterio.DatasetReader.read`` on
confirmation labels until :meth:`AttemptGuard.lock_label_access` succeeds.

The guard provides:

* whole-cohort, all-item label/prediction/reference grid checks;
* a deterministic execution-bundle digest for all frozen scientific inputs;
* an append-only, hash-chained attempt journal and inter-process lock;
* consumed-cohort refusal (including the historical 26 ``stage_d_eval`` IDs);
* post-lock code/checkpoint/input mutation refusal;
* raw stdout/stderr tee paths, a first aggregation checkpoint, and atomic
  no-clobber result commits.

It cannot prove that an Owner approval identifier is authentic; the caller is
responsible for binding that identifier to a real Owner decision.  It also
cannot prevent someone from bypassing it with a separate script.  Its purpose
is to make the safe path explicit, auditable, and difficult to bypass
accidentally.  Synthetic tests should always use temporary directories.
"""

from __future__ import annotations

import contextlib
import copy
import fcntl
import hashlib
import importlib.metadata
import io
import json
import math
import os
import platform
import re
import sys
import tempfile
import uuid
from collections.abc import Collection, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, TextIO, cast

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONSUMED_LEDGER = (
    REPO_ROOT
    / "benchmarks/spartinashift/v1_benchmark/phase2/"
    "CONFIRMATORY_COHORT_CONSUMPTION_LEDGER.json"
)

# Metadata copied from the frozen preregistration §5.  No label path or pixel
# is constructed from this set.  Any future cohort intersecting this set is
# refused when the historical CONSUMED_CONFIRMATORY ledger is supplied.
STAGE_D_EVAL_UNIT_IDS = frozenset(
    {
        "CNA10K-R00218-C00057",
        "CNA10K-R00223-C00044",
        "CNA10K-R00226-C00070",
        "CNA10K-R00227-C00072",
        "CNA10K-R00229-C00078",
        "CNA10K-R00230-C00077",
        "CNA10K-R00230-C00080",
        "CNA10K-R00231-C00081",
        "CNA10K-R00234-C00086",
        "CNA10K-R00273-C00139",
        "CNA10K-R00277-C00146",
        "CNA10K-R00279-C00144",
        "CNA10K-R00286-C00145",
        "CNA10K-R00293-C00148",
        "CNA10K-R00304-C00153",
        "CNA10K-R00332-C00147",
        "CNA10K-R00334-C00161",
        "CNA10K-R00368-C00141",
        "CNA10K-R00378-C00131",
        "CNA10K-R00403-C00138",
        "CNA10K-R00403-C00140",
        "CNA10K-R00406-C00144",
        "CNA10K-R00409-C00120",
        "CNA10K-R00411-C00120",
        "CNA10K-R00426-C00107",
        "CNA10K-R00428-C00111",
    }
)

State = Literal[
    "PREFLIGHT",
    "LOCKED_LABEL_ACCESS",
    "INFERENCE",
    "AGGREGATION",
    "PERSISTED",
    "FAILED",
]

_ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "PREFLIGHT": frozenset({"LOCKED_LABEL_ACCESS", "FAILED"}),
    "LOCKED_LABEL_ACCESS": frozenset({"INFERENCE", "FAILED"}),
    "INFERENCE": frozenset({"AGGREGATION", "FAILED"}),
    "AGGREGATION": frozenset({"PERSISTED", "FAILED"}),
    "PERSISTED": frozenset(),
    "FAILED": frozenset(),
}
_GATED_STATES = frozenset({"LOCKED_LABEL_ACCESS", "INFERENCE", "AGGREGATION", "PERSISTED"})
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


class ConfirmationGuardError(RuntimeError):
    """Base class for protocol hardening failures."""


class CohortConsumedError(ConfirmationGuardError):
    """A consumed cohort or one of its protected units was requested again."""


class OneShotError(ConfirmationGuardError):
    """A prior gated/persisted attempt forbids another attempt."""


class DuplicateProcessLockError(ConfirmationGuardError):
    """Another live process holds the lock for this evaluation key."""


class ProtocolMutationError(ConfirmationGuardError):
    """A frozen bundle input changed after label access was locked."""

    def __init__(self, changes: Sequence[Mapping[str, Any]]) -> None:
        self.changes = list(changes)
        super().__init__(f"frozen execution bundle changed after lock: {self.changes}")


class ApprovalError(ConfirmationGuardError):
    """The Owner approval record does not match this protocol version."""


class InvalidTransitionError(ConfirmationGuardError):
    """The requested state transition violates the state machine."""


class JournalError(ConfirmationGuardError):
    """The append-only journal is missing, malformed, or tampered with."""


class GridContractError(ConfirmationGuardError):
    """One or more expected items failed the grid contract."""

    def __init__(self, report: Mapping[str, Any]) -> None:
        self.report = dict(report)
        super().__init__(
            f"grid contract failed for {len(self.report.get('failures', []))} "
            f"role checks across {len(self.report.get('checked_item_ids', []))} checked items; "
            f"see report failures: {self.report.get('failures', [])[:3]}"
        )


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def canonical_json(value: Any) -> str:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str
    )


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _json_bytes(value: Any) -> bytes:
    text = json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, default=str) + "\n"
    return text.encode("utf-8")


def _fsync_directory(path: Path) -> None:
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    fd = os.open(path, flags)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_write_bytes(
    path: str | Path,
    data: bytes,
    *,
    overwrite: bool = False,
) -> Path:
    """Write bytes through a same-directory temporary file.

    With ``overwrite=False`` the final link is exclusive: an existing result
    can never be replaced silently.  The temporary file is fsynced before it
    becomes visible at the destination.
    """

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if overwrite:
            os.replace(tmp, target)
        else:
            try:
                os.link(tmp, target)
            except FileExistsError as exc:
                raise OneShotError(f"refusing to overwrite existing artifact: {target}") from exc
            tmp.unlink()
        _fsync_directory(target.parent)
    finally:
        if tmp.exists():
            tmp.unlink()
    return target


def atomic_write_json(path: str | Path, value: Any, *, overwrite: bool = False) -> Path:
    return atomic_write_bytes(path, _json_bytes(value), overwrite=overwrite)


def _resolution(value: Any) -> tuple[float, float]:
    if isinstance(value, Mapping):
        return float(value["x"]), float(value["y"])
    if isinstance(value, Sequence) and len(value) >= 2:
        return float(value[0]), float(value[1])
    raise ValueError(f"invalid pixel size/resolution: {value!r}")


def _close(a: float, b: float) -> bool:
    return math.isclose(float(a), float(b), rel_tol=1e-12, abs_tol=1e-9)


def _crs_equal(a: Any, b: Any) -> bool:
    try:
        from rasterio.crs import CRS

        return bool(CRS.from_user_input(a) == CRS.from_user_input(b))
    except Exception:
        return str(a).strip().upper() == str(b).strip().upper()


@dataclass(frozen=True)
class GridSpec:
    """Declared or observed north-up/affine raster grid.

    ``pixel_size`` is compared independently in addition to the six affine
    coefficients.  For rotated grids callers must supply the actual affine
    transform; the origin convenience constructor is north-up only.
    """

    crs: str
    transform: tuple[float, ...]
    height: int
    width: int
    pixel_size: tuple[float, float] | None = None

    def __post_init__(self) -> None:
        transform = tuple(float(v) for v in self.transform)
        if len(transform) != 6 or not all(math.isfinite(v) for v in transform):
            raise ValueError(f"transform must contain six finite coefficients: {self.transform!r}")
        if self.height <= 0 or self.width <= 0:
            raise ValueError("raster height and width must be positive")
        if not str(self.crs).strip() or str(self.crs).strip().upper() in {"NONE", "UNKNOWN"}:
            raise ValueError("CRS must be explicitly declared and known")
        if self.pixel_size is None:
            # Lengths of the first two affine column vectors also handle
            # rotated rasters; transform equality remains a separate check.
            pixel_size = (
                math.hypot(transform[0], transform[1]),
                math.hypot(transform[3], transform[4]),
            )
        else:
            pixel_size = (float(self.pixel_size[0]), float(self.pixel_size[1]))
        if pixel_size[0] <= 0 or pixel_size[1] <= 0:
            raise ValueError(f"invalid pixel size: {pixel_size!r}")
        object.__setattr__(self, "transform", transform)
        object.__setattr__(self, "pixel_size", pixel_size)

    @property
    def resolution(self) -> tuple[float, float]:
        return cast(tuple[float, float], self.pixel_size)

    @classmethod
    def from_rasterio(cls, src: Any) -> GridSpec:
        return cls(
            crs=str(src.crs),
            transform=tuple(src.transform)[:6],
            height=int(src.height),
            width=int(src.width),
            pixel_size=(float(src.res[0]), float(src.res[1])),
        )

    @classmethod
    def from_raster_header(cls, path: str | Path) -> GridSpec:
        """Read only raster metadata; this method never calls ``read``."""

        import rasterio

        with rasterio.open(path) as src:
            return cls.from_rasterio(src)

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> GridSpec:
        height = int(value["height"])
        width = int(value["width"])
        if value.get("crs") is None:
            raise ValueError(f"grid mapping has no explicit CRS: {value!r}")
        crs = value["crs"]
        pixel_size = (
            _resolution(value["pixel_size"])
            if "pixel_size" in value
            else _resolution(value["resolution"])
            if "resolution" in value
            else None
        )
        if "transform" in value:
            transform = tuple(float(v) for v in value["transform"])
        elif "origin" in value:
            if pixel_size is None:
                pixel_size = (30.0, 30.0)
            ox, oy = (float(v) for v in value["origin"])
            px, py = pixel_size
            transform = (px, 0.0, ox, 0.0, -py, oy)
        else:
            raise ValueError(f"grid mapping needs transform or origin: {value!r}")
        return cls(
            crs=str(crs),
            transform=transform,
            height=height,
            width=width,
            pixel_size=pixel_size,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "crs": self.crs,
            "transform": list(self.transform),
            "height": self.height,
            "width": self.width,
            "pixel_size": list(self.resolution),
        }


def grid_differences(reference: GridSpec, observed: GridSpec) -> dict[str, Any]:
    """Return all differing grid components for one role (no fail-fast)."""

    differences: dict[str, Any] = {}
    if not _crs_equal(reference.crs, observed.crs):
        differences["crs"] = {"reference": reference.crs, "observed": observed.crs}
    if (reference.height, reference.width) != (observed.height, observed.width):
        differences["shape"] = {
            "reference": [reference.height, reference.width],
            "observed": [observed.height, observed.width],
        }
    resolution_equal = all(
        _close(a, b)
        for a, b in zip(reference.resolution, observed.resolution, strict=True)
    )
    if not resolution_equal:
        differences["pixel_size"] = {
            "reference": list(reference.resolution),
            "observed": list(observed.resolution),
        }
    bad_indices = [
        i
        for i, (a, b) in enumerate(zip(reference.transform, observed.transform, strict=True))
        if not _close(a, b)
    ]
    if bad_indices:
        differences["transform"] = {
            "indices": bad_indices,
            "reference": list(reference.transform),
            "observed": list(observed.transform),
        }
    return differences


@dataclass(frozen=True)
class GridContractItem:
    item_id: str
    reference: GridSpec
    label: GridSpec
    prediction: GridSpec


@dataclass(frozen=True)
class ResamplingDeclaration:
    """Explicit authorization for a source-grid mismatch.

    The declaration names the item/role/method and protocol version.  It is not
    permission for silent reprojection: every use is included in the preflight
    report.  Any resampled arrays used for scoring must still be materialized
    on ``reference``; runtime prediction checks enforce that output grid.
    """

    item_id: str
    role: Literal["label", "prediction"]
    method: str
    reason: str
    protocol_version: str


def audit_grid_contract(
    items: Sequence[GridContractItem],
    expected_item_ids: Collection[str],
    *,
    declarations: Sequence[ResamplingDeclaration] = (),
    protocol_version: str | None = None,
) -> dict[str, Any]:
    """Check every expected item and aggregate all failures.

    ``expected_item_ids`` is mandatory so that an omitted item is a failure
    rather than a shorter-looking successful loop.  Both label and prediction
    grids are checked for every item.
    """

    expected = list(dict.fromkeys(str(v) for v in expected_item_ids))
    by_id: dict[str, GridContractItem] = {}
    duplicates: list[str] = []
    for contract in items:
        if contract.item_id in by_id:
            duplicates.append(contract.item_id)
        by_id[contract.item_id] = contract
    declaration_map = {(d.item_id, d.role): d for d in declarations}
    failures: list[dict[str, Any]] = []
    declared_uses: list[dict[str, Any]] = []

    for item_id in expected:
        item = by_id.get(item_id)
        if item is None:
            failures.append({"item_id": item_id, "role": "item", "differences": {"missing": True}})
            continue
        for role in ("label", "prediction"):
            observed = getattr(item, role)
            differences = grid_differences(item.reference, observed)
            if not differences:
                continue
            declaration = declaration_map.get((item_id, role))  # type: ignore[arg-type]
            valid_declaration = (
                declaration is not None
                and bool(declaration.method.strip())
                and (protocol_version is None or declaration.protocol_version == protocol_version)
            )
            if valid_declaration and declaration is not None:
                declared_uses.append(
                    {
                        "item_id": item_id,
                        "role": role,
                        "method": declaration.method,
                        "reason": declaration.reason,
                        "protocol_version": declaration.protocol_version,
                        "source_differences": differences,
                        "output_must_match_reference": True,
                    }
                )
            else:
                failures.append(
                    {"item_id": item_id, "role": role, "differences": differences}
                )

    expected_set = set(expected)
    for unexpected in sorted(set(by_id) - expected_set):
        failures.append(
            {"item_id": unexpected, "role": "item", "differences": {"unexpected": True}}
        )
    for duplicate in sorted(set(duplicates)):
        failures.append(
            {"item_id": duplicate, "role": "item", "differences": {"duplicate": True}}
        )

    checked = [item_id for item_id in expected if item_id in by_id]
    return {
        "schema_version": 1,
        "status": "PASS" if not failures else "FAIL",
        "n_expected": len(expected),
        "n_checked": len(checked),
        "checked_item_ids": checked,
        "failures": failures,
        "declared_resampling": declared_uses,
    }


def verify_grid_contract(
    items: Sequence[GridContractItem],
    expected_item_ids: Collection[str],
    *,
    declarations: Sequence[ResamplingDeclaration] = (),
    protocol_version: str | None = None,
) -> dict[str, Any]:
    report = audit_grid_contract(
        items,
        expected_item_ids,
        declarations=declarations,
        protocol_version=protocol_version,
    )
    if report["status"] != "PASS":
        raise GridContractError(report)
    return report


def verify_prediction_grid(
    *, item_id: str, reference: GridSpec, prediction: GridSpec
) -> None:
    differences = grid_differences(reference, prediction)
    if differences:
        report = {
            "status": "FAIL",
            "n_expected": 1,
            "n_checked": 1,
            "checked_item_ids": [item_id],
            "failures": [{"item_id": item_id, "role": "prediction", "differences": differences}],
            "declared_resampling": [],
        }
        raise GridContractError(report)


def _file_digest(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"path": str(path), "exists": False}
    return {
        "path": str(path),
        "exists": True,
        "bytes": path.stat().st_size,
        "sha256": sha256_file(path),
    }


def capture_environment() -> dict[str, Any]:
    packages: dict[str, str] = {}
    for name in ("numpy", "rasterio", "torch", "segmentation-models-pytorch"):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = "NOT_INSTALLED"
    return {
        "python": platform.python_version(),
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "packages": packages,
    }


def build_execution_bundle(
    *,
    cohort_id: str,
    protocol_version: str,
    checkpoint: str | Path,
    cohort_definition: str | Path,
    preregistration: str | Path,
    code_files: Sequence[str | Path] | Mapping[str, str | Path],
    thresholds: Mapping[str, Any],
    environment: Mapping[str, Any] | None = None,
    extra_files: Mapping[str, str | Path] | None = None,
    git_commit: str | None = None,
    root: str | Path | None = None,
    required_preflight_checks: Collection[str] = ("F1", "F2", "F3", "F4", "F5"),
) -> dict[str, Any]:
    """Freeze all scientific inputs before label-pixel access.

    ``code_files`` should include the future runner, grid/data loader,
    metrics, bootstrap/model code, and this guard.  Environment variables are
    intentionally not captured wholesale because they may contain secrets.
    """

    root_path = Path(root).resolve() if root is not None else None

    def label_for(path: Path, explicit: str | None = None) -> str:
        if explicit is not None:
            return explicit
        resolved = path.resolve()
        if root_path is not None:
            try:
                return resolved.relative_to(root_path).as_posix()
            except ValueError:
                pass
        return str(resolved)

    files: dict[str, Any] = {
        "checkpoint": _file_digest(Path(checkpoint)),
        "cohort_definition": _file_digest(Path(cohort_definition)),
        "preregistration": _file_digest(Path(preregistration)),
    }
    if isinstance(code_files, Mapping):
        for label, path in sorted(code_files.items()):
            files[f"code:{label}"] = _file_digest(Path(path))
    else:
        for raw_path in sorted((Path(p) for p in code_files), key=lambda p: str(p)):
            files[f"code:{label_for(raw_path)}"] = _file_digest(raw_path)
    for label, path in sorted((extra_files or {}).items()):
        files[f"extra:{label}"] = _file_digest(Path(path))

    manifest: dict[str, Any] = {
        "schema_version": 1,
        "cohort_id": cohort_id,
        "protocol_version": protocol_version,
        "git_commit": git_commit,
        "files": files,
        "thresholds": dict(thresholds),
        "required_preflight_checks": sorted(set(required_preflight_checks)),
        "environment_is_live": environment is None,
        "environment": dict(environment) if environment is not None else capture_environment(),
    }
    for role, record in files.items():
        if not record.get("exists"):
            raise FileNotFoundError(f"execution bundle input missing ({role}): {record['path']}")
    manifest["bundle_sha256"] = sha256_bytes(canonical_json(manifest).encode("utf-8"))
    return manifest


def bundle_digest(manifest: Mapping[str, Any]) -> str:
    body = {k: v for k, v in manifest.items() if k != "bundle_sha256"}
    return sha256_bytes(canonical_json(body).encode("utf-8"))


def bundle_mutations(manifest: Mapping[str, Any]) -> list[dict[str, Any]]:
    changes: list[dict[str, Any]] = []
    expected_digest = manifest.get("bundle_sha256")
    if not isinstance(expected_digest, str) or bundle_digest(manifest) != expected_digest:
        changes.append({"role": "manifest", "reason": "bundle_digest_mismatch"})
    for role, frozen in manifest.get("files", {}).items():
        current = _file_digest(Path(frozen["path"]))
        if not current.get("exists") or current.get("sha256") != frozen.get("sha256"):
            changes.append({"role": role, "frozen": frozen, "current": current})
    if manifest.get("environment_is_live"):
        current_environment = capture_environment()
        if current_environment != manifest.get("environment"):
            changes.append(
                {
                    "role": "environment",
                    "frozen": manifest.get("environment"),
                    "current": current_environment,
                }
            )
    return changes


@dataclass(frozen=True)
class OwnerApproval:
    """A recorded Owner decision identifier, not a cryptographic attestation."""

    approval_id: str
    protocol_version: str
    bundle_sha256: str
    approved_by: str = "OWNER"
    approved_at_utc: str = ""
    note: str = ""

    def as_dict(self) -> dict[str, str]:
        return {
            "approval_id": self.approval_id,
            "protocol_version": self.protocol_version,
            "bundle_sha256": self.bundle_sha256,
            "approved_by": self.approved_by,
            "approved_at_utc": self.approved_at_utc,
            "note": self.note,
        }


def _normalized_cohort(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")


def assert_cohort_unconsumed(
    cohort_id: str,
    *,
    unit_ids: Collection[str] = (),
    ledger_path: str | Path | None = DEFAULT_CONSUMED_LEDGER,
) -> None:
    """Refuse consumed cohorts and any cohort containing a protected unit.

    ``ledger_path=None`` is only for isolated synthetic fixtures.  Production
    callers should retain the default so the historical 26-unit ledger cannot
    be bypassed by renaming ``stage_d_eval``.
    """

    if ledger_path is None:
        return
    path = Path(ledger_path)
    if not path.is_file():
        raise FileNotFoundError(f"consumed-cohort ledger not found: {path}")
    ledger = json.loads(path.read_text(encoding="utf-8"))
    entries = [ledger]
    for extra in ledger.get("consumed_cohorts", []):
        if isinstance(extra, Mapping):
            entries.append(extra)

    requested = _normalized_cohort(cohort_id)
    requested_units = set(unit_ids)
    for entry in entries:
        if entry.get("status") != "CONSUMED_CONFIRMATORY":
            continue
        cohort = entry.get("cohort", {})
        definition = str(cohort.get("definition", entry.get("definition", "")))
        entry_id = str(cohort.get("cohort_id", entry.get("cohort_id", "")))
        aliases = {_normalized_cohort(entry_id)} if entry_id else set()
        aliases.update(
            _normalized_cohort(v)
            for v in entry.get("aliases", [])
            if isinstance(v, str)
        )
        known_units = set(entry.get("unit_ids", [])) | set(cohort.get("unit_ids", []))
        is_stage_d = "stage_d_eval" in definition or "stage_d_eval" in json.dumps(entry)
        if is_stage_d:
            known_units.update(STAGE_D_EVAL_UNIT_IDS)
            aliases.update(
                {
                    "stage_d_eval",
                    "stage_d_eval_26",
                    "26_unit_stage_d_eval_cohort",
                    "phase6_confirmatory_26",
                }
            )
        normalized_known_units = {_normalized_cohort(unit) for unit in known_units}
        id_match = bool(requested) and requested in aliases | normalized_known_units
        unit_match = bool(requested_units & known_units)
        if id_match or unit_match:
            raise CohortConsumedError(
                f"cohort {cohort_id!r} intersects consumed confirmatory cohort "
                f"{entry_id or 'stage_d_eval'}; no new inference or label-pixel "
                "access is authorized. Published metrics may still be read."
            )


class AttemptGuard:
    """Persistent one-shot state machine for one cohort/protocol/checkpoint.

    The state directory is keyed by ``cohort_id + protocol_version +
    checkpoint_sha256``.  A failed preflight may be retried because no labels
    were unlocked.  After LOCKED_LABEL_ACCESS, any further attempt under the
    same key is refused, including a crash before results were persisted.
    A changed protocol version gets a new key but still requires a matching
    OwnerApproval and can never bypass a consumed-cohort ledger.
    """

    def __init__(
        self,
        state_dir: str | Path,
        *,
        cohort_id: str,
        protocol_version: str,
        checkpoint_sha256: str,
        unit_ids: Collection[str] = (),
        consumed_ledger_path: str | Path | None = DEFAULT_CONSUMED_LEDGER,
    ) -> None:
        if not _HEX64.fullmatch(checkpoint_sha256):
            raise ValueError("checkpoint_sha256 must be 64 lowercase hex characters")
        self.cohort_id = cohort_id
        self.protocol_version = protocol_version
        self.checkpoint_sha256 = checkpoint_sha256
        self.unit_ids = tuple(unit_ids)
        self.consumed_ledger_path = consumed_ledger_path
        key_body = f"{cohort_id}\0{protocol_version}\0{checkpoint_sha256}".encode()
        key_digest = sha256_bytes(key_body)[:20]
        safe_cohort = re.sub(r"[^A-Za-z0-9_.-]+", "_", cohort_id)[:60].strip("._") or "cohort"
        self._state_root = Path(state_dir)
        self._cohort_lock_path = self._state_root / f".{safe_cohort}.cohort.lock"
        self.guard_dir = self._state_root / f"{safe_cohort}--{key_digest}"
        self.journal_path = self.guard_dir / "journal.jsonl"
        self.lock_path = self.guard_dir / "process.lock"
        self.persisted_path = self.guard_dir / "persisted.json"
        self.attempts_dir = self.guard_dir / "attempts"
        self._cohort_lock_fd: int | None = None
        self._lock_fd: int | None = None
        self._records: list[dict[str, Any]] = []
        self._attempt_id: str | None = None
        self._attempt_dir: Path | None = None
        self._state: str | None = None
        self._bundle: dict[str, Any] | None = None
        self._preflight_complete = False
        self._aggregation_checkpoint_written = False

    @property
    def attempt_id(self) -> str | None:
        return self._attempt_id

    @property
    def state(self) -> str | None:
        return self._state

    @property
    def bundle(self) -> dict[str, Any] | None:
        return self._bundle

    @property
    def transcript_paths(self) -> dict[str, Path]:
        if self._attempt_dir is None:
            raise ConfirmationGuardError("start() must precede transcript access")
        return {
            "stdout": self._attempt_dir / "raw_stdout.log",
            "stderr": self._attempt_dir / "raw_stderr.log",
        }

    def journal_records(self) -> list[dict[str, Any]]:
        return [dict(record) for record in self._records]

    def _verify_journal_file(self, path: Path) -> list[dict[str, Any]]:
        if not path.exists():
            return []
        records: list[dict[str, Any]] = []
        prev_hash = "GENESIS"
        for line_number, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            try:
                record = json.loads(line)
                stored_hash = record.pop("record_hash")
                expected_hash = sha256_bytes(canonical_json(record).encode("utf-8"))
                if record["seq"] != line_number or record["prev_hash"] != prev_hash:
                    raise ValueError("sequence or previous-hash link mismatch")
                if stored_hash != expected_hash:
                    raise ValueError("record hash mismatch")
                record["record_hash"] = stored_hash
            except Exception as exc:
                raise JournalError(f"invalid journal at line {line_number}: {exc}") from exc
            records.append(record)
            prev_hash = stored_hash
        return records

    def _verify_journal(self) -> list[dict[str, Any]]:
        return self._verify_journal_file(self.journal_path)

    def _lock_one(self, path: Path, description: str) -> int:
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            os.close(fd)
            raise DuplicateProcessLockError(
                f"another live process holds {description}: {path}"
            ) from exc
        return fd

    def _acquire_process_lock(self) -> None:
        self._state_root.mkdir(parents=True, exist_ok=True)
        self._cohort_lock_fd = self._lock_one(self._cohort_lock_path, "cohort lock")
        self.guard_dir.mkdir(parents=True, exist_ok=True)
        try:
            self._lock_fd = self._lock_one(self.lock_path, "attempt-key lock")
        except Exception:
            self.close()
            raise

    def close(self) -> None:
        for attr in ("_lock_fd", "_cohort_lock_fd"):
            fd = getattr(self, attr)
            if fd is not None:
                try:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                finally:
                    os.close(fd)
                    setattr(self, attr, None)

    def __enter__(self) -> AttemptGuard:
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        if exc is not None and self._state not in {"PERSISTED", "FAILED", None}:
            with contextlib.suppress(Exception):
                self.fail(f"{type(exc).__name__}: {exc}")
        self.close()

    def _assert_no_persisted_result_for_cohort(self) -> None:
        """Prevent a protocol-version bump from publishing this cohort twice."""

        if not self._state_root.exists():
            return
        pattern = "*--*/persisted.json"
        for marker in self._state_root.glob(pattern):
            if marker == self.persisted_path or not marker.is_file():
                continue
            try:
                record = json.loads(marker.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise JournalError(f"unreadable persisted-result marker: {marker}: {exc}") from exc
            if record.get("cohort_id") == self.cohort_id:
                raise OneShotError(
                    f"cohort {self.cohort_id!r} already has persisted results under "
                    f"protocol {record.get('protocol_version')!r}: {marker}"
                )

    def _assert_no_prior_gated_attempt(self, records: Sequence[Mapping[str, Any]]) -> None:
        self._assert_no_persisted_result_for_cohort()
        if self.persisted_path.exists():
            raise OneShotError(f"results already persisted: {self.persisted_path}")
        gated_attempts = {
            str(record["attempt_id"])
            for record in records
            if record.get("to_state") in _GATED_STATES
        }
        # Also cover a checkpoint change, which changes this guard directory's
        # key.  Every sibling journal for the same cohort/protocol is verified
        # before its gated transitions count as prior consumption.
        for journal in self._state_root.glob("*--*/journal.jsonl"):
            if journal == self.journal_path or not journal.is_file():
                continue
            sibling_records = self._verify_journal_file(journal)
            start = next((r for r in sibling_records if r.get("to_state") == "PREFLIGHT"), None)
            if start is None:
                continue
            attempt_id = str(start.get("attempt_id", ""))
            bundle_path = journal.parent / "attempts" / attempt_id / "execution_bundle.json"
            if not bundle_path.is_file():
                raise JournalError(f"prior attempt bundle is missing: {bundle_path}")
            prior_bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
            if (
                prior_bundle.get("cohort_id") == self.cohort_id
                and prior_bundle.get("protocol_version") == self.protocol_version
                and any(r.get("to_state") in _GATED_STATES for r in sibling_records)
            ):
                gated_attempts.add(attempt_id)
        if gated_attempts:
            raise OneShotError(
                "a prior attempt already reached LOCKED_LABEL_ACCESS or later "
                f"({sorted(gated_attempts)}); same-protocol retry is forbidden "
                "even after a crash, including with a different checkpoint. "
                "A changed protocol version and new Owner approval are "
                "required; consumed cohorts remain forbidden."
            )

    def start(self, bundle: Mapping[str, Any]) -> str:
        """Acquire the key and create a new PREFLIGHT attempt.

        No label-pixel read is permitted until ``lock_label_access``.  If a
        previous attempt failed during PREFLIGHT, a new preflight attempt is
        allowed; the journal retains both attempts.
        """

        assert_cohort_unconsumed(
            self.cohort_id,
            unit_ids=self.unit_ids,
            ledger_path=self.consumed_ledger_path,
        )
        if bundle.get("cohort_id") != self.cohort_id:
            raise ConfirmationGuardError("bundle cohort_id does not match guard key")
        if bundle.get("protocol_version") != self.protocol_version:
            raise ApprovalError("bundle protocol_version does not match guard key")
        checkpoint = bundle.get("files", {}).get("checkpoint", {})
        if checkpoint.get("sha256") != self.checkpoint_sha256:
            raise ConfirmationGuardError("bundle checkpoint hash does not match guard key")
        if bundle_digest(bundle) != bundle.get("bundle_sha256"):
            raise ConfirmationGuardError("execution bundle digest is invalid")

        self._acquire_process_lock()
        try:
            self._records = self._verify_journal()
            self._assert_no_prior_gated_attempt(self._records)
            attempt_id = uuid.uuid4().hex
            attempt_dir = self.attempts_dir / attempt_id
            attempt_dir.mkdir(parents=True, exist_ok=False)
            for name in ("raw_stdout.log", "raw_stderr.log"):
                (attempt_dir / name).touch(exist_ok=False)
            atomic_write_json(attempt_dir / "execution_bundle.json", bundle)
            self._attempt_id = attempt_id
            self._attempt_dir = attempt_dir
            self._bundle = copy.deepcopy(dict(bundle))
            self._state = None
            self._preflight_complete = False
            self._aggregation_checkpoint_written = False
            self._append(
                event="STATE_TRANSITION",
                to_state="PREFLIGHT",
                payload={
                    "bundle_sha256": bundle["bundle_sha256"],
                    "transcripts": {
                        "stdout": str(attempt_dir / "raw_stdout.log"),
                        "stderr": str(attempt_dir / "raw_stderr.log"),
                    },
                },
            )
            return attempt_id
        except Exception:
            self.close()
            raise

    def _require_active(self) -> None:
        if self._lock_fd is None or self._attempt_id is None or self._state is None:
            raise ConfirmationGuardError("start() must complete before this operation")

    def _append(
        self,
        *,
        event: str,
        to_state: str,
        payload: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        if self._attempt_id is None:
            raise JournalError("cannot append without an attempt_id")
        seq = len(self._records) + 1
        prev_hash = self._records[-1]["record_hash"] if self._records else "GENESIS"
        record: dict[str, Any] = {
            "schema_version": 1,
            "seq": seq,
            "attempt_id": self._attempt_id,
            "event": event,
            "from_state": self._state,
            "to_state": to_state,
            "at_utc": utc_now(),
            "pid": os.getpid(),
            "payload": dict(payload or {}),
            "prev_hash": prev_hash,
        }
        record["record_hash"] = sha256_bytes(canonical_json(record).encode("utf-8"))
        line = (json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
        fd = os.open(self.journal_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.write(fd, line)
            os.fsync(fd)
        finally:
            os.close(fd)
        self._records.append(record)
        self._state = to_state
        return record

    def _transition(self, to_state: State, payload: Mapping[str, Any] | None = None) -> None:
        self._require_active()
        assert self._state is not None
        if to_state not in _ALLOWED_TRANSITIONS[self._state]:
            raise InvalidTransitionError(f"illegal transition {self._state} -> {to_state}")
        # Hash again at the gate and at every later transition.  This closes
        # the preflight-to-label-access TOCTOU window as well as post-lock
        # edits; failure before the gate remains a retryable PREFLIGHT failure.
        self._assert_frozen_or_fail()
        self._append(event="STATE_TRANSITION", to_state=to_state, payload=payload)

    def _assert_frozen_or_fail(self) -> None:
        if self._bundle is None:
            raise ConfirmationGuardError("no frozen bundle")
        changes = bundle_mutations(self._bundle)
        if changes:
            if self._state not in {"FAILED", "PERSISTED"}:
                self._append(
                    event="STATE_TRANSITION",
                    to_state="FAILED",
                    payload={"reason": "FROZEN_BUNDLE_MUTATION_AFTER_LOCK", "changes": changes},
                )
            raise ProtocolMutationError(changes)

    def complete_preflight(
        self,
        report: Mapping[str, Any],
        *,
        expected_item_ids: Collection[str],
        checks: Mapping[str, Any] | None = None,
    ) -> None:
        """Persist and hash all preflight evidence before label access.

        ``checks`` maps every other required preflight check (for example
        ``F1_cohort``, ``F2_disjointness``, ``F3_checksums``, ``F4_thresholds``,
        ``F5_preprocessing``) to either ``True``, ``{"status": "PASS"}`` or a
        mapping containing ``passed: true``.  F6 is an output/cohort-
        sufficiency rule and is not falsified early; the future adapter must
        record its post-evaluation verdict separately.
        """

        self._require_active()
        if self._state != "PREFLIGHT" or self._preflight_complete:
            raise InvalidTransitionError("preflight can only complete once per attempt")
        if report.get("status") != "PASS":
            raise GridContractError(report)
        expected_ids = list(dict.fromkeys(str(v) for v in expected_item_ids))
        checked_ids = [str(v) for v in report.get("checked_item_ids", [])]
        expected = int(report.get("n_expected", -1))
        checked = int(report.get("n_checked", -2))
        if (
            not expected_ids
            or expected != len(expected_ids)
            or checked != expected
            or sorted(checked_ids) != sorted(expected_ids)
            or len(checked_ids) != len(set(checked_ids))
            or report.get("failures")
        ):
            raise GridContractError(report)
        check_evidence: dict[str, Any] = {}
        supplied_checks = dict(checks or {})
        missing_checks = [
            name
            for name in self._bundle.get("required_preflight_checks", [])
            if name not in supplied_checks
        ] if self._bundle is not None else []
        if missing_checks:
            raise ConfirmationGuardError(f"missing required preflight checks: {missing_checks}")
        for name, evidence in supplied_checks.items():
            if evidence is True:
                passed = True
                normalized: Any = {"status": "PASS"}
            elif isinstance(evidence, Mapping):
                passed = evidence.get("status") == "PASS" or evidence.get("passed") is True
                normalized = dict(evidence)
            else:
                passed = False
                normalized = evidence
            if not passed:
                raise ConfirmationGuardError(f"preflight check {name!r} is not PASS")
            check_evidence[name] = normalized
        if self._bundle is not None and bundle_mutations(self._bundle):
            changes = bundle_mutations(self._bundle)
            self._append(
                event="STATE_TRANSITION",
                to_state="FAILED",
                payload={"reason": "FROZEN_BUNDLE_MUTATION_BEFORE_GATE", "changes": changes},
            )
            raise ProtocolMutationError(changes)
        assert self._attempt_dir is not None
        path = self._attempt_dir / "grid_preflight.json"
        atomic_write_json(path, report)
        preflight_document = {
            "schema_version": 1,
            "attempt_id": self._attempt_id,
            "expected_item_ids": expected_ids,
            "grid_report": str(path),
            "grid_report_sha256": sha256_file(path),
            "checks": check_evidence,
            "completed_at_utc": utc_now(),
        }
        preflight_path = self._attempt_dir / "preflight.json"
        atomic_write_json(preflight_path, preflight_document)
        self._append(
            event="PREFLIGHT_COMPLETE",
            to_state="PREFLIGHT",
            payload={
                "preflight": str(preflight_path),
                "preflight_sha256": sha256_file(preflight_path),
                "grid_report": str(path),
                "grid_report_sha256": sha256_file(path),
                "n_items": checked,
                "checks": sorted(check_evidence),
            },
        )
        self._preflight_complete = True

    def lock_label_access(self, approval: OwnerApproval) -> None:
        """The only transition that authorizes label-pixel reads."""

        self._require_active()
        if self._state != "PREFLIGHT" or not self._preflight_complete:
            raise InvalidTransitionError("all preflight must pass before label access lock")
        if approval.approved_by != "OWNER" or not approval.approval_id.strip():
            raise ApprovalError("a non-empty OWNER approval_id is required")
        if approval.protocol_version != self.protocol_version:
            raise ApprovalError(
                f"approval protocol {approval.protocol_version!r} does not match "
                f"frozen protocol {self.protocol_version!r}; a new bundle is required"
            )
        if self._bundle is None or approval.bundle_sha256 != self._bundle["bundle_sha256"]:
            raise ApprovalError("approval is not bound to this exact frozen execution bundle")
        self._transition("LOCKED_LABEL_ACCESS", {"approval": approval.as_dict()})

    def inference_started(self) -> None:
        self._transition("INFERENCE")

    def aggregation_started(self) -> None:
        self._transition("AGGREGATION")

    def fail(self, error: BaseException | str) -> None:
        """Record an ordinary failure; hard kills leave the prior state intact."""

        self._require_active()
        if self._state in {"FAILED", "PERSISTED"}:
            return
        message = str(error)
        error_type = type(error).__name__ if isinstance(error, BaseException) else "RuntimeError"
        self._append(
            event="STATE_TRANSITION",
            to_state="FAILED",
            payload={"error_type": error_type, "error": message[:4000]},
        )

    def write_first_aggregation_checkpoint(
        self,
        payload: Mapping[str, Any],
        *,
        output_dir: str | Path,
    ) -> Path:
        """Persist pooled/per-item state before bootstrap or later aggregation.

        Call immediately after the first per-item and pooled aggregation,
        before cluster bootstrap CIs.  This closes the historical gap where a
        bootstrap crash left no numeric artifact at all.
        """

        self._require_active()
        if self._state != "AGGREGATION":
            raise InvalidTransitionError("aggregation checkpoint requires AGGREGATION state")
        self._assert_frozen_or_fail()
        document = {
            "schema_version": 1,
            "checkpoint_kind": "FIRST_POOLED_AGGREGATION",
            "attempt_id": self._attempt_id,
            "protocol_version": self.protocol_version,
            "bundle_sha256": self._bundle["bundle_sha256"] if self._bundle else None,
            "written_at_utc": utc_now(),
            "payload": dict(payload),
        }
        path = Path(output_dir) / "AGGREGATION_CHECKPOINT.json"
        atomic_write_json(path, document)
        self._append(
            event="AGGREGATION_CHECKPOINT_WRITTEN",
            to_state="AGGREGATION",
            payload={"path": str(path), "sha256": sha256_file(path)},
        )
        self._aggregation_checkpoint_written = True
        return path

    def persist_results(
        self,
        files: Mapping[str, str | bytes],
        *,
        output_dir: str | Path,
    ) -> dict[str, Any]:
        """Atomically publish result files and set the one-shot commit marker.

        All temporary files are complete and fsynced before exclusive linking
        makes them visible.  A persistence intent is journaled first, so a
        crash between renames cannot be mistaken for permission to rerun.
        """

        self._require_active()
        if self._state == "PERSISTED":
            raise OneShotError("this attempt already persisted results")
        if self._state != "AGGREGATION":
            raise InvalidTransitionError("results can only persist from AGGREGATION")
        if not self._aggregation_checkpoint_written:
            raise InvalidTransitionError(
                "write_first_aggregation_checkpoint() is mandatory before result commit"
            )
        self._assert_frozen_or_fail()
        if self.persisted_path.exists():
            raise OneShotError(f"results already persisted: {self.persisted_path}")
        if not files:
            raise ValueError("at least one result file is required")

        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        normalized: dict[str, bytes] = {}
        for name, value in files.items():
            relative = Path(name)
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError(f"unsafe result filename: {name}")
            if name in normalized:
                raise ValueError(f"duplicate result filename: {name}")
            normalized[name] = value.encode("utf-8") if isinstance(value, str) else value
        for name in normalized:
            if (out / name).exists():
                raise OneShotError(f"refusing to overwrite existing result: {out / name}")

        assert self._attempt_dir is not None
        intent = {
            "attempt_id": self._attempt_id,
            "output_dir": str(out),
            "files": {name: sha256_bytes(data) for name, data in normalized.items()},
            "recorded_at_utc": utc_now(),
        }
        intent_path = self._attempt_dir / "persistence_intent.json"
        atomic_write_json(intent_path, intent)
        self._append(
            event="PERSISTENCE_INTENT",
            to_state="AGGREGATION",
            payload={"intent": str(intent_path)},
        )

        staged: list[tuple[Path, Path]] = []
        try:
            for name, data in normalized.items():
                target = out / name
                target.parent.mkdir(parents=True, exist_ok=True)
                fd, tmp_name = tempfile.mkstemp(
                    prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
                )
                tmp = Path(tmp_name)
                with os.fdopen(fd, "wb") as handle:
                    handle.write(data)
                    handle.flush()
                    os.fsync(handle.fileno())
                staged.append((tmp, target))
            for tmp, target in staged:
                try:
                    os.link(tmp, target)
                except FileExistsError as exc:
                    raise OneShotError(f"result appeared during commit: {target}") from exc
                tmp.unlink()
            _fsync_directory(out)
        finally:
            for tmp, _ in staged:
                if tmp.exists():
                    tmp.unlink()

        result_manifest = {
            "schema_version": 1,
            "attempt_id": self._attempt_id,
            "cohort_id": self.cohort_id,
            "protocol_version": self.protocol_version,
            "checkpoint_sha256": self.checkpoint_sha256,
            "bundle_sha256": self._bundle["bundle_sha256"] if self._bundle else None,
            "output_dir": str(out),
            "files": {
                name: {"sha256": sha256_bytes(data), "bytes": len(data)}
                for name, data in normalized.items()
            },
            "transcripts": {k: str(v) for k, v in self.transcript_paths.items()},
            "persisted_at_utc": utc_now(),
        }
        manifest_path = self._attempt_dir / "result_manifest.json"
        atomic_write_json(manifest_path, result_manifest)
        atomic_write_json(
            self.persisted_path,
            result_manifest,
            overwrite=False,
        )
        self._transition(
            "PERSISTED",
            payload={
                "result_manifest": str(manifest_path),
                "files": result_manifest["files"],
                "transcripts": result_manifest["transcripts"],
            },
        )
        return result_manifest

    @contextmanager
    def record_transcripts(self) -> Iterator[dict[str, Path]]:
        """Tee current-process stdout/stderr to the attempt directory.

        For hard-kill/complete shell fidelity, prefer launching the runner with
        external ``>raw_stdout.log 2>raw_stderr.log`` redirection as well.
        """

        paths = self.transcript_paths
        old_stdout, old_stderr = sys.stdout, sys.stderr
        stdout_handle = paths["stdout"].open("a", encoding="utf-8")
        stderr_handle = paths["stderr"].open("a", encoding="utf-8")
        tee_out = _TeeText(old_stdout, stdout_handle)
        tee_err = _TeeText(old_stderr, stderr_handle)
        sys.stdout = cast(TextIO, tee_out)
        sys.stderr = cast(TextIO, tee_err)
        try:
            yield paths
        finally:
            sys.stdout = old_stdout
            sys.stderr = old_stderr
            tee_out.flush()
            tee_err.flush()
            stdout_handle.close()
            stderr_handle.close()


class _TeeText(io.TextIOBase):
    def __init__(self, original: TextIO, capture: TextIO) -> None:
        self.original = original
        self.capture = capture

    def write(self, text: str) -> int:
        written = self.original.write(text)
        self.capture.write(text)
        if "\n" in text:
            self.capture.flush()
        return written

    def flush(self) -> None:
        self.original.flush()
        self.capture.flush()
