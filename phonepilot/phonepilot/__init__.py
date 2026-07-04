"""PhonePilot — control Android phones with natural-language AI commands."""

__version__ = "0.1.0"

from .manager import MobileDeviceManager
from .ai_planner import MobileAIPlanner

__all__ = ["MobileDeviceManager", "MobileAIPlanner", "__version__"]
