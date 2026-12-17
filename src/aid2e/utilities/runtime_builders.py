# SPDX-FileCopyrightText: 2026 AID(2)E
# SPDX-License-Identifier: MIT

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any, Dict, Optional, Union
import importlib
import json
import shlex

from aid2e.utilities.configurations.full_config import FullConfig
from aid2e.utilities.configurations.optimizer_config import OptimizerConfiguration
from aid2e.utilities.configurations.problem_config import ProblemConfiguration
from aid2e.utilities.configurations.scheduler_cascade import resolve_scheduler_cascade
from aid2e.utilities.configurations.scheduler_config import SchedulerConfiguration
from aid2e.utilities.configurations.workflow_config import (
    WorkflowsConfiguration,
    WorkflowDefinition,
)
from aid2e.utilities.workflows.execution_logger import ExecutionLogger
from aid2e.utilities.workflows.execution_utils import InvalidDesignError


def infer_optimizer_backend(optimizer_cfg: OptimizerConfiguration) -> str:
    """Infer optimizer backend name from optimizer configuration."""
    name = (optimizer_cfg.name or "").strip().lower()
    opt_type = (optimizer_cfg.type or "").strip().lower()
    params = optimizer_cfg.parameters or {}
    algorithm = str(params.get("algorithm", "")).strip().lower()

    tokens = {name, opt_type, algorithm}
    if tokens & {"ax", "bo", "mobo", "bayesian"}:
        return "ax"
    if tokens & {"pymoo", "ga", "nsga2", "nsga3", "moead", "evolutionary"}:
        return "pymoo"

    raise ValueError(
        "Could not infer optimizer backend from optimizer config. "
        "Use optimizer.name/type like 'ax' or 'pymoo'."
    )


def build_optimizer_from_config(
    problem_cfg: ProblemConfiguration,
    optimizer_cfg: OptimizerConfiguration,
    *,
    backend: Optional[str] = None,
):
    """Build a concrete optimizer from parsed configs."""
    backend_name = (backend or infer_optimizer_backend(optimizer_cfg)).lower()
    objective_names = [obj.name for obj in problem_cfg.objectives]
    objective_directions = {obj.name: obj.direction for obj in problem_cfg.objectives}
    optimizer_config = _parse_optimizer_config(optimizer_cfg, backend_name)

    if backend_name == "ax":
        from aid2e.optimizers.ax import AxOptimizer

        return AxOptimizer(
            search_space=problem_cfg.design_config,
            config=optimizer_config,
            objective_names=objective_names,
            objective_directions=objective_directions,
            seed=optimizer_config.seed,
        )

    from aid2e.optimizers.pymoo import PyMOOOptimizer

    return PyMOOOptimizer(
        search_space=problem_cfg.design_config,
        config=optimizer_config,
        objective_names=objective_names,
        objective_directions=objective_directions,
        seed=optimizer_config.seed,
    )


def _parse_optimizer_config(optimizer_cfg: OptimizerConfiguration, backend: str):
    params = dict(optimizer_cfg.parameters or {})
    if backend == "ax":
        from aid2e.optimizers.ax import AxOptimizerConfig

        return AxOptimizerConfig(**params)
    if backend == "pymoo":
        from aid2e.optimizers.pymoo import PyMOOOptimizerConfig

        params.setdefault("seed", None)
        return PyMOOOptimizerConfig(**params)

    raise ValueError(f"Unsupported optimizer backend: {backend}")


def build_scheduler_runtime_config(
    scheduler_cfg: Optional[SchedulerConfiguration],
) -> Optional[Dict[str, Any]]:
    """Convert SchedulerConfiguration to DAGExecutor scheduler payload."""
    if scheduler_cfg is None:
        return None

    runner_type = scheduler_cfg.runner_type
    max_retries = scheduler_cfg.max_retries
    output_location = scheduler_cfg.output_location
    monitor_interval = scheduler_cfg.monitor_interval
    params = dict(scheduler_cfg.parameters or {})

    if not params:
        payload = scheduler_cfg.model_dump()
        if runner_type == "JobLibRunner":
            params = dict(payload.get("joblib") or {})
        elif runner_type == "PanDAiDDSRunner":
            params = dict(payload.get("pandaidds") or payload.get("panda") or {})

    if runner_type == "JobLibRunner":
        from aid2e.schedulers.joblib import JobLibRunnerConfig

        cfg = JobLibRunnerConfig(**params)
    elif runner_type == "SlurmRunner":
        from aid2e.schedulers.slurm import SlurmRunnerConfig

        cfg = SlurmRunnerConfig(**params)
    elif runner_type == "PanDAiDDSRunner":
        from aid2e.schedulers.panda_idds import PanDAiDDSRunnerConfig

        cfg = PanDAiDDSRunnerConfig(**params)
    else:
        raise ValueError(f"Unsupported scheduler runner_type: {runner_type}")

    return {
        "runner_type": runner_type,
        "max_retries": max_retries,
        "output_location": output_location,
        "monitor_interval": monitor_interval,
        "config": cfg,
    }


def build_scheduler_from_config(scheduler_cfg: Optional[SchedulerConfiguration]):
    """Build a scheduler instance from scheduler configuration."""
    runtime_cfg = build_scheduler_runtime_config(scheduler_cfg)
    if runtime_cfg is None:
        return None

    runner_type = runtime_cfg["runner_type"]
    cfg_obj = runtime_cfg["config"]
    if runner_type == "JobLibRunner":
        from aid2e.schedulers.joblib import JobLibScheduler

        return JobLibScheduler(config=cfg_obj)
    if runner_type == "SlurmRunner":
        from aid2e.schedulers.slurm import SlurmScheduler

        return SlurmScheduler(config=cfg_obj)
    if runner_type == "PanDAiDDSRunner":
        from aid2e.schedulers.panda_idds import PanDAiDDSScheduler

        return PanDAiDDSScheduler(config=cfg_obj)

    raise ValueError(f"Unsupported scheduler runner_type: {runner_type}")


def _resolve_callable(spec: str):
    """Resolve a callable from '<module>:<symbol>' or '<module>.<symbol>'."""
    if ":" in spec:
        module_name, symbol_name = spec.split(":", 1)
    else:
        module_name, symbol_name = spec.rsplit(".", 1)
    module = importlib.import_module(module_name)
    return getattr(module, symbol_name)


def _resolve_workflow_python_callables(
    workflow: WorkflowDefinition,
) -> WorkflowDefinition:
    """Resolve string payload callable references for workflow jobs."""
    wf = workflow.model_copy(deep=True)
    for branch in wf.branches:
        for stage in branch.stages:
            resolved_jobs = []
            for job in stage.jobs:
                payload = dict(job.payload or {})
                callable_spec = payload.get("python_callable")
                if isinstance(callable_spec, str):
                    payload["python_callable"] = _resolve_callable(callable_spec)
                resolved_jobs.append(job.model_copy(update={"payload": payload}))
            stage.jobs = resolved_jobs
    return wf


def select_workflow(
    workflows_cfg: Union[WorkflowDefinition, WorkflowsConfiguration],
    workflow_name: Optional[str] = None,
) -> WorkflowDefinition:
    """Select one workflow definition from a workflow config container."""
    if isinstance(workflows_cfg, WorkflowDefinition):
        return workflows_cfg

    workflows = workflows_cfg.workflows
    if not workflows:
        raise ValueError("No workflows found in workflow configuration")

    if workflow_name:
        for wf in workflows:
            if wf.name == workflow_name:
                return wf
        raise ValueError(f"Workflow '{workflow_name}' not found in config")

    return workflows[0]


def validate_optimization_config(
    config: FullConfig, workflow_name: Optional[str] = None,
) -> WorkflowDefinition:
    """Check configuration requirements without constructing runners or optimizers."""
    if config.workflows is None:
        raise ValueError("Optimization requires a 'workflows' section")
    workflow = select_workflow(config.workflows, workflow_name=workflow_name)
    _validate_workflow_objectives(workflow)
    if config.scheduler is None:
        raise ValueError("Optimization requires a top-level 'scheduler' section")
    build_scheduler_runtime_config(config.scheduler)
    backend = infer_optimizer_backend(config.optimizer)
    optimizer_config = _parse_optimizer_config(config.optimizer, backend)
    if backend == "ax" and optimizer_config.warm_start_path is not None:
        if not Path(optimizer_config.warm_start_path).is_file():
            raise ValueError(f"Ax warm-start snapshot not found: {optimizer_config.warm_start_path}")
    _trial_failure_settings(config.problem)
    return workflow


def _validate_workflow_objectives(workflow: WorkflowDefinition) -> None:
    if workflow.objectives:
        raise ValueError(
            "Canonical full-config workflows must not repeat 'workflows[].objectives'. "
            "Use 'problem.objectives' as the single source of truth."
        )


def build_workflow_executor_from_config(
    workflows_cfg: Union[WorkflowDefinition, WorkflowsConfiguration],
    *,
    problem_cfg: Optional[ProblemConfiguration] = None,
    scheduler_cfg: Optional[SchedulerConfiguration] = None,
    workflow_name: Optional[str] = None,
    base_output_dir: str = "/tmp/aid2e_runs",
    log_level: str = "INFO",
    config_dir: Optional[str] = None,
    trial_metadata: Optional[Dict[str, Any]] = None,
    output_dir: Optional[str] = None,
    work_dir: Optional[str] = None,
):
    """Build a DAGExecutor from loaded workflow, problem, and scheduler configs."""
    from aid2e.utilities.workflows import DAGExecutor

    workflow = select_workflow(workflows_cfg, workflow_name=workflow_name)
    if problem_cfg is not None:
        _validate_workflow_objectives(workflow)
    resolved = _resolve_workflow_python_callables(workflow)
    if problem_cfg is not None:
        resolved.objectives = list(problem_cfg.objectives)

    workflow_global_scheduler = (
        workflows_cfg.global_scheduler
        if isinstance(workflows_cfg, WorkflowsConfiguration)
        else None
    )
    global_scheduler = (
        scheduler_cfg if scheduler_cfg is not None else workflow_global_scheduler
    )

    def resolve_stage_scheduler(branch, stage):
        return build_scheduler_runtime_config(
            resolve_scheduler_cascade(
                stage_scheduler=stage.scheduler,
                branch_scheduler=branch.scheduler,
                workflow_scheduler=resolved.scheduler,
                global_scheduler=global_scheduler,
            )
        )

    runtime_scheduler_cfg = build_scheduler_runtime_config(global_scheduler)

    return DAGExecutor(
        workflow=resolved,
        base_output_dir=base_output_dir,
        log_level=log_level,
        problem_config=problem_cfg,
        scheduler_config=runtime_scheduler_cfg,
        scheduler_config_resolver=resolve_stage_scheduler,
        config_dir=config_dir,
        trial_metadata=trial_metadata,
        output_dir=output_dir,
        work_dir=work_dir,
    )


def run_trial_workflow(
    config_path: str,
    run_dir: str,
    run_work_dir: str,
    trial_index: int,
    design_point: Dict[str, Any],
    workflow_name: Optional[str] = None,
    log_level: str = "WARNING",
) -> Dict[str, Any]:
    """Execute one optimizer candidate through the configured workflow."""
    from aid2e.utilities.configurations import load_config

    config_path_obj = Path(config_path).resolve()
    config = load_config(str(config_path_obj))
    trial_name = f"trial_{trial_index}"
    output_dir = Path(run_dir).resolve() / "trials" / trial_name
    work_dir = Path(run_work_dir).resolve() / "trials" / trial_name

    trial_metadata = {
        "trial_index": trial_index,
        "config_path": str(config_path_obj),
    }
    trial_payload = {
        "trial_index": trial_index,
        "output_dir": shlex.quote(str(output_dir)),
        "config_path": shlex.quote(str(config_path_obj)),
    }
    workflow = select_workflow(
        config.workflows,
        workflow_name=workflow_name,
    ).model_copy(deep=True)
    workflow.name = f"{workflow.name}_trial_{trial_index}"
    for branch in workflow.branches:
        for stage in branch.stages:
            for job in stage.jobs:
                job.payload = {**job.payload, **trial_payload}

    executor = build_workflow_executor_from_config(
        workflow,
        problem_cfg=config.problem,
        scheduler_cfg=config.scheduler,
        log_level=log_level,
        config_dir=str(config_path_obj.parent),
        trial_metadata=trial_metadata,
        output_dir=str(output_dir),
        work_dir=str(work_dir),
    )
    try:
        return executor.execute(design_point)
    except InvalidDesignError as error:
        return {"invalid_design": True, "reason": str(error)}


def _trial_failure_settings(
    problem: ProblemConfiguration,
) -> tuple[str, Dict[str, float], int]:
    evaluation_config = problem.evaluation_config or {}
    trial_failure_policy = evaluation_config.get("trial_failure_policy", "fail")
    if trial_failure_policy not in {"fail", "penalty"}:
        raise ValueError("trial_failure_policy must be 'fail' or 'penalty'")
    penalty_objectives = evaluation_config.get("penalty_objectives", {})
    if trial_failure_policy == "penalty":
        try:
            penalty_objectives = {
                objective.name: float(penalty_objectives[objective.name])
                for objective in problem.objectives
            }
        except KeyError as error:
            raise ValueError(
                f"penalty_objectives missing declared objective: {error.args[0]}"
            ) from error
    max_failed_trials = int(evaluation_config.get("max_failed_trials", 0))
    return trial_failure_policy, penalty_objectives, max_failed_trials


def run_optimization(
    config: FullConfig,
    config_path: str,
    *,
    workflow_name: Optional[str] = None,
    output_dir: Optional[str] = None,
    run_id: Optional[str] = None,
    log_level: str = "WARNING",
) -> Dict[str, Path]:
    """Run an optimization from a full configuration."""
    config_path_obj = Path(config_path).resolve()
    output_root = Path(output_dir or config.problem.output_location).resolve()
    run_name = run_id or datetime.now().strftime("%Y%m%d_%H%M")
    run_dir = output_root / run_name
    run_work_dir = Path(config.problem.work_location).resolve() / run_name
    run_dir.mkdir(parents=True, exist_ok=True)
    run_started_at = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    outputs = {
        "run_dir": run_dir,
        "summary": run_dir / "run.json",
        "resolved_config": run_dir / "resolved_config.json",
        "optimization_results": run_dir / "optimization_results.json",
        "pareto_front": run_dir / "pareto_front.json",
    }
    trial_failure_policy, penalty_objectives, max_failed_trials = _trial_failure_settings(config.problem)
    failed_trials: set[int] = set()
    errors_by_trial: Dict[int, Dict[str, float]] = {}

    optimizer = build_optimizer_from_config(config.problem, config.optimizer)
    optimizer_config = optimizer.config
    n_iterations = optimizer_config.n_iterations
    batch_size = getattr(optimizer_config, "batch_size", None)
    scheduler = build_scheduler_from_config(config.scheduler)
    if scheduler is None:
        raise ValueError("Optimization execution requires a scheduler configuration")

    logger = ExecutionLogger(
        "optimizer", str(run_dir), log_level=log_level, enable_file_logging=False
    )
    outputs["optimizer_checkpoints"] = logger.checkpoint_file
    completed = 0
    batch_id = 0

    def save_summary(status: str, error: Optional[str] = None) -> None:
        trials = optimizer.get_trials()
        summary = {
            "run_id": run_name,
            "started_at": run_started_at,
            "config_path": str(config_path_obj),
            "workflow": select_workflow(
                config.workflows, workflow_name=workflow_name
            ).name,
            "run_dir": str(run_dir),
            "work_dir": str(run_work_dir),
            "updated_at": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
            "status": status,
            "error": error,
            "n_trials": len(trials),
            "completed_trials": sum(
                t.status == "completed" and t.index not in failed_trials for t in trials
            ),
            "failed_trials": len(failed_trials),
            "penalized_trials": sum(
                bool((t.metadata or {}).get("penalized")) for t in trials
            ),
            "pending_trials": sum(
                t.index not in failed_trials
                and t.status not in {"completed", "failed", "aborted", "cancelled"}
                for t in trials
            ),
        }
        outputs["summary"].write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )

    try:
        snapshot = config.model_dump(mode="python", serialize_as_any=True)
        snapshot["problem"]["output_location"] = str(output_root)
        snapshot["optimizer"]["parameters"] = optimizer_config.model_dump(mode="python")
        # Parameter models currently serialize their type property incorrectly.
        design = snapshot["problem"]["design_config"]
        groups = design["design_parameters"] or design["epic_design_parameters"]
        for group in groups.values():
            for parameter in group["parameters"].values():
                parameter["type"] = "range" if "bounds" in parameter else "choice"
        outputs["resolved_config"].write_text(
            json.dumps(
                snapshot,
                indent=2,
                default=lambda value: (
                    f"{value.__module__}:{value.__qualname__}"
                    if callable(value)
                    else str(value)
                ),
            )
            + "\n",
            encoding="utf-8",
        )
        save_summary("running")
        while completed < n_iterations:
            batch_id += 1
            n_new = (
                min(batch_size, n_iterations - completed)
                if batch_size is not None
                else 1
            )
            existing_trial_indices = {trial.index for trial in optimizer.get_trials()}
            logger.checkpoint(
                "candidate_generation_start",
                "start",
                "Generating candidates",
                context={"batch_id": batch_id},
            )
            design_points = optimizer.suggest_candidates(n_candidates=n_new)
            logger.checkpoint(
                "candidate_generation_complete",
                "success",
                "Candidates generated",
                context={"batch_id": batch_id},
            )
            if not design_points:
                raise RuntimeError("Optimizer did not suggest any candidates")
            new_trials = [
                trial
                for trial in optimizer.get_trials()
                if trial.index not in existing_trial_indices
            ]
            if len(new_trials) != len(design_points):
                raise RuntimeError(
                    "Optimizer must record one trial for each suggested candidate"
                )
            assignments = [
                (trial.index, design_point)
                for trial, design_point in zip(new_trials, design_points)
            ]
            completed += len(assignments) if batch_size is not None else 1

            batch_results = _run_trial_batch(
                scheduler,
                batch_id,
                assignments,
                optimizer,
                config_path_obj,
                run_dir,
                run_work_dir,
                workflow_name,
                failed_trials,
                trial_failure_policy,
                penalty_objectives,
                log_level,
                logger,
            )
            update_started = perf_counter()
            for trial_index, (
                design_point,
                raw_metrics,
                metadata,
            ) in batch_results.items():
                metrics = {
                    name: float(raw_metrics[name]) for name in optimizer.objective_names
                }
                errors_by_trial[trial_index] = {
                    f"{name}_err": float(raw_metrics[f"{name}_err"])
                    for name in optimizer.objective_names
                    if f"{name}_err" in raw_metrics
                }
                optimizer.update_with_results(
                    trial_index,
                    design_point,
                    metrics,
                    uncertainties={
                        name.removesuffix("_err"): error
                        for name, error in errors_by_trial[trial_index].items()
                    },
                )
                if metadata:
                    optimizer.set_trial_status(
                        trial_index,
                        "completed",
                        metadata=metadata,
                    )
            logger.checkpoint(
                "optimizer_update_complete",
                "success",
                "Optimizer updated",
                context={
                    "batch_id": batch_id,
                    "duration": perf_counter() - update_started,
                },
            )
            outputs.update(
                optimizer.save_optimization_results(
                    run_dir,
                    errors_by_trial=errors_by_trial,
                )
            )
            save_summary("running")
            if len(failed_trials) > max_failed_trials:
                raise RuntimeError(
                    f"Too many failed trials: {len(failed_trials)} failed, "
                    f"max_failed_trials={max_failed_trials}"
                )
        save_summary("completed")
    except BaseException as error:
        try:
            outputs.update(optimizer.save_optimization_results(run_dir))
        except Exception as save_error:
            logger.log_error(f"Could not save optimization results: {save_error}")
        save_summary(
            (
                "interrupted"
                if isinstance(error, (KeyboardInterrupt, SystemExit))
                else "failed"
            ),
            str(error),
        )
        raise
    finally:
        scheduler.shutdown()

    return outputs


def _trial_jobs(
    assignments: list[tuple[int, Dict[str, Any]]],
    config_path: Path,
    run_dir: Path,
    run_work_dir: Path,
    workflow_name: Optional[str],
    log_level: str,
) -> list[dict]:
    return [
        {
            "job_id": str(trial_index),
            "name": f"trial_{trial_index}",
            "function": run_trial_workflow,
            "payload": {"output_dir": str(run_dir / "trials" / f"trial_{trial_index}" / "log")},
            "params": {
                "config_path": str(config_path),
                "run_dir": str(run_dir),
                "run_work_dir": str(run_work_dir),
                "trial_index": trial_index,
                "design_point": design_point,
                "workflow_name": workflow_name,
                "log_level": log_level,
            },
        }
        for trial_index, design_point in assignments
    ]


def run_dryrun(
    config: FullConfig,
    config_path: str,
    *,
    workflow_name: str,
    run_dir: Path,
    run_work_dir: Path,
    log_level: str = "WARNING",
) -> Dict[str, float]:
    """Run one trial with the configured workflow and design values."""
    from aid2e.optimizers.base import validate_objective_results

    design = config.problem.design_config
    design_point = {name: parameter.value for name, parameter in design.get_flat_parameters().items()}
    valid, violations = design.check_constraints(design_point)
    if not valid:
        raise InvalidDesignError("Configured design violates constraints: " + ", ".join(violations))

    # The CLI reserves the output directory when opening its log. Reserve the
    # work directory separately when the configured roots differ.
    if run_work_dir != run_dir:
        run_work_dir.mkdir(parents=True, exist_ok=False)
    jobs = _trial_jobs(
        [(0, design_point)], Path(config_path).resolve(), run_dir, run_work_dir,
        workflow_name, log_level,
    )
    scheduler = build_scheduler_from_config(config.scheduler)
    try:
        result = scheduler.run_stage(
            "dryrun_trial", jobs, parallelism_policy={"max_concurrent": 1},
            working_dir=str(run_work_dir),
        )
    finally:
        scheduler.shutdown()

    if not result.job_statuses:
        raise RuntimeError(result.error_message or "Scheduler returned no dryrun trial result")
    if len(result.job_statuses) != 1 or result.job_statuses[0].job_id != "0":
        raise RuntimeError("Scheduler returned unexpected dryrun trial results")
    status = result.job_statuses[0]
    if not result.success or status.status != "completed":
        raise RuntimeError(status.stderr or result.error_message or f"Dry run trial {status.status}")

    payload = _trial_objective_payload(status.outputs or {})
    names = [objective.name for objective in config.problem.objectives]
    metrics, _ = validate_objective_results(
        names,
        {name: payload[name] for name in names if name in payload},
        {name: payload[f"{name}_err"] for name in names if f"{name}_err" in payload},
    )
    return metrics


def _run_trial_batch(
    scheduler,
    batch_id: int,
    assignments: list[tuple[int, Dict[str, Any]]],
    optimizer,
    config_path: Path,
    run_dir: Path,
    run_work_dir: Path,
    workflow_name: Optional[str],
    failed_trials: set[int],
    trial_failure_policy: str,
    penalty_objectives: Dict[str, float],
    log_level: str,
    logger: ExecutionLogger,
) -> Dict[int, tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]]:
    """Submit one optimizer batch through the configured scheduler."""
    active_trials = {
        trial_index: design_point for trial_index, design_point in assignments
    }
    job_definitions = _trial_jobs(
        assignments, config_path, run_dir, run_work_dir, workflow_name, log_level,
    )
    logger.checkpoint("batch_execution_start", "start", "Executing trial batch", context={"batch_id": batch_id})
    result = scheduler.run_stage(
        f"optimizer_batch_{batch_id}_trials",
        job_definitions,
        parallelism_policy={"max_concurrent": len(assignments)},
        working_dir=str(run_work_dir),
    )
    logger.checkpoint(
        "batch_execution_complete",
        "success" if result.success else "error",
        "Trial batch returned",
        context={"batch_id": batch_id},
    )
    failed_reasons = {}
    completed_payloads = {}
    invalid_designs = set()
    for status in result.job_statuses:
        if str(status.job_id).isdigit() and int(status.job_id) in active_trials:
            trial_index = int(status.job_id)
            if status.status == "completed":
                try:
                    completed_payloads[trial_index] = _completed_status_payload(
                        status.outputs or {}, optimizer
                    )
                except ValueError as error:
                    failed_reasons[trial_index] = str(error)
                    if isinstance(error, InvalidDesignError):
                        invalid_designs.add(trial_index)
            else:
                failed_reasons[trial_index] = status.stderr or result.error_message
            failed = trial_index in failed_reasons
            logger.checkpoint(
                "trial_collected",
                "error" if failed else "success",
                "Trial result collected",
                context={
                    "batch_id": batch_id,
                    "trial_index": trial_index,
                    "status": "failed" if failed else status.status,
                    "metrics": status.metrics,
                    "parameters": active_trials[trial_index],
                    "outputs": status.outputs,
                    "return_code": status.return_code,
                    "error": failed_reasons.get(trial_index),
                },
            )
    trial_results = {}
    if not result.success and not failed_reasons:
        raise RuntimeError(result.error_message or "Optimizer trial batch failed")
    update_started = perf_counter()
    for trial_index, reason in sorted(failed_reasons.items()):
        design_point = active_trials.pop(trial_index)
        failed_trials.add(trial_index)
        if trial_failure_policy == "penalty" and trial_index in invalid_designs:
            trial_results[trial_index] = (
                design_point,
                penalty_objectives,
                {"penalized": True, "reason": reason},
            )
        else:
            optimizer.mark_trial_failed(
                trial_index,
                parameters=design_point,
                reason=reason,
            )

    if failed_reasons:
        logger.checkpoint(
            "optimizer_update_complete",
            "success",
            "Failed trials updated",
            context={"batch_id": batch_id, "duration": perf_counter() - update_started},
        )

    missing_results = sorted(set(active_trials) - set(completed_payloads))
    if missing_results:
        raise RuntimeError(
            "Completed optimizer batch missing trial results: "
            + ", ".join(str(index) for index in missing_results)
        )
    trial_results.update(
        {
            trial_index: (
                design_point,
                completed_payloads[trial_index],
                {},
            )
            for trial_index, design_point in active_trials.items()
        }
    )
    return trial_results


def _completed_status_payload(
    outputs: Dict[str, Any],
    optimizer,
) -> Dict[str, Any]:
    """Return the objective payload from scheduler job outputs."""
    payload = _trial_objective_payload(outputs)
    optimizer.validate_results(
        {name: payload[name] for name in optimizer.objective_names if name in payload},
        {name: payload[f"{name}_err"] for name in optimizer.objective_names if f"{name}_err" in payload},
    )
    return payload


def _trial_objective_payload(outputs: Dict[str, Any]) -> Dict[str, Any]:
    if "result" in outputs:
        payload = outputs["result"]
    elif "objectives" in outputs:
        payload = outputs["objectives"]
    else:
        payload = outputs
    if not isinstance(payload, dict):
        raise ValueError("Completed trial did not return objective outputs")
    if payload.get("invalid_design") is True:
        raise InvalidDesignError(payload.get("reason") or "Invalid design")
    return payload
