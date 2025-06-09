"""
Mock drivers and test utilities for RedByteAi testing.

This module provides mock implementations of driver interfaces for testing purposes,
allowing unit tests to run without requiring actual hardware.
"""

import asyncio
import io
from typing import Any, Dict

from redbyte_ai.drivers.base import BaseDriver


class MockDriver(BaseDriver):
    """
    Mock driver implementation for testing.

    This driver simulates hardware operations and captures data to in-memory buffers,
    allowing tests to verify driver behavior without requiring actual hardware.
    """

    def __init__(self, driver_id: str):
        """
        Initialize the mock driver.

        Args:
            driver_id: Unique identifier for this driver instance
        """
        super().__init__(driver_id)
        self._capture_buffer = io.BytesIO()
        self._params: Dict[str, Any] = {}
        self._connection_params: Dict[str, Any] = {}
        self._connect_delay = 0.0
        self._capture_delay = 0.0

    @property
    def capture_buffer(self) -> io.BytesIO:
        """Access to the internal capture buffer for testing."""
        return self._capture_buffer

    @property
    def params(self) -> Dict[str, Any]:
        """Access to stored parameters for testing."""
        return self._params.copy()

    @property
    def connection_params(self) -> Dict[str, Any]:
        """Access to connection parameters for testing."""
        return self._connection_params.copy()

    def set_connect_delay(self, delay: float) -> None:
        """Set artificial delay for connect operations (for testing timeouts)."""
        self._connect_delay = delay

    def set_capture_delay(self, delay: float) -> None:
        """Set artificial delay for capture operations (for testing timeouts)."""
        self._capture_delay = delay

    async def connect(self, **params: Any) -> None:
        """
        Simulate connecting to hardware device.

        Args:
            **params: Connection parameters (stored for verification)
        """
        self.logger.info(f"MockDriver connecting with params: {params}")

        if self._connect_delay > 0:
            await asyncio.sleep(self._connect_delay)

        self._connection_params = params.copy()
        self._connected = True
        self.logger.info(f"MockDriver {self.driver_id} connected successfully")

    async def capture(self, **params: Any) -> bytes:
        """
        Simulate capturing data from hardware device.

        Args:
            **params: Capture parameters

        Returns:
            Mock captured data as bytes
        """
        self.logger.info(f"MockDriver capturing with params: {params}")

        if not self._connected:
            raise RuntimeError(f"Driver {self.driver_id} is not connected")

        if self._capture_delay > 0:
            await asyncio.sleep(self._capture_delay)

        # Generate mock data based on parameters
        mock_data = self._generate_mock_data(**params)

        # Store in buffer
        self._capture_buffer.seek(0)
        self._capture_buffer.write(mock_data)
        self._capture_buffer.truncate()

        self.logger.info(f"MockDriver captured {len(mock_data)} bytes")
        return mock_data

    async def set_param(self, name: str, value: Any) -> None:
        """
        Set a parameter on the mock device.

        Args:
            name: Parameter name
            value: Parameter value
        """
        self.logger.info(f"MockDriver setting param: {name} = {value}")

        if not self._connected:
            raise RuntimeError(f"Driver {self.driver_id} is not connected")

        self._params[name] = value
        self.logger.debug(f"MockDriver param {name} set to {value}")

    async def close(self) -> None:
        """Close the connection to the mock device."""
        self.logger.info(f"MockDriver {self.driver_id} closing connection")

        self._connected = False
        self._connection_params.clear()

        # Reset capture buffer
        self._capture_buffer.seek(0)
        self._capture_buffer.truncate()

        self.logger.info(f"MockDriver {self.driver_id} closed successfully")

    def _generate_mock_data(self, **params: Any) -> bytes:
        """
        Generate mock captured data based on parameters.

        Args:
            **params: Capture parameters

        Returns:
            Mock data as bytes
        """
        # Default mock data
        base_data = b"MOCK_CAPTURE_DATA"

        # Modify based on parameters
        if "format" in params:
            format_prefix = f"FORMAT_{params['format'].upper()}_".encode()
            base_data = format_prefix + base_data

        if "resolution" in params:
            resolution_suffix = f"_{params['resolution']}".encode()
            base_data = base_data + resolution_suffix

        if "size" in params:
            # Generate data of specific size
            requested_size = params["size"]
            if requested_size > len(base_data):
                padding = b"x" * (requested_size - len(base_data))
                base_data = base_data + padding
            else:
                base_data = base_data[:requested_size]

        return base_data

    def reset(self) -> None:
        """Reset the mock driver to initial state (for test cleanup)."""
        self._connected = False
        self._params.clear()
        self._connection_params.clear()
        self._capture_buffer.seek(0)
        self._capture_buffer.truncate()
        self._connect_delay = 0.0
        self._capture_delay = 0.0
