"""Tiny supervisor wrapper that persists a child exit record.

Usage: python -m spartina.orchestration.child_wrapper <exit_json> <argv...>

The scheduler may restart while a child runs; after the child exits its
return code is otherwise unreachable (the scheduler is not its parent).
This wrapper writes an atomically-replaced JSON record before exiting so
recovery can distinguish success from failure without guessing.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def main() -> int:
    if len(sys.argv) < 3:
        print("usage: child_wrapper.py <exit_json> <argv...>", file=sys.stderr)
        return 127
    exit_path = Path(sys.argv[1])
    argv = sys.argv[2:]
    started = _now()
    try:
        proc = subprocess.run(argv)
        rc = proc.returncode
    except FileNotFoundError as exc:
        rc = 127
        error = repr(exc)
    except OSError as exc:
        rc = 126
        error = repr(exc)
    else:
        error = None
    rec = {"pid": os.getpid(), "argv": argv, "exit_code": rc,
           "started_utc": started, "ended_utc": _now(), "error": error}
    exit_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = exit_path.with_name(
        f".{exit_path.name}.tmp.{os.getpid()}.{uuid.uuid4().hex[:6]}")
    tmp.write_text(json.dumps(rec, indent=1))
    os.replace(tmp, exit_path)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
