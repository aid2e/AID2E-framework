# SPDX-FileCopyrightText: 2026 AID(2)E
# SPDX-License-Identifier: MIT

from aid2e import __MAIN_VERSION__

__version__ = __MAIN_VERSION__

from .base_models import (
    BaseParameter,
    ChoiceParameter,
    ContainerConfig,
    Parameter,
    RangeParameter,
)
from .design_config import (
    DesignConfig,
    DesignConfigLoader,
    DesignParameters,
    ParameterConstraint,
    ParameterGroup,
)
from .env_config import (
    EnvironmentConfig,
    EnvironmentConfigLoader,
)
from .full_config import FullConfig, load_config
from .loaders import (
    load_optimizer_config,
    load_problem_config,
    load_raw_config,
    load_scheduler_config,
    load_workflow_config,
)
from .objectives import (
    InlineObjective,
    ObjectiveDefinition,
    ObjectiveDirection,
    ObjectivePlanSpec,
    ObjectivesRegistry,
    ScriptObjective,
    StepPlanSpec,
    StepStage,
)
from .optimizer_config import OptimizerConfiguration
from .problem_config import ProblemConfigLoader, ProblemConfiguration
from .scheduler_cascade import (
    create_scheduler_context,
    resolve_scheduler_cascade,
)
from .scheduler_config import (
    SchedulerConfigLoader,
    SchedulerConfiguration,
)
# FIXME why is this exported but not the optimizer registry?
from .scheduler_registry import get, list_registered, register
from .stack_config import (
    StackBranchDefinition,
    StackJobDefinition,
    StackLayerConfig,
    StackStageDefinition,
    StackWorkflowDefinition,
    StackWorkflowsConfiguration,
)
from .stack_registry import StackRegistry
from .workflow_config import (
    ArtifactSpec,
    BranchDefinition,
    CombinedObjectiveMetric,
    CombinedObjectivePlan,
    JobDefinition,
    JobFactory,
    ParallelismPolicy,
    StageDefinition,
    WorkflowDefinition,
    WorkflowsConfiguration,
)

__all__ = [

    # base_models
    "BaseParameter",
    "ChoiceParameter",
    "ContainerConfig",
    "RangeParameter",
    "Parameter",

    # design_config
    "DesignConfig",
    "DesignConfigLoader",
    "DesignParameters",
    "ParameterConstraint",
    "ParameterGroup",

    # env_config
    "EnvironmentConfig",
    "EnvironmentConfigLoader",

    # full_config
    "FullConfig",
    "load_config",

    # loaders
    "load_optimizer_config",
    "load_problem_config",
    "load_raw_config",
    "load_scheduler_config",
    "load_workflow_config",

    # objectives
    "InlineObjective",
    "ObjectiveDefinition",
    "ObjectiveDirection",
    "ObjectivePlanSpec",
    "ObjectivesRegistry",
    "ScriptObjective",
    "StepPlanSpec",
    "StepStage",

    # optimizer_config
    "OptimizerConfiguration",

    # problem_config
    "ProblemConfiguration",
    "ProblemConfigLoader",

    # stack_config
    "StackBranchDefinition",
    "StackJobDefinition",
    "StackLayerConfig",
    "StackStageDefinition",
    "StackWorkflowDefinition",
    "StackWorkflowsConfiguration",

    # scheduler_cascade
    "create_scheduler_context",
    "resolve_scheduler_cascade",

    # scheduler_config
    "SchedulerConfigLoader",
    "SchedulerConfiguration",

    # scheduler_registry
    "get",
    "list_registered",
    "register",

    # stack_registry
    "StackRegistry",

    # workflow_config
    "ArtifactSpec",
    "BranchDefinition",
    "CombinedObjectiveMetric",
    "CombinedObjectivePlan",
    "JobDefinition",
    "JobFactory",
    "ParallelismPolicy",
    "StageDefinition",
    "WorkflowsConfiguration",
    "WorkflowDefinition",
]
