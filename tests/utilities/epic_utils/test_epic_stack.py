# SPDX-FileCopyrightText: 2026 AID(2)E
# SPDX-License-Identifier: MIT

import subprocess

import pytest

from aid2e.utilities.epic_utils.epic_stack import (
    EpicAnaLayer,
    EpicGeoLayer,
    EpicRecLayer,
    EpicSimLayer,
    EpicStack,
)


def _make_epic_stack_payload() -> dict:
    """Build a dictionary of epic stack layer inputs, outputs, and arguments for tests."""
    return {
        "geo_input": [
            "./epic/my_epic.xml",
        ],
        "geo_output": [
            "overlap_output.log",
        ],
        "geo_args": [
            "--tolerance 0.01",
        ],
        "sim_input": [
            "steering_input.py",
            "hepmc_input.hepmc",
            "hepmc_tree_input.hepmc3.root",
            "macro_input.mac",
        ],
        "sim_output": [
            "sim_output.edm4hep.root",
        ],
        "sim_args": [
            "--numberOfEvents 100",
            "--skipNEvents 10",
        ],
        "rec_output": [
            "rec_output.edm4eic.root",
        ],
        "rec_args": [
            "-Pnthreads=8",
            "-Pjana:global_loglevel=debug",
        ],
    }


@pytest.mark.parametrize(
    "summary,command_status,expected",
    [
        ("0", 0, 0),
        ("2", 0, 9),
        ("0 found", 0, 0),
        ("2 found", 0, 9),
        ("", 0, 1),
        ("2", 1, 1),
    ],
)
def test_epic_geo_layer(tmp_path, summary, command_status, expected):
    """EpicGeoLayer functionality"""
    payload = _make_epic_stack_payload()
    geolayer = EpicGeoLayer()
    command = geolayer.make_command(
        payload["geo_input"], payload["geo_output"], payload["geo_args"]
    )
    assert command.startswith(
        "checkOverlaps --tolerance 0.01 -c ./epic/my_epic.xml"
        " >& overlap_output.log || exit 1\ngrep"
    )
    assert ":[[:space:]]*0([[:space:]]|$)" in command
    stub = f"checkOverlaps() {{ echo 'Number of illegal overlaps/extrusions : {summary}'; return {command_status}; }}; "
    assert (
        subprocess.run(["bash", "-c", stub + command], cwd=tmp_path).returncode
        == expected
    )


def test_epic_sim_layer():
    """Validate EpicSimLayer functionality"""
    payload = _make_epic_stack_payload()
    simlayer = EpicSimLayer()
    command = simlayer.make_command(
        payload["sim_input"], payload["sim_output"], payload["sim_args"]
    )
    assert (
        command
        == "npsim --compactFile $DETECTOR_PATH/$DETECTOR_CONFIG.xml --numberOfEvents 100 --skipNEvents 10 --enableG4GPS -G --steeringFile steering_input.py -I hepmc_input.hepmc -I hepmc_tree_input.hepmc3.root --macroFile macro_input.mac --outputFile sim_output.edm4hep.root"
    )


def test_epic_rec_layer():
    """Validate EpicRecLayer functionality"""
    payload = _make_epic_stack_payload()
    reclayer = EpicRecLayer()
    command = reclayer.make_command(
        payload["sim_output"], payload["rec_output"], payload["rec_args"]
    )
    assert (
        command
        == "eicrecon -Pnthreads=8 -Pjana:global_loglevel=debug -Ppodio:output_file=rec_output.edm4eic.root sim_output.edm4hep.root"
    )


def test_epic_stack(tmp_path, monkeypatch):
    """Validate EpicStack functionality"""
    from aid2e.utilities.configurations.stack_config import StackLayerConfig
    from aid2e.utilities.workflows.execution_engine import JobContext, WorkflowContext

    payload = _make_epic_stack_payload()
    epstack = EpicStack()
    assert isinstance(epstack, EpicStack)
    assert isinstance(epstack["geo"], EpicGeoLayer)
    assert isinstance(epstack["sim"], EpicSimLayer)
    assert isinstance(epstack["rec"], EpicRecLayer)
    assert isinstance(epstack["ana"], EpicAnaLayer)

    geocomm = epstack["geo"].make_command(
        payload["geo_input"], payload["geo_output"], payload["geo_args"]
    )
    simcomm = epstack["sim"].make_command(
        payload["sim_input"], payload["sim_output"], payload["sim_args"]
    )
    reccomm = epstack["rec"].make_command(
        payload["sim_output"], payload["rec_output"], payload["rec_args"]
    )
    assert ":[[:space:]]*0([[:space:]]|$)" in geocomm
    assert (
        simcomm
        == "npsim --compactFile $DETECTOR_PATH/$DETECTOR_CONFIG.xml --numberOfEvents 100 --skipNEvents 10 --enableG4GPS -G --steeringFile steering_input.py -I hepmc_input.hepmc -I hepmc_tree_input.hepmc3.root --macroFile macro_input.mac --outputFile sim_output.edm4hep.root"
    )
    assert (
        reccomm
        == "eicrecon -Pnthreads=8 -Pjana:global_loglevel=debug -Ppodio:output_file=rec_output.edm4eic.root sim_output.edm4hep.root"
    )

    monkeypatch.setenv("EPIC_CONFIG", "test")
    workflow = WorkflowContext(
        "test", parameters={"prepared_geometry_dir": str(tmp_path)}
    )
    for layer in ("geo", "rec"):
        context = JobContext(
            task_id=layer,
            job_id=layer,
            stage_id="test",
            workflow_id="test",
            workflow_context=workflow,
        )
        config = StackLayerConfig(layer=layer, inputs=["input"], outputs=["output"])
        epstack.make_driver_script(
            str(tmp_path / f"{layer}.sh"), [config], context=context
        )
        assert context.payload.get("invalid_design_exit_codes", []) == (
            [9] if layer == "geo" else []
        )
