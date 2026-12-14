#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 AID(2)E
# SPDX-License-Identifier: MIT

import click
import importlib.metadata

from aid2e import __MAIN_VERSION__

# Import commands from modular files
from .config_commands import describe, inspect, validate
from .workflow_commands import dryrun, optimize
from .utility_commands import list_resources, version


@click.group()
@click.version_option(version=__MAIN_VERSION__, prog_name="aid2e")
def cli():
    """
    AID2E - AI assisted Detector Design for EIC.
    
    Check YAML syntax, execute one workflow evaluation, then run the
    full optimization.

    \b
    Getting started:
      aid2e optimize config.yml --validate-only
      aid2e dryrun config.yml
      aid2e optimize config.yml

    Use aid2e COMMAND --help for command options and outputs.
    """
    pass


def _load_plugin_commands(group: click.Group):
    """
    Discover and register plugin commands from entry points.

    Uses the `aid2e.commands` entry point group. Each entry point must
    resolve to a Click command object.

    Args:
        group: Click command group to register plugins to
    """
    try:
        eps = importlib.metadata.entry_points()
        candidates = (
            eps.select(group="aid2e.commands")
            if hasattr(eps, "select")
            else eps.get("aid2e.commands", [])
        )
        for ep in candidates:
            try:
                cmd = ep.load()
                if isinstance(cmd, click.core.Command):
                    group.add_command(cmd)
            except Exception:
                # Swallow plugin errors to keep the CLI functional
                continue
    except Exception:
        # If entry point discovery fails, keep the CLI functional
        pass


# Register commands from modular files
cli.add_command(describe)
cli.add_command(inspect)
cli.add_command(validate)
cli.add_command(dryrun)
cli.add_command(optimize)
cli.add_command(list_resources, name="list")
cli.add_command(version)

# Load plugin commands
_load_plugin_commands(cli)


if __name__ == "__main__":
    cli()
