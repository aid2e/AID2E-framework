# SPDX-FileCopyrightText: 2026 AID(2)E
# SPDX-License-Identifier: MIT

from aid2e import __MAIN_VERSION__

from aid2e.schedulers.base import BaseScheduler, JobStatus, StageExecutionResult
from aid2e.schedulers._registry import (
    get,
    get_scheduler,
    is_registered,
    is_scheduler_registered,
    list_registered,
    list_registered_schedulers,
    register,
    register_scheduler,
)

__version__ = __MAIN_VERSION__

# Lazy imports for joblib to avoid circular dependencies with joblib multiprocessing
def __getattr__(name: str):
    """Lazy-load joblib subpackage when accessed."""
    if name == "joblib":
        from aid2e.schedulers import joblib as _joblib
        return _joblib
    if name == "JobLibRunnerConfig":
        from aid2e.schedulers.joblib import JobLibRunnerConfig
        return JobLibRunnerConfig
    if name == "JobLibScheduler":
        from aid2e.schedulers.joblib import JobLibScheduler
        return JobLibScheduler
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = [
    "BaseScheduler",
    "get",
    "get_scheduler",
    "is_registered",
    "is_scheduler_registered",
    "joblib",
    "JobLibRunnerConfig",
    "JobLibScheduler",
    "JobStatus",
    "list_registered",
    "list_registered_schedulers",
    "register",
    "register_scheduler",
    "StageExecutionResult",
]
