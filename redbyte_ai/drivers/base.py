"""
Base Driver Interface for RedByteAi Hardware Abstraction Layer.

This module defines the abstract base class that all hardware drivers must implement,
ensuring a consistent interface for hardware operations across different device types.
"""

import abc
import logging
from pathlib import Path
from typing import Any, Optional, Type, Union

logger = logging.getLogger(__name__)


class BaseDriver(abc.ABC):
    """
    Abstract base class for all hardware drivers.

    This class defines the common interface that all driver implementations must provide,
    ensuring consistent behavior across different hardware types (cameras, sensors,
    actuators, etc.).

    All methods involving I/O operations are async to support RedByteAi's asyncio architecture.
    """

    def __init__(self, driver_id: str) -> None:
        """
        Initialize the base driver.

        Args:
            driver_id: Unique identifier for this driver instance
        """
        self.driver_id = driver_id
        self.logger = logging.getLogger(f"{__name__}.{driver_id}")
        self._connected = False

    @property
    def connected(self) -> bool:
        """Return True if driver is currently connected."""
        return self._connected

    @abc.abstractmethod
    async def connect(self, **params: Any) -> None:
        """
        Establish connection to the hardware device.

        Args:
            **params: Device-specific connection parameters
                     (e.g., ip, port, device_path, baud_rate, etc.)

        Raises:
            NotImplementedError: Must be implemented by subclasses
        """
        self.logger.debug(f"BaseDriver.connect called with params: {params}")
        raise NotImplementedError("connect() must be implemented by subclasses")

    @abc.abstractmethod
    async def capture(self, **params: Any) -> Union[bytes, Path]:
        """
        Capture data from the hardware device.

        Args:
            **params: Capture-specific parameters
                     (e.g., resolution, format, duration, etc.)

        Returns:
            Captured data as bytes or Path to saved file

        Raises:
            NotImplementedError: Must be implemented by subclasses
        """
        self.logger.debug(f"BaseDriver.capture called with params: {params}")
        raise NotImplementedError("capture() must be implemented by subclasses")

    @abc.abstractmethod
    async def set_param(self, name: str, value: Any) -> None:
        """
        Set a parameter on the hardware device.

        Args:
            name: Parameter name
            value: Parameter value

        Raises:
            NotImplementedError: Must be implemented by subclasses
        """
        self.logger.debug(f"BaseDriver.set_param called: {name} = {value}")
        raise NotImplementedError("set_param() must be implemented by subclasses")

    @abc.abstractmethod
    async def close(self) -> None:
        """
        Close the connection to the hardware device.

        Should gracefully handle cases where device is already disconnected.

        Raises:
            NotImplementedError: Must be implemented by subclasses
        """
        self.logger.debug("BaseDriver.close called")
        raise NotImplementedError("close() must be implemented by subclasses")

    # Context Manager Support

    async def __aenter__(self) -> "BaseDriver":
        """Async context manager entry."""
        return self

    async def __aexit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc_val: Optional[BaseException],
        exc_tb: Optional[object],
    ) -> None:
        """Async context manager exit - ensures close."""
        if self._connected:
            try:
                await self.close()
            except Exception as e:
                self.logger.error(f"Error during close in context manager: {e}")

    def __repr__(self) -> str:
        """String representation of the driver."""
        status = "connected" if self._connected else "disconnected"
        return f"{self.__class__.__name__}(id='{self.driver_id}', status='{status}')"
