"""
REST API Interface for PhotoRobot.

This module provides a comprehensive REST API using FastAPI for controlling
PhotoRobot systems, managing devices, executing workflows, and monitoring
system status. Supports both synchronous and asynchronous operations.
"""

import asyncio
import logging
import time
import json
from typing import Dict, Any, List, Optional, Union
from pathlib import Path
import uuid

from fastapi import FastAPI, HTTPException, BackgroundTasks, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import uvicorn

from ..core.device_manager import DeviceManager, DeviceType, DeviceStatus
from ..core.sync_managers import NtpSyncManager, PtpSyncManager, SyncStatus
from ..logic import (
    WorkflowEngine, WorkflowDefinition, WorkflowStep, WorkflowStatus,
    CaptureOperations, CaptureSettings, MotionController,
    WorkflowTemplateRegistry, BatchProcessor, BatchConfiguration,
    JobStatus, JobPriority
)
from ..utils.config_loader import ConfigLoader
from ..utils.exceptions import RedByteAiError, DeviceNotFoundError, WorkflowError, CameraCaptureError, MotionControlError, BatchProcessingError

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
        debug: bool = False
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
            redoc_url="/redoc"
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
                device_count = len(self.device_manager.list_devices())
                connected_count = len([
                    d for d in self.device_manager.list_devices()
                    if self.device_manager.get_device_info(d).status == DeviceStatus.CONNECTED
                ])
                active_workflows = len(self.workflow_engine.get_running_executions())
                queue_status = self.batch_processor.get_queue_status()
                
                status = SystemStatus(
                    system_running=True,
                    devices_connected=connected_count,
                    active_workflows=active_workflows,
                    queue_size=queue_status.get('queue_size', 0),
                    uptime_seconds=time.time() - self.start_time
                )
                
                return ApiResponse(
                    success=True,
                    message="System status retrieved",
                    data=status.dict()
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
                    success=True,
                    message="System initialized successfully"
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
                
                return ApiResponse(
                    success=True,
                    message="System shutdown successfully"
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
                    devices.append(DeviceInfo(
                        device_id=device_id,
                        device_type=info.device_type.value,
                        status=info.status.value,
                        last_seen=info.last_seen,
                        error_message=info.error_message,
                        metadata=info.metadata
                    ))
                
                return ApiResponse(
                    success=True,
                    message=f"Retrieved {len(devices)} devices",
                    data=devices
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))
        
        @app.get("/api/devices/{device_id}", response_model=ApiResponse)
        async def get_device(device_id: str):
            """Get specific device information."""
            try:
                info = self.device_manager.get_device_info(device_id)
                if not info:
                    raise HTTPException(status_code=404, detail=f"Device {device_id} not found")
                
                device_info = DeviceInfo(
                    device_id=device_id,
                    device_type=info.device_type.value,
                    status=info.status.value,
                    last_seen=info.last_seen,
                    error_message=info.error_message,
                    metadata=info.metadata
                )
                
                return ApiResponse(
                    success=True,
                    message=f"Device {device_id} information",
                    data=device_info.dict()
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
                    config.auto_connect
                )
                
                return ApiResponse(
                    success=True,
                    message=f"Camera {config.camera_id} added successfully"
                )
            except Exception as e:
                raise HTTPException(status_code=400, detail=str(e))
        
        @app.post("/api/devices/turntables", response_model=ApiResponse)
        async def add_turntable(config: TurntableConfig):
            """Add a new turntable."""
            try:
                await self.device_manager.add_turntable(
                    config.turntable_id,
                    config.connection_params,
                    config.auto_connect
                )
                
                return ApiResponse(
                    success=True,
                    message=f"Turntable {config.turntable_id} added successfully"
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
                        message=f"Device {device_id} connected successfully"
                    )
                else:
                    raise HTTPException(status_code=400, detail=f"Failed to connect to {device_id}")
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))
        
        @app.post("/api/devices/{device_id}/disconnect", response_model=ApiResponse)
        async def disconnect_device(device_id: str):
            """Disconnect from a device."""
            try:
                await self.device_manager.disconnect_device(device_id)
                return ApiResponse(
                    success=True,
                    message=f"Device {device_id} disconnected successfully"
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
                        "file_path": str(result.file_path) if result.file_path else None,
                        "image_size": len(result.image_data) if result.image_data else None,
                        "error": result.error
                    }
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))
        
        @app.post("/api/capture/synchronized", response_model=ApiResponse)
        async def capture_synchronized(request: CaptureRequest):
            """Capture synchronized images from multiple cameras."""
            try:
                settings = CaptureSettings(**request.settings) if request.settings else None
                
                result = await self.capture_ops.capture_synchronized(
                    camera_ids=request.camera_ids,
                    settings=settings,
                    save_to_files=request.save_to_files,
                    capture_id=request.capture_id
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
                        "total_time_ms": result.total_time_ms
                    }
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
                    message=f"Turntable {turntable_id} homing: {'success' if success else 'failed'}"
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
                    "shortest": RotationDirection.SHORTEST
                }
                direction = direction_map.get(request.direction.lower(), RotationDirection.SHORTEST)
                
                success = await self.motion_ctrl.move_to_angle(
                    request.turntable_id,
                    request.angle_degrees,
                    request.speed_rpm,
                    direction
                )
                
                return ApiResponse(
                    success=success,
                    message=f"Turntable {request.turntable_id} move to {request.angle_degrees}°: {'success' if success else 'failed'}"
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))
        
        @app.get("/api/motion/status/{turntable_id}", response_model=ApiResponse)
        async def get_motion_status(turntable_id: str):
            """Get turntable motion status."""
            try:
                status = {
                    "current_position": self.motion_ctrl.get_current_position(turntable_id),
                    "target_position": self.motion_ctrl.get_target_position(turntable_id),
                    "is_homed": self.motion_ctrl.is_homed(turntable_id)
                }
                
                return ApiResponse(
                    success=True,
                    message=f"Motion status for {turntable_id}",
                    data=status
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
                    template_data.append({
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
                                "required": param.required
                            }
                            for name, param in template.parameters.items()
                        }
                    })
                
                return ApiResponse(
                    success=True,
                    message=f"Retrieved {len(templates)} workflow templates",
                    data=template_data
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))
        
        @app.post("/api/workflows/create", response_model=ApiResponse)
        async def create_workflow_from_template(request: TemplateWorkflowRequest):
            """Create workflow from template."""
            try:
                workflow = self.template_registry.create_workflow_from_template(
                    request.template_id,
                    request.parameters,
                    request.workflow_id
                )
                
                self.workflow_engine.register_workflow(workflow)
                
                return ApiResponse(
                    success=True,
                    message=f"Workflow {workflow.workflow_id} created from template {request.template_id}",
                    data={
                        "workflow_id": workflow.workflow_id,
                        "name": workflow.name,
                        "description": workflow.description,
                        "steps": len(workflow.steps)
                    }
                )
            except Exception as e:
                raise HTTPException(status_code=400, detail=str(e))
        
        @app.post("/api/workflows/execute", response_model=ApiResponse)
        async def execute_workflow(request: WorkflowRequest):
            """Execute a workflow."""
            try:
                execution_id = await self.workflow_engine.execute_workflow(
                    request.workflow_id,
                    request.context,
                    request.execution_id
                )
                
                return ApiResponse(
                    success=True,
                    message=f"Workflow {request.workflow_id} execution started",
                    data={
                        "execution_id": execution_id,
                        "workflow_id": request.workflow_id
                    }
                )
            except Exception as e:
                raise HTTPException(status_code=400, detail=str(e))
        
        @app.get("/api/workflows/executions/{execution_id}", response_model=ApiResponse)
        async def get_workflow_execution(execution_id: str):
            """Get workflow execution status."""
            try:
                execution = self.workflow_engine.get_execution_status(execution_id)
                if not execution:
                    raise HTTPException(status_code=404, detail=f"Execution {execution_id} not found")
                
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
                        "results": execution.results
                    }
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))
        
        @app.post("/api/workflows/executions/{execution_id}/cancel", response_model=ApiResponse)
        async def cancel_workflow_execution(execution_id: str):
            """Cancel a workflow execution."""
            try:
                success = await self.workflow_engine.cancel_workflow(execution_id)
                
                return ApiResponse(
                    success=success,
                    message=f"Workflow execution {execution_id}: {'cancelled' if success else 'not found or already completed'}"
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
                    max_retries=request.max_retries
                )
                
                return ApiResponse(
                    success=True,
                    message=f"Batch job {job_id} submitted successfully",
                    data={"job_id": job_id}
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
                    job_data.append({
                        "job_id": job.job_id,
                        "job_name": job.job_name,
                        "status": job.status.value,
                        "priority": job.priority.value,
                        "created_time": job.created_time,
                        "start_time": job.start_time,
                        "end_time": job.end_time,
                        "retry_count": job.retry_count,
                        "max_retries": job.max_retries
                    })
                
                return ApiResponse(
                    success=True,
                    message=f"Retrieved {len(jobs)} batch jobs",
                    data=job_data
                )
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))
        
        @app.get("/api/batch/status", response_model=ApiResponse)
        async def get_batch_status():
            """Get batch processor status."""
            try:
                status = self.batch_processor.get_queue_status()
                
                return ApiResponse(
                    success=True,
                    message="Batch processor status",
                    data=status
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
                        "devices_connected": len([
                            d for d in self.device_manager.list_devices()
                            if self.device_manager.get_device_info(d).status == DeviceStatus.CONNECTED
                        ]),
                        "active_workflows": len(self.workflow_engine.get_running_executions()),
                        "queue_size": self.batch_processor.get_queue_status().get('queue_size', 0)
                    }
                    
                    await websocket.send_text(json.dumps(status_data))
                    await asyncio.sleep(5)  # Update every 5 seconds
                    
            except WebSocketDisconnect:
                self._websocket_connections.remove(websocket)
    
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
            camera_ids = step.parameters.get('camera_ids', [])
            settings_dict = step.parameters.get('capture_settings', {})
            
            if camera_ids:
                settings = CaptureSettings(**settings_dict) if settings_dict else None
                result = await self.capture_ops.capture_synchronized(
                    camera_ids, settings, save_to_files=True
                )
                return {
                    "capture_id": result.capture_id,
                    "successful_cameras": result.successful_cameras,
                    "failed_cameras": result.failed_cameras
                }
            return {"skipped": "no_cameras"}
        
        # Motion step handlers
        async def motion_home_handler(execution, step, device_manager):
            turntable_id = step.parameters.get('turntable_id')
            if turntable_id:
                success = await self.motion_ctrl.home_turntable(turntable_id)
                return {"homing_success": success}
            return {"skipped": "no_turntable"}
        
        async def motion_move_handler(execution, step, device_manager):
            turntable_id = step.parameters.get('turntable_id')
            angle = step.parameters.get('angle_degrees', 0.0)
            speed = step.parameters.get('speed_rpm', 5.0)
            
            if turntable_id:
                success = await self.motion_ctrl.move_to_angle(turntable_id, angle, speed)
                return {"motion_success": success, "target_angle": angle}
            return {"skipped": "no_turntable"}
        
        # Wait step handler
        async def wait_handler(execution, step, device_manager):
            duration = step.parameters.get('duration_seconds', 1.0)
            await asyncio.sleep(duration)
            return {"waited_seconds": duration}
        
        # Marker step handler
        async def marker_handler(execution, step, device_manager):
            return {"marker": step.parameters}
        
        # Register handlers
        self.workflow_engine.register_step_handler("initialize", initialize_handler)
        self.workflow_engine.register_step_handler("synchronized_capture", capture_handler)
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
            log_level="info" if self.debug else "warning"
        )

# Convenience function for creating and running API server
def create_api_server(
    config_path: Optional[str] = None,
    host: str = "0.0.0.0",
    port: int = 8000,
    debug: bool = False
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
    
    return RedByteAiAPI(
        config_loader=config_loader,
        host=host,
        port=port,
        debug=debug
    )

async def run_api_server(
    config_path: Optional[str] = None,
    host: str = "0.0.0.0",
    port: int = 8000,
    debug: bool = False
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