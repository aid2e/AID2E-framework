# SPDX-FileCopyrightText: 2026 AID(2)E
# SPDX-License-Identifier: MIT

from typing import Optional, get_args

import click

from aid2e import __MAIN_VERSION__
from aid2e.utilities.configurations import SchedulerConfiguration, StackRegistry


@click.command(
    short_help="List built-in optimizers, schedulers, and experimental stacks."
)
@click.argument(
    "item_type",
    type=click.Choice(["optimizers", "schedulers", "stacks"]),
    required=False,
)
def list_resources(item_type: Optional[str]):
    """List built-in optimizers, schedulers, and registered experimental stacks.

    Choose a category to list its names, or omit it to show all three.
    """
    if item_type is None or item_type == "optimizers":
        click.echo(click.style("Built-in Optimizers", fg="cyan", bold=True))
        click.echo("  ax     Bayesian optimization")
        click.echo("  pymoo  Evolutionary optimization")
        click.echo()

    if item_type is None or item_type == "schedulers":
        click.echo(click.style("Built-in Schedulers", fg="cyan", bold=True))
        runner_type = SchedulerConfiguration.model_fields["runner_type"].annotation
        for name in sorted(get_args(runner_type)):
            click.echo(f"  {name}")
        click.echo()

    if item_type is None or item_type == "stacks":
        click.echo(click.style("Experimental Stacks", fg="cyan", bold=True))
        for name in sorted(StackRegistry.list_registered_stacks()):
            click.echo(f"  {name}")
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
