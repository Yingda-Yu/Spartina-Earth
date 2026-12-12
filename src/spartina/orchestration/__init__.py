"""Shared experiment orchestration primitives for Spartina Earth.

The scheduler is deliberately dependency-free (stdlib only) so it can run as
a detached daemon independent of any agent session.  See
``docs``/phase2 EXPERIMENT_SCHEDULER_RELIABILITY_REPORT.md for the operational
contract and recovery-test evidence.
"""

from .scheduler import (  # noqa: F401
    Scheduler,
    SchedulerAlreadyRunning,
    SchedulerConfig,
    artifact_state,
    process_identity,
)

__all__ = [
    "Scheduler",
    "SchedulerAlreadyRunning",
    "SchedulerConfig",
    "artifact_state",
    "process_identity",
]
