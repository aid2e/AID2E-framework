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
