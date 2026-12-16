# SPDX-FileCopyrightText: 2026 AID(2)E
# SPDX-License-Identifier: MIT

from pathlib import Path
import json
import shutil
import tempfile

import pytest

from aid2e.schedulers.panda_idds import runner as panda_runner
from aid2e.schedulers.panda_idds.config import PanDAiDDSRunnerConfig
from aid2e.utilities.workflows import (
    DAGExecutor,
    BashExecutionEngine,
)
from aid2e.utilities.configurations import (
    BranchDefinition,
    JobDefinition,
    JobFactory,
    ParallelismPolicy,
    SchedulerConfiguration,
    StageDefinition,
    WorkflowDefinition,
)
from aid2e.utilities.runtime_builders import build_workflow_executor_from_config
from aid2e.utilities.workflows.execution_engine import WorkflowContext
from aid2e.utilities.workflows.execution_utils import InvalidDesignError
from tests.schedulers.test_pandaidds_runner import install_fake_idds


def panda_dag_test_evaluator(context=None, **kwargs):
    return {"unused": True}


class TestDAGExecutorBasics:
    """Test DAG Executor initialization and basic operations."""

    def test_executor_initialization(self, tmp_path):
        """Test DAGExecutor initialization with minimal workflow."""
        workflow = WorkflowDefinition(
            name="test_workflow",
            branches=[],
            objectives=[],
        )

        executor = DAGExecutor(
            workflow=workflow,
            base_output_dir=str(tmp_path),
            log_level="INFO",
        )

        assert executor.workflow.name == "test_workflow"
        assert executor.output_dir.exists()
        assert executor.global_xcom == {}
        assert executor.logger is not None

    def test_executor_output_directory_creation(self, tmp_path):
        """Test explicit output and work directory creation."""
        workflow = WorkflowDefinition(name="test_workflow", branches=[], objectives=[])
        output_dir = tmp_path / "output" / "trials" / "trial_0"
        work_dir = tmp_path / "work" / "trials" / "trial_0"

        executor = DAGExecutor(
            workflow,
            output_dir=str(output_dir),
            work_dir=str(work_dir),
        )

        assert executor.output_dir == output_dir
        assert executor.work_dir == work_dir
        assert output_dir.exists()
        assert work_dir.exists()


class TestBranchExecution:
    """Test branch execution logic."""

    def test_joblib_python_results_stay_with_their_own_job(self, tmp_path):
        """Downstream callables can still read upstream values by name."""

        def simulate(context):
            context.xcom_push("simulation_only", 12)
            return {"source": "simulation"}

        def analyze(context):
            context.xcom_push("analysis:unit", "mm")
            context.xcom_push("result", {"source": "not the return value"})
            return {
                "source": "analysis",
                "input": context.xcom_pull("simulate", "result"),
            }

        def report(context):
            return {
                "source": "report",
                "analysis": context.xcom_pull("analyze", "result"),
                "unit": context.xcom_pull("analyze", "analysis:unit"),
            }

        stages = [
            StageDefinition(
                name=f"{name}_stage",
                jobs=[
                    JobDefinition(
                        name=name,
                        command="",
                        payload={"engine_type": "python", "python_callable": func},
                    )
                ],
            )
            for name, func in [
                ("simulate", simulate),
                ("analyze", analyze),
                ("report", report),
            ]
        ]
        workflow = WorkflowDefinition(
            name="joblib_results",
            branches=[BranchDefinition(name="main", stages=stages)],
            objectives=[],
        )
        executor = DAGExecutor(
            workflow,
            base_output_dir=str(tmp_path),
            scheduler_config={"runner_type": "JobLibRunner", "n_jobs": 1},
        )

        executor.execute({})

        assert executor.global_xcom["report:result"] == {
            "source": "report",
            "analysis": {
                "source": "analysis",
                "input": {"source": "simulation"},
            },
            "unit": "mm",
        }
        assert executor.global_xcom["simulate:simulation_only"] == 12
        assert "analyze:simulation_only" not in executor.global_xcom
        assert "analyze:simulate:simulation_only" not in executor.global_xcom
        assert "report:analysis:unit" not in executor.global_xcom

    def test_empty_workflow_execution(self, tmp_path):
        """Test executing workflow with no branches."""
        workflow = WorkflowDefinition(
            name="empty_workflow",
            branches=[],
            objectives=[],
        )

        executor = DAGExecutor(workflow, base_output_dir=str(tmp_path))
        design_point = {"x1": 0.5}

        # Should complete without error (no branches to execute)
        objectives = executor.execute(design_point)

        assert objectives == {}  # No objectives computed

    def test_single_branch_with_one_stage(self, tmp_path):
        """Test executing single branch with one stage."""
        job = JobDefinition(
            name="test_job",
            command="echo 'Hello from job'",
            payload={"engine_type": "bash"},
        )

        stage = StageDefinition(
            name="test_stage",
            jobs=[job],
        )

        branch = BranchDefinition(
            name="main",
            stages=[stage],
        )

        workflow = WorkflowDefinition(
            name="single_branch_workflow",
            branches=[branch],
            objectives=[],
        )

        executor = DAGExecutor(
            workflow,
            base_output_dir=str(tmp_path),
            scheduler_config={"runner_type": "JobLibRunner"},
        )
        design_point = {"x1": 0.5, "x2": 0.7}

        objectives = executor.execute(design_point)

        # Should complete successfully
        assert objectives == {}  # No objectives defined

        # Check that job was executed (XCom should have entry)
        assert len(executor.global_xcom) > 0

        checkpoints = json.loads(executor.logger.checkpoint_file.read_text())[
            "checkpoints"
        ]
        saved = next(
            cp["context"] for cp in checkpoints if cp["stage"] == "job_complete"
        )
        assert saved["stage_name"] == "test_stage"
        assert saved["metrics"]["started_at"] <= saved["metrics"]["finished_at"]


class TestStageExecution:
    """Test stage execution with job expansion."""

    @pytest.mark.parametrize("scheduled,exit_code", [(False, 1), (False, 9), (True, 9)])
    def test_job_execution_ends_after_expected_retries(
        self, tmp_path, scheduled, exit_code
    ):
        """Test job with retries"""
        job = JobDefinition(
            name="failing_job",
            command=f"exit {exit_code}",
            payload={"engine_type": "bash", "invalid_design_exit_codes": [9]},
        )

        stage = StageDefinition(
            name="failing_stage",
            jobs=[job],
        )

        branch = BranchDefinition(name="main", stages=[stage])
        workflow = WorkflowDefinition(
            name="failing_workflow", branches=[branch], objectives=[]
        )
        executor = DAGExecutor(
            workflow,
            base_output_dir=str(tmp_path),
            scheduler_config={"runner_type": "JobLibRunner"} if scheduled else None,
        )

        with pytest.raises(
            InvalidDesignError if exit_code == 9 else RuntimeError
        ) as run_error:
            executor.execute({"x1": 0.5, "x2": 0.7, "x3": 0.3})
        if not scheduled and exit_code == 1:
            assert "Job failing_job failed after 4 attempts" in str(run_error.value)

    @pytest.mark.parametrize("factory_type", ["range", "payloads"])
    @pytest.mark.parametrize("factory_scope", ["stage", "job"])
    def test_job_expansion_with_factory(
        self, tmp_path, monkeypatch, factory_type, factory_scope
    ):
        """Test stage/job factories and optional payload job names."""
        job = JobDefinition(
            name="parallel_job",
            command="echo 'Job execution'",
            payload={"engine_type": "bash"},
        )

        stage = StageDefinition(
            name="parallel_stage",
            jobs=[job],
            job_factory=JobFactory(type="range", params={"n": 3}),
        )

        branch = BranchDefinition(name="main", stages=[stage])
        workflow = WorkflowDefinition(
            name="parallel_workflow", branches=[branch], objectives=[]
        )

        executor = DAGExecutor(workflow, base_output_dir=str(tmp_path))

        # Test job expansion
        if factory_type == "payloads":
            stage.job_factory = JobFactory(
                type="payloads", params={"from": "example:payloads"}
            )
            executor.workflow_context = WorkflowContext(workflow.name)
            monkeypatch.setattr(
                executor,
                "_resolve_callable",
                lambda _: lambda **kwargs: [
                    {"job_name": "bic_sim_0"},
                    {},
                    {"job_name": "drich_sim_0"},
                ],
            )
        if factory_scope == "job":
            stage.jobs[0].job_factory = stage.job_factory
            stage.job_factory = None
            stage.jobs.extend(
                [
                    JobDefinition(
                        name="other",
                        command="true",
                        job_factory=JobFactory(type="range", params={"n": 2}),
                    ),
                    JobDefinition(name="single", command="true"),
                ]
            )
        expanded_jobs = executor._expand_jobs(stage)

        assert len(expanded_jobs) == (6 if factory_scope == "job" else 3)
        assert expanded_jobs[0].name == (
            "bic_sim_0" if factory_type == "payloads" else "parallel_job_0"
        )
        assert expanded_jobs[1].name == "parallel_job_1"
        assert expanded_jobs[2].name == (
            "drich_sim_0" if factory_type == "payloads" else "parallel_job_2"
        )

        # Check job_index in payload
        assert expanded_jobs[0].payload["job_index"] == 0
        assert expanded_jobs[1].payload["job_index"] == 1
        assert expanded_jobs[2].payload["job_index"] == 2
        if factory_scope == "job":
            assert [job.name for job in expanded_jobs[3:]] == [
                "other_0",
                "other_1",
                "single",
            ]
            stage.job_factory = stage.jobs[0].job_factory
            with pytest.raises(ValueError, match="either stage-level or job-level"):
                executor._expand_jobs(stage)

    def test_stage_without_job_factory(self, tmp_path):
        """Test stage execution without job factory."""
        job1 = JobDefinition(name="job1", command="echo 'Job 1'", payload={})
        job2 = JobDefinition(name="job2", command="echo 'Job 2'", payload={})

        stage = StageDefinition(
            name="multi_job_stage",
            jobs=[job1, job2],
            job_factory=None,
        )

        executor = DAGExecutor(
            WorkflowDefinition(name="test", branches=[], objectives=[]),
            base_output_dir=str(tmp_path),
        )

        expanded = executor._expand_jobs(stage)

        assert len(expanded) == 2
        assert expanded[0].name == "job1"
        assert expanded[1].name == "job2"

    def test_runtime_builder_resolves_stage_scheduler_cascade(self, tmp_path):
        """Stage scheduler overrides branch, workflow, and global schedulers."""
        global_scheduler = SchedulerConfiguration(
            runner_type="JobLibRunner",
            parameters={"n_jobs": 1},
        )
        workflow_scheduler = SchedulerConfiguration(
            runner_type="SlurmRunner",
            parameters={"ntasks": 1, "mem": "2G"},
        )
        branch_scheduler = SchedulerConfiguration(
            runner_type="JobLibRunner",
            parameters={"n_jobs": 3},
        )
        stage_scheduler = SchedulerConfiguration(
            runner_type="SlurmRunner",
            parameters={"ntasks": 1, "mem": "4G"},
        )
        stage = StageDefinition(
            name="stage_override",
            scheduler=stage_scheduler,
            jobs=[
                JobDefinition(
                    name="job",
                    command="echo test",
                    payload={"engine_type": "bash"},
                )
            ],
        )
        branch_stage = StageDefinition(
            name="branch_default",
            jobs=[
                JobDefinition(
                    name="job",
                    command="echo test",
                    payload={"engine_type": "bash"},
                )
            ],
        )
        branch = BranchDefinition(
            name="main",
            scheduler=branch_scheduler,
            stages=[stage, branch_stage],
        )
        workflow = WorkflowDefinition(
            name="cascade_workflow",
            scheduler=workflow_scheduler,
            branches=[branch],
            objectives=[],
        )

        executor = build_workflow_executor_from_config(
            workflow,
            scheduler_cfg=global_scheduler,
            base_output_dir=str(tmp_path),
        )

        resolved = {}

        def capture_scheduler_config(
            stage, jobs, stage_context, design_point, scheduler_config
        ):
            resolved[stage.name] = scheduler_config

        executor._execute_stage_with_scheduler = capture_scheduler_config
        executor.execute({"x": 1.0})

        assert resolved["stage_override"]["runner_type"] == "SlurmRunner"
        assert resolved["stage_override"]["config"].mem == "4G"
        assert resolved["branch_default"]["config"].n_jobs == 3


class TestExecutionEngineSelection:
    """Test execution engine selection logic."""

    def test_bash_engine_selection(self, tmp_path):
        """Test that BashExecutionEngine is selected for bash jobs."""
        job = JobDefinition(
            name="bash_job",
            command="echo 'test'",
            payload={"engine_type": "bash"},
        )

        executor = DAGExecutor(
            WorkflowDefinition(name="test", branches=[], objectives=[]),
            base_output_dir=str(tmp_path),
        )

        engine = executor._create_engine(job, "test_job_id")

        assert isinstance(engine, BashExecutionEngine)
        assert engine.engine_id == "test_job_id"
        assert engine.bash_command == "echo 'test'"

    def test_container_engine_selection(self, tmp_path):
        """Test that ContainerExecutionEngine is selected for container jobs."""
        from aid2e.utilities.workflows import ContainerExecutionEngine

        job = JobDefinition(
            name="container_job",
            command="python script.py",
            payload={
                "engine_type": "container",
                "image": "python:3.9",
                "container_command": ["/bin/bash", "-c", "python script.py"],
                "environment": {"ENV_VAR": "value"},
            },
        )

        executor = DAGExecutor(
            WorkflowDefinition(name="test", branches=[], objectives=[]),
            base_output_dir=str(tmp_path),
        )

        engine = executor._create_engine(job, "container_job_id")

        assert isinstance(engine, ContainerExecutionEngine)
        assert engine.image == "python:3.9"
        assert engine.environment == {"ENV_VAR": "value"}

    def test_default_to_bash_engine(self, tmp_path):
        """Test that jobs default to BashExecutionEngine if type not specified."""
        job = JobDefinition(
            name="default_job",
            command="ls -la",
            payload={},  # No engine_type specified
        )

        executor = DAGExecutor(
            WorkflowDefinition(name="test", branches=[], objectives=[]),
            base_output_dir=str(tmp_path),
        )

        engine = executor._create_engine(job, "default_job_id")

        assert isinstance(engine, BashExecutionEngine)


class TestContextHierarchy:
    """Test context hierarchy creation and propagation."""

    def test_branch_context_creation(self, tmp_path):
        """Test BranchContext creation with parameters."""
        from aid2e.utilities.workflows import BranchContext

        branch = BranchDefinition(name="test_branch", stages=[])

        # Simulate branch context creation (from _execute_branch)
        branch_context = BranchContext(
            branch_id=branch.name,
            parameters={},
        )

        assert branch_context.branch_id == "test_branch"
        assert branch_context.parameters == {}

    def test_stage_context_with_branch_parent(self, tmp_path):
        """Test StageContext with parent BranchContext."""
        from aid2e.utilities.workflows import BranchContext, StageContext

        branch_context = BranchContext(
            branch_id="main",
            parameters={"branch_param": "value1"},
        )

        stage = StageDefinition(
            name="test_stage",
            jobs=[],
            parallelism=ParallelismPolicy(
                max_concurrent=4, retry_max=2, timeout_sec=300
            ),
        )

        stage_context = StageContext(
            stage_id=stage.name,
            parameters=stage.parallelism.model_dump(),
            branch_context=branch_context,
        )

        assert stage_context.stage_id == "test_stage"
        assert stage_context.parameters["max_concurrent"] == 4
        assert stage_context.branch_context.branch_id == "main"


class TestDAGConstruction:
    """Test DAG construction from workflow stages."""

    def test_dag_from_sequential_stages(self, tmp_path):
        """Test DAG construction from sequential stages."""
        stage1 = StageDefinition(name="stage1", jobs=[])
        stage2 = StageDefinition(name="stage2", jobs=[])
        stage3 = StageDefinition(name="stage3", jobs=[])

        stages = [stage1, stage2, stage3]

        executor = DAGExecutor(
            WorkflowDefinition(name="test", branches=[], objectives=[]),
            base_output_dir=str(tmp_path),
        )

        dag = executor._build_dag_from_stages(stages, "test_branch")

        assert len(dag.nodes) == 3
        assert dag.nodes[0].node_id == "stage1"
        assert dag.nodes[0].depends_on == []  # First stage has no deps

        assert dag.nodes[1].node_id == "stage2"
        assert dag.nodes[1].depends_on == ["stage1"]  # Depends on stage1

        assert dag.nodes[2].node_id == "stage3"
        assert dag.nodes[2].depends_on == ["stage2"]  # Depends on stage2


class TestObjectiveComputation:
    """Test objective computation from outputs."""

    def test_objectives_from_xcom(self, tmp_path):
        """Test extracting objectives from XCom data."""
        from aid2e.utilities.configurations.objectives import (
            ObjectiveDefinition,
            ObjectiveDirection,
        )

        workflow = WorkflowDefinition(
            name="test",
            branches=[],
            objectives=[
                ObjectiveDefinition(name="f1", direction=ObjectiveDirection.MINIMIZE),
                ObjectiveDefinition(name="f2", direction=ObjectiveDirection.MINIMIZE),
            ],
        )
        executor = DAGExecutor(workflow, base_output_dir=str(tmp_path))

        # Simulate job outputs in XCom with correct key format (job_id:key)
        executor.global_xcom["job1:objectives"] = {"f1": 0.5, "f2": 0.8}
        executor.global_xcom["job2:result"] = "other output"

        objectives = executor._compute_objectives()

        assert objectives == {"f1": 0.5, "f2": 0.8}

    def test_empty_objectives_when_no_xcom(self, tmp_path):
        """Test that empty objectives returned when no XCom data."""
        workflow = WorkflowDefinition(name="test", branches=[], objectives=[])
        executor = DAGExecutor(workflow, base_output_dir=str(tmp_path))

        objectives = executor._compute_objectives()

        assert objectives == {}


class TestEndToEndExecution:
    """End-to-end integration tests."""

    def test_complete_workflow_execution(self, tmp_path):
        """Test complete workflow execution end-to-end."""
        # Create a simple workflow
        job = JobDefinition(
            name="eval_job",
            command="echo 'Evaluating design point'",
            payload={"engine_type": "bash"},
        )

        stage = StageDefinition(
            name="evaluate",
            jobs=[job],
            job_factory=JobFactory(type="range", params={"n": 2}),  # 2 parallel jobs
        )

        branch = BranchDefinition(name="main", stages=[stage])

        workflow = WorkflowDefinition(
            name="complete_workflow",
            branches=[branch],
            objectives=[],
        )

        executor = DAGExecutor(workflow, base_output_dir=str(tmp_path))
        design_point = {"x1": 0.5, "x2": 0.7, "x3": 0.3}

        # Execute workflow
        objectives = executor.execute(design_point)

        # Verify execution
        assert objectives == {}  # No objectives defined

        # Should have executed 2 jobs (from job_factory n=2)
        assert len(executor.global_xcom) >= 2

        # Check output directories exists
        assert executor.output_dir.exists()
        assert (executor.output_dir / "evaluate").exists()
        assert any((executor.output_dir / "evaluate").iterdir())

        # Confirm that 2 job directories were created
        job_dirs = list((executor.output_dir / "evaluate").glob("eval_job_*"))
        assert len(job_dirs) == 2

    def test_pandaidds_scheduler_workflow_returns_objectives(
        self, monkeypatch, tmp_path
    ):
        """Test DAGExecutor extracts objectives from mocked PanDA/iDDS outputs."""
        state = install_fake_idds(monkeypatch, result={"f1": 1.2, "f2": 0.4})
        monkeypatch.setattr(panda_runner._time, "sleep", lambda _: None)

        job = JobDefinition(
            name="dtlz2_eval",
            command="",
            payload={
                "engine_type": "python",
                "python_callable": panda_dag_test_evaluator,
                "op_kwargs": {"label": "mocked-panda"},
            },
        )
        stage = StageDefinition(
            name="evaluate",
            jobs=[job],
            parallelism=ParallelismPolicy(
                max_concurrent=1, retry_max=0, timeout_sec=30
            ),
        )
        workflow = WorkflowDefinition(
            name="pandaidds_workflow",
            branches=[BranchDefinition(name="main", stages=[stage])],
            objectives=[
                {"name": "f1", "direction": "minimize"},
                {"name": "f2", "direction": "minimize"},
            ],
        )
        executor = DAGExecutor(
            workflow=workflow,
            base_output_dir=str(tmp_path),
            scheduler_config={
                "runner_type": "PanDAiDDSRunner",
                "config": PanDAiDDSRunnerConfig(
                    name="user.test.panda",
                    source_dir=str(tmp_path),
                ),
            },
        )

        objectives = executor.execute({"DTLZ2_variables.x1": 0.5})

        assert objectives == {"f1": 1.2, "f2": 0.4}
        assert executor.global_xcom["dtlz2_eval:objectives"] == {"f1": 1.2, "f2": 0.4}
        assert executor.global_xcom["evaluate:dtlz2_eval:results_details"] == {
            "attempt": 1
        }
        assert state["work_params"]["op_kwargs"] == {"label": "mocked-panda"}
        assert state["work_params"]["context_payload"]["job_id"] == "dtlz2_eval"


# Pytest fixtures
@pytest.fixture
def tmp_path():
    """Create temporary directory for test outputs."""
    tmp_dir = Path(tempfile.mkdtemp())
    yield tmp_dir
    shutil.rmtree(tmp_dir)
