# AID2E CLI

## Overview

The AID2E CLI provides commands for inspecting configuration files and running optimization workflows. See the [configuration guide](configuration.md) for supported configuration types.

## CLI Commands

The available commands are:

```text
aid2e
|-- describe     configuration summary
|-- inspect      detailed configuration inspection
|-- validate     configuration validation
|-- dryrun       one real workflow evaluation
|-- optimize     config-driven optimization
|-- list         built-in optimizer backends and repository examples
`-- version      framework version
```

## Implemented Commands

### `aid2e describe <config_file>`

**Purpose:** Quick, human-readable summary with automatic configuration type detection.

**Features:**

- Detects `full`, `problem`, `optimizer`, or `design` configurations.
- Supports compact and detailed output.
- Supports text, JSON, and YAML output.

**Usage:**

```bash
aid2e describe config.yml
aid2e describe design.params --compact
aid2e describe config.yml --format json
aid2e describe config.yml --format yaml
```

### `aid2e inspect <config_file>`

**Purpose:** Detailed inspection with optional section filtering.

**Features:**

- Filters with `--section [problem|optimizer|design|all]`.
- Displays parameter bounds, choices, and constraints.

**Usage:**

```bash
aid2e inspect config.yml
aid2e inspect config.yml --section optimizer
aid2e inspect config.yml --section design
aid2e inspect config.yml --section problem
```

### `aid2e validate <config_file>`

**Purpose:** Check configuration syntax and structure using the matching model for recognized files.

**Features:**

- Detects the configuration type.
- Validates with the corresponding loader and model.
- Checks YAML syntax for unrecognized files.
- Reports validation errors.
- Returns `0` on success, `1` when validation fails, and `2` for invalid CLI
  usage. Any other nonzero exit code also indicates failure.

**Usage:**

```bash
aid2e validate config.yml
aid2e validate design.params
aid2e validate problem.yml
```

### `aid2e dryrun <config_file>`

Execute one real evaluation through the configured scheduler using the design
parameter values declared in the configuration. The command reports the
objective values and the log path. Failed jobs or missing or invalid objectives
produce a nonzero exit code.

```bash
aid2e dryrun config.yml
aid2e dryrun config.yml --workflow workflow_name --output results -v
```

Use `--workflow` to select a workflow by name. The first workflow in the file
is selected by default. Use `--output` to override the output directory and
`--run-id` to name a new run directory. The default run ID
starts with `dryrun_`. The run directory contains `run.log` and the artifacts
for `trials/trial_0/`. Use `-v` or `-vv` to increase log detail.

### `aid2e optimize <config_file>`

**Purpose:** Run config-driven optimization through the configured optimizer, scheduler, and workflow.

**Options:**

- `--validate-only`: Parse the supplied YAML file and exit. A success means the YAML is parseable. Configuration fields, referenced files, scheduler access, and installed software are outside this check. The flag also bypasses workflow selection and creates no run directories.
- `-v`, `--verbosity`: Increase logging verbosity; may be repeated.
- `--workflow TEXT`: Select a workflow by name. Defaults to the first workflow in the file. Each run selects one workflow.
- `--output DIRECTORY`: Override the configured output directory for this run.
- `--run-id TEXT`: Set the run directory name under the output directory. When
  omitted, AID2E uses a timestamp in `YYYYMMDD_HHMM` format.

**Usage:**

```bash
aid2e optimize workflow.yml
aid2e optimize workflow.yml --validate-only
aid2e optimize workflow.yml --workflow workflow_name
aid2e optimize workflow.yml -vv
```

### `aid2e list [optimizers|templates|problems]`

**Purpose:** List built-in optimizer backends (`ax` and `pymoo`) and examples
from the repository. `templates` shows paths relative to the repository root.
`problems` shows example `problem.problem_type` values.

**Usage:**

```bash
aid2e list
aid2e list optimizers
aid2e list templates
aid2e list problems
```

### `aid2e version`

**Purpose:** Display the installed AID2E framework version.

```bash
aid2e version
```

## Verify the CLI

```bash
aid2e --help
aid2e describe examples/dtlz2/configurations/dtlz2_ax_joblib.yml
aid2e inspect examples/dtlz2/configurations/dtlz2_ax_joblib.yml
aid2e optimize examples/dtlz2/configurations/dtlz2_ax_joblib.yml --validate-only
aid2e dryrun examples/dtlz2/configurations/dtlz2_ax_joblib.yml
aid2e list
aid2e version
```

## Run records

After each completed batch, `aid2e optimize` saves `optimization_results.json` (trial results) and `pareto_front.json` (Pareto solutions) under `<output>/<run-id>/`. Records include design parameters, objectives, objective errors, and trial metadata. Trial results also include status. Trial workflow outputs are kept under `trials/trial_<index>/`. Output and work directories default to `problem.output_location` and `problem.work_location` in the configuration file. Use `--output` to override the output directory for a run. Trial progress is logged to `run.log` in the run output directory.

Objective fields named `<objective>_err` are saved as `objective_errors` and passed to Ax as standard errors. Penalized trials retain the penalty flag and failure reason in metadata, and count toward `max_failed_trials`.

Ax saves the latest fitted model as `ax_model.pkl`. With `save_model_history: true`, it also saves the model used to propose each Bayesian batch.

`aid2e optimize --validate-only` checks YAML syntax. Use `aid2e dryrun` to exercise the external software environment with one trial. Saved results do not provide automatic CLI resume.

See the [CLI and runtime notes](notes/cli.md) for module structure, planned commands, and runtime responsibilities.

## CLI Design Principles

The CLI follows these design principles:

1. **Auto-detection**: Commands should detect config type automatically.
2. **Consistency**: Similar output formats across commands.
3. **Composability**: JSON and YAML output formats for scripting.
4. **Clear errors**: Specific, actionable error messages.
5. **Progressive disclosure**: Compact by default, detailed on demand.
6. **Exit codes**: `0` for success, `1` for command failures, and `2` for invalid CLI usage.
