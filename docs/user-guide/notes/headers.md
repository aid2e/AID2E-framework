# Header Graveyard

```
# SPDX-FileCopyrightText: 2026 AID(2)E
# SPDX-License-Identifier: MIT
```

```
# SPDX-FileCopyrightText: 2026 AID(2)E
# SPDX-License-Identifier: 0BSD
```

This page collects all of the old headers in our source code from before PR#81.
The idea is to hold these somewhere before removing them for good, since they
might be useful raw material for further documentation.

---

# `src/aid2e`

## `__init__.py`

```python
"""AID2E Framework - AI assisted Detector Design for EIC."""
```

---

# `src/aid2e/cli`

## `aid2e_cli.py`

```python
"""
AID2E Command Line Interface.

Main CLI entry point that coordinates all command modules:
- Config commands: describe, inspect, validate (config_commands.py)
- Workflow commands: optimize, run (workflow_commands.py)
- Utility commands: list, version (utility_commands.py)
"""
```

## `config_commands.py`

```python
"""
Configuration inspection commands for AID2E CLI.

Core commands for examining, describing, and validating configuration files:
- describe: Quick summary with auto-detection
- inspect: Detailed inspection with section filtering  
- validate: Syntax and structure validation
"""
```

## `_helpers.py`

```python
"""
Shared helper functions for CLI commands.

This module contains utilities used across multiple CLI commands,
including config type detection, parameter counting, and formatters
for different output modes.
"""
```

## `__init__.py`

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

## `utility_commands.py`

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

## `workflow_commands.py`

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

# `src/aid2e/optimizers`

## `__init__.py`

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

## `base.py`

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
f
## `ax/config.py`

```python
"""Pydantic models for Ax-based optimizer configuration."""
```

## `ax/__init__.py`

```python
"""Ax-based Bayesian optimization for AID2E framework.

This subpackage provides Ax-based optimizers and their configurations
following the hybrid architecture pattern.
"""
```

## `ax/optimizer.py`

```python
"""Ax-based Bayesian optimizer for AID2E framework."""
```

## `ax/_resolver.py`

```python
"""Resolvers for YAML-friendly Ax / BoTorch symbol configuration.

This module keeps the public Ax optimizer config serializable and YAML-friendly
by resolving supported string symbols into the concrete Python classes that Ax's
Modular BoTorch generator expects at runtime.
"""
```

## `pymoo/config.py`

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

## `pymoo/__init__.py`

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

## `pymoo/optimizer.py`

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
