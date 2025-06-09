"""
REST API Interface for PhotoRobot.

This module provides a comprehensive REST API using FastAPI for controlling
PhotoRobot systems, managing devices, executing workflows, and monitoring
system status. Supports both synchronous and asynchronous operations.
"""

import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import uvicorn
from fastapi import (
    FastAPI,
    File,
    HTTPException,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..core.device_manager import DeviceManager, DeviceStatus
from ..logic import (
    BatchProcessor,
    CaptureOperations,
    CaptureSettings,
    JobPriority,
    MotionController,
    WorkflowEngine,
    WorkflowTemplateRegistry,
)
from ..utils.config_loader import ConfigLoader
from ..utils.exceptions import ConfigurationError

logger = logging.getLogger(__name__)

# Pydantic Models for API


class DeviceInfo(BaseModel):
    """Device information model."""

    device_id: str
    device_type: str
    status: str
    last_seen: Optional[float] = None
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = {}


class CameraConfig(BaseModel):
    """Camera configuration model."""

    camera_id: str
    camera_type: str
    connection_params: Dict[str, Any]
    auto_connect: bool = True


class TurntableConfig(BaseModel):
    """Turntable configuration model."""

    turntable_id: str
    connection_params: Dict[str, Any]
    auto_connect: bool = True


class CaptureRequest(BaseModel):
    """Capture request model."""

    camera_ids: List[str]
    settings: Optional[Dict[str, Any]] = None
    save_to_files: bool = True
    capture_id: Optional[str] = None


class MotionRequest(BaseModel):
    """Motion control request model."""

    turntable_id: str
    angle_degrees: float
    speed_rpm: Optional[float] = 5.0
    direction: str = "shortest"


class WorkflowRequest(BaseModel):
    """Workflow execution request model."""

    workflow_id: str
    context: Optional[Dict[str, Any]] = None
    execution_id: Optional[str] = None


class TemplateWorkflowRequest(BaseModel):
    """Template workflow creation request model."""

    template_id: str
    parameters: Dict[str, Any]
    workflow_id: Optional[str] = None


class BatchJobRequest(BaseModel):
    """Batch job submission request model."""

    template_id: str
    parameters: Dict[str, Any]
    job_name: Optional[str] = None
    priority: str = "NORMAL"
    scheduled_time: Optional[float] = None
    max_retries: Optional[int] = None


class SystemStatus(BaseModel):
    """System status model."""

    system_running: bool
    devices_connected: int
    active_workflows: int
    queue_size: int
    uptime_seconds: float


class ConfigValidationRequest(BaseModel):
    """Configuration validation request model."""

    config: Dict[str, Any]
    validate_devices: bool = True
    validate_connectivity: bool = False


class ValidationError(BaseModel):
    """Configuration validation error model."""

    field: str
    message: str
    severity: str = "error"  # error, warning, info


class ConfigValidationResponse(BaseModel):
    """Configuration validation response model."""

    valid: bool
    errors: List[ValidationError] = []
    warnings: List[ValidationError] = []
    summary: Dict[str, Any] = {}


class ApiResponse(BaseModel):
    """Standard API response model."""

    success: bool
    message: str
    data: Optional[Any] = None
    timestamp: float = Field(default_factory=time.time)


class RedByteAiAPI:
    """
    RedByteAi REST API server.

    Provides comprehensive REST API for RedByteAi system control,
    including device management, workflow execution, and monitoring.
    """

    def __init__(
        self,
        config_loader: ConfigLoader,
        host: str = "0.0.0.0",
        port: int = 8000,
        debug: bool = False,
    ):
        """
        Initialize RedByteAi API server.

        Args:
            config_loader: Configuration loader instance
            host: Host address to bind to
            port: Port to bind to
            debug: Enable debug mode
        """
        self.logger = logging.getLogger(f"{__name__}.RedByteAiAPI")
        self.config_loader = config_loader
        self.host = host
        self.port = port
        self.debug = debug

        # Core components
        self.device_manager = DeviceManager(config_loader)
        self.workflow_engine = WorkflowEngine(self.device_manager)
        self.capture_ops = CaptureOperations(self.device_manager)
        self.motion_ctrl = MotionController(self.device_manager)
        self.template_registry = WorkflowTemplateRegistry(self.device_manager)
        self.batch_processor = BatchProcessor(
            self.device_manager, self.workflow_engine, self.template_registry
        )

        # API state
        self.start_time = time.time()
        self._websocket_connections: List[WebSocket] = []

        # Create FastAPI app
        self.app = self._create_app()

    def _create_app(self) -> FastAPI:
        """Create and configure FastAPI application."""
        app = FastAPI(
            title="RedByteAi API",
            description="REST API for RedByteAi multi-camera control system",
            version="1.0.0",
            docs_url="/docs",
            redoc_url="/redoc",
        )

        # Add CORS middleware
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

        # Mount static files
        static_dir = Path(__file__).parent / "static"
        if static_dir.exists():
            app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

        # Register routes
        self._register_routes(app)

        return app

    def _register_routes(self, app: FastAPI) -> None:
        """Register all API routes."""

        # System routes
        @app.get("/", response_class=HTMLResponse)
        async def root():
            """Serve main web interface."""
            return """
            <html>
                <head><title>RedByteAi Control</title></head>
                <body>
                    <h1>RedByteAi Control System</h1>
                    <p>API Documentation: <a href="/docs">/docs</a></p>
                    <p>System Status: <a href="/api/system/status">/api/system/status</a></p>
                </body>
            </html>
            """

        @app.get("/api/system/status", response_model=ApiResponse)
        async def get_system_status():
            """Get overall system status."""
            try:
                connected_count = len(
                    [
                        d
                        for d in self.device_manager.list_devices()
                        if self.device_manager.get_device_info(d).status
                        == DeviceStatus.CONNECTED
                    ]
                )
                active_workflows = len(self.workflow_engine.get_running_executions())
                queue_status = self.batch_processor.get_queue_status()

                status = SystemStatus(
                    system_running=True,
                    devices_connected=connected_count,
                    active_workflows=active_workflows,
                    queue_size=queue_status.get("queue_size", 0),
                    uptime_seconds=time.time() - self.start_time,
                )

                return ApiResponse(
                    success=True, message="System status retrieved", data=status.model_dump()
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

        @app.post("/api/system/initialize", response_model=ApiResponse)
        async def initialize_system():
            """Initialize RedByteAi system."""
            try:
                await self.device_manager.initialize()
                await self.workflow_engine.start()
                await self.batch_processor.start()

                return ApiResponse(
                    success=True, message="System initialized successfully"
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

        @app.post("/api/system/shutdown", response_model=ApiResponse)
        async def shutdown_system():
            """Shutdown RedByteAi system."""
            try:
                await self.batch_processor.stop()
                await self.workflow_engine.stop()
                await self.device_manager.shutdown()

                return ApiResponse(success=True, message="System shutdown successfully")
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

        # Configuration validation routes
        @app.post("/api/config/validate", response_model=ApiResponse)
        async def validate_config(request: ConfigValidationRequest):
            """
            Validate configuration against RedByteAi system requirements.
            
            This endpoint provides comprehensive validation of configuration files,
            including schema validation, device connectivity checks, and compatibility
            verification with the current system version.
            """
            try:
                return await self._validate_configuration(
                    request.config,
                    request.validate_devices,
                    request.validate_connectivity
                )
            except Exception as e:
                self.logger.error(f"Configuration validation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        @app.post("/api/config/validate/file", response_model=ApiResponse)
        async def validate_config_file(
            file: UploadFile = File(...),
            validate_devices: bool = True,
            validate_connectivity: bool = False
        ):
            """
            Validate configuration file upload.
            
            Accepts YAML or JSON configuration files and performs the same
            validation as the JSON endpoint.
            """
            try:
                # Read and parse the uploaded file
                content = await file.read()

                if file.filename and (file.filename.endswith('.yaml') or file.filename.endswith('.yml')):
                    import yaml
                    try:
                        config_data = yaml.safe_load(content.decode('utf-8'))
                    except yaml.YAMLError as e:
                        raise HTTPException(
                            status_code=400,
                            detail=f"Invalid YAML format: {str(e)}"
                        )
                elif file.filename and file.filename.endswith('.json'):
                    try:
                        config_data = json.loads(content.decode('utf-8'))
                    except json.JSONDecodeError as e:
                        raise HTTPException(
                            status_code=400,
                            detail=f"Invalid JSON format: {str(e)}"
                        )
                else:
                    # Try YAML first, then JSON
                    try:
                        import yaml
                        config_data = yaml.safe_load(content.decode('utf-8'))
                    except yaml.YAMLError:
                        try:
                            config_data = json.loads(content.decode('utf-8'))
                        except json.JSONDecodeError:
                            raise HTTPException(
                                status_code=400,
                                detail="File must be valid YAML or JSON format"
                            )

                # Ensure config_data is a dictionary
                if not isinstance(config_data, dict):
                    raise HTTPException(
                        status_code=400,
                        detail="Configuration must be a JSON object/YAML mapping"
                    )

                return await self._validate_configuration(
                    config_data,
                    validate_devices,
                    validate_connectivity
                )
            except HTTPException:
                raise
            except Exception as e:
                self.logger.error(f"File validation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        @app.get("/api/config/schema", response_model=ApiResponse)
        async def get_config_schema():
            """
            Get the configuration schema for RedByteAi systems.
            
            Returns a JSON schema that describes the expected structure
            and validation rules for configuration files.
            """
            try:
                schema = {
                    "type": "object",
                    "properties": {
                        "system": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "logging": {
                                    "type": "object",
                                    "properties": {
                                        "level": {"type": "string", "enum": ["DEBUG", "INFO", "WARNING", "ERROR"]},
                                        "console_output": {"type": "boolean"},
                                        "file_output": {"type": "boolean"},
                                        "log_directory": {"type": "string"}
                                    }
                                }
                            }
                        },
                        "cameras": {
                            "oneOf": [
                                {
                                    "type": "object",
                                    "patternProperties": {
                                        "^[a-zA-Z0-9_-]+$": {
                                            "type": "object",
                                            "properties": {
                                                "type": {"type": "string", "enum": ["axis", "onvif", "demo", "allied_vision"]},
                                                "connection_params": {"type": "object"},
                                                "auto_connect": {"type": "boolean"}
                                            },
                                            "required": ["type"]
                                        }
                                    }
                                },
                                {
                                    "type": "array",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "id": {"type": "string"},
                                            "type": {"type": "string", "enum": ["axis", "onvif", "demo", "allied_vision"]},
                                            "connection_params": {"type": "object"},
                                            "auto_connect": {"type": "boolean"}
                                        },
                                        "required": ["id", "type"]
                                    }
                                }
                            ]
                        },
                        "turntable": {
                            "type": "object",
                            "properties": {
                                "port": {"type": "string"},
                                "baudrate": {"type": "integer"},
                                "timeout": {"type": "number"}
                            },
                            "required": ["port"]
                        },
                        "synchronization": {
                            "type": "object",
                            "properties": {
                                "method": {"type": "string", "enum": ["ntp", "system"]},
                                "ntp_servers": {"type": "array", "items": {"type": "string"}},
                                "sync_interval": {"type": "integer"},
                                "tolerance_ms": {"type": "integer"}
                            }
                        },
                        "workflows": {
                            "type": "object",
                            "properties": {
                                "default_output_directory": {"type": "string"},
                                "image_format": {"type": "string", "enum": ["jpeg", "png", "tiff"]},
                                "image_quality": {"type": "integer", "minimum": 1, "maximum": 100}
                            }
                        }
                    }
                }

                return ApiResponse(
                    success=True,
                    message="Configuration schema retrieved",
                    data=schema
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

        # Device management routes
        @app.get("/api/devices", response_model=ApiResponse)
        async def list_devices():
            """List all devices."""
            try:
                devices = []
                for device_id in self.device_manager.list_devices():
                    info = self.device_manager.get_device_info(device_id)
                    devices.append(
                        DeviceInfo(
                            device_id=device_id,
                            device_type=info.device_type.value,
                            status=info.status.value,
                            last_seen=info.last_seen,
                            error_message=info.error_message,
                            metadata=info.metadata,
                        )
                    )

                return ApiResponse(
                    success=True,
                    message=f"Retrieved {len(devices)} devices",
                    data=devices,
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

        @app.get("/api/devices/{device_id}", response_model=ApiResponse)
        async def get_device(device_id: str):
            """Get specific device information."""
            try:
                info = self.device_manager.get_device_info(device_id)
                if not info:
                    raise HTTPException(
                        status_code=404, detail=f"Device {device_id} not found"
                    )

                device_info = DeviceInfo(
                    device_id=device_id,
                    device_type=info.device_type.value,
                    status=info.status.value,
                    last_seen=info.last_seen,
                    error_message=info.error_message,
                    metadata=info.metadata,
                )

                return ApiResponse(
                    success=True,
                    message=f"Device {device_id} information",
                    data=device_info.model_dump(),
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

        @app.post("/api/devices/cameras", response_model=ApiResponse)
        async def add_camera(config: CameraConfig):
            """Add a new camera."""
            try:
                await self.device_manager.add_camera(
                    config.camera_id,
                    config.camera_type,
                    config.connection_params,
                    config.auto_connect,
                )

                return ApiResponse(
                    success=True,
                    message=f"Camera {config.camera_id} added successfully",
                )
            except Exception as e:
                raise HTTPException(status_code=400, detail=str(e))

        @app.post("/api/devices/turntables", response_model=ApiResponse)
        async def add_turntable(config: TurntableConfig):
            """Add a new turntable."""
            try:
                await self.device_manager.add_turntable(
                    config.turntable_id, config.connection_params, config.auto_connect
                )

                return ApiResponse(
                    success=True,
                    message=f"Turntable {config.turntable_id} added successfully",
                )
            except Exception as e:
                raise HTTPException(status_code=400, detail=str(e))

        @app.post("/api/devices/{device_id}/connect", response_model=ApiResponse)
        async def connect_device(device_id: str):
            """Connect to a device."""
            try:
                success = await self.device_manager.connect_device(device_id)
                if success:
                    return ApiResponse(
                        success=True,
                        message=f"Device {device_id} connected successfully",
                    )
                else:
                    raise HTTPException(
                        status_code=400, detail=f"Failed to connect to {device_id}"
                    )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

        @app.post("/api/devices/{device_id}/disconnect", response_model=ApiResponse)
        async def disconnect_device(device_id: str):
            """Disconnect from a device."""
            try:
                await self.device_manager.disconnect_device(device_id)
                return ApiResponse(
                    success=True,
                    message=f"Device {device_id} disconnected successfully",
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

        # Capture operations routes
        @app.post("/api/capture/single/{camera_id}", response_model=ApiResponse)
        async def capture_single(camera_id: str, save_to_file: bool = True):
            """Capture single image from camera."""
            try:
                result = await self.capture_ops.capture_single(
                    camera_id, save_to_file=save_to_file
                )

                return ApiResponse(
                    success=result.success,
                    message=f"Capture from {camera_id}: {'success' if result.success else 'failed'}",
                    data={
                        "camera_id": result.camera_id,
                        "timestamp": result.timestamp,
                        "file_path": str(result.file_path)
                        if result.file_path
                        else None,
                        "image_size": len(result.image_data)
                        if result.image_data
                        else None,
                        "error": result.error,
                    },
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

        @app.post("/api/capture/synchronized", response_model=ApiResponse)
        async def capture_synchronized(request: CaptureRequest):
            """Capture synchronized images from multiple cameras."""
            try:
                settings = (
                    CaptureSettings(**request.settings) if request.settings else None
                )

                result = await self.capture_ops.capture_synchronized(
                    camera_ids=request.camera_ids,
                    settings=settings,
                    save_to_files=request.save_to_files,
                    capture_id=request.capture_id,
                )

                return ApiResponse(
                    success=len(result.successful_cameras) > 0,
                    message=f"Synchronized capture: {len(result.successful_cameras)}/{len(request.camera_ids)} successful",
                    data={
                        "capture_id": result.capture_id,
                        "timestamp": result.timestamp,
                        "successful_cameras": result.successful_cameras,
                        "failed_cameras": result.failed_cameras,
                        "sync_offset_ms": result.sync_offset_ms,
                        "total_time_ms": result.total_time_ms,
                    },
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

        # Motion control routes
        @app.post("/api/motion/home/{turntable_id}", response_model=ApiResponse)
        async def home_turntable(turntable_id: str):
            """Home a turntable."""
            try:
                success = await self.motion_ctrl.home_turntable(turntable_id)

                return ApiResponse(
                    success=success,
                    message=f"Turntable {turntable_id} homing: {'success' if success else 'failed'}",
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

        @app.post("/api/motion/move", response_model=ApiResponse)
        async def move_turntable(request: MotionRequest):
            """Move turntable to specific angle."""
            try:
                from ..logic.motion_control import RotationDirection

                direction_map = {
                    "cw": RotationDirection.CLOCKWISE,
                    "ccw": RotationDirection.COUNTER_CLOCKWISE,
                    "shortest": RotationDirection.SHORTEST,
                }
                direction = direction_map.get(
                    request.direction.lower(), RotationDirection.SHORTEST
                )

                success = await self.motion_ctrl.move_to_angle(
                    request.turntable_id,
                    request.angle_degrees,
                    request.speed_rpm,
                    direction,
                )

                return ApiResponse(
                    success=success,
                    message=f"Turntable {request.turntable_id} move to {request.angle_degrees}°: {'success' if success else 'failed'}",
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

        @app.get("/api/motion/status/{turntable_id}", response_model=ApiResponse)
        async def get_motion_status(turntable_id: str):
            """Get turntable motion status."""
            try:
                status = {
                    "current_position": self.motion_ctrl.get_current_position(
                        turntable_id
                    ),
                    "target_position": self.motion_ctrl.get_target_position(
                        turntable_id
                    ),
                    "is_homed": self.motion_ctrl.is_homed(turntable_id),
                }

                return ApiResponse(
                    success=True,
                    message=f"Motion status for {turntable_id}",
                    data=status,
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

        # Workflow routes
        @app.get("/api/workflows/templates", response_model=ApiResponse)
        async def list_workflow_templates():
            """List available workflow templates."""
            try:
                templates = self.template_registry.list_templates()
                template_data = []

                for template in templates:
                    template_data.append(
                        {
                            "template_id": template.template_id,
                            "name": template.name,
                            "description": template.description,
                            "category": template.category,
                            "version": template.version,
                            "parameters": {
                                name: {
                                    "type": param.parameter_type,
                                    "description": param.description,
                                    "default": param.default_value,
                                    "required": param.required,
                                }
                                for name, param in template.parameters.items()
                            },
                        }
                    )

                return ApiResponse(
                    success=True,
                    message=f"Retrieved {len(templates)} workflow templates",
                    data=template_data,
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

        @app.post("/api/workflows/create", response_model=ApiResponse)
        async def create_workflow_from_template(request: TemplateWorkflowRequest):
            """Create workflow from template."""
            try:
                workflow = self.template_registry.create_workflow_from_template(
                    request.template_id, request.parameters, request.workflow_id
                )

                self.workflow_engine.register_workflow(workflow)

                return ApiResponse(
                    success=True,
                    message=f"Workflow {workflow.workflow_id} created from template {request.template_id}",
                    data={
                        "workflow_id": workflow.workflow_id,
                        "name": workflow.name,
                        "description": workflow.description,
                        "steps": len(workflow.steps),
                    },
                )
            except Exception as e:
                raise HTTPException(status_code=400, detail=str(e))

        @app.post("/api/workflows/execute", response_model=ApiResponse)
        async def execute_workflow(request: WorkflowRequest):
            """Execute a workflow."""
            try:
                execution_id = await self.workflow_engine.execute_workflow(
                    request.workflow_id, request.context, request.execution_id
                )

                return ApiResponse(
                    success=True,
                    message=f"Workflow {request.workflow_id} execution started",
                    data={
                        "execution_id": execution_id,
                        "workflow_id": request.workflow_id,
                    },
                )
            except Exception as e:
                raise HTTPException(status_code=400, detail=str(e))

        @app.get("/api/workflows/executions/{execution_id}", response_model=ApiResponse)
        async def get_workflow_execution(execution_id: str):
            """Get workflow execution status."""
            try:
                execution = self.workflow_engine.get_execution_status(execution_id)
                if not execution:
                    raise HTTPException(
                        status_code=404, detail=f"Execution {execution_id} not found"
                    )

                return ApiResponse(
                    success=True,
                    message=f"Execution {execution_id} status",
                    data={
                        "execution_id": execution.execution_id,
                        "workflow_id": execution.workflow_def.workflow_id,
                        "status": execution.status.value,
                        "start_time": execution.start_time,
                        "end_time": execution.end_time,
                        "current_step": execution.current_step,
                        "completed_steps": execution.completed_steps,
                        "failed_steps": execution.failed_steps,
                        "results": execution.results,
                    },
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

        @app.post(
            "/api/workflows/executions/{execution_id}/cancel",
            response_model=ApiResponse,
        )
        async def cancel_workflow_execution(execution_id: str):
            """Cancel a workflow execution."""
            try:
                success = await self.workflow_engine.cancel_workflow(execution_id)

                return ApiResponse(
                    success=success,
                    message=f"Workflow execution {execution_id}: {'cancelled' if success else 'not found or already completed'}",
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

        # Batch processing routes
        @app.post("/api/batch/submit", response_model=ApiResponse)
        async def submit_batch_job(request: BatchJobRequest):
            """Submit a batch job."""
            try:
                priority = JobPriority[request.priority.upper()]

                job_id = await self.batch_processor.submit_template_job(
                    template_id=request.template_id,
                    parameters=request.parameters,
                    job_name=request.job_name,
                    priority=priority,
                    scheduled_time=request.scheduled_time,
                    max_retries=request.max_retries,
                )

                return ApiResponse(
                    success=True,
                    message=f"Batch job {job_id} submitted successfully",
                    data={"job_id": job_id},
                )
            except Exception as e:
                raise HTTPException(status_code=400, detail=str(e))

        @app.get("/api/batch/jobs", response_model=ApiResponse)
        async def list_batch_jobs():
            """List all batch jobs."""
            try:
                jobs = self.batch_processor.list_jobs()
                job_data = []

                for job in jobs:
                    job_data.append(
                        {
                            "job_id": job.job_id,
                            "job_name": job.job_name,
                            "status": job.status.value,
                            "priority": job.priority.value,
                            "created_time": job.created_time,
                            "start_time": job.start_time,
                            "end_time": job.end_time,
                            "retry_count": job.retry_count,
                            "max_retries": job.max_retries,
                        }
                    )

                return ApiResponse(
                    success=True,
                    message=f"Retrieved {len(jobs)} batch jobs",
                    data=job_data,
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

        @app.get("/api/batch/status", response_model=ApiResponse)
        async def get_batch_status():
            """Get batch processor status."""
            try:
                status = self.batch_processor.get_queue_status()

                return ApiResponse(
                    success=True, message="Batch processor status", data=status
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

        # WebSocket for real-time updates
        @app.websocket("/ws")
        async def websocket_endpoint(websocket: WebSocket):
            """WebSocket endpoint for real-time updates."""
            await websocket.accept()
            self._websocket_connections.append(websocket)

            try:
                while True:
                    # Send periodic status updates
                    status_data = {
                        "type": "status_update",
                        "timestamp": time.time(),
                        "devices_connected": len(
                            [
                                d
                                for d in self.device_manager.list_devices()
                                if self.device_manager.get_device_info(d).status
                                == DeviceStatus.CONNECTED
                            ]
                        ),
                        "active_workflows": len(
                            self.workflow_engine.get_running_executions()
                        ),
                        "queue_size": self.batch_processor.get_queue_status().get(
                            "queue_size", 0
                        ),
                    }

                    await websocket.send_text(json.dumps(status_data))
                    await asyncio.sleep(5)  # Update every 5 seconds

            except WebSocketDisconnect:
                self._websocket_connections.remove(websocket)

    async def _validate_configuration(
        self, config_data: Dict[str, Any], validate_devices: bool = True, validate_connectivity: bool = False
    ) -> ApiResponse:
        """
        Comprehensive configuration validation helper method.
        
        Args:
            config_data: Configuration dictionary to validate
            validate_devices: Whether to validate device configurations
            validate_connectivity: Whether to test device connectivity
            
        Returns:
            ApiResponse with validation results
        """
        errors = []
        warnings = []
        summary = {}

        try:
            # Create a temporary ConfigLoader to validate the configuration
            temp_loader = ConfigLoader()
            temp_loader._config = config_data
            temp_loader._loaded = True

            # Basic schema validation using the ConfigLoader's validation
            try:
                temp_loader._validate_config()
                summary["schema_validation"] = "passed"
            except ConfigurationError as e:
                errors.append(ValidationError(
                    field="schema",
                    message=str(e),
                    severity="error"
                ))
                summary["schema_validation"] = "failed"

            # Validate system configuration
            system_config = config_data.get("system", {})
            if system_config:
                logging_config = system_config.get("logging", {})
                if "level" in logging_config:
                    valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR"]
                    if logging_config["level"] not in valid_levels:
                        errors.append(ValidationError(
                            field="system.logging.level",
                            message=f"Invalid logging level. Must be one of: {valid_levels}",
                            severity="error"
                        ))
                summary["system_validation"] = "passed" if not any(e.field.startswith("system") for e in errors) else "failed"

            # Validate camera configurations
            cameras_config = config_data.get("cameras", {})
            camera_count = 0
            if cameras_config:
                if isinstance(cameras_config, list):
                    camera_count = len(cameras_config)
                    for i, camera in enumerate(cameras_config):
                        self._validate_camera_config(camera, f"cameras[{i}]", errors, warnings)
                elif isinstance(cameras_config, dict):
                    camera_count = len(cameras_config)
                    for camera_id, camera_config in cameras_config.items():
                        self._validate_camera_config(camera_config, f"cameras.{camera_id}", errors, warnings)

                summary["camera_count"] = camera_count
                summary["camera_validation"] = "passed" if not any(e.field.startswith("cameras") for e in errors) else "failed"
            else:
                warnings.append(ValidationError(
                    field="cameras",
                    message="No cameras configured",
                    severity="warning"
                ))
                summary["camera_count"] = 0
                summary["camera_validation"] = "warning"

            # Validate turntable configuration
            turntable_config = config_data.get("turntable")
            if turntable_config:
                if not isinstance(turntable_config, dict):
                    errors.append(ValidationError(
                        field="turntable",
                        message="Turntable configuration must be an object",
                        severity="error"
                    ))
                else:
                    if "port" not in turntable_config:
                        errors.append(ValidationError(
                            field="turntable.port",
                            message="Turntable configuration missing required 'port' field",
                            severity="error"
                        ))
                    if validate_connectivity and "port" in turntable_config:
                        # Basic port validation
                        port = turntable_config["port"]
                        if not isinstance(port, str) or not port.strip():
                            errors.append(ValidationError(
                                field="turntable.port",
                                message="Turntable port must be a non-empty string",
                                severity="error"
                            ))
                summary["turntable_validation"] = "passed" if not any(e.field.startswith("turntable") for e in errors) else "failed"
            else:
                summary["turntable_validation"] = "not_configured"

            # Validate synchronization configuration
            sync_config = config_data.get("synchronization", {})
            if sync_config:
                if "method" in sync_config:
                    valid_methods = ["ntp", "system"]
                    if sync_config["method"] not in valid_methods:
                        errors.append(ValidationError(
                            field="synchronization.method",
                            message=f"Invalid synchronization method. Must be one of: {valid_methods}",
                            severity="error"
                        ))
                if "tolerance_ms" in sync_config:
                    tolerance = sync_config["tolerance_ms"]
                    if not isinstance(tolerance, (int, float)) or tolerance < 0:
                        errors.append(ValidationError(
                            field="synchronization.tolerance_ms",
                            message="Tolerance must be a non-negative number",
                            severity="error"
                        ))
                summary["synchronization_validation"] = "passed" if not any(e.field.startswith("synchronization") for e in errors) else "failed"

            # Validate workflow configuration
            workflow_config = config_data.get("workflows", {})
            if workflow_config:
                if "image_format" in workflow_config:
                    valid_formats = ["jpeg", "png", "tiff"]
                    if workflow_config["image_format"] not in valid_formats:
                        errors.append(ValidationError(
                            field="workflows.image_format",
                            message=f"Invalid image format. Must be one of: {valid_formats}",
                            severity="error"
                        ))
                if "image_quality" in workflow_config:
                    quality = workflow_config["image_quality"]
                    if not isinstance(quality, int) or quality < 1 or quality > 100:
                        errors.append(ValidationError(
                            field="workflows.image_quality",
                            message="Image quality must be an integer between 1 and 100",
                            severity="error"
                        ))
                summary["workflow_validation"] = "passed" if not any(e.field.startswith("workflows") for e in errors) else "failed"

            # Device connectivity validation (if requested)
            if validate_connectivity and validate_devices:
                await self._validate_device_connectivity(config_data, errors, warnings, summary)

            # Determine overall validation result
            is_valid = len(errors) == 0
            summary["total_errors"] = len(errors)
            summary["total_warnings"] = len(warnings)
            summary["overall_status"] = "valid" if is_valid else "invalid"

            # Prepare response
            validation_response = ConfigValidationResponse(
                valid=is_valid,
                errors=errors,
                warnings=warnings,
                summary=summary
            )

            return ApiResponse(
                success=True,
                message=f"Configuration validation complete: {'valid' if is_valid else 'invalid'}",
                data=validation_response.model_dump()
            )

        except Exception as e:
            self.logger.error(f"Validation error: {e}")
            return ApiResponse(
                success=False,
                message=f"Validation failed with error: {str(e)}",
                data=ConfigValidationResponse(
                    valid=False,
                    errors=[ValidationError(
                        field="validation",
                        message=f"Internal validation error: {str(e)}",
                        severity="error"
                    )],
                    summary={"validation_error": True}
                ).model_dump()
            )

    def _validate_camera_config(
        self, camera_config: Dict[str, Any], field_prefix: str, errors: List[ValidationError], warnings: List[ValidationError]
    ) -> None:
        """Validate individual camera configuration."""
        if not isinstance(camera_config, dict):
            errors.append(ValidationError(
                field=field_prefix,
                message="Camera configuration must be an object",
                severity="error"
            ))
            return

        # Check required fields
        if "type" not in camera_config:
            errors.append(ValidationError(
                field=f"{field_prefix}.type",
                message="Camera configuration missing required 'type' field",
                severity="error"
            ))
        else:
            valid_types = ["axis", "onvif", "demo", "allied_vision"]
            if camera_config["type"] not in valid_types:
                errors.append(ValidationError(
                    field=f"{field_prefix}.type",
                    message=f"Invalid camera type. Must be one of: {valid_types}",
                    severity="error"
                ))

        # Check connection parameters
        if "connection_params" in camera_config:
            conn_params = camera_config["connection_params"]
            if not isinstance(conn_params, dict):
                errors.append(ValidationError(
                    field=f"{field_prefix}.connection_params",
                    message="Connection parameters must be an object",
                    severity="error"
                ))
            elif camera_config.get("type") in ["axis", "onvif"]:
                # Validate network camera parameters
                if "ip_address" not in conn_params and "hostname" not in conn_params:
                    warnings.append(ValidationError(
                        field=f"{field_prefix}.connection_params",
                        message="Network cameras should specify ip_address or hostname",
                        severity="warning"
                    ))

    async def _validate_device_connectivity(
        self, config_data: Dict[str, Any], errors: List[ValidationError], warnings: List[ValidationError], summary: Dict[str, Any]
    ) -> None:
        """Validate device connectivity (basic checks without actual connection attempts)."""
        # This is a placeholder for more sophisticated connectivity validation
        # In a production system, you might want to:
        # 1. Ping network devices
        # 2. Check port availability
        # 3. Validate credentials
        # 4. Test basic communication

        connectivity_summary = {
            "camera_connectivity": "not_tested",
            "turntable_connectivity": "not_tested"
        }

        # For now, just log that connectivity validation was requested
        self.logger.info("Connectivity validation requested but not implemented in this version")
        warnings.append(ValidationError(
            field="connectivity",
            message="Connectivity validation is not fully implemented in this version",
            severity="warning"
        ))

        summary.update(connectivity_summary)

    async def start(self) -> None:
        """Start the API server and initialize RedByteAi system."""
        self.logger.info(f"Starting RedByteAi API server on {self.host}:{self.port}")

        # Initialize system components
        await self.device_manager.initialize()
        await self.workflow_engine.start()
        await self.batch_processor.start()

        # Register custom workflow handlers
        await self._register_workflow_handlers()

        self.logger.info("RedByteAi API server ready")

    async def stop(self) -> None:
        """Stop the API server and shutdown RedByteAi system."""
        self.logger.info("Stopping RedByteAi API server")

        # Close WebSocket connections
        for ws in self._websocket_connections:
            await ws.close()

        # Shutdown system components
        await self.batch_processor.stop()
        await self.workflow_engine.stop()
        await self.device_manager.shutdown()

        self.logger.info("RedByteAi API server stopped")

    async def _register_workflow_handlers(self) -> None:
        """Register step handlers for workflow execution."""

        # Initialize step handler
        async def initialize_handler(execution, step, device_manager):
            return {"initialized": True, "timestamp": time.time()}

        # Capture step handler
        async def capture_handler(execution, step, device_manager):
            camera_ids = step.parameters.get("camera_ids", [])
            settings_dict = step.parameters.get("capture_settings", {})

            if camera_ids:
                settings = CaptureSettings(**settings_dict) if settings_dict else None
                result = await self.capture_ops.capture_synchronized(
                    camera_ids, settings, save_to_files=True
                )
                return {
                    "capture_id": result.capture_id,
                    "successful_cameras": result.successful_cameras,
                    "failed_cameras": result.failed_cameras,
                }
            return {"skipped": "no_cameras"}

        # Motion step handlers
        async def motion_home_handler(execution, step, device_manager):
            turntable_id = step.parameters.get("turntable_id")
            if turntable_id:
                success = await self.motion_ctrl.home_turntable(turntable_id)
                return {"homing_success": success}
            return {"skipped": "no_turntable"}

        async def motion_move_handler(execution, step, device_manager):
            turntable_id = step.parameters.get("turntable_id")
            angle = step.parameters.get("angle_degrees", 0.0)
            speed = step.parameters.get("speed_rpm", 5.0)

            if turntable_id:
                success = await self.motion_ctrl.move_to_angle(
                    turntable_id, angle, speed
                )
                return {"motion_success": success, "target_angle": angle}
            return {"skipped": "no_turntable"}

        # Wait step handler
        async def wait_handler(execution, step, device_manager):
            duration = step.parameters.get("duration_seconds", 1.0)
            await asyncio.sleep(duration)
            return {"waited_seconds": duration}

        # Marker step handler
        async def marker_handler(execution, step, device_manager):
            return {"marker": step.parameters}

        # Register handlers
        self.workflow_engine.register_step_handler("initialize", initialize_handler)
        self.workflow_engine.register_step_handler(
            "synchronized_capture", capture_handler
        )
        self.workflow_engine.register_step_handler("motion_home", motion_home_handler)
        self.workflow_engine.register_step_handler("motion_move", motion_move_handler)
        self.workflow_engine.register_step_handler("wait", wait_handler)
        self.workflow_engine.register_step_handler("marker", marker_handler)

    def run(self) -> None:
        """Run the API server."""
        uvicorn.run(
            self.app,
            host=self.host,
            port=self.port,
            log_level="info" if self.debug else "warning",
        )


# Convenience function for creating and running API server
def create_api_server(
    config_path: Optional[str] = None,
    host: str = "0.0.0.0",
    port: int = 8000,
    debug: bool = False,
) -> RedByteAiAPI:
    """
    Create a new RedByteAiAPI server instance.

    This factory function simplifies the creation of a RedByteAiAPI server
    by automatically loading the configuration.

    Args:
        config_path: Optional path to configuration file.
        host: Host address to bind to.
        port: Port to bind to.
        debug: Enable debug mode.

    Returns:
        An instance of RedByteAiAPI.
    """
    if config_path:
        config_loader = ConfigLoader(config_path)
    else:
        config_loader = ConfigLoader()

    return RedByteAiAPI(config_loader=config_loader, host=host, port=port, debug=debug)


async def run_api_server(
    config_path: Optional[str] = None,
    host: str = "0.0.0.0",
    port: int = 8000,
    debug: bool = False,
) -> None:
    """
    Run PhotoRobot API server.

    Args:
        config_path: Path to configuration file
        host: Host address to bind to
        port: Port to bind to
        debug: Enable debug mode
    """
    api_server = create_api_server(config_path, host, port, debug)

    try:
        await api_server.start()
        api_server.run()
    finally:
        await api_server.stop()
