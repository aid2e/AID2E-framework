# Header Graveyard

This page collects all of the old headers in our source code from before PR#81.
The idea is to hold these somewhere before removing them for good, since they
might be useful raw material for further documentation.

---

## `src/aid2e`

### `__init__.py`

```python
"""AID2E Framework - AI assisted Detector Design for EIC."""
```

---

## `src/aid2e/cli`

### `aid2e_cli.py`

```python
"""
AID2E Command Line Interface.

Main CLI entry point that coordinates all command modules:
- Config commands: describe, inspect, validate (config_commands.py)
- Workflow commands: optimize, run (workflow_commands.py)
- Utility commands: list, version (utility_commands.py)
"""
```

### `config_commands.py`

```python
"""
Configuration inspection commands for AID2E CLI.

Core commands for examining, describing, and validating configuration files:
- describe: Quick summary with auto-detection
- inspect: Detailed inspection with section filtering  
- validate: Syntax and structure validation
"""
```

### `_helpers.py`

```python
"""
Shared helper functions for CLI commands.

This module contains utilities used across multiple CLI commands,
including config type detection, parameter counting, and formatters
for different output modes.
"""
```

### `__init__.py`

```python
"""
AID2E CLI package.

Modular command-line interface with organized command categories:
- Config commands: describe, inspect, validate
- Workflow commands: optimize, run (future)
- Utility commands: list, version

The CLI can be imported in two ways for backward compatibility:
	from aid2e.cli.aid2e_cli import cli  # Legacy
	from aid2e.cli import cli             # Preferred
"""
```

### `utility_commands.py`

```python
"""
Utility commands for AID2E CLI.

Auxiliary commands for displaying information and managing resources:
- list: Show available optimizers/templates/problems
- version: Display version information
- init: Create configs from templates (planned)
- graph: Visualize workflow structure (planned)
"""
``` 

### `workflow_commands.py`

```python
"""
Workflow execution commands for AID2E CLI.

Commands for running optimization workflows and managing execution lifecycle:
- optimize: Run optimization from configuration
- run: Execute one configured workflow without the optimizer loop (planned)
- resume: Restart from checkpoint (planned)
- stop: Halt running optimization (planned)
- status: Check optimization progress (planned)
- clean: Remove temporary files (planned)
"""
```

---

## `src/aid2e/optimizers`

### `__init__.py`

```python
"""AID2E Optimizers module - Bayesian and evolutionary algorithms.

This module provides various optimization algorithms for multi-objective
optimization problems, including:

- BaseOptimizer: Abstract base class defining the common optimizer interface.
- AxOptimizer: Bayesian optimization using Ax with Sobol initialization,
  SAASBO surrogate model, and qNEHVI acquisition function.
- PyMOOProblem: PyMOO-only public ``Problem`` wrapper for structural ask/tell
  integrations. Ax does not expose an equivalent public problem wrapper.
- PyMOOOptimizer: Evolutionary optimization (GA, NSGA-II, NSGA-III, MOEA/D)
  via PyMOO's ask/tell interface for external evaluation.
- compute_pareto_front: Backend-agnostic Pareto front utility.

Attributes:
    __version__: Version string inherited from the main aid2e package.
"""
```

### `base.py`

```python
"""Base optimizer abstractions for the AID2E framework.

This module defines reusable dataclasses and abstract interfaces that optimizers
use to consume design parameter definitions coming from the design configuration
layer. Search spaces are built from typed design parameters, and trials track
optimizer evaluations in a consistent structure.

Key concepts:
    - ``SearchSpace``: Typed parameter domain derived from a DesignConfig.
    - ``Trial``: One evaluated point in the search space, with metrics attached.
    - ``BaseOptimizer``: Abstract base that all optimizer backends must implement.
    - ``compute_pareto_front``: Backend-agnostic utility for Pareto front extraction.

Entrypoints:
    Most users interact with a concrete backend (e.g. ``AxOptimizer``,
    ``PyMOOOptimizer``) rather than these base classes directly.
"""
```

### `ax/config.py`

```python
"""Pydantic models for Ax-based optimizer configuration."""
```

### `ax/__init__.py`

```python
"""Ax-based Bayesian optimization for AID2E framework.

This subpackage provides Ax-based optimizers and their configurations
following the hybrid architecture pattern.
"""
```

### `ax/optimizer.py`

```python
"""Ax-based Bayesian optimizer for AID2E framework."""
```

### `ax/_resolver.py`

```python
"""Resolvers for YAML-friendly Ax / BoTorch symbol configuration.

This module keeps the public Ax optimizer config serializable and YAML-friendly
by resolving supported string symbols into the concrete Python classes that Ax's
Modular BoTorch generator expects at runtime.
"""
```

### `pymoo/config.py`

```python
"""Pydantic configuration model for PyMOO-based optimizers.

Supported algorithms and their best use cases:

- ``ga``: Single-objective Genetic Algorithm.
- ``nsga2``: NSGA-II — fast, well-tested, good for 2-3 objectives.
- ``nsga3``: NSGA-III — structured reference directions, 3+ objectives.
- ``moead``: MOEA/D — weight-decomposition, highly customisable, 3+ objectives.

Auto-registration with the canonical optimizer config registry happens at
import time so configuration utilities can resolve ``"pymoo"`` lazily.

Project: AID2E v0.0.0 — AI assisted Detector Design for EIC
Homepage: https://aid2e.github.io/AID2E-framework
Repository: https://github.com/aid2e/AID2E-framework.git
"""
```

### `pymoo/__init__.py`

```pymoo
"""PyMOO-based evolutionary optimization for AID2E framework.

This subpackage provides GA, NSGA-II, NSGA-III, and MOEA/D via the PyMOO
library, integrated with the AID2E ``BaseOptimizer`` interface using PyMOO's
ask/tell protocol for external evaluation.

``PyMOOProblem`` is the public PyMOO Problem class for this search space and
is structural-only for ask/tell workflows in AID2E. ``AID2EProblem`` remains
available as a deprecated compatibility alias for one iteration.
"""
```

### `pymoo/optimizer.py`

```pymoo
"""PyMOO-based evolutionary optimizer for AID2E framework.

AID2E philosophy — separation of concerns
------------------------------------------
An AID2E optimizer is a *candidate generator* and a *result ledger*. It has
no knowledge of how evaluations are performed — that is the job of schedulers,
workflow engines, and simulation back-ends.  The optimizer only:

1. Produces design-point candidates (``suggest_candidates``).
2. Records objective values once evaluations are complete (``update_with_results``).

This module wires the PyMOO evolutionary library into that interface via the
**ask/tell protocol**:

- ``suggest_candidates()`` → ``algorithm.ask()`` — returns the current
  generation as parameter dicts.
- ``update_with_results()`` → buffers one result; flushes
  ``algorithm.tell()`` automatically when the full generation has results.

The ``_flush_generation`` mechanism is entirely internal. Callers never need
to think in terms of "generations" — they simply call the same two methods
repeatedly regardless of the backend.

PyMOOProblem
------------
The public ``PyMOOProblem`` class represents the search space as a proper
PyMOO ``Problem``.  It is structural only (variables, bounds, objectives)
and intentionally does not evaluate candidates.  Evaluations are always
handled externally by workflow/scheduler components and reported back via
``update_with_results``.

Backend switching
-----------------
Use ``seed_from_trials(prior_optimizer.get_trials())`` to inject completed
results from a different backend (e.g. a random-initialisation phase) before
starting the evolutionary search.

Project: AID2E v0.0.0 — AI assisted Detector Design for EIC
Homepage: https://aid2e.github.io/AID2E-framework
Repository: https://github.com/aid2e/AID2E-framework.git
"""
```

---

## `src/aid2e/schedulers`

### `base.py`

```python
"""Base scheduler abstract class for job execution.

All schedulers (JobLib, SLURM, PanDA, etc.) inherit from BaseScheduler
and implement the core interface: run_stage(), check_status(), cancel_job().

Project: AID2E v0.0.0 - AI assisted Detector Design for EIC
Homepage: https://aid2e.github.io/AID2E-framework
Repository: https://github.com/aid2e/AID2E-framework.git
"""
```

### `__init__.py`

```python
"""Schedulers for local and distributed execution backends.

Current built-in scheduler:
- JobLibScheduler: Local parallel execution using joblib.

Registries mirror the optimizer layout for consistency, providing register,
get, and list_registered helpers in aid2e.schedulers._registry.
"""
```

### `_registry.md`

```python
"""Registry and factory for scheduler implementations.

Aligns with the optimizer registry pattern: register, get, list_registered, and
is_registered. Uses lazy registration to avoid circular imports with joblib.
"""
```

### `JobLib/config.py`

```python
"""Pydantic configuration model for JobLib scheduler.

Registers the JobLib runner configuration with the scheduler config registry.
"""
```

### `JobLib/__init__.py`

```python
"""JobLib scheduler package for AID2E."""
```

### `JobLib/runner.py`

```python
"""JobLib-based scheduler for local parallel job execution."""
```

### `PanDAiDDS/config.py`

```python
"""Pydantic configuration model for the PanDAiDDS scheduler.

This module defines a Pydantic model that mirrors the expected PanDAiDDS
attributes used when submitting jobs to the PanDA system. The fields are
inferred from the example `panda_attrs` dictionary used by the EPIC/PanDA
integration.

The model is registered with the scheduler configuration registry so the
framework can discover and validate PanDA runner configurations.
"""
```

### `PanDAiDDS/__init__.py`

```python
"""PanDAiDDS scheduler package for AID2E."""
```

### `PanDAiDDS/multistage_graph.py`

```python
"""PanDA/iDDS-local builder for stage-native dependency graph payloads.

This module intentionally accepts plain dictionaries instead of importing
workflow executor models. It gives the PanDA scheduler a place to translate
stage-shaped metadata into the ``panda_multistage`` coordinator payload without
putting scheduler-specific graph semantics in core AID2E execution code.
"""
```

### `PanDAiDDS/multistage.py`

```python
"""Coordinate PanDA/iDDS submission for an AID2E multi-stage workflow.

The PanDA runner translates AID2E stage records into this module's scheduler-
specific payload. This coordinator submits remote works with iDDS dependency
metadata, executes explicitly local stages, and returns final objective outputs
to the scheduler without exposing PanDA concepts to the generic DAG executor.
"""
```

### `PanDAiDDS/runner.py`

```python
"""PanDA / iDDS-backed scheduler runner.

This runner integrates with the iDDS workflow API when available to submit
function-based work to PanDA. For simpler command-based jobs it falls back
to local execution (previously done with joblib) so the scheduler remains
usable without iDDS installed.

The implementation favors clarity and conservative behavior:
- If a job dict contains a "function" key, we try to submit it via iDDS.
- Otherwise we execute the provided "command" locally and collect outputs.

This file intentionally keeps iDDS imports inside functions so the module
can be imported even when iDDS is not installed.
"""
```

### `Slurm/config.py`

```python
"""Pydantic configuration model for the Slurm scheduler."""
```

## `Slurm/__init__.py`

```python
"""Slurm scheduler package for AID2E."""
```

## `src/aid2e/utilities`

### `__init__.py`

```python
"""AID2E Utilities module."""
```

### `runtime_builders.py`

```python
"""Runtime builder helpers for config-driven AID2E execution."""
```

### `configurations/design_config.py`

```python
"""Design configuration models for detector parameter spaces.

This module provides a framework for defining and managing design parameter
spaces, including parameter groups, constraints, and constraint validation.
It accepts only the canonical ``design_space`` schema.

Key Classes:
    - ParameterGroup: Container for related parameters with shared properties.
    - ParameterConstraint: Mathematical constraint rule on design parameters.
    - DesignParameters: Collection of parameter groups.
    - DesignConfig: Complete design configuration with constraints and validation.
    - DesignConfigLoader: YAML file loader with path/inline resolution.

Typical Usage:
    >>> config = DesignConfigLoader.load('design.params')
    >>> param_names = config.get_parameter_names()
    >>> bounds = config.get_parameter_bounds('group.param_name')
    >>> is_valid, failures = config.validate_constraints(param_values)
"""
```

### `configurations/env_config.py`

```python
"""Base environment configuration model

Defines generic base model for configuring environment variables.

Project: AID2E v0.0.0 - AI assisted Detector Design for EIC
Homepage: https://aid2e.github.io/aid2e-framework
Repository: https://github.com/aid2e/AID2E-framework.git
"""
```

### `configurations/experimental_stack_config.py`

```python
"""Experimental software stack configuration models

Defines models necessary for wiring experimental software stacks into workflows.
Allows users to specify layers of a pre-defined stack as part of a workflow.

Key Classes:
    - StackLayerConfig, configures a stack layer

Project: AID2E v0.0.0 - AI assisted Detector Design for EIC
Homepage: https://aid2e.github.io/aid2e-framework
Repository: https://github.com/aid2e/AID2E-framework.git
"""
```

### `configurations/full_config.py`

```python
"""Full configuration loader for canonical AID2E config files."""
```

### `configurations/__init__.py`

```python
"""Configuration utilities for AID2E Framework."""
```

### `configurations/loaders.py`

```python
"""Configuration loader wrappers for AID2E.

These helpers provide section-level loading APIs on top of the existing
``load_config`` flow so callers can load canonical config sections directly.
"""
```

### `configurations/objectives.py`

```python
"""Unified objective definition models.

This module defines the single source of truth for objectives across AID2E:
- How objectives are specified in problems (name + direction)
- How they're executed in workflows through one or more script/inline steps
- How they're optimized by algorithms (directives like "minimize:f1")

Key concepts:
    ObjectiveDirection: MINIMIZE or MAXIMIZE
    ObjectivePlanSpec: How to compute an objective through one or more steps
    ObjectiveDefinition: Complete spec (name + direction + objective plan)
    ObjectivesRegistry: Runtime mapping of objective names to definitions

Project: AID2E v0.0.0 - AI assisted Detector Design for EIC
Homepage: https://aid2e.github.io/aid2e-framework
Repository: https://github.com/aid2e/AID2E-framework.git
"""
```

### `configurations/optimization_registry.py`

```python
"""Canonical registry for optimizer parameter-schema models.

Optimizer backends register their Pydantic config models here, and config
utilities use the registry to validate ``optimizer.parameters`` payloads.
Built-in backends are loaded lazily so schema lookup works even before their
config modules have been imported elsewhere.
"""
```

### `configurations/optimizer_config.py`

```python
"""Optimizer configuration models.

Defines the canonical top-level ``optimizer`` section used by full AID2E
configuration files. Problem objectives and problem/design constraints live in
the ``problem`` section; optimizer configuration is limited to backend
selection and backend-specific parameters.
"""
```

### `configurations/problem_config.py`

```python
"""Problem configuration models and loader.

Defines generic problem models and a YAML-based loader that parses files like
`examples/basic/problem.config`. The schema focuses on objectives (direction
plus optional objective plan), and the design space reference, while keeping
environment and workflow management outside of the problem scope.

Notes:
        - This module intentionally avoids importing ePIC-specific utilities to
            keep `ProblemConfiguration` generic. ePIC specializations live under
            `epic_utils`.
        - The loader is designed to be modular and future-proof: new keys under
            the top-level `problem` block can be added without breaking existing
            behavior.
        - Objectives now normalize to the unified
            `objectives.ObjectiveDefinition` model with support for script,
            inline, or step-based objective plans.
"""
```

### `configurations/scheduler_cascade.py`

```python
"""Scheduler cascade resolution utilities.

This module provides functions to resolve the effective scheduler configuration
for a given stage/branch/workflow, following the cascade precedence:

    global default → workflow-level default → branch-level default → stage-level override

The cascade allows users to set sensible defaults at higher levels and override
them at lower levels only when needed.
"""
```

### `configurations/scheduler_config.py`

```python
"""Scheduler configuration models.

Unified scheduler configuration for AID2E workflow execution.
Runner-specific parameters are validated via the scheduler registry.

Supports multiple execution backends:
- JobLibRunner: Local parallel execution using joblib
- SlurmRunner: HPC cluster execution via SLURM
- PanDAiDDSRunner: Distributed execution via PanDA iDDS

Project: AID2E v0.0.0 - AI assisted Detector Design for EIC
Homepage: https://aid2e.github.io/aid2e
Repository: https://github.com/aid2e/AID2E-framework.git
"""
```

### `configurations/scheduler_registry.py`

```python
"""Registry for runner-specific scheduler config models.

Follows the optimizer _registry pattern: register/get/list_registered. The
registry maps runner type names (e.g., "JobLibRunner") to Pydantic config
classes (e.g., JobLibRunnerConfig) used to validate runner-specific parameters.
"""
```

### `configurations/stack_regsitry.py`

```python
"""Registry for stack-specific configuration and stack implementation classes.

Project: AID2E v0.0.0 - AI assisted Detector Design for EIC
Homepage: https://aid2e.github.io/aid2e-framework
Repository: https://github.com/aid2e/AID2E-framework.git
"""
```
### `configurations/workflow_config.py`

```python
"""Workflow configuration models for multi-stage, multi-objective orchestration.

Defines DAG-based workflows with branches, stages, jobs, and objective computation specs.
Reuses ObjectiveDefinition from objectives.py for unified objective specification.

Key concepts:
    Workflow: An end-to-end evaluation unit (one design point evaluation).
    Branch: Optional subgraph inside a workflow (useful for multiple independent pipelines).
    Stage/Layer: Logical step group where multiple jobs run in parallel (fan-out).
    Job/Task: Smallest schedulable unit (one simulation, one training run, etc).
    Scheduler: Runtime executor for jobs (submit, monitor, collect status/artifacts).

Project: AID2E v0.0.0 - AI assisted Detector Design for EIC
Homepage: https://aid2e.github.io/aid2e-framework
Repository: https://github.com/aid2e/AID2E-framework.git
"""
```

### `epic_utils/epic_design_config.py`

```python
"""
ePIC-specific design configuration. Extends the base
DesignConfig from the configurations module.
"""
```

### `epic_utils/epic_env_config.py`

```python
"""ePIC environment configuration utilities."""
```

### `epic_utils/epic_problem_config.py`

```python
"""ePIC-specific problem configuration models."""
```

### `epic_utils/epic_stack_config.py`

```python
"""
ePIC software stack configurations. Narrows/extends StackLayerConfig, StackJobDefintion,
and StackStageDefinition from the configurations module to be ePIC-specific.

Project: AID2E v0.0.0 - AI assisted Detector Design for EIC
Homepage: https://aid2e.github.io/aid2e-framework
Repository: https://github.com/aid2e/AID2E-framework.git
"""
```

### `epic_utils/epic_stack.py`

```python
"""
ePIC software stack definitions. Define concrete classes inheriting
from abstract base StackLayer and ExperimentStack from the workflows
module.
"""
```

### `epic_utils/__init__.py`

```python
"""ePIC-specific utilities for AID2E Framework."""
```

### `workflows/dag_executor.py`

```python
"""DAG Executor for orchestrating workflow execution with evaluators.

The DAG Executor is the central orchestration engine that executes workflows
using the evaluator framework. It handles:
- Topological sorting of stages based on dependencies
- Context hierarchy (Branch → Stage → Job)
- Evaluator selection and execution
- XCom data passing between jobs
- Checkpoint logging and artifact collection
- Objective computation from outputs

Key workflow:
    1. Build DAG from workflow definition
    2. Topologically sort stages
    3. For each layer (stages that can run in parallel):
       - Create StageContext with parameters
       - Expand jobs via job_factory
       - For each job:
         - Create JobContext with design point
         - Select appropriate evaluator (Bash, Python, Container)
         - Execute evaluator.execute(context)
         - Log checkpoint
    4. Compute objectives from collected outputs
    5. Return objectives to optimizer

Project: AID2E v0.0.0 - AI assisted Detector Design for EIC
Homepage: https://aid2e.github.io/aid2e-framework
Repository: https://github.com/aid2e/AID2E-framework.git
"""
```

### `workflows/dag_types.py`

```python
"""DAG (Directed Acyclic Graph) types and validation for workflow execution.

This module defines the core DAG structures used to represent workflow stages
and their dependencies. It provides topological sorting and cycle detection
to ensure workflows are executable.

Inspired by multi-step execution patterns, the DAG supports:
- Explicit stage dependencies (depends_on list)
- Topological ordering for correct execution sequence
- Cycle detection to prevent invalid workflows
- Comprehensive validation with detailed error reporting

Key concepts:
    DagNode: A stage or job in the workflow DAG
    DagEdge: A directed dependency edge between two nodes
    DagDefinition: Complete DAG with nodes and edges
    TopologicalOrder: Result of topological sort with validation
    DagValidator: Helper for comprehensive DAG validation

Project: AID2E v0.0.0 - AI assisted Detector Design for EIC
Homepage: https://aid2e.github.io/aid2e-framework
Repository: https://github.com/aid2e/AID2E-framework.git
"""
```

### `workflows/execution_engine.py`

```python
"""ExecutionEngine for DAG-based workflow execution.
ExecutionEngines are the smallest executable units in a workflow. They encapsulate
the logic to execute a specific job type (bash command, Python function,
Docker container, etc). Each execution engine runs within a JobContext and can
exchange data via XCom.

Inspired by Apache Airflow's operator model, execution engines provide:
- Job execution logic
- Parameter handling and templating
- Context-aware execution (logs, XCom, artifacts)
- Failure handling and retries

Supported execution engines:
    BaseExecutionEngine: Abstract base for all execution engines
    BashExecutionEngine: Execute shell commands
    PythonExecutionEngine: Execute Python functions
    ContainerExecutionEngine: Execute Docker containers

Context hierarchy:
    JobContext: Execution context for a single job
    StageContext: Parameters shared across all jobs in a stage
    BranchContext: Parameters shared across all stages in a branch

Project: AID2E v0.0.0 - AI assisted Detector Design for EIC
Homepage: https://aid2e.github.io/aid2e-framework
Repository: https://github.com/aid2e/AID2E-framework.git
"""
```

### `workflows/execution_logger.py`

```python
"""Execution logging and checkpointing utilities for workflow jobs.

Provides comprehensive logging with checkpoints, allowing jobs to be traced
and debugged with detailed context at each execution stage.

Project: AID2E v0.0.0 - AI assisted Detector Design for EIC
Homepage: https://aid2e.github.io/aid2e-framework
Repository: https://github.com/aid2e/AID2E-framework.git
"""
```

### `workflows/execution_utils.py`

```python
"""Helpers for invoking objective scripts in workflows.

These utilities build language-agnostic command-line arguments and environment
variables for passing design parameters and collecting objective outputs.

Contract:
- Flags: --design_params_file, --output_file
- Env:   AID2E_PARAMS_FILE, AID2E_OUTPUT_FILE

Use both for maximum compatibility with Python, bash/csh, or other executables.
"""
```

### `workflows/experimental_stack.py`

```python
"""Experimental software stack base classes

This module defines a framework for interfacing with a generic experimental
software stack. Components of the stack are represented as layers defined
by a name, a command to be run, and a rule dictating how arguments are
combined. These are layers are collected into a thin container, which
represents the stack.

Key Classes:
    - StackLayer: Abstract base class representing a component of a stack
    - ExperimentStack: Base container to hold layers representing the stack

Project: AID2E v0.0.0 - AI assisted Detector Design for EIC
Homepage: https://aid2e.github.io/aid2e-framework
Repository: https://github.com/aid2e/AID2E-framework.git
"""
```

### `workflows/geometry_utils.py`

```python
"""Helpers for modifying detector geometry in workflows.

These utilities facilitate modifying detector geometries
based on design parameters.

Project: AID2E v0.0.0 - AI assisted Detector Design for EIC
Homepage: https://aid2e.github.io/aid2e-framework
Repository: https://github.com/aid2e/AID2E-framework.git

"""
```

### `workflows/__init__.py`

```python
"""Workflow utilities for AID2E Framework"""
```

### `workflows/rule_resolution.py`

```python
"""Rule resolution and payload validation for job execution.

Implements template-based command construction and payload
validation for conditional job execution.

Project: AID2E v0.0.0 - AI assisted Detector Design for EIC
Homepage: https://aid2e.github.io/aid2e-framework
Repository: https://github.com/aid2e/AID2E-framework.git
"""
```
---

## `tests`

### `conftest.py`

```python
"""Shared pytest fixtures for integration tests."""
```

### `__init__.py`

```python
"""Integration tests for AID2E Framework."""
```

### `test_example_configs_load.py`

```python
"""Smoke tests for canonical full configurations built in-memory."""
```

### `test_integration.py`

```python
"""Integration tests for aid2e package."""
```

---

## `tests/integration`

### `__init__.py`

```python
"""Integration tests for cross-package functionality."""
```

### `test_integration_example.py`

```python
"""Example integration test."""
```

---

## `tests/test_cli`

### `test_cli_module.py`

```python
"""Tests for aid2e.cli module."""
```

### `test_cli.py`

```python
"""Tests for aid2e.cli CLI functionality."""
```

### `test_helpers.py`

```python
"""
Unit tests for CLI helper functions (_helpers.py).

Tests config type detection, parameter counting, and formatting utilities.
"""
```

### `test_modular_structure.py`

```python
"""
Unit tests for modular CLI structure.

Tests command registration, imports, and modular organization.
"""
```

---

## `tests/test_integration`

### `test_full_example_config.py`

```python
"""Integration test for canonical full-config loading."""
```

---

## `tests/test_optimizers`

### `test_base_optimizer_integration.py`

```python
"""Integration tests for BaseOptimizer and the strict Ax optimizer surface."""
```

### `test_constraint_integration.py`

```python
"""Constraint integration tests across DesignConfig, SearchSpace, and Ax."""
```

### `test_optimizer_interface.py`

```python
"""Extensible test suite for optimizer implementations.

This module provides an AbstractOptimizerTestSuite base class that any optimizer
implementation should extend and pass. This ensures consistent interface compliance
and behavior across all optimizer implementations.

Usage:
    >>> class TestMyOptimizer(AbstractOptimizerTestSuite):
    ...     @staticmethod
    ...     def create_optimizer(**kwargs):
    ...         return MyOptimizer(**kwargs)
    ...     
    ...     @staticmethod
    ...     def get_config_class():
    ...         return MyOptimizerConfig
    
Project: AID2E v0.0.0 - AI assisted Detector Design for EIC
Homepage: https://aid2e.github.io/aid2e-framework
Repository: https://github.com/aid2e/AID2E-framework.git
"""
```

### `test_optimizers_module.py`

```python
"""Tests for aid2e.optimizers module."""
```

### `test_pymoo_defaults.py`

```python
"""Regression tests for PyMOO default algorithm inference."""
```

---

## `tests/test_schedulers`

### `__init__.py`

```python
"""Tests for AID2E schedulers module."""
```

### `test_check_panda_jobs.py`

```python
"""Tests for the read-only PanDA/iDDS workflow inspection helper."""
```

### `test_joblib_scheduler.py`

```python
"""Tests for JobLibScheduler and scheduler registry.

Tests cover:
- JobLibScheduler job execution
- Parallelism policy respect (max_concurrent, timeout, retry)
- Artifact collection from job outputs
- Registry registration and lookup
- Status checking and cancellation
"""
```

### `test_pandaidds_config.py`

```python
"""Tests for PanDAiDDS scheduler configuration."""
```

### `test_pandaidds_runner.py`

```python
"""Mocked PanDA/iDDS runner contract tests."""
```

### `test_schedulers_module.py`

```python
"""Tests for aid2e.schedulers module."""
```

---

## `tests/test_utilities`

### `test_utilities_module.py`

```python
"""Tests for aid2e.utilities module."""
```

### `test_configurations/test_ax_config_loading.py`

```python
"""Tests for Ax optimizer configuration parsing and validation."""
```

### `test_configurations/test_config_file_loading.py`

```python
"""Tests for canonical configuration loaders using DTLZ2-style fixtures."""
```

### `test_configurations/test_configurations_module.py`

```python
"""Tests for aid2e.utilities.configurations module."""
```

### `test_configurations/test_optimizer_registry.py`

```python
"""Tests for the canonical optimizer config registry."""
```

### `test_epic_utils/test_epic_design_config.py`

```python
"""Tests for epic design configuration utilities."""
```

### `test_epic_utils/test_epic_env_config.py`

```python
"""Test ePIC environment configuration."""
```

### `test_epic_utils/test_epic_stack_config.py`

```python
"""Test ePIC stack/workflow configuration."""
``` 

### `test_epic_utils/test_epic_stack.py`

```python
"""Tests for epic stack utilities."""
```

### `test_epic_utils/test_epic_utils_module.py`

```python
"""Tests for aid2e.utilities.epic_utils module."""
```

### `test_workflows/test_dag_executor.py`

```python
"""Unit tests for DAG Executor.

Tests the DAGExecutor orchestration engine including:
- Workflow execution with design points
- Branch and stage execution
- Context hierarchy (Branch → Stage → Job)
- Evaluator selection and execution
- XCom data passing
- Topological sorting
- Checkpoint logging

Project: AID2E v0.0.0 - AI assisted Detector Design for EIC
"""
```

### `test_workflows/test_dag_types.py`

```python
"""Tests for DAG types and validation."""
```

### `test_workflows/test_execution_engine.py`

```python
"""Unit tests for ExecutionEngine module.

Tests cover:
- JobContext (XCom push/pull, artifacts, logs)
- Template (template substitution)
- BashExecutionEngine (command execution, templating)
- PythonExecutionEngine (function execution, arguments)
- ContainerExecutionEngine (docker command building)

Project: AID2E v0.0.0
"""
```

### `test_workflows/test_experimental_stack.py`

```python
"""Tests for experimental stacks and layers."""
```

### `test_workflows/test_rule_resolution.py`

```python
"""Unit tests for rule resolution and payload validation.

Tests cover:
- Rule template resolution with various template formats
- Payload template substitution (strings, dicts, lists)
- Conditional execution via payload validation
- Logging and checkpointing
- Error handling

Project: AID2E v0.0.0
"""
```

### `test_workflows/test_workflows_module.py`

```python
"""Tests for aid2e.utilities.workflows module."""
```
