# Quick Start

Follow the [installation guide](installation.md), then run the following commands from the repository root. Confirm that the `aid2e` command is available:

```bash
aid2e version
aid2e --help
```

## Review the Example Configuration

The DTLZ2 example is a full configuration with an optimizer (Ax), a scheduler (JobLib), and an inline objective evaluator:

```bash
aid2e describe examples/dtlz2/configurations/dtlz2_ax_joblib.yml
```

## Check YAML Syntax

Check that AID2E can parse the YAML:

```bash
aid2e optimize examples/dtlz2/configurations/dtlz2_ax_joblib.yml --validate-only
```

This checks the syntax of the supplied file. The next step exercises the
configuration, scheduler, and software environment with one trial.

## Run One Workflow Evaluation

```bash
aid2e dryrun examples/dtlz2/configurations/dtlz2_ax_joblib.yml
```

This submits one trial through JobLib using the configured design parameter
values. It prints the objective values and the path to the run log.

## Run the Optimization

```bash
aid2e optimize examples/dtlz2/configurations/dtlz2_ax_joblib.yml
```

For this Ax example, `n_iterations` controls the total number of trial evaluations:

```yaml
optimizer:
  parameters:
    n_iterations: 100
```

Reduce `n_iterations` for a shorter initial run. The optimizer, scheduler, and their parameters can be changed in the same configuration.

## Review the Results

Each run creates a directory under the configured `problem.output_location`.
For this example, the output path relative to the working directory is:

```text
examples/dtlz2/configurations/output/<run-id>/
```

The primary outputs are `optimization_results.json` and `pareto_front.json`.

See the [CLI guide](../user-guide/cli.md) for configuration inspection, workflow selection, logging, and other commands.
