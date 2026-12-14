# SPDX-FileCopyrightText: 2026 AID(2)E
# SPDX-License-Identifier: MIT

from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Optional
import logging
import time
import traceback
import click
import yaml

from aid2e.utilities.configurations import load_config
from aid2e.utilities.runtime_builders import (
    run_dryrun,
    run_optimization,
    validate_optimization_config,
)


@contextmanager
def _run_logging(run_dir: Path, verbosity: int, *, exclusive: bool = False):
    """Write runtime messages to a run log for the duration of the command."""
    run_dir.mkdir(parents=True, exist_ok=not exclusive)
    log_level = "DEBUG" if verbosity > 1 else "INFO" if verbosity else "WARNING"
    handler = logging.FileHandler(run_dir / "run.log")
    handler.setLevel(log_level)
    formatter = logging.Formatter(
        "%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S+00:00",
    )
    formatter.converter = time.gmtime
    handler.setFormatter(formatter)
    root_logger = logging.getLogger()
    previous_level = root_logger.level
    root_logger.addHandler(handler)
    root_logger.setLevel(min(previous_level, handler.level))
    try:
        yield log_level
    except Exception:
        logging.getLogger(__name__).exception("Run failed")
        raise
    finally:
        root_logger.removeHandler(handler)
        root_logger.setLevel(previous_level)
        handler.close()


def _show_run(title: str, workflow_name: str, scheduler_name: str, run_dir: Path):
    click.echo(title)
    click.echo(f"  Workflow: {workflow_name}")
    click.echo(f"  Scheduler: {scheduler_name}")
    click.echo(f"  Run directory: {run_dir}")
    click.echo(f"  Log: {run_dir / 'run.log'}")


@click.command(name="optimize", short_help="Run the full optimization.")
@click.argument("config_file", type=click.Path(exists=True, dir_okay=False))
@click.option("--validate-only", is_flag=True, help="Check YAML syntax and exit.")
@click.option("-v", "--verbosity", count=True, help="Write INFO (-v) or DEBUG (-vv) messages to the run log.")
@click.option("--workflow", "workflow_name", help="Workflow name. Defaults to the first workflow in the file.")
@click.option("--output", "output_dir", type=click.Path(file_okay=False), help="Override problem.output_location.")
@click.option("--run-id", help="Run directory name. Defaults to YYYYMMDD_HHMM.")
def optimize(
    config_file: str,
    validate_only: bool,
    verbosity: int,
    workflow_name: Optional[str],
    output_dir: Optional[str],
    run_id: Optional[str],
):
    """Run the full optimization using CONFIG_FILE.

    Submit trials through the configured scheduler and save optimization results,
    the Pareto front, and run.log in the run directory.

    --validate-only parses CONFIG_FILE without checking configuration fields,
    referenced files, or the execution environment.
    """
    try:
        if validate_only:
            with open(config_file, "rb") as stream:
                yaml.safe_load(stream)
            click.echo("YAML syntax is valid.")
            return

        config = load_config(config_file)
        workflow = validate_optimization_config(config, workflow_name)
        run_id = run_id or datetime.now().strftime("%Y%m%d_%H%M")
        output_root = Path(output_dir or config.problem.output_location).resolve()
        run_dir = output_root / run_id
        with _run_logging(run_dir, verbosity) as log_level:
            _show_run(f"Running optimization with {config.optimizer.name}", workflow.name,
                      config.scheduler.runner_type, run_dir)
            results = run_optimization(
                config,
                config_file,
                workflow_name=workflow_name,
                output_dir=str(output_root),
                run_id=run_id,
                log_level=log_level,
            )
    except Exception as error:
        if verbosity > 1:
            traceback.print_exc()
        raise click.ClickException(str(error)) from error

    click.echo("Optimization completed.")
    click.echo(f"  Results: {results['optimization_results']}")


@click.command(name="dryrun", short_help="Run one workflow evaluation using the configured design.")
@click.argument("config_file", type=click.Path(exists=True, dir_okay=False))
@click.option("-v", "--verbosity", count=True, help="Write INFO (-v) or DEBUG (-vv) messages to the run log.")
@click.option("--workflow", "workflow_name", help="Workflow name. Defaults to the first workflow in the file.")
@click.option("--output", "output_dir", type=click.Path(file_okay=False), help="Override problem.output_location.")
@click.option("--run-id", help="New run directory name. Defaults to a timestamp prefixed with dryrun_.")
def dryrun(
    config_file: str,
    verbosity: int,
    workflow_name: Optional[str],
    output_dir: Optional[str],
    run_id: Optional[str],
):
    """Execute one workflow evaluation using CONFIG_FILE.

    Use the design values declared in the configuration. This submits real jobs
    through the configured scheduler and writes logs and workflow artifacts.
    The command prints the objective values and exits with an error if the trial
    fails or its objectives are invalid.
    """
    try:
        config = load_config(config_file)
        workflow = validate_optimization_config(config, workflow_name)
        run_id = run_id or datetime.now().strftime("dryrun_%Y%m%d_%H%M%S_%f")
        if Path(run_id).name != run_id or run_id in {".", ".."}:
            raise ValueError("--run-id must be a directory name")
        run_dir = Path(output_dir or config.problem.output_location).resolve() / run_id
        run_work_dir = Path(config.problem.work_location).resolve() / run_id
        if run_dir.exists() or run_work_dir.exists():
            raise ValueError(f"Run directory already exists for {run_id!r}. Choose a new --run-id.")
        with _run_logging(run_dir, verbosity, exclusive=True) as log_level:
            _show_run("Running one workflow evaluation", workflow.name,
                      config.scheduler.runner_type, run_dir)
            objectives = run_dryrun(
                config,
                config_file,
                workflow_name=workflow.name,
                run_dir=run_dir,
                run_work_dir=run_work_dir,
                log_level=log_level,
            )
    except Exception as error:
        if verbosity > 1:
            traceback.print_exc()
        raise click.ClickException(str(error)) from error

    click.echo("Dry run completed.")
    for name, value in objectives.items():
        click.echo(f"  {name}: {value}")


# Future commands (planned, not registered yet)

def resume_command():
    """
    Resume optimization from checkpoint (PLANNED).

    Will support:
    - Restart interrupted optimization from saved state
    - Continue from specific iteration
    - Merge results with previous runs

    Usage:
        aid2e resume checkpoint.json
        aid2e resume checkpoint.json --iterations 50
    """
    pass


def stop_command():
    """
    Gracefully halt running optimization (PLANNED).

    Will support:
    - Stop by run ID or process ID
    - Save checkpoint before stopping
    - Force stop option

    Usage:
        aid2e stop <run_id>
        aid2e stop <run_id> --force
        aid2e stop --all
    """
    pass


def status_command():
    """
    Check progress of optimizations (PLANNED).

    Will support:
    - Show active runs
    - Display iteration progress
    - Show current best objectives
    - List completed runs

    Usage:
        aid2e status
        aid2e status <run_id>
        aid2e status --all
    """
    pass


def clean_command():
    """
    Remove temporary and intermediate files (PLANNED).

    Will support:
    - Clean work directories
    - Remove old checkpoints
    - Clear cache files
    - Dry-run to preview deletions

    Usage:
        aid2e clean <output_dir>
        aid2e clean <output_dir> --dry-run
        aid2e clean <output_dir> --keep-checkpoints
    """
    pass
