# SPDX-FileCopyrightText: 2026 AID(2)E
# SPDX-License-Identifier: MIT

from abc import ABC, abstractmethod
from typing import Any, Dict

from pydantic import BaseModel


class EnvironmentConfig(ABC, BaseModel):
    """Configures environment variables

    Generic base model for configuring environment variables. Must
    be specialized for specific for specifc contexts such as
    EpicConfiguration.

    Example:
        >>> class MyEnvConfig(EnvironmentConfiguration):
        ...     geometry_install: str
        ...     def activate(self) -> None:
        ...         os.environ['GEOMETRY_INSTALL'] = self.geometry_install
        ...         print(f"[INFO] Set $GEOMETRY_INSTALL to {self.geometry_install}")
    """

    @property
    @abstractmethod
    def key(self) -> str:
        """YAML key associated with model (e.g. epic_environment_config)"""
        pass

    @abstractmethod
    def activate(self) -> None:
        """
        Activate environment variables. Must be implemented
        by subclasses.
        """
        pass


class EnvironmentConfigLoader(ABC):
    """Loader for environment variables

    Generic base class for loading environment config
    models.  Must be specialized for specific contexts
    like EnvironmentConfig.

    Example:
        >>> class MyEnvConfigLoader(EnvironmentConfigLoader[MyEnvConfig]):
        ...     @staticmethod
        ...     def load(file_path: str) -> MyEnvConfigLoader:
        ...         with open(file_path, 'r') as file:
        ...             data = yaml.safe_load(file)
        ...         return MyEnvConfigLoader(**data)
    """

    @staticmethod
    @abstractmethod
    def load(
        env_data: Dict[str, Any] = None, file_path: str = None
    ) -> "EnvironmentConfig":
        """
        Load an environment configuration from a YAML file.
        Must instantiate and return a subclass of
        EnvironmentConfig.
        """
        pass
