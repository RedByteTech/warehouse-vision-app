"""
Real-time Monitoring Dashboard for RedByteAi.

This module provides real-time monitoring capabilities using WebSocket connections,
system metrics collection, and live status updates for RedByteAi operations,
device health, workflow progress, and system performance.
"""

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set

import psutil
from fastapi import WebSocket, WebSocketDisconnect

from ..core.device_manager import DeviceManager
from ..logic import BatchProcessor, WorkflowEngine

logger = logging.getLogger(__name__)


@dataclass
class SystemMetrics:
    """System performance metrics."""

    timestamp: float
    cpu_percent: float
    memory_percent: float
    disk_usage_percent: float
    network_bytes_sent: int
    network_bytes_recv: int
    active_connections: int
    uptime_seconds: float


@dataclass
class DeviceMetrics:
    """Device-specific metrics."""

    device_id: str
    device_type: str
    status: str
    last_seen: Optional[float]
    response_time_ms: Optional[float]
    error_count: int
    success_count: int
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class WorkflowMetrics:
    """Workflow execution metrics."""

    workflow_id: str
    execution_id: str
    status: str
    start_time: float
    current_step: Optional[str]
    progress_percent: float
    completed_steps: int
    total_steps: int
    estimated_completion: Optional[float]


@dataclass
class DashboardUpdate:
    """Dashboard update message."""

    update_type: str
    timestamp: float
    data: Dict[str, Any]


class RealTimeMonitor:
    """
    Real-time monitoring system for RedByteAi.

    Collects system metrics, device status, workflow progress, and other
    operational data, broadcasting updates via WebSocket connections.
    """

    def __init__(
        self,
        device_manager: DeviceManager,
        workflow_engine: WorkflowEngine,
        batch_processor: BatchProcessor,
    ):
        """
        Initialize real-time monitor.

        Args:
            device_manager: Device manager instance
            workflow_engine: Workflow engine instance
            batch_processor: Batch processor instance
        """
        self.logger = logging.getLogger(f"{__name__}.RealTimeMonitor")
        self.device_manager = device_manager
        self.workflow_engine = workflow_engine
        self.batch_processor = batch_processor

        # WebSocket connections
        self._connections: Set[WebSocket] = set()

        # Monitoring state
        self._running = False
        self._monitor_task: Optional[asyncio.Task] = None
        self._update_interval = 5.0  # seconds

        # Metrics storage
        self._system_metrics: List[SystemMetrics] = []
        self._device_metrics: Dict[str, DeviceMetrics] = {}
        self._workflow_metrics: Dict[str, WorkflowMetrics] = {}

        # Configuration
        self._max_metrics_history = 100
        self._start_time = time.time()

    async def start(self) -> None:
        """Start the real-time monitor."""
        if self._running:
            return

        self.logger.info("Starting real-time monitoring system")
        self._running = True

        # Start monitoring task
        self._monitor_task = asyncio.create_task(self._monitoring_loop())

        self.logger.info("Real-time monitoring system started")

    async def stop(self) -> None:
        """Stop the real-time monitor."""
        if not self._running:
            return

        self.logger.info("Stopping real-time monitoring system")
        self._running = False

        # Stop monitoring task
        if self._monitor_task and not self._monitor_task.done():
            self._monitor_task.cancel()
            try:
                await self._monitor_task
            except asyncio.CancelledError:
                pass

        # Close all WebSocket connections
        for ws in self._connections.copy():
            await self._disconnect_client(ws)

        self.logger.info("Real-time monitoring system stopped")

    async def add_client(self, websocket: WebSocket) -> None:
        """Add a WebSocket client for real-time updates."""
        await websocket.accept()
        self._connections.add(websocket)

        # Send initial data
        await self._send_initial_data(websocket)

        self.logger.info(f"Added WebSocket client: {websocket.client}")

    async def remove_client(self, websocket: WebSocket) -> None:
        """Remove a WebSocket client."""
        await self._disconnect_client(websocket)

    async def _disconnect_client(self, websocket: WebSocket) -> None:
        """Disconnect a WebSocket client."""
        if websocket in self._connections:
            self._connections.remove(websocket)
            try:
                await websocket.close()
            except Exception as e:
                self.logger.warning(f"Error closing WebSocket: {e}")

        self.logger.info(f"Removed WebSocket client: {websocket.client}")

    async def _send_initial_data(self, websocket: WebSocket) -> None:
        """Send initial dashboard data to a new client."""
        try:
            # Send current system status
            system_data = await self._collect_system_metrics()
            await self._send_to_client(
                websocket,
                DashboardUpdate(
                    update_type="initial_system",
                    timestamp=time.time(),
                    data=system_data.__dict__,
                ),
            )

            # Send device status
            device_data = await self._collect_device_metrics()
            await self._send_to_client(
                websocket,
                DashboardUpdate(
                    update_type="initial_devices",
                    timestamp=time.time(),
                    data={
                        "devices": [
                            metrics.__dict__ for metrics in device_data.values()
                        ]
                    },
                ),
            )

            # Send workflow status
            workflow_data = await self._collect_workflow_metrics()
            await self._send_to_client(
                websocket,
                DashboardUpdate(
                    update_type="initial_workflows",
                    timestamp=time.time(),
                    data={
                        "workflows": [
                            metrics.__dict__ for metrics in workflow_data.values()
                        ]
                    },
                ),
            )

            # Send batch status
            batch_status = self.batch_processor.get_queue_status()
            await self._send_to_client(
                websocket,
                DashboardUpdate(
                    update_type="initial_batch",
                    timestamp=time.time(),
                    data=batch_status,
                ),
            )

        except Exception as e:
            self.logger.error(f"Error sending initial data: {e}")

    async def _send_to_client(
        self, websocket: WebSocket, update: DashboardUpdate
    ) -> None:
        """Send update to a specific client."""
        try:
            message = json.dumps(
                {
                    "type": update.update_type,
                    "timestamp": update.timestamp,
                    "data": update.data,
                }
            )
            await websocket.send_text(message)
        except Exception as e:
            self.logger.warning(f"Failed to send update to client: {e}")
            await self._disconnect_client(websocket)

    async def _broadcast_update(self, update: DashboardUpdate) -> None:
        """Broadcast update to all connected clients."""
        if not self._connections:
            return

        message = json.dumps(
            {
                "type": update.update_type,
                "timestamp": update.timestamp,
                "data": update.data,
            }
        )

        # Send to all clients
        disconnected = []
        for ws in self._connections:
            try:
                await ws.send_text(message)
            except Exception as e:
                self.logger.warning(f"Failed to send update to client {ws.client}: {e}")
                disconnected.append(ws)

        # Remove disconnected clients
        for ws in disconnected:
            await self._disconnect_client(ws)

    async def _monitoring_loop(self) -> None:
        """Main monitoring loop."""
        self.logger.info("Starting monitoring loop")

        while self._running:
            try:
                # Collect and broadcast metrics
                await self._collect_and_broadcast_metrics()

                # Wait for next update
                await asyncio.sleep(self._update_interval)

            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in monitoring loop: {e}")
                await asyncio.sleep(1.0)  # Brief pause on error

        self.logger.info("Monitoring loop stopped")

    async def _collect_and_broadcast_metrics(self) -> None:
        """Collect metrics and broadcast updates."""
        # System metrics
        system_metrics = await self._collect_system_metrics()
        self._system_metrics.append(system_metrics)

        # Keep only recent metrics
        if len(self._system_metrics) > self._max_metrics_history:
            self._system_metrics = self._system_metrics[-self._max_metrics_history :]

        await self._broadcast_update(
            DashboardUpdate(
                update_type="system_update",
                timestamp=time.time(),
                data=system_metrics.__dict__,
            )
        )

        # Device metrics
        device_metrics = await self._collect_device_metrics()
        self._device_metrics.update(device_metrics)

        await self._broadcast_update(
            DashboardUpdate(
                update_type="device_update",
                timestamp=time.time(),
                data={
                    "devices": [metrics.__dict__ for metrics in device_metrics.values()]
                },
            )
        )

        # Workflow metrics
        workflow_metrics = await self._collect_workflow_metrics()
        self._workflow_metrics.update(workflow_metrics)

        await self._broadcast_update(
            DashboardUpdate(
                update_type="workflow_update",
                timestamp=time.time(),
                data={
                    "workflows": [
                        metrics.__dict__ for metrics in workflow_metrics.values()
                    ]
                },
            )
        )

        # Batch metrics
        batch_status = self.batch_processor.get_queue_status()
        await self._broadcast_update(
            DashboardUpdate(
                update_type="batch_update", timestamp=time.time(), data=batch_status
            )
        )

    async def _collect_system_metrics(self) -> SystemMetrics:
        """Collect system performance metrics."""
        try:
            # CPU and memory
            cpu_percent = psutil.cpu_percent(interval=None)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage("/")

            # Network stats
            network = psutil.net_io_counters()

            # Active connections
            active_connections = len(self._connections)

            # Uptime
            uptime = time.time() - self._start_time

            return SystemMetrics(
                timestamp=time.time(),
                cpu_percent=cpu_percent,
                memory_percent=memory.percent,
                disk_usage_percent=disk.percent,
                network_bytes_sent=network.bytes_sent,
                network_bytes_recv=network.bytes_recv,
                active_connections=active_connections,
                uptime_seconds=uptime,
            )

        except Exception as e:
            self.logger.warning(f"Error collecting system metrics: {e}")
            return SystemMetrics(
                timestamp=time.time(),
                cpu_percent=0.0,
                memory_percent=0.0,
                disk_usage_percent=0.0,
                network_bytes_sent=0,
                network_bytes_recv=0,
                active_connections=len(self._connections),
                uptime_seconds=time.time() - self._start_time,
            )

    async def _collect_device_metrics(self) -> Dict[str, DeviceMetrics]:
        """Collect device-specific metrics."""
        metrics = {}

        for device_id in self.device_manager.list_devices():
            try:
                device_info = self.device_manager.get_device_info(device_id)

                # Get existing metrics or create new
                existing = self._device_metrics.get(device_id)

                metrics[device_id] = DeviceMetrics(
                    device_id=device_id,
                    device_type=device_info.device_type.value,
                    status=device_info.status.value,
                    last_seen=device_info.last_seen,
                    response_time_ms=None,  # Would be measured during actual operations
                    error_count=existing.error_count if existing else 0,
                    success_count=existing.success_count if existing else 0,
                    metadata=device_info.metadata,
                )

            except Exception as e:
                self.logger.warning(
                    f"Error collecting metrics for device {device_id}: {e}"
                )

        return metrics

    async def _collect_workflow_metrics(self) -> Dict[str, WorkflowMetrics]:
        """Collect workflow execution metrics."""
        metrics = {}

        # Get running workflows
        running_executions = self.workflow_engine.get_running_executions()

        for execution_id in running_executions:
            try:
                execution = self.workflow_engine.get_execution_status(execution_id)
                if not execution:
                    continue

                # Calculate progress
                total_steps = len(execution.workflow_def.steps)
                completed_steps = len(execution.completed_steps)
                progress_percent = (
                    (completed_steps / total_steps * 100) if total_steps > 0 else 0
                )

                # Estimate completion time
                estimated_completion = None
                if execution.start_time and completed_steps > 0:
                    elapsed = time.time() - execution.start_time
                    avg_time_per_step = elapsed / completed_steps
                    remaining_steps = total_steps - completed_steps
                    estimated_completion = time.time() + (
                        remaining_steps * avg_time_per_step
                    )

                metrics[execution_id] = WorkflowMetrics(
                    workflow_id=execution.workflow_def.workflow_id,
                    execution_id=execution_id,
                    status=execution.status.value,
                    start_time=execution.start_time or time.time(),
                    current_step=execution.current_step,
                    progress_percent=progress_percent,
                    completed_steps=completed_steps,
                    total_steps=total_steps,
                    estimated_completion=estimated_completion,
                )

            except Exception as e:
                self.logger.warning(
                    f"Error collecting metrics for workflow {execution_id}: {e}"
                )

        return metrics

    def get_system_metrics_history(
        self, duration_seconds: int = 300
    ) -> List[SystemMetrics]:
        """Get system metrics history for specified duration."""
        cutoff_time = time.time() - duration_seconds
        return [m for m in self._system_metrics if m.timestamp >= cutoff_time]

    def get_device_metrics(
        self, device_id: Optional[str] = None
    ) -> Dict[str, DeviceMetrics]:
        """Get current device metrics."""
        if device_id:
            return (
                {device_id: self._device_metrics[device_id]}
                if device_id in self._device_metrics
                else {}
            )
        return self._device_metrics.copy()

    def get_workflow_metrics(
        self, execution_id: Optional[str] = None
    ) -> Dict[str, WorkflowMetrics]:
        """Get current workflow metrics."""
        if execution_id:
            return (
                {execution_id: self._workflow_metrics[execution_id]}
                if execution_id in self._workflow_metrics
                else {}
            )
        return self._workflow_metrics.copy()

    def get_connection_count(self) -> int:
        """Get number of active WebSocket connections."""
        return len(self._connections)


class DashboardManager:
    """
    RedByteAi dashboard interface.

    Provides WebSocket endpoints and manages client connections for the
    RedByteAi dashboard interface.
    """

    def __init__(
        self,
        device_manager: DeviceManager,
        workflow_engine: WorkflowEngine,
        batch_processor: BatchProcessor,
    ):
        """
        Initialize dashboard manager.

        Args:
            device_manager: Device manager instance
            workflow_engine: Workflow engine instance
            batch_processor: Batch processor instance
        """
        self.logger = logging.getLogger(f"{__name__}.DashboardManager")

        # Create real-time monitor
        self.monitor = RealTimeMonitor(device_manager, workflow_engine, batch_processor)

        # State
        self._running = False

    async def start(self) -> None:
        """Start the dashboard manager."""
        if self._running:
            return

        self.logger.info("Starting dashboard manager")
        self._running = True

        # Start real-time monitor
        await self.monitor.start()

        self.logger.info("Dashboard manager started")

    async def stop(self) -> None:
        """Stop the dashboard manager."""
        if not self._running:
            return

        self.logger.info("Stopping dashboard manager")
        self._running = False

        # Stop real-time monitor
        await self.monitor.stop()

        self.logger.info("Dashboard manager stopped")

    async def handle_websocket(self, websocket: WebSocket) -> None:
        """Handle WebSocket connection for dashboard updates."""
        try:
            await self.monitor.add_client(websocket)

            # Keep connection alive and handle messages
            while True:
                try:
                    # Wait for messages (client can send commands)
                    message = await websocket.receive_text()
                    await self._handle_client_message(websocket, message)

                except WebSocketDisconnect:
                    break
                except Exception as e:
                    self.logger.warning(f"Error handling WebSocket message: {e}")
                    break

        except Exception as e:
            self.logger.error(f"Error in WebSocket handler: {e}")

        finally:
            await self.monitor.remove_client(websocket)

    async def _handle_client_message(self, websocket: WebSocket, message: str) -> None:
        """Handle message from WebSocket client."""
        try:
            data = json.loads(message)
            command = data.get("command")

            if command == "request_update":
                # Client requesting immediate update
                await self.monitor._send_initial_data(websocket)

            elif command == "set_update_interval":
                # Client requesting different update interval
                interval = data.get("interval", 5.0)
                if 1.0 <= interval <= 60.0:  # Reasonable bounds
                    self.monitor._update_interval = interval

            else:
                self.logger.warning(f"Unknown command from client: {command}")

        except json.JSONDecodeError:
            self.logger.warning(f"Invalid JSON from client: {message}")
        except Exception as e:
            self.logger.error(f"Error handling client message: {e}")

    def get_metrics_summary(self) -> Dict[str, Any]:
        """Get summary of current metrics for API endpoints."""
        system_metrics = (
            self.monitor._system_metrics[-1] if self.monitor._system_metrics else None
        )

        return {
            "system": system_metrics.__dict__ if system_metrics else {},
            "devices": {k: v.__dict__ for k, v in self.monitor._device_metrics.items()},
            "workflows": {
                k: v.__dict__ for k, v in self.monitor._workflow_metrics.items()
            },
            "connections": self.monitor.get_connection_count(),
            "running": self._running,
        }
