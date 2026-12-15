# SPDX-FileCopyrightText: 2026 AID(2)E
# SPDX-License-Identifier: MIT

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from time import time
from typing import Any, Dict, List, Optional, Tuple
import datetime
import hashlib
import importlib
import json
import logging
import os
import re
import subprocess
import threading
import time as _time
import uuid

from aid2e.schedulers.base import BaseScheduler, JobStatus, StageExecutionResult
from aid2e.schedulers.panda_idds.config import PanDAiDDSRunnerConfig
from aid2e.utilities.workflows.execution_engine import JobContext


def _callable_reference(func: Any) -> str:
    """Return an importable ``module:qualname`` reference for a Python callable."""
    module = getattr(func, "__module__", None)
    qualname = getattr(func, "__qualname__", None)
    if not module or not qualname:
        raise RuntimeError(
            f"Cannot submit non-importable callable to PanDA/iDDS: {func!r}"
        )
    if module == "__main__" or "<locals>" in qualname:
        raise RuntimeError(
            f"Function '{getattr(func, '__name__', func)}' must be defined in an "
            "importable module for remote PanDA/iDDS execution."
        )
    return f"{module}:{qualname}"


def _resolve_callable_reference(callable_ref: str) -> Any:
    """Resolve a ``module:qualname`` reference without invoking scheduler code."""
    module_name, qualname = callable_ref.split(":", 1)
    target = importlib.import_module(module_name)
    for attr in qualname.split("."):
        target = getattr(target, attr)
    return target


def _normalize_all2one_input_datasets(
    input_datasets: Dict[str, Any],
) -> Tuple[Dict[str, str], Dict[str, List[str]]]:
    """Expand list-valued all2one inputs into iDDS-supported mappings.

    iDDS requires each ``input_datasets`` value to be one dataset string.  The
    AID2E YAML remains convenient by allowing one callable argument to name a
    list of datasets.  Generated input-map names are recorded so the remote
    adapter can combine the file lists back into the original argument.
    """
    if not isinstance(input_datasets, dict):
        raise ValueError("all2one input_datasets must be a mapping")

    normalized: Dict[str, str] = {}
    groups: Dict[str, List[str]] = {}
    source_keys = set(input_datasets)
    for argument_name, datasets in input_datasets.items():
        if isinstance(datasets, str):
            normalized[argument_name] = datasets
            continue
        if not isinstance(datasets, list) or not datasets:
            raise ValueError(
                f"all2one input_datasets[{argument_name!r}] must be a dataset string "
                "or a non-empty list of dataset strings"
            )

        aliases = []
        for index, dataset in enumerate(datasets):
            if not isinstance(dataset, str) or not dataset:
                raise ValueError(
                    f"all2one input_datasets[{argument_name!r}][{index}] "
                    "must be a non-empty dataset string"
                )
            alias = f"{argument_name}__aid2e_{index}"
            if alias in source_keys or alias in normalized:
                raise ValueError(
                    f"all2one generated input dataset key collides with {alias!r}"
                )
            normalized[alias] = dataset
            aliases.append(alias)
        groups[argument_name] = aliases
    return normalized, groups


def _restore_all2one_runtime_inputs(
    runtime_kwargs: Dict[str, Any],
    input_dataset_groups: Optional[Dict[str, List[str]]],
) -> Dict[str, Any]:
    """Restore generated iDDS input maps to the callable's YAML argument."""
    restored = dict(runtime_kwargs)
    for argument_name, aliases in (input_dataset_groups or {}).items():
        file_names: List[Any] = []
        for alias in aliases:
            value = restored.pop(alias, None)
            if value is None:
                continue
            if isinstance(value, (list, tuple)):
                file_names.extend(value)
            else:
                file_names.append(value)
        restored[argument_name] = file_names
    return restored


class _TrialGraphContext(SimpleNamespace):
    """Minimal context used by PanDA trial graph bridge final/local stages."""

    def xcom_push(self, key: str, value: Any) -> None:
        if not hasattr(self, "xcom") or self.xcom is None:
            self.xcom = {}
        self.xcom[key] = value


def _remote_python_callable_entrypoint(
    callable_ref: str,
    context_payload: Dict[str, Any],
    op_kwargs: Optional[Dict[str, Any]] = None,
    with_context: bool = True,
    input_dataset_groups: Optional[Dict[str, List[str]]] = None,
    **runtime_kwargs: Any,
) -> Any:
    """Worker-side PanDA entrypoint that only runs the requested Python callable.

    The client submits this adapter to iDDS/PanDA instead of submitting the
    user callable and local JobContext directly. iDDS may inject runtime
    arguments such as input dataset file lists, so merge those into the user
    callable kwargs before dispatch.
    """
    func = _resolve_callable_reference(callable_ref)
    context = JobContext(**context_payload)
    merged_kwargs = dict(op_kwargs or {})
    merged_kwargs.update(
        _restore_all2one_runtime_inputs(runtime_kwargs, input_dataset_groups)
    )
    if with_context:
        return func(context, **merged_kwargs)
    return func(**merged_kwargs)


class PanDAiDDSScheduler(BaseScheduler):
    """Scheduler that prefers PanDA/iDDS for function-style work.

    Notes:
    - This is a pragmatic adapter. To enable full iDDS capabilities you must
      install the `idds` package and ensure any function objects submitted are
      importable in the remote environment used by PanDA.
    """

    def __init__(self, config: Optional[PanDAiDDSRunnerConfig] = None) -> None:
        super().__init__(config)
        self.config = config or PanDAiDDSRunnerConfig()
        self.logger = logging.getLogger("PanDAiDDSScheduler")

        # in-memory bookkeeping organized by stage_name
        self.running_jobs: Dict[str, Dict[str, Any]] = {}
        self.running_stages: Dict[str, Dict[str, Any]] = {}
        # running_funcs: stage_name -> job_id -> func_name -> {work, tf_id, status, results}
        self.running_funcs: Dict[str, Dict[str, Any]] = {}
        # jobs: stage_name -> job_id -> tf_id
        self.jobs: Dict[str, Dict[str, Any]] = {}
        self.num_checks: int = 0
        self.workflow = None
        self.workflow_id = None
        self.lock = threading.Lock()
        # Cache workflows per stage_name to ensure one workflow per stage
        self.stage_workflows: Dict[str, Any] = {}
        self.completed_jobs: Dict[str, Dict[str, Any]] = {}
        self.submission_id = (
            datetime.datetime.utcnow().strftime("%Y%m%d%H%M%S%f") + uuid.uuid4().hex[:8]
        )
        self.work_counter: int = 0

    def _execute_job(
        self,
        job_def: Dict[str, Any],
        working_dir: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Execute a command-based job locally."""
        command = job_def.get("command")

        if not command:
            return {
                "status": "failed",
                "return_code": -1,
                "stdout": "",
                "stderr": (
                    "Local job has no command. "
                    f"Available keys: {list(job_def.keys())}"
                ),
                "outputs": {},
            }

        try:
            completed = subprocess.run(
                command,
                shell=True,
                cwd=working_dir,
                capture_output=True,
                text=True,
            )

            if completed.returncode != 0:
                self.logger.error(
                    "Local job failed: command=%r, return_code=%s\n"
                    "STDOUT:\n%s\nSTDERR:\n%s",
                    command,
                    completed.returncode,
                    completed.stdout,
                    completed.stderr,
                )

            return {
                "status": "completed" if completed.returncode == 0 else "failed",
                "return_code": completed.returncode,
                "stdout": completed.stdout,
                "stderr": completed.stderr,
                "outputs": {},
            }

        except Exception as exc:
            self.logger.exception("Local job execution failed")

            return {
                "status": "failed",
                "return_code": -1,
                "stdout": "",
                "stderr": str(exc),
                "outputs": {},
            }

    # --- Run stage (synchronous convenience wrapper) -----------------------
    def run_stage(
        self,
        stage_name: str,
        job_definitions: List[Dict[str, Any]],
        parallelism_policy: Optional[Dict[str, Any]] = None,
        working_dir: Optional[str] = None,
    ) -> StageExecutionResult:
        """Execute a stage: prefer iDDS submissions for function-jobs, fallback to local commands.

        This method runs synchronously: it will submit all jobs first, then poll
        until all jobs complete, and finally return a StageExecutionResult.
        """
        policy = parallelism_policy or {}
        poll_interval = policy.get("poll_interval", 5)

        self.logger.info(
            "Running stage '%s' with %d jobs", stage_name, len(job_definitions)
        )

        job_statuses: List[JobStatus] = []
        all_artifacts: Dict[str, Any] = {}
        all_success = True

        # Map job_id to job_def for easy lookup during polling
        job_id_to_job_def: Dict[str, Dict[str, Any]] = {}

        # Create a simple stage id for bookkeeping
        stage_id = uuid.uuid4().hex
        self.running_stages[stage_id] = {
            "status": "running",
            "jobs": [],
            "result": None,
        }

        # Phase 1: Submit all jobs
        submitted_job_ids = []
        local_job_results = {}
        multistage_futures = {}
        multistage_executor = None

        def submit_multistage(job_id, runner, job_definition):
            nonlocal multistage_executor
            if multistage_executor is None:
                max_concurrent = int(
                    policy.get("max_concurrent") or len(job_definitions) or 1
                )
                multistage_executor = ThreadPoolExecutor(
                    max_workers=max(1, max_concurrent)
                )
            multistage_futures[job_id] = multistage_executor.submit(
                runner,
                stage_name,
                job_definition,
                working_dir,
                poll_interval,
            )

        for index, job_def in enumerate(job_definitions):
            job_name = job_def.get("name", f"job_{index}")
            job_id = job_def.get("job_id") or f"{stage_name}_{job_name}_{index}"
            job_def.setdefault("job_id", job_id)
            job_id_to_job_def[job_id] = job_def

            trial_graph_job = self._try_build_trial_multistage_graph_job(job_def)
            if trial_graph_job is not None:
                self.logger.info(
                    "Running optimizer trial %s as a PanDA multi-stage graph", job_id
                )
                submit_multistage(
                    job_id, self._run_multistage_graph_job, trial_graph_job
                )
                continue

            if self._is_panda_multistage_job(job_def):
                self.logger.info(
                    "Running multi-stage function job %s via iDDS/PanDA", job_id
                )
                submit_multistage(job_id, self._run_multistage_job, job_def)
                continue

            if self._is_panda_multistage_graph_job(job_def):
                self.logger.info(
                    "Building and running multi-stage graph job %s via iDDS/PanDA",
                    job_id,
                )
                submit_multistage(job_id, self._run_multistage_graph_job, job_def)
                continue

            # If the job provides a function object, try to submit to iDDS.
            if job_def.get("function") is not None:
                try:
                    self.logger.info("Submitting function job %s to iDDS/PanDA", job_id)
                    # normalize job to the shape expected by submit_job
                    job_dict = job_def.copy()
                    job_dict.setdefault("job_id", job_id)
                    self.submit_job(stage_name, job_dict, working_dir)
                    submitted_job_ids.append(job_id)
                except RuntimeError as exc:
                    self.logger.exception(
                        "Failed to submit function job %s: %s", job_id, exc
                    )
                    # mark as failed immediately
                    local_job_results[job_id] = {
                        "status": "failed",
                        "return_code": -1,
                        "stdout": "",
                        "stderr": str(exc),
                        "outputs": {},
                    }
                    all_success = False
            else:
                # Fallback: execute the command locally
                self.logger.info("Executing local job %s", job_id)
                result = self._execute_job(job_def, working_dir)
                local_job_results[job_id] = result

        for job_id, future in multistage_futures.items():
            try:
                multistage_result = future.result()
                local_job_results[job_id] = multistage_result
                self.completed_jobs[job_id] = multistage_result
            except Exception as exc:
                self.logger.exception(
                    "Failed to run multi-stage job %s: %s", job_id, exc
                )
                local_job_results[job_id] = {
                    "status": "failed",
                    "return_code": -1,
                    "stdout": "",
                    "stderr": str(exc),
                    "outputs": {},
                }
                all_success = False
        if multistage_executor is not None:
            multistage_executor.shutdown()

        # Phase 2: Poll all submitted iDDS jobs until they finish
        poll_count = 0
        while submitted_job_ids:
            _time.sleep(poll_interval)
            poll_count += 1
            # Only log polling message every 10th iteration to reduce noise
            if poll_count % 60 == 1:
                self.logger.info(
                    "Polling %d remaining jobs (poll #%d)",
                    len(submitted_job_ids),
                    poll_count,
                )

            # check status of all remaining jobs
            for job_id in list(submitted_job_ids):
                try:
                    # Find job_def for this job_id to extract job_context
                    job_def = job_id_to_job_def.get(job_id, None)
                    job_context = job_def.get("job_context") if job_def else None
                    self.check_single_job_status(
                        {"job_id": job_id, "stage_name": stage_name}, job_context
                    )
                except Exception as exc:
                    # if job still running, check_single_job_status may raise until finished
                    self.logger.debug("Job %s not finished yet: %s", job_id, exc)

                # if running_funcs no longer contains job_id, it's done or failed
                stage_funcs = self.running_funcs.get(stage_name, {})
                if job_id not in stage_funcs:
                    self.logger.info("Job %s finished", job_id)
                    submitted_job_ids.remove(job_id)
                    local_job_results[job_id] = self.completed_jobs.get(
                        job_id,
                        {
                            "status": "completed",
                            "return_code": 0,
                            "stdout": "",
                            "stderr": "",
                            "outputs": {},
                        },
                    )

        # Phase 3: Consolidate results
        for index, job_def in enumerate(job_definitions):
            job_name = job_def.get("name", f"job_{index}")
            job_id = job_def.get("job_id") or f"{stage_name}_{job_name}_{index}"
            result = local_job_results.get(job_id, {})

            return_code = result.get("return_code", -1)
            success = return_code == 0
            status = result.get("status", "completed" if success else "failed")

            job_statuses.append(
                JobStatus(
                    job_id=job_id,
                    status=status,
                    return_code=return_code,
                    stdout=result.get("stdout", ""),
                    stderr=result.get("stderr", ""),
                    outputs=result.get("outputs"),
                    metrics=result.get("metrics"),
                )
            )

            if result.get("outputs"):
                all_artifacts.update(result["outputs"])

            if not success:
                all_success = False

        self.running_stages[stage_id]["status"] = (
            "completed" if all_success else "failed"
        )
        result = StageExecutionResult(
            stage_name=stage_name,
            job_statuses=job_statuses,
            artifacts=all_artifacts,
            success=all_success,
            error_message=(
                None if all_success else f"Some jobs failed in stage '{stage_name}'"
            ),
        )
        self.running_stages[stage_id]["result"] = result

        return result

    def get_stage_results(self, stage_id: str) -> StageExecutionResult:
        """Return stored StageExecutionResult for a stage.

        Raises KeyError if unknown, RuntimeError if not finished.
        """
        if stage_id not in self.running_stages:
            raise KeyError(f"Unknown stage_id: {stage_id}")
        state = self.running_stages[stage_id]
        if state.get("status") in ("queued", "running"):
            raise RuntimeError(
                f"Stage {stage_id} is not yet finished (status={state.get('status')})"
            )
        result = state.get("result")
        if result is None:
            raise RuntimeError(f"Stage {stage_id} completed but no result is available")
        return result

    def _normalize_function_outputs(self, results: Any) -> Dict[str, Any]:
        """Convert an iDDS function return value into scheduler outputs."""
        if isinstance(results, dict):
            return {"objectives": results}
        if results is None:
            return {}
        return {"result": results}

    def _find_running_stage_for_job(self, job_id: str) -> Optional[str]:
        for stage_name, stage_jobs in self.running_funcs.items():
            if job_id in stage_jobs:
                return stage_name
        return None

    def check_status(self, job_id: str) -> JobStatus:
        """Check the status of a previously submitted job.

        Args:
            job_id: Unique job identifier.

        Returns:
            JobStatus with current state and metrics.
        """
        if job_id in self.completed_jobs:
            cached = self.completed_jobs[job_id]
            return JobStatus(
                job_id=job_id,
                status=cached.get("status", "completed"),
                return_code=cached.get("return_code"),
                stdout=cached.get("stdout", ""),
                stderr=cached.get("stderr", ""),
                outputs=cached.get("outputs"),
                metrics=cached.get("metrics"),
            )

        if self._find_running_stage_for_job(job_id):
            return JobStatus(
                job_id=job_id,
                status="running",
                return_code=None,
            )

        return JobStatus(
            job_id=job_id,
            status="unknown",
            return_code=None,
        )

    def cancel_job(self, job_id: str) -> bool:
        """Cancel a job if it is still running.

        Args:
            job_id: Unique job identifier.

        Returns:
            True if the job was cancelled, False otherwise.
        """
        stage_name = self._find_running_stage_for_job(job_id)

        if not stage_name:
            self.logger.warning("Cannot cancel job %s: stage not found", job_id)
            return False

        entry = self.running_funcs[stage_name].get(job_id, {})
        cancelled = False
        for func_name, g in entry.get("funcs", {}).items():
            work = g.get("work")
            try:
                if work and not work.is_terminated():
                    work.cancel()
                    cancelled = True
            except Exception:
                self.logger.exception("Failed to cancel work for job %s", job_id)

        return cancelled

    def submit_stage(
        self,
        stage_name: str,
        job_definitions: List[Dict[str, Any]],
        parallelism_policy: Optional[Dict[str, Any]] = None,
        working_dir: Optional[str] = None,
    ) -> str:
        """Submit a stage for asynchronous execution and return a stage_id.

        This schedules the full `run_stage` call in a background thread and
        stores the `StageExecutionResult` in memory for later retrieval.
        """
        stage_id = uuid.uuid4().hex
        self.logger.info("Submitting stage '%s' as %s", stage_name, stage_id)

        # state holder
        state: Dict[str, Any] = {
            "thread": None,
            "status": "queued",
            "result": None,
            "submitted_at": time(),
            "job_count": len(job_definitions),
        }

        def _target() -> None:
            try:
                state["status"] = "running"
                result = self.run_stage(
                    stage_name, job_definitions, parallelism_policy, working_dir
                )
                state["result"] = result
                state["status"] = "completed" if result.success else "failed"
            except Exception as exc:  # pragma: no cover - background safety
                self.logger.exception("Asynchronous stage execution failed: %s", exc)
                state["result"] = StageExecutionResult(
                    stage_name=stage_name,
                    job_statuses=[],
                    artifacts={},
                    success=False,
                    error_message=str(exc),
                )
                state["status"] = "failed"

        thread = threading.Thread(
            target=_target, name=f"PanDAiDDS-stage-{stage_id}", daemon=True
        )
        state["thread"] = thread
        self.running_stages[stage_id] = state
        thread.start()

        return stage_id

    def check_stage_status(self, stage_id: str):
        """Return a StageStatus summarizing progress for a submitted stage.

        If the stage_id is unknown, raises KeyError.
        """
        from aid2e.schedulers.base import StageStatus

        if stage_id not in self.running_stages:
            raise KeyError(f"Unknown stage_id: {stage_id}")

        state = self.running_stages[stage_id]
        status = state.get("status", "unknown")
        result: Optional[StageExecutionResult] = state.get("result")
        total = state.get("job_count")
        completed_jobs = 0
        job_statuses = None

        if result is not None:
            job_statuses = result.job_statuses
            completed_jobs = len(job_statuses)

        progress = None
        if total and total > 0:
            progress = float(completed_jobs) / float(total) if total else None

        return StageStatus(
            stage_id=stage_id,
            status=status,
            completed_jobs=completed_jobs,
            total_jobs=total,
            progress=progress,
            job_statuses=job_statuses,
        )

    # --- IDDS / PanDA integration helpers (best-effort, optional) ---------
    def submit_idds_workflow(self, stage_name: str):
        """Define and submit an iDDS workflow for a stage. Returns the workflow object.

        This method is idempotent per stage_name: if a workflow for the given
        stage has already been submitted, it returns the cached workflow.
        Otherwise, it creates, submits, and caches a new workflow.

        Raises RuntimeError if iDDS is not available.
        """
        # Workflow creation must be serialized when optimizer trials run in
        # parallel; all works in one AID2E stage share the same iDDS workflow.
        with self.lock:
            if stage_name in self.stage_workflows:
                self.logger.debug(
                    "Returning cached workflow for stage '%s'", stage_name
                )
                return self.stage_workflows[stage_name]
            try:
                from idds.iworkflow.workflow import workflow as workflow_def  # type: ignore
            except Exception as exc:  # pragma: no cover - optional dependency
                raise RuntimeError(
                    "idds.iworkflow is not available; install idds to use PanDA runner"
                ) from exc

            workflow_name = (
                f"{self.config.name or 'aid2e'}.{stage_name}."
                f"{datetime.datetime.now().strftime('%Y%m%d_%H_%M_%S')}"
            )
            self.logger.info("Defining workflow for experiment %s", workflow_name)

            wf_builder = workflow_def(
                func=lambda: None,
                name=workflow_name,
                service="panda",
                cloud=self.config.cloud,
                queue=self.config.queue,
                init_env=self.config.init_env,
                source_dir=self.config.source_dir,
                source_dir_parent_level=self.config.source_dir_parent_level,
                exclude_source_files=self.config.exclude_source_files,
                max_walltime=self.config.max_walltime,
                core_count=self.config.core_count,
                total_memory=self.config.total_memory,
                enable_separate_log=self.config.enable_separate_log,
                local=True,
                return_workflow=True,
                post_script=self.config.post_script,
            )
            workflow = wf_builder()
            workflow.pre_run()
            workflow.prepare()
            req_id = workflow.submit()
            self.logger.info("Workflow id for experiment %s: %s", workflow_name, req_id)
            if not req_id:
                raise RuntimeError(
                    f"Failed to submit workflow for experiment {workflow_name} to PanDA"
                )

            self.workflow = workflow
            self.workflow_id = req_id
            self.stage_workflows[stage_name] = workflow
            return workflow

    def _next_work_name(self, stage_name: str, job_id: str, func_name: str) -> str:
        """Build a compact iDDS work/job key used for PanDA and Rucio artifacts.

        Rucio validates generated DIDs with strict length limits. Logical AID2E
        job ids can be descriptive and multi-stage child ids include step and child
        labels, so keep the public work name short and carry the full identity in a
        stable hash.
        """
        with self.lock:
            self.work_counter += 1
            counter = self.work_counter
        scope = self._panda_user_scope()
        run_id = self._rucio_safe_token(self.submission_id)[-12:]
        digest_source = (
            f"{self.submission_id}:{stage_name}:{job_id}:{func_name}:{counter}"
        )
        digest = hashlib.sha1(digest_source.encode("utf-8")).hexdigest()[:8]
        return f"{scope}.a2e.{run_id}.{counter:06d}.{digest}"

    def _panda_user_scope(self) -> str:
        name = str(self.config.name or "")
        parts = name.split(".")
        if len(parts) >= 2 and parts[0] == "user" and parts[1]:
            return f"user.{self._rucio_safe_token(parts[1])}"
        return "user.aid2e"

    def _rucio_safe_token(self, value: str) -> str:
        token = re.sub(r"[^A-Za-z0-9._-]", "_", str(value))
        token = token.strip("._-")
        return token or "aid2e"

    def _context_payload_for_callable_work(
        self,
        stage_name: str,
        job_id: str,
        job: Dict[str, Any],
        params: Dict[str, Any],
        working_dir: Optional[str],
    ) -> Dict[str, Any]:
        """Build the serializable context payload sent to the remote adapter."""
        if job.get("context_payload") is not None:
            return dict(job["context_payload"])

        context = params.pop("context", None) or job.get("job_context")
        if context is None:
            return {
                "task_id": job_id,
                "job_id": job_id,
                "stage_id": stage_name,
                "workflow_id": job.get("workflow_id", "pandaidds"),
                "design_point": job.get("payload", {}).get("design_point", {}),
                "payload": dict(job.get("payload") or {}),
                "xcom": {},
                "execution_dir": working_dir,
                "output_dir": working_dir,
            }

        return {
            "task_id": getattr(context, "task_id", job_id),
            "job_id": getattr(context, "job_id", job_id),
            "stage_id": getattr(context, "stage_id", stage_name),
            "workflow_id": getattr(context, "workflow_id", "pandaidds"),
            "design_point": dict(getattr(context, "design_point", {}) or {}),
            "payload": dict(
                getattr(context, "payload", None) or job.get("payload") or {}
            ),
            "xcom": dict(getattr(context, "xcom", {}) or {}),
            "artifacts": dict(getattr(context, "artifacts", {}) or {}),
            "logs": list(getattr(context, "logs", []) or []),
            "execution_dir": getattr(context, "execution_dir", None),
            "output_dir": getattr(context, "output_dir", None),
        }

    def _idds_work_dataset_kwargs(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Extract iDDS dataset/dependency kwargs from a scheduler payload."""
        aliases = {
            "output_file": "output_file_name",
            "output_dataset": "output_dataset_name",
        }
        allowed = {
            "output_file_name",
            "output_dataset_name",
            "num_events",
            "num_events_per_job",
            "input_datasets",
            "parent_internal_id",
        }
        kwargs: Dict[str, Any] = {}
        for key, value in payload.items():
            normalized = aliases.get(key, key)
            if normalized in allowed and value is not None:
                if (
                    normalized == "output_dataset_name"
                    and isinstance(value, str)
                    and not value.endswith("/")
                ):
                    value = f"{value}/"
                kwargs[normalized] = value
        return kwargs

    def _submit_callable_work(
        self,
        stage_name: str,
        job_definition: Dict[str, Any],
        working_dir: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Submit one Python callable as one iDDS work.

        This is the shared low-level submission contract for callable work. It
        keeps the PanDA/iDDS work naming rule centralized:
        the iDDS work name is also the job key, and the log dataset is derived
        from that same value.
        """
        try:
            from idds.iworkflow.work import work as work_def  # type: ignore
        except Exception as exc:  # pragma: no cover - optional dependency
            raise RuntimeError(
                "idds.iworkflow.work is not available; install idds to use PanDA runner"
            ) from exc

        workflow = self.submit_idds_workflow(stage_name)

        job = job_definition
        job_id = job.get("job_id") or uuid.uuid4().hex
        func = job.get("function")
        if func is None:
            raise ValueError("Job dict must contain 'function' to submit to PanDA/iDDS")

        callable_ref = _callable_reference(func)
        func_name = getattr(func, "__name__", str(func))
        work_name = self._next_work_name(stage_name, job_id, func_name)
        self.logger.info("Defining work %s", work_name)

        params = dict(job.get("params", {}))

        # remap local optimizer paths for execution on PanDA workers (/srv/...)
        if self._is_trial_workflow_wrapper(job):
            source_root = Path(self.config.source_dir).resolve()

            for key in ("config_path", "run_dir", "run_work_dir"):
                if key in params:
                    local_path = Path(params[key]).resolve()
                    params[key] = str(local_path.relative_to(source_root))

        with_context = (
            "context" in params
            or job.get("job_context") is not None
            or job.get("context_payload") is not None
        )
        context_payload = self._context_payload_for_callable_work(
            stage_name,
            job_id,
            job,
            params,
            working_dir,
        )
        work_params = {
            "callable_ref": callable_ref,
            "context_payload": context_payload,
            "op_kwargs": params,
            "with_context": with_context,
        }
        work_kwargs = {
            "func": _remote_python_callable_entrypoint,
            "workflow": workflow,
            "return_work": True,
            "map_results": True,
            "name": work_name,
            "job_key": work_name,
            "log_dataset_name": f"{work_name}.log/",
        }
        dataset_kwargs = self._idds_work_dataset_kwargs(job.get("payload") or {})
        input_dataset_groups: Dict[str, List[str]] = {}
        if (
            job.get("payload", {}).get("dep_map") == "all2one"
            and "input_datasets" in dataset_kwargs
        ):
            dataset_kwargs["input_datasets"], input_dataset_groups = (
                _normalize_all2one_input_datasets(dataset_kwargs["input_datasets"])
            )
        if input_dataset_groups:
            work_params["input_dataset_groups"] = input_dataset_groups
        work_kwargs.update(dataset_kwargs)
        work_builder = work_def(**work_kwargs)
        work = work_builder(**work_params)

        try:
            work.core_count = int(getattr(self.config, "core_count", 1))
        except Exception:
            pass

        tf_id = work.submit()
        self.logger.info(
            "Submitted work %s to PanDA/iDDS, transform id %s", work_name, tf_id
        )
        if not tf_id:
            raise RuntimeError(f"Failed to submit {work_name} to PanDA")

        return {
            "func_name": func_name,
            "work_name": work_name,
            "work": work,
            "tf_id": tf_id,
            "internal_id": getattr(work, "internal_id", None),
        }

    def _try_build_trial_multistage_graph_job(
        self, job_definition: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Build a PanDA graph job for optimizer trial wrappers when possible.

        The generic optimizer submits each trial as a callable ``run_trial_workflow``
        job. For PanDA/iDDS multi-stage workflows, submitting that wrapper as a
        remote PanDA job would hide the sim/reco -> ana graph inside another job.
        When the referenced workflow carries PanDA stage dependency metadata, build
        the graph in this scheduler layer and submit the graph works directly.
        """
        if not self._is_trial_workflow_wrapper(job_definition):
            return None

        params = dict(job_definition.get("params") or {})
        config_path = params.get("config_path")
        trial_index = params.get("trial_index")
        design_point = dict(params.get("design_point") or {})
        if config_path is None or trial_index is None:
            return None

        from aid2e.utilities.configurations import load_config
        from aid2e.utilities.runtime_builders import select_workflow

        config_path_obj = Path(str(config_path)).resolve()
        config = load_config(str(config_path_obj))
        workflow = select_workflow(
            config.workflows,
            workflow_name=params.get("workflow_name"),
        ).model_copy(deep=True)
        if not workflow.branches:
            return None
        if len(workflow.branches) != 1:
            raise ValueError(
                "panda multistage optimizer trial graph currently supports one workflow branch"
            )

        trial_name = f"trial_{trial_index}"
        run_dir = Path(
            str(params.get("run_dir") or config.problem.output_location)
        ).resolve()
        run_work_dir = Path(
            str(params.get("run_work_dir") or config.problem.work_location)
        ).resolve()
        trial_payload = {
            "trial_index": trial_index,
            "output_dir": str(run_dir / "trials" / trial_name),
            "config_path": str(config_path_obj),
        }
        stage_records = [
            self._stage_record_for_trial_graph(stage, trial_payload)
            for stage in workflow.branches[0].stages
            if stage.jobs
        ]
        if not self._is_panda_multistage_stage_records(stage_records):
            return None

        context = _TrialGraphContext(
            task_id=job_definition.get("job_id") or trial_name,
            job_id=job_definition.get("job_id") or str(trial_index),
            stage_id=workflow.branches[0].name,
            workflow_id=f"{workflow.name}_{trial_name}",
            design_point=design_point,
            payload=trial_payload,
            xcom={},
            artifacts={},
            logs=[],
            execution_dir=str(run_work_dir / "trials" / trial_name),
            output_dir=str(run_dir / "trials" / trial_name),
        )
        return {
            "job_id": job_definition.get("job_id") or str(trial_index),
            "name": job_definition.get("name") or trial_name,
            "payload": {
                "engine_type": "panda_multistage_graph",
                "stage_records": stage_records,
                "trial_index": trial_index,
                "design_point": design_point,
            },
            "job_context": context,
        }

    def _is_trial_workflow_wrapper(self, job_definition: Dict[str, Any]) -> bool:
        func = job_definition.get("function")
        return getattr(func, "__name__", None) == "run_trial_workflow"

    def _stage_record_for_trial_graph(
        self, stage: Any, trial_payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        record: Dict[str, Any] = {"name": stage.name}
        stage_scheduler = getattr(stage, "scheduler", None)
        if getattr(stage_scheduler, "runner_type", None) == "JobLibRunner":
            record["runner"] = "local"

        jobs = []
        for job in stage.jobs:
            payload = {**dict(job.payload or {}), **trial_payload}
            jobs.append(
                {
                    "name": job.name,
                    "payload": payload,
                }
            )
        record["jobs"] = jobs
        return record

    def _is_panda_multistage_stage_records(
        self, stage_records: List[Dict[str, Any]]
    ) -> bool:
        graph_keys = {
            "depends_on",
            "dep_map",
            "input_datasets",
            "output_dataset",
        }
        for stage in stage_records:
            for job in stage.get("jobs", []):
                payload = job.get("payload") or {}
                if payload.get("engine_type") == "panda_multistage_graph":
                    return True
                if graph_keys & set(payload):
                    return True
        return False

    def _is_panda_multistage_job(self, job_definition: Dict[str, Any]) -> bool:
        payload = job_definition.get("payload") or {}
        return payload.get("engine_type") == "panda_multistage"

    def _is_panda_multistage_graph_job(self, job_definition: Dict[str, Any]) -> bool:
        payload = job_definition.get("payload") or {}
        return payload.get("engine_type") == "panda_multistage_graph"

    def _run_multistage_job(
        self,
        stage_name: str,
        job_definition: Dict[str, Any],
        working_dir: Optional[str],
        poll_interval: float,
    ) -> Dict[str, Any]:
        from aid2e.schedulers.panda_idds.multistage import PanDAMultiStageJob

        job = PanDAMultiStageJob(
            scheduler=self,
            stage_name=stage_name,
            job_definition=job_definition,
            working_dir=working_dir,
            poll_interval=poll_interval,
        )
        return job.run()

    def _run_multistage_graph_job(
        self,
        stage_name: str,
        job_definition: Dict[str, Any],
        working_dir: Optional[str],
        poll_interval: float,
    ) -> Dict[str, Any]:
        from aid2e.schedulers.panda_idds.multistage_graph import (
            PanDAMultiStageGraphBuilder,
        )

        graph_job = PanDAMultiStageGraphBuilder().build_scheduler_job(job_definition)
        return self._run_multistage_job(
            stage_name, graph_job, working_dir, poll_interval
        )

    def submit_job(
        self,
        stage_name: str,
        job_definition: Dict[str, Any],
        working_dir: Optional[str] = None,
    ) -> None:
        """Submit a single function-based job to iDDS/PanDA.

        The method expects job_definition to contain at least a 'function' key.
        This mirrors the upstream runner but intentionally keeps the interface
        loose: any missing integration points raise a RuntimeError describing
        the problem.
        """
        job = job_definition
        job_id = job.get("job_id") or uuid.uuid4().hex
        job.setdefault("job_id", job_id)

        # Initialize stage-level tracking if needed
        if stage_name not in self.running_funcs:
            self.running_funcs[stage_name] = {}
        if stage_name not in self.jobs:
            self.jobs[stage_name] = {}

        # simple bookkeeping entry for this job
        self.running_funcs[stage_name][job_id] = {"funcs": {}}

        submitted = self._submit_callable_work(stage_name, job, working_dir)
        func_name = submitted["func_name"]
        work_name = submitted["work_name"]
        work = submitted["work"]
        tf_id = submitted["tf_id"]

        # store mapping under stage_name -> job_id -> funcs -> func_name
        self.running_funcs[stage_name][job_id]["funcs"][func_name] = {
            "work": work,
            "tf_id": tf_id,
            "status": "New",
            "results": None,
            "job_key": work_name,
        }
        self.jobs[stage_name][job_id] = tf_id

    @staticmethod
    def _execution_timing(details: Optional[Dict[str, Any]]) -> Dict[str, str]:
        """Format times returned by iDDS"""
        metrics = (details or {}).get("metrics") or {}
        return {
            key: datetime.datetime.fromisoformat(str(metrics[field]))
            .replace(tzinfo=datetime.timezone.utc)
            .isoformat(timespec="seconds")
            for key, field in (
                ("started_at", "start_time"),
                ("finished_at", "end_time"),
            )
            if metrics.get(field) is not None
        }

    def check_single_job_status(
        self, job: Dict[str, Any], job_context: Any = None
    ) -> None:
        """Check status of a single submitted job and update running_funcs state.

        Expects job dict with 'job_id' and optionally 'stage_name'.
        If stage_name is not provided, searches all stages.
        Optionally accepts job_context for passing execution context.
        Raises on irrecoverable errors.
        """
        job_id = job.get("job_id")
        if not job_id:
            raise ValueError("job must contain 'job_id'")

        stage_name = job.get("stage_name") or self._find_running_stage_for_job(job_id)

        if not stage_name or stage_name not in self.running_funcs:
            raise RuntimeError(f"No running entry for job {job_id} (stage not found)")

        # find the job entry in the stage
        entry = self.running_funcs[stage_name].get(job_id)
        if not entry:
            raise RuntimeError(
                f"No running entry for job {job_id} in stage {stage_name}"
            )

        # entry may have multiple func names; pick the first
        func_name, info = next(iter(entry.get("funcs", {}).items()), (None, None))
        if func_name is None:
            # older-style storage format
            func_name = next(iter(entry.keys()))
            info = entry[func_name]

        work = info.get("work")
        tf_id = info.get("tf_id")
        if not work or not tf_id:
            raise RuntimeError(f"Job {job_id} has no work or no transform id")

        # ensure async result initialized if available
        try:
            work.init_async_result()
        except Exception:
            pass

        status = work.get_status()
        if work.is_finished(status):
            self.logger.info("Job %s finished (transform %s)", job_id, tf_id)
            results = None
            details = None
            try:
                ret = work.get_results()
                try:
                    results, details = ret.get_result(
                        name=work.name,
                        key=info.get("job_key", work.name),
                        verbose=True,
                        with_details=True,
                    )
                    self.logger.debug(
                        "Extracted results for job %s: %s, details: %s",
                        job_id,
                        results,
                        details,
                    )
                except Exception:
                    results = ret
                info["results"] = results
            except Exception as exc:
                self.logger.exception("Failed to fetch results for job %s", job_id)
                self.completed_jobs[job_id] = {
                    "status": "failed",
                    "return_code": -1,
                    "stdout": "",
                    "stderr": str(exc),
                    "outputs": {},
                    "metrics": {"transform_id": tf_id},
                }
            else:
                outputs = self._normalize_function_outputs(results)
                if job_context is not None and hasattr(job_context, "xcom_push"):
                    try:
                        if isinstance(results, dict):
                            job_context.xcom_push("objectives", results)
                        if details is not None:
                            job_context.xcom_push("results_details", details)
                    except Exception:
                        self.logger.debug(
                            "Failed to push iDDS results to job context", exc_info=True
                        )
                self.completed_jobs[job_id] = {
                    "status": "completed",
                    "return_code": 0,
                    "stdout": "",
                    "stderr": "",
                    "outputs": outputs,
                    "metrics": {
                        "transform_id": tf_id,
                        **self._execution_timing(details),
                    },
                }
            info["status"] = "finished"
            self.running_funcs[stage_name].pop(job_id, None)
        elif work.is_failed(status):
            self.logger.info("Job %s failed (transform %s)", job_id, tf_id)
            info["status"] = "failed"
            self.completed_jobs[job_id] = {
                "status": "failed",
                "return_code": -1,
                "stdout": "",
                "stderr": f"PanDA/iDDS work failed with status {status}",
                "outputs": {},
                "metrics": {"transform_id": tf_id},
            }
            self.running_funcs[stage_name].pop(job_id, None)

    def check_job_status(self, job: Dict[str, Any]) -> None:
        """Wrapper around check_single_job_status that throttles verbose logs."""
        if self.num_checks % 60 == 0:
            self.logger.info("Check job %s status", job.get("job_id"))
        self.check_single_job_status(job, job.get("job_context"))
        self.num_checks += 1

    # convenience alias for upstream name
    submit_workflow = submit_idds_workflow
