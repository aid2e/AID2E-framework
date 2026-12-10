# SPDX-FileCopyrightText: 2026 AID(2)E
# SPDX-License-Identifier: MIT

from aid2e import __MAIN_VERSION__

from .dag_executor import (
    create_executor_from_config,
    DAGExecutor,
)
from .dag_types import (
    CycleDetectionResult,
    DagDefinition,
    DagEdge,
    DagNode,
    DagNodeType,
    DagValidator,
    detect_cycles,
    TopologicalOrder,
    topological_sort,
)
from .execution_utils import build_objective_call
from .execution_engine import (
    BaseExecutionEngine,
    BashExecutionEngine,
    BranchContext,
    ContainerExecutionEngine,
    JobContext,
    PythonExecutionEngine,
    StackExecutionEngine,
    StageContext,
    Template,
    WorkflowContext,
)
from .experimental_stack import (
    AnaLayer,
    ExperimentStack,
    StackLayer,
)
from .geometry_utils import modify_xml_files

__version__ = __MAIN_VERSION__
__all__ = [

    # dag_executor
    "create_executor_from_config",
    "DAGExecutor",

    # dag_types
    "CycleDetectionResult",
    "DagDefinition",
    "DagEdge",
    "DagNode",
    "DagNodeType",
    "DagValidator",
    "detect_cycles",
    "TopologicalOrder",
    "topological_sort",

    # execution_engine
    "BranchContext",
    "ContainerExecutionEngine",
    "BaseExecutionEngine",
    "BashExecutionEngine",
    "JobContext",
    "PythonExecutionEngine",
    "StackExecutionEngine",
    "StageContext",
    "Template",
    "WorkflowContext",

    # execution_utils
    "build_objective_call",

    # experimental_stack
    "AnaLayer",
    "ExperimentStack",
    "StackLayer",

    # geometry_utils
    "modify_xml_files",
]
