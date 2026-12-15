# SPDX-FileCopyrightText: 2026 AID(2)E
# SPDX-License-Identifier: MIT

from __future__ import annotations

from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, Field

from .optimizer_registry import get


class OptimizerConfiguration(BaseModel):
    """Canonical optimizer section model.
    """
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., description="Optimizer/backend name, for example 'ax'.")
    type: str = Field(..., description="Optimizer family, for example 'bayesian'.")
    parameters: Dict[str, Any] = Field(
        default_factory=dict,
        description="Optimizer runtime parameters and backend-specific settings.",
    )

    def parse_algorithm_params(self) -> Optional[BaseModel]:
        """Parse registered backend-specific parameters if a model exists."""
        model = get(self.name)
        if model:
            return model(**(self.parameters or {}))
        return None
