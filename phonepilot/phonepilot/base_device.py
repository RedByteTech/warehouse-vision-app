"""Abstract mobile device interface."""

import abc
from typing import Any, Dict, List, Optional

from .actions import DeviceSnapshot, MobileAction, MobilePlatform


class BaseMobileDevice(abc.ABC):
    def __init__(self, device_id: str, platform: MobilePlatform) -> None:
        self.device_id = device_id
        self.platform = platform
        self._connected = False

    @property
    def connected(self) -> bool:
        return self._connected

    @abc.abstractmethod
    async def connect(self, config: Optional[Dict[str, Any]] = None) -> None: ...

    @abc.abstractmethod
    async def disconnect(self) -> None: ...

    @abc.abstractmethod
    async def get_snapshot(self) -> DeviceSnapshot: ...

    @abc.abstractmethod
    async def execute_action(self, action: MobileAction) -> Dict[str, Any]: ...

    @abc.abstractmethod
    async def take_screenshot(self, output_path: str) -> str: ...

    @classmethod
    @abc.abstractmethod
    async def discover(cls) -> List[Dict[str, Any]]: ...
