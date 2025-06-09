"""
Hardware-agnostic driver boundary for RedByteAi.

This package provides abstract base classes and interfaces for hardware drivers,
enabling consistent interaction with various hardware components while maintaining
clean separation between hardware-specific implementations and business logic.
"""

from .base import BaseDriver

__all__ = ["BaseDriver"]
