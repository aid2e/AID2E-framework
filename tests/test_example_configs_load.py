# SPDX-FileCopyrightText: 2026 AID(2)E
# SPDX-License-Identifier: MIT

from pathlib import Path
import py_compile

import yaml

from aid2e.utilities.configurations import FullConfig, load_config


def test_canonical_full_config_loads(tmp_path):
    """Canonical full configs should load and preserve objective directions."""
    output_dir = tmp_path / "output"
    work_dir = tmp_path / "work"
    output_dir.mkdir()
    work_dir.mkdir()

    cfg_path = tmp_path / "full.yml"
    cfg_path.write_text(
        yaml.safe_dump(
            {
                "problem": {
                    "name": "Smoke Problem",
                    "problem_type": "toy",
                    "output_location": str(output_dir),
                    "work_location": str(work_dir),
                    "inline_design": {
                        "design_space": {
                            "design_parameters": {
                                "group": {
                                    "parameters": {
                                        "x": {"value": 0.5, "bounds": [0.0, 1.0]},
                                        "label": {
                                            "value": "a",
                                            "choices": ["a", "b"],
                                        },
                                    }
                                }
                            },
                            "parameter_constraints": [
                                {"name": "bound", "rule": "group.x <= 1.0"}
                            ],
                        }
                    },
                    "objectives": [
                        {"name": "f1", "direction": "minimize"},
                        {"name": "f2", "direction": "maximize"},
                    ],
                },
                "optimizer": {
                    "name": "MOBO",
                    "type": "Bayesian",
                    "parameters": {"n_iterations": 3},
                },
            }
        )
    )

    config = load_config(str(cfg_path))
    assert config.problem.objectives
    assert [obj.to_directive() for obj in config.problem.objectives] == [
        "minimize:f1",
        "maximize:f2",
    ]


def test_cli_smoke_example_configs_load() -> None:
    """Runnable DTLZ2 examples should load with ten design variables."""
    example_paths = [
        Path("examples/dtlz2/configurations/dtlz2_ax_joblib.yml"),
        Path("examples/dtlz2/configurations/dtlz2_ax_joblib.json"),
        Path("examples/dtlz2/configurations/dtlz2_ax_slurm.yml"),
        Path("examples/dtlz2/configurations/dtlz2_ax_constraints.yml"),
        Path("examples/dtlz2/configurations/dtlz2_objective_collection.yml"),
        Path("examples/dtlz2/configurations/dtlz2_objective_plans.yml"),
        Path("examples/dtlz2/configurations/dtlz2_pymoo_joblib.yml"),
        Path("examples/dtlz2/configurations/dtlz2_scheduler_cascade.yml"),
        Path("examples/dtlz2/configurations/dtlz2_sobol_joblib.yml"),
        Path("examples/dtlz2/configurations/dtlz2_ax_panda.yml"),
        Path(
            "examples/dtlz2/schedulers/panda-idds/"
            "dtlz2_ax_panda_multistage_file_datasets.yml"
        ),
    ]

    for cfg_path in example_paths:
        config = load_config(str(cfg_path))
        assert len(config.problem.design_config.get_parameter_names()) == 10
        assert config.scheduler is not None
        assert config.workflows is not None


def test_full_config_loads_via_fullconfig(tmp_path):
    """Ensure a canonical full config loads as FullConfig, too."""
    output_dir = tmp_path / "output"
    work_dir = tmp_path / "work"
    output_dir.mkdir()
    work_dir.mkdir()

    config_path = tmp_path / "full.yml"
    config_path.write_text(
        yaml.safe_dump(
            {
                "problem": {
                    "name": "DTLZ2 Multi-Objective Optimization",
                    "problem_type": "toy",
                    "output_location": str(output_dir),
                    "work_location": str(work_dir),
                    "inline_design": {
                        "design_space": {
                            "design_parameters": {
                                "DTLZ2_variables": {
                                    "parameters": {
                                        "x1": {"value": 0.5, "bounds": [0.0, 1.0]},
                                        "x2": {"value": 0.5, "bounds": [0.0, 1.0]},
                                    }
                                }
                            },
                            "parameter_constraints": [
                                {
                                    "name": "simple_constraint",
                                    "rule": "DTLZ2_variables.x1 < 1.0",
                                }
                            ],
                        },
                    },
                    "objectives": [
                        {"name": "f1", "direction": "minimize"},
                        {"name": "f2", "direction": "minimize"},
                    ],
                },
                "optimizer": {
                    "name": "MOBO",
                    "type": "Bayesian",
                    "parameters": {"n_iterations": 5, "n_initial_samples": 2},
                },
            }
        )
    )

    cfg = load_config(str(config_path))

    assert isinstance(cfg, FullConfig)
    assert cfg.problem.name == "DTLZ2 Multi-Objective Optimization"
    assert "DTLZ2_variables.x1" in cfg.problem.design_config.get_parameter_names()
    assert len(cfg.problem.objectives) == 2
    assert cfg.optimizer.name == "MOBO"


def test_optimizer_only_example_scripts_compile() -> None:
    """New optimizer-only example scripts should compile cleanly."""
    script_paths = [
        Path("examples/dtlz2/python_api/dtlz2_ax_optimizer.py"),
        Path("examples/dtlz2/python_api/dtlz2_pymoo_optimizer.py"),
    ]

    for script_path in script_paths:
        py_compile.compile(str(script_path), doraise=True)
