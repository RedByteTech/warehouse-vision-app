"""Simulated phone for development without hardware."""

import asyncio
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .actions import DeviceSnapshot, MobileAction, MobileActionType, MobilePlatform
from .base_device import BaseMobileDevice
from .exceptions import DeviceOperationError


class DemoMobileDevice(BaseMobileDevice):
    DEFAULT_WIDTH = 1080
    DEFAULT_HEIGHT = 2400

    def __init__(self, device_id: str = "demo-phone-01") -> None:
        super().__init__(device_id, MobilePlatform.DEMO)
        self._history: List[Dict[str, Any]] = []
        self._current_app = "com.android.launcher"
        self._typed_buffer = ""
        self._last_screenshot: Optional[str] = None

    async def connect(self, config: Optional[Dict[str, Any]] = None) -> None:
        await asyncio.sleep(0.02)
        self._connected = True

    async def disconnect(self) -> None:
        self._connected = False

    async def get_snapshot(self) -> DeviceSnapshot:
        if not self._connected:
            raise DeviceOperationError("Demo device is not connected")
        return DeviceSnapshot(
            device_id=self.device_id,
            platform=self.platform,
            connected=True,
            model="Demo Pixel 8",
            screen_width=self.DEFAULT_WIDTH,
            screen_height=self.DEFAULT_HEIGHT,
            last_screenshot_path=self._last_screenshot,
            metadata={
                "current_app": self._current_app,
                "typed_buffer": self._typed_buffer,
                "action_count": len(self._history),
            },
        )

    async def execute_action(self, action: MobileAction) -> Dict[str, Any]:
        if not self._connected:
            raise DeviceOperationError("Demo device is not connected")

        params = action.params
        if action.action == MobileActionType.TAP:
            msg = f"Tapped ({params.get('x')}, {params.get('y')})"
        elif action.action == MobileActionType.SWIPE:
            msg = "Swipe completed"
        elif action.action == MobileActionType.TYPE:
            text = str(params.get("text", ""))
            self._typed_buffer += text
            msg = f"Typed '{text}'"
        elif action.action == MobileActionType.KEY:
            msg = f"Pressed {params.get('key', '').upper()}"
        elif action.action == MobileActionType.LAUNCH:
            package = str(params.get("package", "com.android.launcher"))
            self._current_app = package
            msg = f"Launched {package}"
        elif action.action == MobileActionType.SCREENSHOT:
            path = str(params.get("path", f"/tmp/{self.device_id}.png"))
            saved = await self.take_screenshot(path)
            return {"success": True, "message": "Screenshot captured", "path": saved}
        elif action.action == MobileActionType.SHELL:
            msg = f"Shell: {params.get('command', '')}"
        elif action.action == MobileActionType.WAIT:
            await asyncio.sleep(int(params.get("milliseconds", 500)) / 1000.0)
            msg = "Wait complete"
        else:
            raise DeviceOperationError(f"Unsupported action: {action.action.value}")

        self._history.append({"timestamp": time.time(), "action": action.to_dict(), "result": msg})
        return {"success": True, "message": msg, "action": action.to_dict()}

    async def take_screenshot(self, output_path: str) -> str:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        png = bytes.fromhex(
            "89504e470d0a1a0a0000000d494844520000000100000001"
            "08060000001f15c4890000000a49444154789c6300010000"
            "0500010d0a2db40000000049454e44ae426082"
        )
        path.write_bytes(png)
        self._last_screenshot = str(path)
        return str(path)

    @classmethod
    async def discover(cls) -> List[Dict[str, Any]]:
        return [{
            "device_id": "demo-phone-01",
            "platform": MobilePlatform.DEMO.value,
            "model": "Demo Pixel 8",
            "status": "available",
        }]

    @property
    def history(self) -> List[Dict[str, Any]]:
        return list(self._history)
