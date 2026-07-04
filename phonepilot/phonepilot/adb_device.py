"""Android control through ADB."""

import asyncio
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from .actions import DeviceSnapshot, MobileAction, MobileActionType, MobilePlatform
from .base_device import BaseMobileDevice
from .exceptions import DeviceConnectionError, DeviceDiscoveryError, DeviceOperationError

logger = logging.getLogger(__name__)

KEYCODES = {
    "HOME": "3", "BACK": "4", "ENTER": "66",
    "VOLUME_UP": "24", "VOLUME_DOWN": "25", "POWER": "26",
}


class AdbAndroidDevice(BaseMobileDevice):
    def __init__(self, device_id: str, adb_path: str = "adb", serial: Optional[str] = None) -> None:
        super().__init__(device_id, MobilePlatform.ANDROID)
        self.adb_path = adb_path
        self.serial = serial or device_id
        self._model: Optional[str] = None
        self._screen_size: Optional[tuple[int, int]] = None

    def _cmd(self) -> List[str]:
        return [self.adb_path, "-s", self.serial]

    async def _run(self, *args: str, timeout: float = 30.0) -> str:
        cmd = self._cmd() + list(args)
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except asyncio.TimeoutError as exc:
            raise DeviceOperationError(f"ADB timed out: {' '.join(cmd)}") from exc
        except FileNotFoundError as exc:
            raise DeviceDiscoveryError("adb not found — install Android platform-tools") from exc

        if proc.returncode != 0:
            raise DeviceOperationError(err.decode("utf-8", errors="replace").strip() or "ADB failed")
        return out.decode("utf-8", errors="replace").strip()

    async def connect(self, config: Optional[Dict[str, Any]] = None) -> None:
        config = config or {}
        if "adb_path" in config:
            self.adb_path = str(config["adb_path"])
        if "serial" in config:
            self.serial = str(config["serial"])

        if await self._run("get-state") != "device":
            raise DeviceConnectionError(f"Device {self.serial} not ready")

        self._model = await self._run("shell", "getprop", "ro.product.model")
        size = await self._run("shell", "wm", "size")
        match = re.search(r"(\d+)x(\d+)", size)
        if match:
            self._screen_size = (int(match.group(1)), int(match.group(2)))
        self._connected = True

    async def disconnect(self) -> None:
        self._connected = False

    async def get_snapshot(self) -> DeviceSnapshot:
        w, h = self._screen_size or (None, None)
        return DeviceSnapshot(
            device_id=self.device_id, platform=self.platform, connected=self._connected,
            model=self._model, screen_width=w, screen_height=h,
            metadata={"serial": self.serial},
        )

    async def execute_action(self, action: MobileAction) -> Dict[str, Any]:
        if not self._connected:
            raise DeviceOperationError("Not connected")

        p = action.params
        if action.action == MobileActionType.TAP:
            await self._run("shell", "input", "tap", str(int(p["x"])), str(int(p["y"])))
            msg = f"Tapped ({p['x']}, {p['y']})"
        elif action.action == MobileActionType.SWIPE:
            await self._run(
                "shell", "input", "swipe",
                str(int(p["x1"])), str(int(p["y1"])),
                str(int(p["x2"])), str(int(p["y2"])),
                str(int(p.get("duration_ms", 300))),
            )
            msg = "Swipe completed"
        elif action.action == MobileActionType.TYPE:
            await self._run("shell", "input", "text", p["text"].replace(" ", "%s"))
            msg = "Text entered"
        elif action.action == MobileActionType.KEY:
            key = KEYCODES.get(str(p["key"]).upper(), str(p["key"]))
            await self._run("shell", "input", "keyevent", key)
            msg = f"Key {p['key']}"
        elif action.action == MobileActionType.LAUNCH:
            pkg = str(p["package"])
            if p.get("activity"):
                await self._run("shell", "am", "start", "-n", f"{pkg}/{p['activity']}")
            else:
                await self._run("shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1")
            msg = f"Launched {pkg}"
        elif action.action == MobileActionType.SCREENSHOT:
            saved = await self.take_screenshot(str(p.get("path", f"/tmp/{self.device_id}.png")))
            return {"success": True, "message": "Screenshot captured", "path": saved}
        elif action.action == MobileActionType.SHELL:
            output = await self._run("shell", str(p["command"]))
            return {"success": True, "message": "Shell OK", "output": output}
        elif action.action == MobileActionType.WAIT:
            await asyncio.sleep(int(p.get("milliseconds", 500)) / 1000.0)
            msg = "Wait complete"
        else:
            raise DeviceOperationError(f"Unknown action: {action.action.value}")

        return {"success": True, "message": msg, "action": action.to_dict()}

    async def take_screenshot(self, output_path: str) -> str:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        proc = await asyncio.create_subprocess_exec(
            *self._cmd(), "exec-out", "screencap", "-p",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        out, err = await proc.communicate()
        if proc.returncode != 0:
            raise DeviceOperationError(err.decode("utf-8", errors="replace"))
        path.write_bytes(out)
        return str(path)

    @classmethod
    async def discover(cls, adb_path: str = "adb") -> List[Dict[str, Any]]:
        try:
            proc = await asyncio.create_subprocess_exec(
                adb_path, "devices", "-l",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            out, err = await proc.communicate()
        except FileNotFoundError as exc:
            raise DeviceDiscoveryError("adb not found") from exc

        if proc.returncode != 0:
            raise DeviceDiscoveryError(err.decode("utf-8", errors="replace"))

        devices: List[Dict[str, Any]] = []
        for line in out.decode("utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line or line.startswith("List of devices"):
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            serial, status = parts[0], parts[1]
            model = next((p.split(":", 1)[1] for p in parts[2:] if p.startswith("model:")), None)
            devices.append({
                "device_id": serial, "platform": MobilePlatform.ANDROID.value,
                "model": model, "status": status, "serial": serial,
            })
        return devices
