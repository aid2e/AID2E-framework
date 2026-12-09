# SPDX-FileCopyrightText: 2026 AID(2)E
# SPDX-License-Identifier: MIT

from aid2e import __MAIN_VERSION__

from .epic_design_config import (
    EpicDesignConfig,
    EpicDesignConfigLoader,
    EpicDesignParameters,
    EpicParameter,
    EpicParameterGroup,
)
from .epic_env_config import (
    EpicEnvConfig,
    EpicEnvConfigLoader,
)
from .epic_stack import (
    EpicAnaLayer,
    EpicGeoLayer,
    EpicRecLayer,
    EpicSimLayer,
    EpicStack,
)
from .epic_stack_config import (
    EpicBranchDefinition,
    EpicJobDefinition,
    EpicLayerConfig,
    EpicStageDefinition,
    EpicWorkflowsConfiguration,
    EpicWorkflowDefinition,
)

__version__ = __MAIN_VERSION__
__all__ = [

    # epic_design_config
    "EpicDesignConfig",
    "EpicDesignConfigLoader",
    "EpicDesignParameters",
    "EpicParameter",
    "EpicParameterGroup",

    # epic_env_config
    "EpicEnvConfig",
    "EpicEnvConfigLoader",

    # epic_stack
    "EpicAnaLayer",
    "EpicGeoLayer",
    "EpicRecLayer",
    "EpicSimLayer",
    "EpicStack",

    # epic_stack_config
    "EpicBranchDefinition",
    "EpicJobDefinition",
    "EpicLayerConfig",
    "EpicStageDefinition",
    "EpicWorkflowsConfiguration",
    "EpicWorkflowDefinition",
]
