"""Device discovery, connection, and AI command execution."""

import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .actions import ActionPlan, MobileAction, MobilePlatform
from .adb_device import AdbAndroidDevice
from .ai_planner import MobileAIPlanner
from .base_device import BaseMobileDevice
from .demo_device import DemoMobileDevice
from .exceptions import DeviceNotFoundError, DeviceOperationError

logger = logging.getLogger(__name__)


class MobileDeviceManager:
    def __init__(self, screenshot_dir: Optional[str] = None, adb_path: str = "adb", include_demo: bool = True) -> None:
        self.adb_path = adb_path
        self.include_demo = include_demo
        self.screenshot_dir = Path(screenshot_dir or "output/screenshots")
        self.screenshot_dir.mkdir(parents=True, exist_ok=True)
        self.planner = MobileAIPlanner()
        self._devices: Dict[str, BaseMobileDevice] = {}

    async def discover_devices(self) -> List[Dict[str, Any]]:
        found: List[Dict[str, Any]] = []
        if self.include_demo:
            found.extend(await DemoMobileDevice.discover())
        try:
            found.extend(await AdbAndroidDevice.discover(self.adb_path))
        except Exception as exc:
            logger.info("ADB discovery skipped: %s", exc)
        return found

    async def connect_device(self, device_id: str, platform: str = "demo", config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        config = config or {}
        plat = MobilePlatform(platform)
        if plat == MobilePlatform.DEMO:
            dev: BaseMobileDevice = DemoMobileDevice(device_id)
        elif plat == MobilePlatform.ANDROID:
            dev = AdbAndroidDevice(device_id, str(config.get("adb_path", self.adb_path)), str(config.get("serial", device_id)))
        else:
            raise DeviceOperationError(f"Unknown platform: {platform}")

        await dev.connect(config)
        self._devices[device_id] = dev
        return (await dev.get_snapshot()).to_dict()

    async def disconnect_device(self, device_id: str) -> None:
        await self._get(device_id).disconnect()
        del self._devices[device_id]

    async def list_connected(self) -> List[Dict[str, Any]]:
        return [(await d.get_snapshot()).to_dict() for d in self._devices.values()]

    async def execute_ai_command(self, device_id: str, instruction: str, use_llm: bool = True) -> Dict[str, Any]:
        dev = self._get(device_id)
        snap = await dev.get_snapshot()
        plan = await self.planner.plan(instruction, snap.screen_width or 1080, snap.screen_height or 2400, use_llm)
        result = await self.execute_plan(device_id, plan)
        result["plan"] = plan.to_dict()
        return result

    async def execute_plan(self, device_id: str, plan: ActionPlan) -> Dict[str, Any]:
        results = []
        for action in plan.actions:
            results.append(await self._get(device_id).execute_action(self._with_screenshot_path(device_id, action)))
        return {"success": all(r.get("success") for r in results), "device_id": device_id, "results": results}

    async def execute_action(self, device_id: str, action: MobileAction) -> Dict[str, Any]:
        return await self._get(device_id).execute_action(self._with_screenshot_path(device_id, action))

    async def take_screenshot(self, device_id: str) -> Dict[str, Any]:
        path = str(self.screenshot_dir / f"{device_id}_{int(time.time())}.png")
        saved = await self._get(device_id).take_screenshot(path)
        return {"success": True, "path": saved}

    def _with_screenshot_path(self, device_id: str, action: MobileAction) -> MobileAction:
        if action.action.value != "screenshot":
            return action
        path = str(self.screenshot_dir / f"{device_id}_{int(time.time())}.png")
        return MobileAction(action.action, {**action.params, "path": path}, action.description)

    def _get(self, device_id: str) -> BaseMobileDevice:
        if device_id not in self._devices:
            raise DeviceNotFoundError(f"Not connected: {device_id}")
        return self._devices[device_id]
