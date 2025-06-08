"""
Command Line Interface for RedByteAi.

This module provides a comprehensive CLI using Click for RedByteAi system
control, allowing users to manage devices, execute workflows, and perform
operations from the command line.
"""

import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Dict, Any, List, Optional

import click
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.live import Live
from rich import print as rprint

from ..core.device_manager import DeviceManager, DeviceType, DeviceStatus
from ..logic import (
    WorkflowEngine, CaptureOperations, CaptureSettings, MotionController,
    WorkflowTemplateRegistry, BatchProcessor, BatchConfiguration,
    JobStatus, JobPriority
)
from ..utils.config_loader import ConfigLoader
from ..utils.logging_config import setup_logging
from ..utils.exceptions import RedByteAiError

console = Console()

class RedByteAiCLI:
    """RedByteAi Command Line Interface."""
    
    def __init__(self, config_path: Optional[str] = None, verbose: bool = False):
        """Initialize RedByteAi CLI."""
        self.config_path = config_path
        self.verbose = verbose
        
        # Setup logging
        setup_logging(
            log_level_str='DEBUG' if verbose else 'WARNING',
            console_output=verbose
        )
        
        # Initialize components
        self.config_loader = ConfigLoader()
        if config_path:
            self.config_loader.load_config(config_path)
        else:
            self.config_loader.reset_to_defaults()
        
        self.device_manager = DeviceManager(self.config_loader)
        self.workflow_engine = WorkflowEngine(self.device_manager)
        self.capture_ops = CaptureOperations(self.device_manager)
        self.motion_ctrl = MotionController(self.device_manager)
        self.template_registry = WorkflowTemplateRegistry(self.device_manager)
        self.batch_processor = BatchProcessor(
            self.device_manager, self.workflow_engine, self.template_registry
        )
        
        self._initialized = False
    
    async def initialize(self) -> None:
        """Initialize RedByteAi system."""
        if self._initialized:
            return
        
        with console.status("Initializing RedByteAi system..."):
            await self.device_manager.initialize()
            await self.workflow_engine.start()
            await self.batch_processor.start()
            
            # Register workflow step handlers
            await self._register_workflow_handlers()
        
        self._initialized = True
        console.print("✅ RedByteAi system initialized", style="green")
    
    async def shutdown(self) -> None:
        """Shutdown RedByteAi system."""
        if not self._initialized:
            return
        
        with console.status("Shutting down RedByteAi system..."):
            await self.batch_processor.stop()
            await self.workflow_engine.stop()
            await self.device_manager.shutdown()
        
        self._initialized = False
        console.print("✅ RedByteAi system shut down", style="green")
    
    async def _register_workflow_handlers(self) -> None:
        """Register step handlers for workflow execution."""
        # Similar to API implementation
        async def initialize_handler(execution, step, device_manager):
            return {"initialized": True, "timestamp": time.time()}
        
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
                    "successful_cameras": result.successful_cameras
                }
            return {"skipped": "no_cameras"}
        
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
        
        async def wait_handler(execution, step, device_manager):
            duration = step.parameters.get('duration_seconds', 1.0)
            await asyncio.sleep(duration)
            return {"waited_seconds": duration}
        
        async def marker_handler(execution, step, device_manager):
            return {"marker": step.parameters}
        
        # Register handlers
        self.workflow_engine.register_step_handler("initialize", initialize_handler)
        self.workflow_engine.register_step_handler("synchronized_capture", capture_handler)
        self.workflow_engine.register_step_handler("motion_home", motion_home_handler)
        self.workflow_engine.register_step_handler("motion_move", motion_move_handler)
        self.workflow_engine.register_step_handler("wait", wait_handler)
        self.workflow_engine.register_step_handler("marker", marker_handler)

# Global CLI instance
cli_instance = None

def get_cli() -> RedByteAiCLI:
    """Get or create CLI instance."""
    global cli_instance
    if cli_instance is None:
        cli_instance = RedByteAiCLI()
    return cli_instance

# Click CLI Application

@click.group()
@click.option('--config', '-c', type=click.Path(exists=True), help='Configuration file path')
@click.option('--verbose', '-v', is_flag=True, help='Enable verbose output')
@click.pass_context
def redbyte_ai(ctx, config, verbose):
    """RedByteAi Multi-Camera Control System CLI."""
    global cli_instance
    cli_instance = RedByteAiCLI(config, verbose)
    ctx.obj = cli_instance

# System Commands

@redbyte_ai.group()
def system():
    """System management commands."""
    pass

@system.command()
@click.pass_obj
def initialize(cli):
    """Initialize RedByteAi system."""
    asyncio.run(cli.initialize())

@system.command()
@click.pass_obj
def shutdown(cli):
    """Shutdown RedByteAi system."""
    asyncio.run(cli.shutdown())

@system.command()
@click.pass_obj
def status(cli):
    """Show system status."""
    async def _status():
        await cli.initialize()
        
        devices = cli.device_manager.list_devices()
        connected_devices = [
            d for d in devices 
            if cli.device_manager.get_device_info(d).status == DeviceStatus.CONNECTED
        ]
        
        running_workflows = cli.workflow_engine.get_running_executions()
        queue_status = cli.batch_processor.get_queue_status()
        
        # Create status table
        table = Table(title="RedByteAi System Status")
        table.add_column("Component", style="cyan")
        table.add_column("Status", style="green")
        table.add_column("Details")
        
        table.add_row("System", "✅ Running", "Initialized and ready")
        table.add_row(
            "Devices", 
            f"✅ {len(connected_devices)}/{len(devices)}", 
            f"{len(connected_devices)} connected, {len(devices) - len(connected_devices)} offline"
        )
        table.add_row(
            "Workflows", 
            f"⚙️ {len(running_workflows)}", 
            f"{len(running_workflows)} active executions"
        )
        table.add_row(
            "Batch Queue", 
            f"📋 {queue_status.get('queue_size', 0)}", 
            f"{queue_status.get('running_jobs', 0)} running, {queue_status.get('total_jobs', 0)} total"
        )
        
        console.print(table)
    
    asyncio.run(_status())

# Device Commands

@redbyte_ai.group()
def device():
    """Device management commands."""
    pass

@device.command()
@click.pass_obj
def list(cli):
    """List all devices."""
    async def _list():
        await cli.initialize()
        
        devices = cli.device_manager.list_devices()
        
        if not devices:
            console.print("No devices configured", style="yellow")
            return
        
        table = Table(title="RedByteAi Devices")
        table.add_column("Device ID", style="cyan")
        table.add_column("Type")
        table.add_column("Status")
        table.add_column("Last Seen")
        table.add_column("Error")
        
        for device_id in devices:
            info = cli.device_manager.get_device_info(device_id)
            
            status_style = "green" if info.status == DeviceStatus.CONNECTED else "red"
            status_text = "🟢 Connected" if info.status == DeviceStatus.CONNECTED else "🔴 Offline"
            
            last_seen = time.strftime("%H:%M:%S", time.localtime(info.last_seen)) if info.last_seen else "Never"
            error = info.error_message or "-"
            
            table.add_row(
                device_id,
                info.device_type.value,
                f"[{status_style}]{status_text}[/{status_style}]",
                last_seen,
                error
            )
        
        console.print(table)
    
    asyncio.run(_list())

@device.command()
@click.pass_obj
def discover(cli):
    """Discover devices on the network."""
    async def _discover():
        await cli.initialize()
        
        with console.status("Discovering devices..."):
            discovered_devices = await cli.device_manager.discover_devices()
        
        if not discovered_devices:
            console.print("No devices found.", style="yellow")
            return
            
        table = Table(title="Discovered Devices")
        table.add_column("IP Address", style="cyan")
        table.add_column("Type", style="green")
        table.add_column("Details")
        
        for dev in discovered_devices:
            details = ", ".join(f"{k}={v}" for k, v in dev.get('details', {}).items())
            table.add_row(dev['ip'], dev['type'], details)
        
        console.print(table)

    asyncio.run(_discover())

@device.command()
@click.argument('device_id')
@click.pass_obj
def connect(cli, device_id):
    """Connect to a device."""
    async def _connect():
        await cli.initialize()
        
        with console.status(f"Connecting to {device_id}..."):
            success = await cli.device_manager.connect_device(device_id)
        
        if success:
            console.print(f"✅ Connected to {device_id}", style="green")
        else:
            console.print(f"❌ Failed to connect to {device_id}", style="red")
    
    asyncio.run(_connect())

@device.command()
@click.argument('device_id')
@click.pass_obj
def disconnect(cli, device_id):
    """Disconnect from a device."""
    async def _disconnect():
        await cli.initialize()
        
        with console.status(f"Disconnecting from {device_id}..."):
            await cli.device_manager.disconnect_device(device_id)
        
        console.print(f"✅ Disconnected from {device_id}", style="green")
    
    asyncio.run(_disconnect())

@device.command()
@click.argument('camera_id')
@click.argument('camera_type')
@click.argument('ip')
@click.option('--username', '-u', default='admin', help='Camera username')
@click.option('--password', '-p', prompt=True, hide_input=True, help='Camera password')
@click.option('--no-connect', is_flag=True, help='Add camera without connecting')
@click.pass_obj
def add_camera(cli, camera_id, camera_type, ip, username, password, no_connect):
    """Add a new camera."""
    async def _add_camera():
        await cli.initialize()
        
        connection_params = {
            'ip': ip,
            'username': username,
            'password': password
        }
        
        auto_connect = not no_connect
        
        with console.status(f"Adding camera {camera_id}..."):
            await cli.device_manager.add_camera(
                camera_id, camera_type, connection_params, auto_connect=auto_connect
            )
        
        if auto_connect:
            console.print(f"✅ Camera {camera_id} added and connected successfully", style="green")
        else:
            console.print(f"✅ Camera {camera_id} added (not connected)", style="green")
    
    asyncio.run(_add_camera())

@device.command()
@click.argument('turntable_id')
@click.argument('port')
@click.option('--baud-rate', '-b', default=115200, help='Serial baud rate')
@click.pass_obj
def add_turntable(cli, turntable_id, port, baud_rate):
    """Add a new turntable."""
    async def _add_turntable():
        await cli.initialize()
        
        connection_params = {
            'port': port,
            'baud_rate': baud_rate
        }
        
        with console.status(f"Adding turntable {turntable_id}..."):
            await cli.device_manager.add_turntable(
                turntable_id, connection_params, auto_connect=True
            )
        
        console.print(f"✅ Turntable {turntable_id} added successfully", style="green")
    
    asyncio.run(_add_turntable())

# Capture Commands

@redbyte_ai.group()
def capture():
    """Image capture commands."""
    pass

@capture.command()
@click.argument('camera_id')
@click.option('--quality', '-q', default=95, help='Image quality (1-100)')
@click.option('--format', '-f', default='jpeg', help='Image format')
@click.pass_obj
def single(cli, camera_id, quality, format):
    """Capture single image from camera."""
    async def _single():
        await cli.initialize()
        
        settings = CaptureSettings(quality=quality, format=format)
        
        with console.status(f"Capturing image from {camera_id}..."):
            result = await cli.capture_ops.capture_single(camera_id, settings)
        
        if result.success:
            console.print(f"✅ Image captured: {result.file_path}", style="green")
            console.print(f"   Size: {len(result.image_data) if result.image_data else 0} bytes")
            console.print(f"   Time: {result.capture_time_ms:.1f}ms")
        else:
            console.print(f"❌ Capture failed: {result.error}", style="red")
    
    asyncio.run(_single())

@capture.command()
@click.argument('camera_ids', nargs=-1, required=True)
@click.option('--quality', '-q', default=95, help='Image quality (1-100)')
@click.option('--format', '-f', default='jpeg', help='Image format')
@click.pass_obj
def sync(cli, camera_ids, quality, format):
    """Capture synchronized images from multiple cameras."""
    async def _sync():
        await cli.initialize()
        
        settings = CaptureSettings(quality=quality, format=format)
        camera_list = list(camera_ids)
        
        with console.status(f"Capturing synchronized images from {len(camera_list)} cameras..."):
            result = await cli.capture_ops.capture_synchronized(camera_list, settings)
        
        if result.successful_cameras:
            console.print(f"✅ Synchronized capture completed", style="green")
            console.print(f"   Successful: {len(result.successful_cameras)}/{len(camera_list)}")
            console.print(f"   Sync offset: {result.sync_offset_ms:.2f}ms")
            console.print(f"   Total time: {result.total_time_ms:.1f}ms")
            
            if result.failed_cameras:
                console.print(f"   Failed cameras: {', '.join(result.failed_cameras)}", style="yellow")
        else:
            console.print(f"❌ All cameras failed to capture", style="red")
    
    asyncio.run(_sync())

# Motion Commands

@redbyte_ai.group()
def motion():
    """Motion control commands."""
    pass

@motion.command()
@click.argument('turntable_id')
@click.pass_obj
def home(cli, turntable_id):
    """Home a turntable."""
    async def _home():
        await cli.initialize()
        
        with console.status(f"Homing turntable {turntable_id}..."):
            success = await cli.motion_ctrl.home_turntable(turntable_id)
        
        if success:
            console.print(f"✅ Turntable {turntable_id} homed successfully", style="green")
        else:
            console.print(f"❌ Failed to home turntable {turntable_id}", style="red")
    
    asyncio.run(_home())

@motion.command()
@click.argument('turntable_id')
@click.argument('angle', type=float)
@click.option('--speed', '-s', default=5.0, help='Rotation speed (RPM)')
@click.pass_obj
def move(cli, turntable_id, angle, speed):
    """Move turntable to specific angle."""
    async def _move():
        await cli.initialize()
        
        with console.status(f"Moving turntable {turntable_id} to {angle}°..."):
            success = await cli.motion_ctrl.move_to_angle(turntable_id, angle, speed)
        
        if success:
            console.print(f"✅ Turntable {turntable_id} moved to {angle}°", style="green")
        else:
            console.print(f"❌ Failed to move turntable {turntable_id}", style="red")
    
    asyncio.run(_move())

@motion.command()
@click.argument('turntable_id')
@click.pass_obj
def status(cli, turntable_id):
    """Get turntable motion status."""
    async def _status():
        await cli.initialize()
        
        current_pos = cli.motion_ctrl.get_current_position(turntable_id)
        target_pos = cli.motion_ctrl.get_target_position(turntable_id)
        is_homed = cli.motion_ctrl.is_homed(turntable_id)
        
        table = Table(title=f"Turntable {turntable_id} Status")
        table.add_column("Property", style="cyan")
        table.add_column("Value", style="green")
        
        table.add_row("Current Position", f"{current_pos:.1f}°" if current_pos is not None else "Unknown")
        table.add_row("Target Position", f"{target_pos:.1f}°" if target_pos is not None else "None")
        table.add_row("Homed", "✅ Yes" if is_homed else "❌ No")
        
        console.print(table)
    
    asyncio.run(_status())

# Workflow Commands

@redbyte_ai.group()
def workflow():
    """Workflow management commands."""
    pass

@workflow.command()
@click.pass_obj
def templates(cli):
    """List available workflow templates."""
    async def _templates():
        await cli.initialize()
        
        templates = cli.template_registry.list_templates()
        
        if not templates:
            console.print("No workflow templates available", style="yellow")
            return
        
        table = Table(title="Workflow Templates")
        table.add_column("Template ID", style="cyan")
        table.add_column("Name")
        table.add_column("Category")
        table.add_column("Description")
        
        for template in templates:
            table.add_row(
                template.template_id,
                template.name,
                template.category,
                template.description[:60] + "..." if len(template.description) > 60 else template.description
            )
        
        console.print(table)
    
    asyncio.run(_templates())

@workflow.command()
@click.argument('template_id')
@click.argument('parameters_file', type=click.Path(exists=True))
@click.pass_obj
def create(cli, template_id, parameters_file):
    """Create workflow from template and parameters file."""
    async def _create():
        await cli.initialize()
        
        with open(parameters_file, 'r') as f:
            parameters = json.load(f)
        
        with console.status(f"Creating workflow from template {template_id}..."):
            workflow = cli.template_registry.create_workflow_from_template(
                template_id, parameters
            )
            cli.workflow_engine.register_workflow(workflow)
        
        console.print(f"✅ Workflow {workflow.workflow_id} created", style="green")
        console.print(f"   Name: {workflow.name}")
        console.print(f"   Steps: {len(workflow.steps)}")
    
    asyncio.run(_create())

@workflow.command()
@click.argument('workflow_id')
@click.pass_obj
def execute(cli, workflow_id):
    """Execute a workflow."""
    async def _execute():
        await cli.initialize()
        
        with console.status(f"Starting workflow {workflow_id}..."):
            execution_id = await cli.workflow_engine.execute_workflow(workflow_id)
        
        console.print(f"✅ Workflow {workflow_id} started", style="green")
        console.print(f"   Execution ID: {execution_id}")
        
        # Monitor execution progress
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            
            task = progress.add_task("Executing workflow...", total=None)
            
            while True:
                execution = cli.workflow_engine.get_execution_status(execution_id)
                if not execution:
                    break
                
                progress.update(task, description=f"Step: {execution.current_step or 'Starting'}")
                
                if execution.status.value in ['completed', 'failed', 'cancelled']:
                    break
                
                await asyncio.sleep(1)
        
        # Final status
        execution = cli.workflow_engine.get_execution_status(execution_id)
        if execution:
            if execution.status.value == 'completed':
                console.print(f"✅ Workflow completed successfully", style="green")
                console.print(f"   Completed steps: {len(execution.completed_steps)}")
                if execution.start_time and execution.end_time:
                    duration = execution.end_time - execution.start_time
                    console.print(f"   Duration: {duration:.1f}s")
            else:
                console.print(f"❌ Workflow {execution.status.value}", style="red")
                if execution.failed_steps:
                    console.print(f"   Failed steps: {', '.join(execution.failed_steps)}")
    
    asyncio.run(_execute())

# Batch Commands

@redbyte_ai.group()
def batch():
    """Batch processing commands."""
    pass

@batch.command()
@click.argument('template_id')
@click.argument('parameters_file', type=click.Path(exists=True))
@click.option('--name', '-n', help='Job name')
@click.option('--priority', '-p', default='NORMAL', type=click.Choice(['LOW', 'NORMAL', 'HIGH', 'URGENT']))
@click.pass_obj
def submit(cli, template_id, parameters_file, name, priority):
    """Submit a batch job."""
    async def _submit():
        await cli.initialize()
        
        with open(parameters_file, 'r') as f:
            parameters = json.load(f)
        
        job_priority = JobPriority[priority.upper()]
        
        with console.status("Submitting batch job..."):
            job_id = await cli.batch_processor.submit_template_job(
                template_id=template_id,
                parameters=parameters,
                job_name=name,
                priority=job_priority
            )
        
        console.print(f"✅ Batch job submitted: {job_id}", style="green")
        console.print(f"   Template: {template_id}")
        console.print(f"   Priority: {priority}")
    
    asyncio.run(_submit())

@batch.command()
@click.pass_obj
def list(cli):
    """List batch jobs."""
    async def _list():
        await cli.initialize()
        
        jobs = cli.batch_processor.list_jobs()
        
        if not jobs:
            console.print("No batch jobs found", style="yellow")
            return
        
        table = Table(title="Batch Jobs")
        table.add_column("Job ID", style="cyan")
        table.add_column("Name")
        table.add_column("Status")
        table.add_column("Priority")
        table.add_column("Created")
        table.add_column("Progress")
        
        for job in jobs:
            status_style = {
                'queued': 'yellow',
                'running': 'blue',
                'completed': 'green',
                'failed': 'red',
                'cancelled': 'orange'
            }.get(job.status.value, 'white')
            
            created_time = time.strftime("%H:%M:%S", time.localtime(job.created_time))
            
            progress_text = ""
            if job.status.value == 'running' and job.start_time:
                elapsed = time.time() - job.start_time
                progress_text = f"{elapsed:.0f}s"
            elif job.retry_count > 0:
                progress_text = f"Retry {job.retry_count}/{job.max_retries}"
            
            table.add_row(
                job.job_id[:8] + "...",
                job.job_name,
                f"[{status_style}]{job.status.value.title()}[/{status_style}]",
                job.priority.value,
                created_time,
                progress_text
            )
        
        console.print(table)
    
    asyncio.run(_list())

@batch.command()
@click.pass_obj
def status(cli):
    """Show batch processor status."""
    async def _status():
        await cli.initialize()
        
        status = cli.batch_processor.get_queue_status()
        
        table = Table(title="Batch Processor Status")
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")
        
        table.add_row("Running", "✅ Yes" if status['running'] else "❌ No")
        table.add_row("Queue Size", str(status['queue_size']))
        table.add_row("Running Jobs", f"{status['running_jobs']}/{status['max_concurrent']}")
        table.add_row("Total Jobs", str(status['total_jobs']))
        table.add_row("Statistics", f"✅ {status['statistics']['completed_jobs']} completed, ❌ {status['statistics']['failed_jobs']} failed")
        
        console.print(table)
    
    asyncio.run(_status())

# Quick automation commands

@redbyte_ai.command()
@click.argument('camera_ids', nargs=-1, required=True)
@click.argument('turntable_id')
@click.option('--steps', '-s', default=36, help='Number of positions (default: 36)')
@click.option('--speed', default=5.0, help='Turntable speed in RPM')
@click.pass_obj
def capture_360(cli, camera_ids, turntable_id, steps, speed):
    """Quick 360-degree capture workflow."""
    async def _capture_360():
        await cli.initialize()
        
        parameters = {
            "camera_ids": list(camera_ids),
            "turntable_id": turntable_id,
            "steps": steps,
            "speed_rpm": speed,
            "capture_settings": {"quality": 95, "format": "jpeg"}
        }
        
        console.print(f"🔄 Starting 360° capture with {len(camera_ids)} cameras...", style="blue")
        console.print(f"   Turntable: {turntable_id}")
        console.print(f"   Positions: {steps} ({360/steps:.1f}° intervals)")
        console.print(f"   Speed: {speed} RPM")
        
        # Create and execute workflow
        with console.status("Creating workflow..."):
            workflow = cli.template_registry.create_workflow_from_template(
                "360_capture", parameters
            )
            cli.workflow_engine.register_workflow(workflow)
            execution_id = await cli.workflow_engine.execute_workflow(workflow.workflow_id)
        
        # Monitor progress
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            
            task = progress.add_task("Executing 360° capture...", total=steps)
            completed = 0
            
            while True:
                execution = cli.workflow_engine.get_execution_status(execution_id)
                if not execution:
                    break
                
                # Count completed capture steps
                new_completed = len([s for s in execution.completed_steps if s.startswith('capture_')])
                if new_completed > completed:
                    completed = new_completed
                    progress.update(task, completed=completed)
                
                if execution.status.value in ['completed', 'failed', 'cancelled']:
                    break
                
                await asyncio.sleep(0.5)
        
        # Final status
        execution = cli.workflow_engine.get_execution_status(execution_id)
        if execution and execution.status.value == 'completed':
            console.print(f"✅ 360° capture completed successfully!", style="green")
            if execution.start_time and execution.end_time:
                duration = execution.end_time - execution.start_time
                console.print(f"   Duration: {duration:.1f}s")
                console.print(f"   Average per position: {duration/steps:.1f}s")
        else:
            console.print(f"❌ 360° capture failed", style="red")
    
    asyncio.run(_capture_360())

if __name__ == '__main__':
    try:
        redbyte_ai()
    except KeyboardInterrupt:
        console.print("\n👋 RedByteAi CLI interrupted by user", style="yellow")
        sys.exit(1)
    except Exception as e:
        console.print(f"\n❌ RedByteAi CLI error: {e}", style="red")
        sys.exit(1) 