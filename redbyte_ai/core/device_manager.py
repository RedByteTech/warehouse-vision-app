"""
Device Manager for PhotoRobot Core Control.

This module provides centralized management and coordination of multiple cameras,
turntables, and other devices in the PhotoRobot system.
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional, Union, Tuple
from dataclasses import dataclass
from enum import Enum
import time
import re

from ..hal.base_camera import BaseCamera
from ..hal.axis_camera import AxisVapixCameraController
from ..hal.onvif_camera import OnvifCameraController
from ..hal.demo_camera import DemoCameraController
from ..hal.turntable_control import SerialTurntableController
from ..utils.exceptions import (
    DeviceManagerError,
    DeviceNotFoundError,
    CameraConnectionError,
    TurntableConnectionError,
    OperationNotSupportedError
)
from ..utils.config_loader import ConfigLoader
from ..hal.discovery import discover_onvif_cameras, discover_axis_cameras

logger = logging.getLogger(__name__)

class DeviceType(Enum):
    """Enumeration of supported device types."""
    CAMERA = "camera"
    TURNTABLE = "turntable"

class DeviceStatus(Enum):
    """Enumeration of device status states."""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    ERROR = "error"
    BUSY = "busy"

@dataclass
class DeviceInfo:
    """Information about a managed device."""
    device_id: str
    device_type: DeviceType
    controller_type: str
    status: DeviceStatus
    config: Dict[str, Any]
    last_seen: float
    error_message: Optional[str] = None
    capabilities: Optional[Dict[str, Any]] = None

class DeviceManager:
    """
    Central manager for all PhotoRobot devices.
    
    Manages the lifecycle of cameras, turntables, and other hardware devices,
    providing unified access and coordination across the entire system.
    """
    
    def __init__(self, config_loader: Optional[ConfigLoader] = None):
        """
        Initialize the device manager.
        
        Args:
            config_loader: Configuration loader instance (creates default if None)
        """
        self.logger = logging.getLogger(f"{__name__}.DeviceManager")
        self._config_loader = config_loader or ConfigLoader()
        
        # Device registries
        self._cameras: Dict[str, BaseCamera] = {}
        self._turntables: Dict[str, SerialTurntableController] = {}
        self._device_info: Dict[str, DeviceInfo] = {}
        
        # State management
        self._initialized = False
        self._shutdown = False
        
        # Coordination locks
        self._device_locks: Dict[str, asyncio.Lock] = {}
        self._global_lock = asyncio.Lock()
        
        # Background tasks
        self._monitor_task: Optional[asyncio.Task] = None
        self._monitor_interval = 30.0  # seconds
    
    async def initialize(self) -> None:
        """
        Initialize the device manager and load configured devices.
        
        Raises:
            DeviceManagerError: If initialization fails
        """
        if self._initialized:
            self.logger.warning("Device manager already initialized")
            return
        
        try:
            self.logger.info("Initializing PhotoRobot Device Manager")
            
            # Load configuration
            self._config_loader.load_config()
            
            # Initialize configured cameras
            await self._initialize_cameras()
            
            # Initialize configured turntables
            await self._initialize_turntables()
            
            # Start device monitoring
            await self._start_monitoring()
            
            self._initialized = True
            self.logger.info(f"Device Manager initialized with {len(self._cameras)} cameras and {len(self._turntables)} turntables")
            
        except Exception as e:
            self._initialized = False
            raise DeviceManagerError(f"Failed to initialize device manager: {e}") from e
    
    async def shutdown(self) -> None:
        """
        Shutdown the device manager and disconnect all devices.
        """
        if self._shutdown:
            return
        
        self.logger.info("Shutting down Device Manager")
        self._shutdown = True
        
        # Stop monitoring
        if self._monitor_task and not self._monitor_task.done():
            self._monitor_task.cancel()
            try:
                await self._monitor_task
            except asyncio.CancelledError:
                pass
        
        # Disconnect all devices
        await self._disconnect_all_devices()
        
        # Clear registries
        self._cameras.clear()
        self._turntables.clear()
        self._device_info.clear()
        self._device_locks.clear()
        
        self.logger.info("Device Manager shutdown complete")
    
    # Device Discovery
    
    async def discover_devices(self, timeout: float = 10.0) -> List[Dict[str, Any]]:
        """
        Discover ONVIF and VAPIX cameras on the network.
        
        Args:
            timeout: Time to wait for discovery responses.
            
        Returns:
            A list of discovered devices, each as a dictionary.
        """
        self.logger.info(f"Starting network discovery for {timeout} seconds...")
        
        onvif_task = asyncio.create_task(discover_onvif_cameras(timeout))
        axis_task = asyncio.create_task(discover_axis_cameras(timeout))
        
        await asyncio.gather(onvif_task, axis_task)
        
        discovered_devices = []
        
        onvif_devices = onvif_task.result()
        if onvif_devices:
            for dev in onvif_devices:
                # Extract IP from EPR or XAddrs
                ip_address = None
                try:
                    # Try to get IP from XAddrs first
                    xaddrs = dev.getXAddrs()
                    if xaddrs:
                        # Parse IP from URL like http://192.168.1.100/onvif/device_service
                        for xaddr in xaddrs:
                            match = re.search(r'http://([^:/]+)', xaddr)
                            if match:
                                ip_address = match.group(1)
                                break
                    
                    if not ip_address:
                        # Try to get from EPR
                        epr = dev.getEPR()
                        match = re.search(r'(\d+\.\d+\.\d+\.\d+)', epr)
                        if match:
                            ip_address = match.group(1)
                    
                    if ip_address:
                        discovered_devices.append({
                            "ip": ip_address,
                            "type": "onvif",
                            "details": {"xaddrs": xaddrs, "epr": dev.getEPR()}
                        })
                except Exception as e:
                    self.logger.warning(f"Failed to parse ONVIF device info: {e}")
        
        axis_devices = axis_task.result()
        if axis_devices:
            for dev in axis_devices:
                # Avoid duplicates if a device supports both
                if not any(d['ip'] == dev['host'] for d in discovered_devices):
                    discovered_devices.append({
                        "ip": dev['host'],
                        "type": "axis_vapix",
                        "details": {"port": dev['port'], "model": dev['model']}
                    })

        self.logger.info(f"Discovered {len(discovered_devices)} devices")
        return discovered_devices
    
    # Device Registration and Management
    
    async def add_camera(
        self, 
        camera_id: str, 
        camera_type: str, 
        config: Dict[str, Any],
        auto_connect: bool = True
    ) -> None:
        """
        Add a camera to the device manager.
        
        Args:
            camera_id: Unique identifier for the camera
            camera_type: Camera controller type ('axis_vapix', 'onvif', etc.)
            config: Camera configuration dictionary
            auto_connect: Whether to automatically connect after adding
        
        Raises:
            DeviceManagerError: If camera addition fails
        """
        async with self._global_lock:
            if camera_id in self._cameras:
                raise DeviceManagerError(f"Camera {camera_id} already exists")
            
            try:
                # Create camera controller
                camera = self._create_camera_controller(camera_type, camera_id)
                
                # Register camera
                self._cameras[camera_id] = camera
                self._device_locks[camera_id] = asyncio.Lock()
                
                # Create device info
                device_info = DeviceInfo(
                    device_id=camera_id,
                    device_type=DeviceType.CAMERA,
                    controller_type=camera_type,
                    status=DeviceStatus.DISCONNECTED,
                    config=config.copy(),
                    last_seen=time.time()
                )
                self._device_info[camera_id] = device_info
                
                self.logger.info(f"Added camera {camera_id} ({camera_type})")
                
                # Auto-connect if requested
                if auto_connect:
                    await self.connect_device(camera_id)
                    
            except Exception as e:
                # Cleanup on error
                self._cameras.pop(camera_id, None)
                self._device_locks.pop(camera_id, None)
                self._device_info.pop(camera_id, None)
                raise DeviceManagerError(f"Failed to add camera {camera_id}: {e}") from e
    
    async def add_turntable(
        self, 
        turntable_id: str, 
        config: Dict[str, Any],
        auto_connect: bool = True
    ) -> None:
        """
        Add a turntable to the device manager.
        
        Args:
            turntable_id: Unique identifier for the turntable
            config: Turntable configuration dictionary
            auto_connect: Whether to automatically connect after adding
        
        Raises:
            DeviceManagerError: If turntable addition fails
        """
        async with self._global_lock:
            if turntable_id in self._turntables:
                raise DeviceManagerError(f"Turntable {turntable_id} already exists")
            
            try:
                # Create turntable controller
                turntable = SerialTurntableController(turntable_id)
                
                # Register turntable
                self._turntables[turntable_id] = turntable
                self._device_locks[turntable_id] = asyncio.Lock()
                
                # Create device info
                device_info = DeviceInfo(
                    device_id=turntable_id,
                    device_type=DeviceType.TURNTABLE,
                    controller_type="serial_stepper",
                    status=DeviceStatus.DISCONNECTED,
                    config=config.copy(),
                    last_seen=time.time()
                )
                self._device_info[turntable_id] = device_info
                
                self.logger.info(f"Added turntable {turntable_id}")
                
                # Auto-connect if requested
                if auto_connect:
                    await self.connect_device(turntable_id)
                    
            except Exception as e:
                # Cleanup on error
                self._turntables.pop(turntable_id, None)
                self._device_locks.pop(turntable_id, None)
                self._device_info.pop(turntable_id, None)
                raise DeviceManagerError(f"Failed to add turntable {turntable_id}: {e}") from e
    
    async def remove_device(self, device_id: str) -> None:
        """
        Remove a device from the manager.
        
        Args:
            device_id: ID of device to remove
        
        Raises:
            DeviceNotFoundError: If device doesn't exist
        """
        async with self._global_lock:
            if device_id not in self._device_info:
                raise DeviceNotFoundError(f"Device {device_id} not found")
            
            try:
                # Disconnect device first
                await self.disconnect_device(device_id)
                
                # Remove from registries
                self._cameras.pop(device_id, None)
                self._turntables.pop(device_id, None)
                self._device_info.pop(device_id, None)
                self._device_locks.pop(device_id, None)
                
                self.logger.info(f"Removed device {device_id}")
                
            except Exception as e:
                raise DeviceManagerError(f"Failed to remove device {device_id}: {e}") from e
    
    # Device Connection Management
    
    async def connect_device(self, device_id: str) -> None:
        """
        Connect a specific device.
        
        Args:
            device_id: ID of device to connect
        
        Raises:
            DeviceNotFoundError: If device doesn't exist
            DeviceManagerError: If connection fails
        """
        if device_id not in self._device_info:
            raise DeviceNotFoundError(f"Device {device_id} not found")
        
        async with self._device_locks[device_id]:
            device_info = self._device_info[device_id]
            
            if device_info.status == DeviceStatus.CONNECTED:
                self.logger.debug(f"Device {device_id} already connected")
                return
            
            try:
                device_info.status = DeviceStatus.CONNECTING
                self.logger.info(f"Connecting to device {device_id}")
                
                if device_info.device_type == DeviceType.CAMERA:
                    camera = self._cameras[device_id]
                    await camera.connect(device_info.config)
                    
                    # Get capabilities after connection
                    try:
                        capabilities = {}
                        if await camera.has_ptz_capabilities():
                            capabilities['ptz'] = await camera.get_ptz_capabilities()
                        device_info.capabilities = capabilities
                    except Exception as e:
                        self.logger.warning(f"Failed to get capabilities for {device_id}: {e}")
                
                elif device_info.device_type == DeviceType.TURNTABLE:
                    turntable = self._turntables[device_id]
                    await turntable.connect(device_info.config)
                
                device_info.status = DeviceStatus.CONNECTED
                device_info.last_seen = time.time()
                device_info.error_message = None
                
                self.logger.info(f"Successfully connected to device {device_id}")
                
            except Exception as e:
                device_info.status = DeviceStatus.ERROR
                device_info.error_message = str(e)
                self.logger.error(f"Failed to connect to device {device_id}: {e}")
                raise DeviceManagerError(f"Failed to connect to device {device_id}: {e}") from e
    
    async def disconnect_device(self, device_id: str) -> None:
        """
        Disconnect a specific device.
        
        Args:
            device_id: ID of device to disconnect
        
        Raises:
            DeviceNotFoundError: If device doesn't exist
        """
        if device_id not in self._device_info:
            raise DeviceNotFoundError(f"Device {device_id} not found")
        
        async with self._device_locks[device_id]:
            device_info = self._device_info[device_id]
            
            try:
                if device_info.device_type == DeviceType.CAMERA and device_id in self._cameras:
                    await self._cameras[device_id].disconnect()
                elif device_info.device_type == DeviceType.TURNTABLE and device_id in self._turntables:
                    await self._turntables[device_id].disconnect()
                
                device_info.status = DeviceStatus.DISCONNECTED
                device_info.error_message = None
                
                self.logger.info(f"Disconnected device {device_id}")
                
            except Exception as e:
                device_info.status = DeviceStatus.ERROR
                device_info.error_message = str(e)
                self.logger.error(f"Error disconnecting device {device_id}: {e}")
    
    async def connect_all_devices(self) -> Dict[str, bool]:
        """
        Connect all registered devices.
        
        Returns:
            Dictionary mapping device_id to connection success status
        """
        results = {}
        
        for device_id in self._device_info.keys():
            try:
                await self.connect_device(device_id)
                results[device_id] = True
            except Exception as e:
                self.logger.error(f"Failed to connect device {device_id}: {e}")
                results[device_id] = False
        
        return results
    
    # Device Access Methods
    
    def get_camera(self, camera_id: str) -> BaseCamera:
        """
        Get a camera controller by ID.
        
        Args:
            camera_id: Camera identifier
        
        Returns:
            Camera controller instance
        
        Raises:
            DeviceNotFoundError: If camera doesn't exist
        """
        if camera_id not in self._cameras:
            raise DeviceNotFoundError(f"Camera {camera_id} not found")
        return self._cameras[camera_id]
    
    def get_turntable(self, turntable_id: str) -> SerialTurntableController:
        """
        Get a turntable controller by ID.
        
        Args:
            turntable_id: Turntable identifier
        
        Returns:
            Turntable controller instance
        
        Raises:
            DeviceNotFoundError: If turntable doesn't exist
        """
        if turntable_id not in self._turntables:
            raise DeviceNotFoundError(f"Turntable {turntable_id} not found")
        return self._turntables[turntable_id]
    
    def get_device_info(self, device_id: str) -> DeviceInfo:
        """
        Get device information.
        
        Args:
            device_id: Device identifier
        
        Returns:
            Device information object
        
        Raises:
            DeviceNotFoundError: If device doesn't exist
        """
        if device_id not in self._device_info:
            raise DeviceNotFoundError(f"Device {device_id} not found")
        return self._device_info[device_id]
    
    def list_cameras(self) -> List[str]:
        """Get list of all registered camera IDs."""
        return list(self._cameras.keys())
    
    def list_turntables(self) -> List[str]:
        """Get list of all registered turntable IDs."""
        return list(self._turntables.keys())
    
    def list_devices(self) -> List[str]:
        """Get list of all registered device IDs."""
        return list(self._device_info.keys())
    
    def get_connected_cameras(self) -> List[str]:
        """Get list of connected camera IDs."""
        return [
            device_id for device_id, info in self._device_info.items()
            if info.device_type == DeviceType.CAMERA and info.status == DeviceStatus.CONNECTED
        ]
    
    def get_connected_turntables(self) -> List[str]:
        """Get list of connected turntable IDs."""
        return [
            device_id for device_id, info in self._device_info.items()
            if info.device_type == DeviceType.TURNTABLE and info.status == DeviceStatus.CONNECTED
        ]
    
    # Status and Health Methods
    
    async def get_system_status(self) -> Dict[str, Any]:
        """
        Get comprehensive system status.
        
        Returns:
            System status dictionary
        """
        status = {
            'initialized': self._initialized,
            'total_devices': len(self._device_info),
            'connected_devices': 0,
            'devices': {},
            'summary': {
                'cameras': {'total': 0, 'connected': 0},
                'turntables': {'total': 0, 'connected': 0}
            }
        }
        
        for device_id, info in self._device_info.items():
            # Update device status
            try:
                if info.device_type == DeviceType.CAMERA and device_id in self._cameras:
                    camera = self._cameras[device_id]
                    if camera.connected:
                        device_status = await camera.get_status()
                    else:
                        device_status = {'connected': False}
                elif info.device_type == DeviceType.TURNTABLE and device_id in self._turntables:
                    turntable = self._turntables[device_id]
                    device_status = await turntable.get_status()
                else:
                    device_status = {'connected': False}
            except Exception as e:
                device_status = {'connected': False, 'error': str(e)}
            
            status['devices'][device_id] = {
                'type': info.device_type.value,
                'controller_type': info.controller_type,
                'status': info.status.value,
                'error_message': info.error_message,
                'last_seen': info.last_seen,
                'capabilities': info.capabilities,
                'device_status': device_status
            }
            
            # Update counters
            if info.status == DeviceStatus.CONNECTED:
                status['connected_devices'] += 1
            
            if info.device_type == DeviceType.CAMERA:
                status['summary']['cameras']['total'] += 1
                if info.status == DeviceStatus.CONNECTED:
                    status['summary']['cameras']['connected'] += 1
            elif info.device_type == DeviceType.TURNTABLE:
                status['summary']['turntables']['total'] += 1
                if info.status == DeviceStatus.CONNECTED:
                    status['summary']['turntables']['connected'] += 1
        
        return status
    
    async def health_check(self) -> Dict[str, Any]:
        """
        Perform health check on all devices.
        
        Returns:
            Health check results
        """
        health = {
            'overall_healthy': True,
            'devices': {},
            'issues': []
        }
        
        for device_id, info in self._device_info.items():
            device_health = {
                'healthy': True,
                'last_check': time.time(),
                'issues': []
            }
            
            try:
                if info.status != DeviceStatus.CONNECTED:
                    device_health['healthy'] = False
                    device_health['issues'].append(f"Device not connected: {info.status.value}")
                    
                elif info.device_type == DeviceType.CAMERA:
                    camera = self._cameras[device_id]
                    camera_status = await camera.get_status()
                    
                    if camera_status.get('error_state'):
                        device_health['healthy'] = False
                        device_health['issues'].append(f"Camera error: {camera_status['error_state']}")
                        
                elif info.device_type == DeviceType.TURNTABLE:
                    turntable = self._turntables[device_id]
                    turntable_status = await turntable.get_status()
                    
                    if not turntable_status.get('connected', False):
                        device_health['healthy'] = False
                        device_health['issues'].append("Turntable not connected")
                        
            except Exception as e:
                device_health['healthy'] = False
                device_health['issues'].append(f"Health check failed: {e}")
            
            health['devices'][device_id] = device_health
            
            if not device_health['healthy']:
                health['overall_healthy'] = False
                health['issues'].extend([f"{device_id}: {issue}" for issue in device_health['issues']])
        
        return health
    
    # Private Helper Methods
    
    async def _initialize_cameras(self) -> None:
        """Initialize cameras from configuration."""
        camera_configs = self._config_loader.get_camera_configs()
        
        for camera_config in camera_configs:
            camera_id = camera_config.get('id')
            camera_type = camera_config.get('type')
            
            if not camera_id or not camera_type:
                self.logger.warning(f"Skipping invalid camera config: {camera_config}")
                continue
            
            try:
                await self.add_camera(camera_id, camera_type, camera_config, auto_connect=False)
                self.logger.info(f"Loaded camera {camera_id} from configuration")
            except Exception as e:
                self.logger.error(f"Failed to load camera {camera_id}: {e}")
    
    async def _initialize_turntables(self) -> None:
        """Initialize turntables from configuration."""
        turntable_config = self._config_loader.get_turntable_config()
        
        if turntable_config and turntable_config.get('id'):
            turntable_id = turntable_config['id']
            
            try:
                await self.add_turntable(turntable_id, turntable_config, auto_connect=False)
                self.logger.info(f"Loaded turntable {turntable_id} from configuration")
            except Exception as e:
                self.logger.error(f"Failed to load turntable {turntable_id}: {e}")
    
    def _create_camera_controller(self, camera_type: str, camera_id: str) -> BaseCamera:
        """Create camera controller instance based on type."""
        if camera_type == 'axis_vapix':
            return AxisVapixCameraController(camera_id)
        elif camera_type == 'onvif':
            return OnvifCameraController(camera_id)
        elif camera_type == 'demo':
            return DemoCameraController(camera_id)
        else:
            raise DeviceManagerError(f"Unsupported camera type: {camera_type}")
    
    async def _start_monitoring(self) -> None:
        """Start background device monitoring."""
        if self._monitor_task is None or self._monitor_task.done():
            self._monitor_task = asyncio.create_task(self._monitor_devices())
    
    async def _monitor_devices(self) -> None:
        """Background task to monitor device health."""
        self.logger.info("Starting device monitoring")
        
        while not self._shutdown:
            try:
                await asyncio.sleep(self._monitor_interval)
                
                if self._shutdown:
                    break
                
                # Update device status
                for device_id, info in self._device_info.items():
                    if info.status == DeviceStatus.CONNECTED:
                        try:
                            # Quick connectivity check
                            if info.device_type == DeviceType.CAMERA:
                                camera = self._cameras[device_id]
                                if not camera.connected:
                                    info.status = DeviceStatus.ERROR
                                    info.error_message = "Camera connection lost"
                                else:
                                    info.last_seen = time.time()
                            elif info.device_type == DeviceType.TURNTABLE:
                                turntable = self._turntables[device_id]
                                if not turntable.connected:
                                    info.status = DeviceStatus.ERROR
                                    info.error_message = "Turntable connection lost"
                                else:
                                    info.last_seen = time.time()
                        except Exception as e:
                            self.logger.warning(f"Monitor check failed for {device_id}: {e}")
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in device monitoring: {e}")
        
        self.logger.info("Device monitoring stopped")
    
    async def _disconnect_all_devices(self) -> None:
        """Disconnect all devices."""
        tasks = []
        
        for device_id in list(self._device_info.keys()):
            try:
                task = asyncio.create_task(self.disconnect_device(device_id))
                tasks.append(task)
            except Exception as e:
                self.logger.error(f"Error scheduling disconnect for {device_id}: {e}")
        
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
    
    # Context Manager Support
    
    async def __aenter__(self):
        """Async context manager entry."""
        await self.initialize()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.shutdown() 