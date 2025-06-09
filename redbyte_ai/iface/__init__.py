"""
User Interfaces for RedByteAi.

This module provides comprehensive user interface components for RedByteAi
system control and monitoring, including REST API, command-line interface,
web-based dashboard, and real-time monitoring capabilities.

Key components:
- RedByteAiAPI: FastAPI-based REST API server
- RedByteAiCLI: Rich command-line interface using Click
- RedByteAiWebInterface: Web-based control dashboard
- DashboardManager: Real-time monitoring and WebSocket support
"""

from .api import (
    ApiResponse,
    BatchJobRequest,
    CameraConfig,
    CaptureRequest,
    # Pydantic models
    DeviceInfo,
    MotionRequest,
    RedByteAiAPI,
    SystemStatus,
    TemplateWorkflowRequest,
    TurntableConfig,
    WorkflowRequest,
    create_api_server,
    run_api_server,
)
from .cli import RedByteAiCLI, get_cli
from .cli import redbyte_ai as cli_app  # Click command groups (for external extension)
from .dashboard import (
    DashboardManager,
    DashboardUpdate,
    DeviceMetrics,
    RealTimeMonitor,
    # Data models
    SystemMetrics,
    WorkflowMetrics,
)
from .web_interface import (
    RedByteAiWebInterface,
    create_web_interface,
    run_web_interface,
)

__all__ = [
    # API Components
    "RedByteAiAPI",
    "create_api_server",
    "run_api_server",
    "DeviceInfo",
    "CameraConfig",
    "TurntableConfig",
    "CaptureRequest",
    "MotionRequest",
    "WorkflowRequest",
    "TemplateWorkflowRequest",
    "BatchJobRequest",
    "SystemStatus",
    "ApiResponse",
    # CLI Components
    "RedByteAiCLI",
    "get_cli",
    "cli_app",
    # Web Interface Components
    "RedByteAiWebInterface",
    "create_web_interface",
    "run_web_interface",
    # Dashboard Components
    "RealTimeMonitor",
    "DashboardManager",
    "SystemMetrics",
    "DeviceMetrics",
    "WorkflowMetrics",
    "DashboardUpdate",
]
