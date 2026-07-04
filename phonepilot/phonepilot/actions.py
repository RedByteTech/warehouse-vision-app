"""Structured mobile actions and device state."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class MobileActionType(str, Enum):
    TAP = "tap"
    SWIPE = "swipe"
    TYPE = "type"
    KEY = "key"
    LAUNCH = "launch"
    SCREENSHOT = "screenshot"
    SHELL = "shell"
    WAIT = "wait"


class MobilePlatform(str, Enum):
    ANDROID = "android"
    DEMO = "demo"


@dataclass
class MobileAction:
    action: MobileActionType
    params: Dict[str, Any] = field(default_factory=dict)
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "action": self.action.value,
            "params": self.params,
            "description": self.description,
        }


@dataclass
class ActionPlan:
    instruction: str
    actions: List[MobileAction]
    reasoning: str = ""
    source: str = "rules"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "instruction": self.instruction,
            "reasoning": self.reasoning,
            "source": self.source,
            "actions": [a.to_dict() for a in self.actions],
        }


@dataclass
class DeviceSnapshot:
    device_id: str
    platform: MobilePlatform
    connected: bool
    model: Optional[str] = None
    screen_width: Optional[int] = None
    screen_height: Optional[int] = None
    last_screenshot_path: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "device_id": self.device_id,
            "platform": self.platform.value,
            "connected": self.connected,
            "model": self.model,
            "screen_width": self.screen_width,
            "screen_height": self.screen_height,
            "last_screenshot_path": self.last_screenshot_path,
            "metadata": self.metadata,
        }
