"""
Hardware Abstraction Layer (HAL) for RedByteAi.

This module provides hardware abstraction for cameras, turntables, and other devices.
All hardware controllers implement async interfaces and use asyncio for I/O operations.

Key principles:
- All methods involving hardware interaction MUST be async def
- Use asyncio-compatible libraries for I/O operations
- Wrap synchronous library calls with asyncio.to_thread() when necessary
- Consistent interface through abstract base classes
"""

from .axis_camera import AxisVapixCameraController
from .base_camera import BaseCamera
from .onvif_camera import OnvifCameraController
from .turntable_control import SerialTurntableController

__all__ = [
    "BaseCamera",
    "AxisVapixCameraController",
    "OnvifCameraController",
    "SerialTurntableController",
]
