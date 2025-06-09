"""
Web-based Control Interface for RedByteAi.

This module provides a web-based control interface using FastAPI's template
rendering and static files, offering an interactive HTML dashboard for
RedByteAi system control and monitoring.
"""

import logging
from pathlib import Path
from typing import Optional

from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from jinja2 import BaseLoader, Environment

from ..utils.config_loader import ConfigLoader
from .api import RedByteAiAPI

logger = logging.getLogger(__name__)


class RedByteAiWebInterface:
    """
    RedByteAi Web-based Control Interface.

    Provides an interactive web dashboard for RedByteAi system control,
    monitoring, and configuration management.
    """

    def __init__(
        self,
        config_loader: ConfigLoader,
        host: str = "0.0.0.0",
        port: int = 8000,
        debug: bool = False,
    ):
        """
        Initialize RedByteAi Web Interface.

        Args:
            config_loader: Configuration loader instance
            host: Host address to bind to
            port: Port to bind to
            debug: Enable debug mode
        """
        self.logger = logging.getLogger(f"{__name__}.RedByteAiWebInterface")
        self.config_loader = config_loader
        self.host = host
        self.port = port
        self.debug = debug

        # Create API instance
        self.api = RedByteAiAPI(config_loader, host, port, debug)

        # Setup web interface
        self._setup_web_interface()

    def _setup_web_interface(self) -> None:
        """Setup web interface routes and templates."""
        app = self.api.app

        # Setup templates
        template_dir = Path(__file__).parent / "templates"
        if template_dir.exists():
            templates = Jinja2Templates(directory=str(template_dir))
        else:
            # Create in-memory templates if directory doesn't exist
            templates = self._create_inline_templates()

        # Web interface routes
        @app.get("/dashboard", response_class=HTMLResponse)
        async def dashboard(request: Request):
            """Main dashboard page."""
            return templates.TemplateResponse(
                "dashboard.html",
                {
                    "request": request,
                    "title": "RedByteAi Dashboard",
                    "api_base": f"http://{self.host}:{self.port}/api",
                },
            )

        @app.get("/devices", response_class=HTMLResponse)
        async def devices_page(request: Request):
            """Device management page."""
            return templates.TemplateResponse(
                "devices.html",
                {
                    "request": request,
                    "title": "Device Management",
                    "api_base": f"http://{self.host}:{self.port}/api",
                },
            )

        @app.get("/capture", response_class=HTMLResponse)
        async def capture_page(request: Request):
            """Capture operations page."""
            return templates.TemplateResponse(
                "capture.html",
                {
                    "request": request,
                    "title": "Capture Operations",
                    "api_base": f"http://{self.host}:{self.port}/api",
                },
            )

        @app.get("/workflows", response_class=HTMLResponse)
        async def workflows_page(request: Request):
            """Workflow management page."""
            return templates.TemplateResponse(
                "workflows.html",
                {
                    "request": request,
                    "title": "Workflow Management",
                    "api_base": f"http://{self.host}:{self.port}/api",
                },
            )

        @app.get("/batch", response_class=HTMLResponse)
        async def batch_page(request: Request):
            """Batch processing page."""
            return templates.TemplateResponse(
                "batch.html",
                {
                    "request": request,
                    "title": "Batch Processing",
                    "api_base": f"http://{self.host}:{self.port}/api",
                },
            )

        @app.get("/config", response_class=HTMLResponse)
        async def config_page(request: Request):
            """Configuration management page."""
            return templates.TemplateResponse(
                "config.html",
                {
                    "request": request,
                    "title": "Configuration",
                    "api_base": f"http://{self.host}:{self.port}/api",
                },
            )

    def _create_inline_templates(self) -> Jinja2Templates:
        """Create templates using in-memory strings."""

        # Base template
        base_template = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}RedByteAi Control{% endblock %}</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    <style>
        .status-indicator { width: 12px; height: 12px; border-radius: 50%; display: inline-block; margin-right: 5px; }
        .status-connected { background-color: #28a745; }
        .status-disconnected { background-color: #dc3545; }
        .status-warning { background-color: #ffc107; }
        .card-metric { text-align: center; padding: 20px; }
        .metric-value { font-size: 2rem; font-weight: bold; }
        .metric-label { color: #6c757d; font-size: 0.9rem; }
        .real-time-data { border-left: 4px solid #007bff; }
    </style>
</head>
<body>
    <nav class="navbar navbar-expand-lg navbar-dark bg-dark">
        <div class="container">
            <a class="navbar-brand" href="/dashboard">
                <i class="fas fa-camera"></i> RedByteAi
            </a>
            <div class="navbar-nav">
                <a class="nav-link" href="/dashboard"><i class="fas fa-tachometer-alt"></i> Dashboard</a>
                <a class="nav-link" href="/devices"><i class="fas fa-video"></i> Devices</a>
                <a class="nav-link" href="/capture"><i class="fas fa-camera"></i> Capture</a>
                <a class="nav-link" href="/workflows"><i class="fas fa-tasks"></i> Workflows</a>
                <a class="nav-link" href="/batch"><i class="fas fa-layer-group"></i> Batch</a>
                <a class="nav-link" href="/config"><i class="fas fa-cog"></i> Config</a>
            </div>
        </div>
    </nav>
    
    <div class="container-fluid mt-4">
        {% block content %}{% endblock %}
    </div>
    
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
    <script>
        const API_BASE = "{{ api_base }}";
        
        // WebSocket connection for real-time updates
        let ws = null;
        function connectWebSocket() {
            const wsUrl = `ws://${window.location.host}/ws`;
            ws = new WebSocket(wsUrl);
            
            ws.onmessage = function(event) {
                const data = JSON.parse(event.data);
                updateRealTimeData(data);
            };
            
            ws.onclose = function() {
                // Reconnect after 5 seconds
                setTimeout(connectWebSocket, 5000);
            };
        }
        
        function updateRealTimeData(data) {
            if (data.type === 'status_update') {
                // Update status indicators
                document.querySelectorAll('.devices-connected').forEach(el => {
                    el.textContent = data.devices_connected || 0;
                });
                document.querySelectorAll('.active-workflows').forEach(el => {
                    el.textContent = data.active_workflows || 0;
                });
                document.querySelectorAll('.queue-size').forEach(el => {
                    el.textContent = data.queue_size || 0;
                });
            }
        }
        
        // API helpers
        async function apiCall(endpoint, method = 'GET', data = null) {
            const options = {
                method: method,
                headers: {
                    'Content-Type': 'application/json'
                }
            };
            
            if (data) {
                options.body = JSON.stringify(data);
            }
            
            try {
                const response = await fetch(API_BASE + endpoint, options);
                return await response.json();
            } catch (error) {
                console.error('API call failed:', error);
                return null;
            }
        }
        
        function showAlert(message, type = 'info') {
            const alertHtml = `
                <div class="alert alert-${type} alert-dismissible fade show" role="alert">
                    ${message}
                    <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
                </div>
            `;
            document.querySelector('.container-fluid').insertAdjacentHTML('afterbegin', alertHtml);
        }
        
        // Initialize
        document.addEventListener('DOMContentLoaded', function() {
            connectWebSocket();
        });
    </script>
    {% block scripts %}{% endblock %}
</body>
</html>
        """

        # Dashboard template
        dashboard_template = """
{% extends "base.html" %}

{% block title %}{{ title }}{% endblock %}

{% block content %}
<div class="row">
    <div class="col-12">
        <h1><i class="fas fa-tachometer-alt"></i> RedByteAi Dashboard</h1>
    </div>
</div>

<div class="row mt-4">
    <div class="col-md-3">
        <div class="card real-time-data">
            <div class="card-body card-metric">
                <div class="metric-value text-primary devices-connected">0</div>
                <div class="metric-label">Devices Connected</div>
            </div>
        </div>
    </div>
    <div class="col-md-3">
        <div class="card real-time-data">
            <div class="card-body card-metric">
                <div class="metric-value text-success active-workflows">0</div>
                <div class="metric-label">Active Workflows</div>
            </div>
        </div>
    </div>
    <div class="col-md-3">
        <div class="card real-time-data">
            <div class="card-body card-metric">
                <div class="metric-value text-warning queue-size">0</div>
                <div class="metric-label">Queued Jobs</div>
            </div>
        </div>
    </div>
    <div class="col-md-3">
        <div class="card">
            <div class="card-body card-metric">
                <div class="metric-value text-info" id="uptime">0s</div>
                <div class="metric-label">System Uptime</div>
            </div>
        </div>
    </div>
</div>

<div class="row mt-4">
    <div class="col-md-6">
        <div class="card">
            <div class="card-header">
                <h5><i class="fas fa-video"></i> Recent Device Activity</h5>
            </div>
            <div class="card-body">
                <div id="device-status">
                    <div class="text-center">
                        <div class="spinner-border" role="status">
                            <span class="visually-hidden">Loading...</span>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>
    <div class="col-md-6">
        <div class="card">
            <div class="card-header">
                <h5><i class="fas fa-tasks"></i> Recent Workflow Activity</h5>
            </div>
            <div class="card-body">
                <div id="workflow-status">
                    <div class="text-center">
                        <div class="spinner-border" role="status">
                            <span class="visually-hidden">Loading...</span>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>
</div>

<div class="row mt-4">
    <div class="col-12">
        <div class="card">
            <div class="card-header">
                <h5><i class="fas fa-layer-group"></i> Quick Actions</h5>
            </div>
            <div class="card-body">
                <div class="row">
                    <div class="col-md-3">
                        <button class="btn btn-primary w-100" onclick="quickCapture()">
                            <i class="fas fa-camera"></i><br>Quick Capture
                        </button>
                    </div>
                    <div class="col-md-3">
                        <button class="btn btn-success w-100" onclick="start360Workflow()">
                            <i class="fas fa-sync-alt"></i><br>360° Capture
                        </button>
                    </div>
                    <div class="col-md-3">
                        <button class="btn btn-warning w-100" onclick="homeAllTurntables()">
                            <i class="fas fa-home"></i><br>Home Turntables
                        </button>
                    </div>
                    <div class="col-md-3">
                        <button class="btn btn-info w-100" onclick="refreshStatus()">
                            <i class="fas fa-refresh"></i><br>Refresh Status
                        </button>
                    </div>
                </div>
            </div>
        </div>
    </div>
</div>
{% endblock %}

{% block scripts %}
<script>
let startTime = Date.now();

async function loadDashboardData() {
    // Load device status
    const devices = await apiCall('/devices');
    if (devices && devices.success) {
        updateDeviceStatus(devices.data);
    }
    
    // Load system status
    const status = await apiCall('/system/status');
    if (status && status.success) {
        updateSystemStatus(status.data);
    }
}

function updateDeviceStatus(devices) {
    const deviceStatusEl = document.getElementById('device-status');
    if (!devices || devices.length === 0) {
        deviceStatusEl.innerHTML = '<div class="text-muted">No devices configured</div>';
        return;
    }
    
    let html = '';
    devices.forEach(device => {
        const statusClass = device.status === 'connected' ? 'status-connected' : 'status-disconnected';
        html += `
            <div class="d-flex justify-content-between align-items-center mb-2">
                <div>
                    <span class="status-indicator ${statusClass}"></span>
                    <strong>${device.device_id}</strong> (${device.device_type})
                </div>
                <small class="text-muted">${device.status}</small>
            </div>
        `;
    });
    deviceStatusEl.innerHTML = html;
}

function updateSystemStatus(status) {
    if (status.uptime_seconds) {
        const uptimeEl = document.getElementById('uptime');
        const uptime = Math.floor(status.uptime_seconds);
        const hours = Math.floor(uptime / 3600);
        const minutes = Math.floor((uptime % 3600) / 60);
        const seconds = uptime % 60;
        uptimeEl.textContent = `${hours}h ${minutes}m ${seconds}s`;
    }
}

async function quickCapture() {
    showAlert('Quick capture functionality would be implemented here', 'info');
}

async function start360Workflow() {
    showAlert('360° workflow creation would be implemented here', 'info');
}

async function homeAllTurntables() {
    showAlert('Homing all turntables...', 'info');
}

async function refreshStatus() {
    loadDashboardData();
    showAlert('Status refreshed', 'success');
}

// Initialize dashboard
document.addEventListener('DOMContentLoaded', function() {
    loadDashboardData();
    setInterval(loadDashboardData, 30000); // Refresh every 30 seconds
});
</script>
{% endblock %}
        """

        # Devices template
        devices_template = """
{% extends "base.html" %}

{% block title %}{{ title }}{% endblock %}

{% block content %}
<div class="row">
    <div class="col-12">
        <div class="d-flex justify-content-between align-items-center">
            <h1><i class="fas fa-video"></i> Device Management</h1>
            <div>
                <button class="btn btn-primary" data-bs-toggle="modal" data-bs-target="#addDeviceModal">
                    <i class="fas fa-plus"></i> Add Device
                </button>
                <button class="btn btn-outline-secondary" onclick="refreshDevices()">
                    <i class="fas fa-refresh"></i> Refresh
                </button>
            </div>
        </div>
    </div>
</div>

<div class="row mt-4">
    <div class="col-12">
        <div class="card">
            <div class="card-body">
                <div id="devices-table">
                    <div class="text-center">
                        <div class="spinner-border" role="status">
                            <span class="visually-hidden">Loading devices...</span>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>
</div>

<!-- Add Device Modal -->
<div class="modal fade" id="addDeviceModal" tabindex="-1">
    <div class="modal-dialog">
        <div class="modal-content">
            <div class="modal-header">
                <h5 class="modal-title">Add New Device</h5>
                <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
            </div>
            <div class="modal-body">
                <form id="addDeviceForm">
                    <div class="mb-3">
                        <label for="deviceType" class="form-label">Device Type</label>
                        <select class="form-select" id="deviceType" onchange="updateDeviceForm()">
                            <option value="">Select device type</option>
                            <option value="camera">Camera</option>
                            <option value="turntable">Turntable</option>
                        </select>
                    </div>
                    <div id="deviceSpecificFields"></div>
                </form>
            </div>
            <div class="modal-footer">
                <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Cancel</button>
                <button type="button" class="btn btn-primary" onclick="addDevice()">Add Device</button>
            </div>
        </div>
    </div>
</div>
{% endblock %}

{% block scripts %}
<script>
async function loadDevices() {
    const response = await apiCall('/devices');
    if (response && response.success) {
        updateDevicesTable(response.data);
    }
}

function updateDevicesTable(devices) {
    const tableEl = document.getElementById('devices-table');
    
    if (!devices || devices.length === 0) {
        tableEl.innerHTML = '<div class="text-center text-muted">No devices configured</div>';
        return;
    }
    
    let html = `
        <table class="table table-striped">
            <thead>
                <tr>
                    <th>Device ID</th>
                    <th>Type</th>
                    <th>Status</th>
                    <th>Last Seen</th>
                    <th>Actions</th>
                </tr>
            </thead>
            <tbody>
    `;
    
    devices.forEach(device => {
        const statusClass = device.status === 'connected' ? 'status-connected' : 'status-disconnected';
        const statusText = device.status === 'connected' ? 'Connected' : 'Offline';
        const lastSeen = device.last_seen ? new Date(device.last_seen * 1000).toLocaleString() : 'Never';
        
        html += `
            <tr>
                <td><strong>${device.device_id}</strong></td>
                <td>${device.device_type}</td>
                <td>
                    <span class="status-indicator ${statusClass}"></span>
                    ${statusText}
                </td>
                <td>${lastSeen}</td>
                <td>
                    <button class="btn btn-sm btn-outline-primary me-1" onclick="connectDevice('${device.device_id}')">
                        <i class="fas fa-plug"></i>
                    </button>
                    <button class="btn btn-sm btn-outline-secondary" onclick="disconnectDevice('${device.device_id}')">
                        <i class="fas fa-unlink"></i>
                    </button>
                </td>
            </tr>
        `;
    });
    
    html += '</tbody></table>';
    tableEl.innerHTML = html;
}

function updateDeviceForm() {
    const deviceType = document.getElementById('deviceType').value;
    const fieldsEl = document.getElementById('deviceSpecificFields');
    
    if (deviceType === 'camera') {
        fieldsEl.innerHTML = `
            <div class="mb-3">
                <label for="cameraId" class="form-label">Camera ID</label>
                <input type="text" class="form-control" id="cameraId" required>
            </div>
            <div class="mb-3">
                <label for="cameraType" class="form-label">Camera Type</label>
                <select class="form-select" id="cameraType" required>
                    <option value="axis_vapix">Axis VAPIX</option>
                    <option value="onvif_generic">ONVIF Generic</option>
                </select>
            </div>
            <div class="mb-3">
                <label for="cameraIp" class="form-label">IP Address</label>
                <input type="text" class="form-control" id="cameraIp" required>
            </div>
            <div class="mb-3">
                <label for="cameraUsername" class="form-label">Username</label>
                <input type="text" class="form-control" id="cameraUsername" value="admin">
            </div>
            <div class="mb-3">
                <label for="cameraPassword" class="form-label">Password</label>
                <input type="password" class="form-control" id="cameraPassword" required>
            </div>
        `;
    } else if (deviceType === 'turntable') {
        fieldsEl.innerHTML = `
            <div class="mb-3">
                <label for="turntableId" class="form-label">Turntable ID</label>
                <input type="text" class="form-control" id="turntableId" required>
            </div>
            <div class="mb-3">
                <label for="turntablePort" class="form-label">Serial Port</label>
                <input type="text" class="form-control" id="turntablePort" placeholder="COM3 or /dev/ttyUSB0" required>
            </div>
            <div class="mb-3">
                <label for="turntableBaud" class="form-label">Baud Rate</label>
                <select class="form-select" id="turntableBaud">
                    <option value="9600">9600</option>
                    <option value="19200">19200</option>
                    <option value="38400">38400</option>
                    <option value="57600">57600</option>
                    <option value="115200" selected>115200</option>
                </select>
            </div>
        `;
    } else {
        fieldsEl.innerHTML = '';
    }
}

async function addDevice() {
    const deviceType = document.getElementById('deviceType').value;
    
    if (deviceType === 'camera') {
        const data = {
            camera_id: document.getElementById('cameraId').value,
            camera_type: document.getElementById('cameraType').value,
            connection_params: {
                ip: document.getElementById('cameraIp').value,
                username: document.getElementById('cameraUsername').value,
                password: document.getElementById('cameraPassword').value
            },
            auto_connect: true
        };
        
        const response = await apiCall('/devices/cameras', 'POST', data);
        if (response && response.success) {
            showAlert('Camera added successfully', 'success');
            bootstrap.Modal.getInstance(document.getElementById('addDeviceModal')).hide();
            loadDevices();
        } else {
            showAlert('Failed to add camera', 'danger');
        }
    } else if (deviceType === 'turntable') {
        const data = {
            turntable_id: document.getElementById('turntableId').value,
            connection_params: {
                port: document.getElementById('turntablePort').value,
                baud_rate: parseInt(document.getElementById('turntableBaud').value)
            },
            auto_connect: true
        };
        
        const response = await apiCall('/devices/turntables', 'POST', data);
        if (response && response.success) {
            showAlert('Turntable added successfully', 'success');
            bootstrap.Modal.getInstance(document.getElementById('addDeviceModal')).hide();
            loadDevices();
        } else {
            showAlert('Failed to add turntable', 'danger');
        }
    }
}

async function connectDevice(deviceId) {
    const response = await apiCall(`/devices/${deviceId}/connect`, 'POST');
    if (response && response.success) {
        showAlert(`Connected to ${deviceId}`, 'success');
        loadDevices();
    } else {
        showAlert(`Failed to connect to ${deviceId}`, 'danger');
    }
}

async function disconnectDevice(deviceId) {
    const response = await apiCall(`/devices/${deviceId}/disconnect`, 'POST');
    if (response && response.success) {
        showAlert(`Disconnected from ${deviceId}`, 'info');
        loadDevices();
    } else {
        showAlert(`Failed to disconnect from ${deviceId}`, 'danger');
    }
}

function refreshDevices() {
    loadDevices();
    showAlert('Device list refreshed', 'success');
}

// Initialize
document.addEventListener('DOMContentLoaded', function() {
    loadDevices();
});
</script>
{% endblock %}
        """

        # Create templates dictionary
        templates_dict = {
            "base.html": base_template,
            "dashboard.html": dashboard_template,
            "devices.html": devices_template,
            "capture.html": "{% extends 'base.html' %}{% block content %}<h1>Capture Operations</h1><p>Capture interface coming soon...</p>{% endblock %}",
            "workflows.html": "{% extends 'base.html' %}{% block content %}<h1>Workflow Management</h1><p>Workflow interface coming soon...</p>{% endblock %}",
            "batch.html": "{% extends 'base.html' %}{% block content %}<h1>Batch Processing</h1><p>Batch interface coming soon...</p>{% endblock %}",
            "config.html": "{% extends 'base.html' %}{% block content %}<h1>Configuration</h1><p>Configuration interface coming soon...</p>{% endblock %}",
        }

        class MemoryLoader(BaseLoader):
            def __init__(self, templates_dict):
                self.templates = templates_dict

            def get_source(self, environment, template):
                if template in self.templates:
                    source = self.templates[template]
                    return source, None, lambda: True
                raise Exception(f"Template {template} not found")

        env = Environment(loader=MemoryLoader(templates_dict))

        class InlineTemplates:
            def __init__(self, env):
                self.env = env

            def TemplateResponse(self, name, context):
                template = self.env.get_template(name)
                content = template.render(context)
                return HTMLResponse(content)

        return InlineTemplates(env)

    async def start(self) -> None:
        """Start the web interface server."""
        await self.api.start()

    async def stop(self) -> None:
        """Stop the web interface server."""
        await self.api.stop()

    def run(self) -> None:
        """Run the web interface server."""
        self.api.run()


# Convenience functions
def create_web_interface(
    config_path: Optional[str] = None,
    host: str = "0.0.0.0",
    port: int = 8000,
    debug: bool = False,
) -> RedByteAiWebInterface:
    """
    Create RedByteAi Web Interface instance.

    Args:
        config_path: Path to configuration file
        host: Host address to bind to
        port: Port to bind to
        debug: Enable debug mode

    Returns:
        RedByteAi Web Interface instance
    """
    config_loader = ConfigLoader()
    if config_path:
        config_loader.load_config(config_path)
    else:
        config_loader.reset_to_defaults()

    return RedByteAiWebInterface(config_loader, host, port, debug)


async def run_web_interface(
    config_path: Optional[str] = None,
    host: str = "0.0.0.0",
    port: int = 8000,
    debug: bool = False,
) -> None:
    """
    Run RedByteAi Web Interface.

    Args:
        config_path: Path to configuration file
        host: Host address to bind to
        port: Port to bind to
        debug: Enable debug mode
    """
    web_interface = create_web_interface(config_path, host, port, debug)

    try:
        await web_interface.start()
        web_interface.run()
    finally:
        await web_interface.stop()
