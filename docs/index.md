# AID2E Framework

AI assisted Detector Design for EIC (AID2E) is a Python framework for configuring and running detector design optimization workflows. It provides typed configuration models, optimizer and scheduler integrations, workflow execution, a command-line interface, and ePIC-specific utilities.

## Start Here

- [Installation](getting-started/installation.md): Install AID2E and optional dependencies.
- [Quick Start](getting-started/quick-start.md): Validate and run the DTLZ2 example.

## User Guide

- [Configuration](user-guide/configuration.md): Define problems, design spaces, optimizers, schedulers, and workflows.
- [Workflows](user-guide/workflows.md): Execute stages, jobs, stack layers, and objective plans.
- [Optimizers](user-guide/optimizers.md): Configure Ax and PyMOO.
- [Schedulers](user-guide/schedulers.md): Configure JobLib, Slurm, and PanDA/iDDS.
- [CLI](user-guide/cli.md): Inspect configurations and run optimization workflows.

## How Optimization Runs

When a user runs `aid2e optimize`, the framework:

1. Loads and validates the full configuration.
2. Builds the configured optimizer and schedulers.
3. Requests a batch of candidate design points from the optimizer.
4. Executes one configured workflow for each candidate.
5. Collects the objective values and updates the optimizer.
6. Saves the run results and requests another batch until the configured evaluation budget is complete.

## Repository Structure

```text
AID2E-framework/
|-- src/aid2e/
|   |-- cli/
|   |-- optimizers/
|   |-- schedulers/
|   `-- utilities/
|       |-- configurations/
|       |-- epic_utils/
|       `-- workflows/
|-- examples/
|-- tests/
|-- docs/
|-- scripts/
|-- .github/workflows/
|-- pyproject.toml
|-- mkdocs.yml
`-- pytest.ini
```

## Support

For issues or questions, use the [AID2E issue tracker](https://github.com/aid2e/AID2E-framework/issues).
