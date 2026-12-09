# SPDX-FileCopyrightText: 2026 AID(2)E
# SPDX-License-Identifier: MIT

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple


class InvalidDesignError(ValueError):
    """An evaluated design is invalid and may receive configured penalties."""


def build_objective_call(
    command: List[str],
    params_file: Path,
    output_file: Path,
) -> Tuple[List[str], Dict[str, str]]:
    """Build command args and environment for objective execution.

    Args:
      command: Base command argv (e.g., ["python", "scripts/dtlz2_problem.py"]).
      params_file: Path to JSON design parameters file.
      output_file: Path to JSON output file.

    Returns:
      A tuple (argv, env) where:
        - argv: command with flags appended
        - env: environment variables to set

    Notes:
      - The flags are appended unconditionally; objective scripts may ignore
        them if they prefer env vars.
      - Caller is responsible for creating parent directories for output_file.
    """
    argv = list(command) + [
        "--design_params_file",
        str(params_file),
        "--output_file",
        str(output_file),
    ]
    env = {
        "AID2E_PARAMS_FILE": str(params_file),
        "AID2E_OUTPUT_FILE": str(output_file),
    }
    return argv, env
