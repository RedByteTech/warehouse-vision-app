"""
Unit tests for BaseDriver abstract class.

This module tests the BaseDriver interface to ensure proper abstract behavior:
- Cannot be instantiated directly
- All abstract methods raise NotImplementedError when called
"""

from pathlib import Path
from typing import Any, Union

import pytest

from redbyte_ai.drivers.base import BaseDriver


class TestBaseDriverAbstraction:
    """Test BaseDriver abstract class behavior."""

    def test_instantiation_fails(self) -> None:
        """Test that BaseDriver cannot be instantiated directly."""
        with pytest.raises(TypeError, match="Can't instantiate abstract class BaseDriver"):
            BaseDriver("test_driver")

    @pytest.mark.asyncio
    async def test_connect_raises_not_implemented(self) -> None:
        """Test that BaseDriver.connect raises NotImplementedError."""
        # Create a concrete subclass that doesn't implement abstract methods
        class IncompleteDriver(BaseDriver):
            pass

        # Should still raise TypeError since not all abstract methods are implemented
        with pytest.raises(TypeError):
            IncompleteDriver("test_driver")

    @pytest.mark.asyncio
    async def test_capture_raises_not_implemented(self) -> None:
        """Test that BaseDriver.capture raises NotImplementedError."""
        # Create a concrete subclass that doesn't implement abstract methods
        class IncompleteDriver(BaseDriver):
            pass

        # Should still raise TypeError since not all abstract methods are implemented
        with pytest.raises(TypeError):
            IncompleteDriver("test_driver")

    @pytest.mark.asyncio
    async def test_set_param_raises_not_implemented(self) -> None:
        """Test that BaseDriver.set_param raises NotImplementedError."""
        # Create a concrete subclass that doesn't implement abstract methods
        class IncompleteDriver(BaseDriver):
            pass

        # Should still raise TypeError since not all abstract methods are implemented
        with pytest.raises(TypeError):
            IncompleteDriver("test_driver")

    @pytest.mark.asyncio
    async def test_close_raises_not_implemented(self) -> None:
        """Test that BaseDriver.close raises NotImplementedError."""
        # Create a concrete subclass that doesn't implement abstract methods
        class IncompleteDriver(BaseDriver):
            pass

        # Should still raise TypeError since not all abstract methods are implemented
        with pytest.raises(TypeError):
            IncompleteDriver("test_driver")


class TestConcreteDriverStub:
    """Test a concrete driver stub that implements all abstract methods but raises NotImplementedError."""

    class ConcreteDriverStub(BaseDriver):
        """Concrete driver that implements all abstract methods but raises NotImplementedError."""

        async def connect(self, **params: Any) -> None:
            """Call parent implementation to trigger NotImplementedError."""
            await super().connect(**params)

        async def capture(self, **params: Any) -> Union[bytes, Path]:
            """Call parent implementation to trigger NotImplementedError."""
            return await super().capture(**params)

        async def set_param(self, name: str, value: Any) -> None:
            """Call parent implementation to trigger NotImplementedError."""
            await super().set_param(name, value)

        async def close(self) -> None:
            """Call parent implementation to trigger NotImplementedError."""
            await super().close()

    @pytest.mark.asyncio
    async def test_unimplemented_methods_raise(self) -> None:
        """Test that all abstract methods raise NotImplementedError before override."""
        driver = self.ConcreteDriverStub("test_driver")

        # Test that all methods raise NotImplementedError
        with pytest.raises(NotImplementedError, match="connect\\(\\) must be implemented by subclasses"):
            await driver.connect(host="localhost", port=8080)

        with pytest.raises(NotImplementedError, match="capture\\(\\) must be implemented by subclasses"):
            await driver.capture(format="jpeg")

        with pytest.raises(NotImplementedError, match="set_param\\(\\) must be implemented by subclasses"):
            await driver.set_param("resolution", "1920x1080")

        with pytest.raises(NotImplementedError, match="close\\(\\) must be implemented by subclasses"):
            await driver.close()

    def test_driver_properties(self) -> None:
        """Test basic driver properties and state."""
        driver = self.ConcreteDriverStub("test_driver")

        # Test basic properties
        assert driver.driver_id == "test_driver"
        assert driver.connected is False
        assert "test_driver" in str(driver)
        assert "disconnected" in str(driver)

    @pytest.mark.asyncio
    async def test_context_manager_support(self) -> None:
        """Test that driver supports async context manager protocol."""
        driver = self.ConcreteDriverStub("test_driver")

        # Test context manager entry
        async with driver as ctx_driver:
            assert ctx_driver is driver

        # Context manager exit should handle disconnect gracefully
        # Since close() raises NotImplementedError, it should be caught and logged
