# SPDX-FileCopyrightText: 2026 AID(2)E
# SPDX-License-Identifier: MIT

from typing import Optional

import click

from aid2e import __MAIN_VERSION__


@click.command(short_help="List built-in optimizers and repository examples.")
@click.argument("item_type", type=click.Choice(["optimizers", "templates", "problems"]), required=False)
def list_resources(item_type: Optional[str]):
    """List built-in optimizer backends and repository examples.

    Choose optimizers for backend names, templates for example YAML paths
    relative to the repository root, or problems for example problem_type values.
    Omit ITEM_TYPE to show all three.
    """
    if item_type is None or item_type == "optimizers":
        click.echo(click.style("Built-in Optimizers", fg="cyan", bold=True))
        click.echo("  ax     Bayesian optimization")
        click.echo("  pymoo  Evolutionary optimization")
        click.echo()

    if item_type is None or item_type == "templates":
        click.echo(click.style("Example Templates in the Repository", fg="cyan", bold=True))
        click.echo("  examples/dtlz2/configurations/dtlz2_ax_joblib.yml")
        click.echo("  examples/dtlz2/configurations/dtlz2_pymoo_joblib.yml")
        click.echo("  examples/epic/drich_bic/workflow.yml")
        click.echo()

    if item_type is None or item_type == "problems":
        click.echo(click.style("Example Problem Types", fg="cyan", bold=True))
        click.echo("  DTLZ2           Multi-objective benchmark")
        click.echo("  EPIC_dRICH_BIC  Joint ePIC dRICH and BIC optimization")
        click.echo("  Set problem.problem_type to describe your own problem.")
        click.echo()


@click.command()
def version():
    """Display version information."""
    click.echo(f"AID2E Framework v{__MAIN_VERSION__}")
    click.echo("AI assisted Detector Design for EIC")


# Future commands (placeholders for documentation)


def init_command():
    """
    Create configuration files from templates (PLANNED).

    Will support:
    - Template-based generation
    - Interactive wizard mode
    - Type-specific templates (design/problem/optimization)

    Usage:
        aid2e init --template dtlz2
        aid2e init --type design > design.yml
        aid2e init --interactive
    """
    pass


def graph_command():
    """
    Visualize workflow structure and dependencies (PLANNED).

    Will support:
    - Dependency graph generation
    - Export to PNG/SVG/DOT
    - Show parameter flow

    Usage:
        aid2e graph config.yml
        aid2e graph config.yml --output workflow.png
        aid2e graph config.yml --format svg
    """
    pass
