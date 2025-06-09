"""
Unit tests for MockDriver implementation.

This module tests the MockDriver to ensure it properly implements the BaseDriver
interface and provides expected mock behavior for testing.
"""

import pytest

from tests._mocks import MockDriver


class TestMockDriver:
    """Test MockDriver implementation."""

    @pytest.mark.asyncio
    async def test_mock_driver_basic_workflow(self):
        """Test basic MockDriver workflow: connect, configure, capture, close."""
        driver = MockDriver("test_mock")

        # Initial state
        assert not driver.connected
        assert driver.driver_id == "test_mock"

        # Connect
        await driver.connect(host="localhost", port=8080)
        assert driver.connected
        assert driver.connection_params == {"host": "localhost", "port": 8080}

        # Set parameters
        await driver.set_param("resolution", "1920x1080")
        await driver.set_param("format", "jpeg")
        assert driver.params == {"resolution": "1920x1080", "format": "jpeg"}

        # Capture data
        data = await driver.capture(format="jpeg", size=50)
        assert isinstance(data, bytes)
        assert len(data) == 50
        assert b"FORMAT_JPEG" in data

        # Check buffer
        buffer_data = driver.capture_buffer.getvalue()
        assert buffer_data == data

        # Close
        await driver.close()
        assert not driver.connected
        assert len(driver.connection_params) == 0

    @pytest.mark.asyncio
    async def test_mock_driver_capture_without_connection(self):
        """Test that MockDriver raises error when capturing without connection."""
        driver = MockDriver("test_mock")

        with pytest.raises(RuntimeError, match="Driver test_mock is not connected"):
            await driver.capture()

    @pytest.mark.asyncio
    async def test_mock_driver_set_param_without_connection(self):
        """Test that MockDriver raises error when setting param without connection."""
        driver = MockDriver("test_mock")

        with pytest.raises(RuntimeError, match="Driver test_mock is not connected"):
            await driver.set_param("test", "value")

    @pytest.mark.asyncio
    async def test_mock_driver_context_manager(self):
        """Test MockDriver as async context manager."""
        async with MockDriver("test_context") as driver:
            await driver.connect(device="/dev/test")
            assert driver.connected

            data = await driver.capture(size=10)
            assert len(data) == 10

        # Should be disconnected after context exit
        assert not driver.connected

    def test_mock_driver_reset(self):
        """Test MockDriver reset functionality."""
        driver = MockDriver("test_reset")

        # Set some state
        driver._connected = True
        driver._params = {"test": "value"}
        driver._connection_params = {"host": "test"}
        driver._capture_buffer.write(b"test_data")

        # Reset
        driver.reset()

        # Verify clean state
        assert not driver.connected
        assert len(driver.params) == 0
        assert len(driver.connection_params) == 0
        assert len(driver.capture_buffer.getvalue()) == 0

    @pytest.mark.asyncio
    async def test_mock_driver_data_generation(self):
        """Test MockDriver data generation with different parameters."""
        driver = MockDriver("test_data")
        await driver.connect()

        # Test with different formats
        jpeg_data = await driver.capture(format="jpeg")
        assert b"FORMAT_JPEG" in jpeg_data

        png_data = await driver.capture(format="png")
        assert b"FORMAT_PNG" in png_data

        # Test with resolution
        hd_data = await driver.capture(resolution="1920x1080")
        assert b"_1920x1080" in hd_data

        # Test with specific size
        small_data = await driver.capture(size=5)
        assert len(small_data) == 5

        large_data = await driver.capture(size=100)
        assert len(large_data) == 100

    @pytest.mark.asyncio
    async def test_mock_driver_delays(self):
        """Test MockDriver artificial delays for timeout testing."""
        driver = MockDriver("test_delays")

        # Test connect delay
        driver.set_connect_delay(0.1)
        import time
        start = time.time()
        await driver.connect()
        elapsed = time.time() - start
        assert elapsed >= 0.1

        # Test capture delay
        driver.set_capture_delay(0.1)
        start = time.time()
        await driver.capture()
        elapsed = time.time() - start
        assert elapsed >= 0.1
