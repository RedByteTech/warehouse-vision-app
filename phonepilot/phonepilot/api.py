"""FastAPI server and mobile web UI."""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from .actions import MobileAction, MobileActionType
from .exceptions import DeviceNotFoundError, PhonePilotError, PlannerError
from .manager import MobileDeviceManager

logger = logging.getLogger(__name__)

STATIC = Path(__file__).parent / "static"


class ConnectRequest(BaseModel):
    device_id: str
    platform: str = "demo"
    config: Dict[str, Any] = Field(default_factory=dict)


class AICommandRequest(BaseModel):
    instruction: str
    use_llm: bool = True


class ActionRequest(BaseModel):
    action: str
    params: Dict[str, Any] = Field(default_factory=dict)
    description: str = ""


def create_app(manager: Optional[MobileDeviceManager] = None) -> FastAPI:
    mgr = manager or MobileDeviceManager()
    app = FastAPI(title="PhonePilot", description="AI mobile device control", version="0.1.0")
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    @app.get("/", response_class=HTMLResponse)
    async def home() -> HTMLResponse:
        ui = STATIC / "control.html"
        if ui.exists():
            return HTMLResponse(ui.read_text(encoding="utf-8"))
        return HTMLResponse("<h1>PhonePilot</h1><p>UI missing. Use /docs</p>")

    @app.get("/api/devices/discover")
    async def discover() -> List[Dict[str, Any]]:
        return await mgr.discover_devices()

    @app.get("/api/devices/connected")
    async def connected() -> List[Dict[str, Any]]:
        return await mgr.list_connected()

    @app.post("/api/devices/connect")
    async def connect(req: ConnectRequest) -> Dict[str, Any]:
        try:
            return await mgr.connect_device(req.device_id, req.platform, req.config)
        except PhonePilotError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/devices/{device_id}/disconnect")
    async def disconnect(device_id: str) -> Dict[str, str]:
        try:
            await mgr.disconnect_device(device_id)
            return {"status": "disconnected"}
        except DeviceNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/devices/{device_id}/ai")
    async def ai_command(device_id: str, req: AICommandRequest) -> Dict[str, Any]:
        try:
            return await mgr.execute_ai_command(device_id, req.instruction, req.use_llm)
        except DeviceNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except PlannerError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except PhonePilotError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/devices/{device_id}/action")
    async def run_action(device_id: str, req: ActionRequest) -> Dict[str, Any]:
        try:
            action = MobileAction(MobileActionType(req.action), req.params, req.description)
            return await mgr.execute_action(device_id, action)
        except DeviceNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except PhonePilotError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/devices/{device_id}/screenshot")
    async def screenshot(device_id: str) -> Dict[str, Any]:
        try:
            return await mgr.take_screenshot(device_id)
        except DeviceNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/screenshots/{filename}")
    async def get_screenshot(filename: str) -> FileResponse:
        path = mgr.screenshot_dir / filename
        if not path.exists():
            raise HTTPException(status_code=404, detail="Not found")
        return FileResponse(path)

    return app
