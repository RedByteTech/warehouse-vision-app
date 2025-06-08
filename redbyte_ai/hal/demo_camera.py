"""
Demo Camera Controller for Testing and Simulation.

This module provides a simulated camera controller that implements the BaseCamera interface
for testing and demonstration purposes when real cameras are not available.
"""

import asyncio
import logging
import time
from typing import Dict, Any, Optional, Union, Tuple
import random
import io

from .base_camera import BaseCamera
from ..utils.exceptions import (
    CameraConnectionError,
    CameraCaptureError,
    CameraOperationError,
    CameraPTZError,
    CameraParameterError,
    OperationNotSupportedError
)

logger = logging.getLogger(__name__)

class DemoCameraController(BaseCamera):
    """
    Demo camera controller for testing and simulation.
    
    This controller simulates all camera operations without requiring actual hardware,
    making it useful for development, testing, and demonstrations.
    """
    
    def __init__(self, camera_id: str):
        """
        Initialize the demo camera controller.
        
        Args:
            camera_id: Unique identifier for this camera instance
        """
        super().__init__(camera_id)
        
        # Simulation state
        self._simulated_ip = None
        self._simulated_model = "Demo Camera"
        self._simulated_serial = f"DEMO_{camera_id.upper()}"
        
        # PTZ simulation state
        self._ptz_pan = 0.0
        self._ptz_tilt = 0.0
        self._ptz_zoom = 1.0
        
        # Recording state
        self._recording = False
        self._recording_start_time = None
        
        # Settings
        self._settings = {
            'resolution': (1920, 1080),
            'quality': 95,
            'format': 'jpeg',
            'exposure': 'auto',
            'white_balance': 'auto'
        }
        
        self.logger.info(f"Demo camera {camera_id} initialized")
    
    async def connect(self, config: Dict[str, Any]) -> None:
        """
        Simulate connection to the camera.
        
        Args:
            config: Camera configuration dictionary
        
        Raises:
            CameraConnectionError: If configuration is invalid
        """
        self.logger.info(f"Connecting to demo camera {self.camera_id}")
        
        # Validate required config fields
        if not config.get('ip'):
            raise CameraConnectionError("IP address is required in config")
        
        # Store config
        self._config = config.copy()
        self._simulated_ip = config['ip']
        
        # Simulate connection delay
        await asyncio.sleep(0.1)
        
        # Simulate occasional connection failures for testing
        if config.get('simulate_failure', False):
            raise CameraConnectionError("Simulated connection failure")
        
        self._connected = True
        self.logger.info(f"Demo camera {self.camera_id} connected to {self._simulated_ip}")
    
    async def disconnect(self) -> None:
        """
        Simulate disconnection from the camera.
        """
        if self._connected:
            self.logger.info(f"Disconnecting demo camera {self.camera_id}")
            
            # Stop any ongoing recording
            if self._recording:
                await self.stop_video_recording()
            
            self._connected = False
            self.logger.info(f"Demo camera {self.camera_id} disconnected")
    
    async def capture_still(self, settings: Optional[Dict[str, Any]] = None) -> bytes:
        """
        Simulate still image capture.
        
        Args:
            settings: Optional capture settings
        
        Returns:
            Simulated image data as bytes
        
        Raises:
            CameraCaptureError: If capture fails
            CameraConnectionError: If camera is not connected
        """
        if not self._connected:
            raise CameraConnectionError("Camera not connected")
        
        self.logger.info(f"Capturing still image from demo camera {self.camera_id}")
        
        # Merge settings
        capture_settings = self._settings.copy()
        if settings:
            capture_settings.update(settings)
        
        # Simulate capture delay
        await asyncio.sleep(0.2)
        
        # Simulate occasional capture failures
        if random.random() < 0.05:  # 5% failure rate
            raise CameraCaptureError("Simulated capture failure")
        
        # Generate fake image data
        width, height = capture_settings.get('resolution', (1920, 1080))
        quality = capture_settings.get('quality', 95)
        format_type = capture_settings.get('format', 'jpeg')
        
        # Create a simple fake image header (JPEG-like)
        fake_image_data = self._generate_fake_image_data(width, height, quality, format_type)
        
        self.logger.info(f"Demo camera {self.camera_id} captured {len(fake_image_data)} bytes")
        return fake_image_data
    
    async def start_video_recording(self, settings: Optional[Dict[str, Any]] = None) -> str:
        """
        Simulate starting video recording.
        
        Args:
            settings: Optional recording settings
        
        Returns:
            Recording identifier
        
        Raises:
            CameraOperationError: If recording start fails
            CameraConnectionError: If camera is not connected
        """
        if not self._connected:
            raise CameraConnectionError("Camera not connected")
        
        if self._recording:
            raise CameraOperationError("Recording already in progress")
        
        self.logger.info(f"Starting video recording on demo camera {self.camera_id}")
        
        # Simulate recording start delay
        await asyncio.sleep(0.1)
        
        self._recording = True
        self._recording_start_time = time.time()
        
        recording_id = f"demo_recording_{self.camera_id}_{int(self._recording_start_time)}"
        self.logger.info(f"Demo camera {self.camera_id} started recording: {recording_id}")
        
        return recording_id
    
    async def stop_video_recording(self) -> str:
        """
        Simulate stopping video recording.
        
        Returns:
            Path to recorded video file
        
        Raises:
            CameraOperationError: If recording stop fails
        """
        if not self._recording:
            raise CameraOperationError("No recording in progress")
        
        self.logger.info(f"Stopping video recording on demo camera {self.camera_id}")
        
        # Simulate recording stop delay
        await asyncio.sleep(0.1)
        
        duration = time.time() - self._recording_start_time
        self._recording = False
        self._recording_start_time = None
        
        video_path = f"demo_outputs/video_{self.camera_id}_{int(time.time())}.mp4"
        self.logger.info(f"Demo camera {self.camera_id} stopped recording: {video_path} ({duration:.1f}s)")
        
        return video_path
    
    async def get_ptz_capabilities(self) -> Dict[str, Any]:
        """
        Get simulated PTZ capabilities.
        
        Returns:
            PTZ capabilities dictionary
        """
        return {
            'pan': {'min': -180.0, 'max': 180.0, 'step': 0.1},
            'tilt': {'min': -90.0, 'max': 90.0, 'step': 0.1},
            'zoom': {'min': 1.0, 'max': 20.0, 'step': 0.1},
            'speeds': {'min': 0.1, 'max': 1.0},
            'presets': True,
            'continuous_move': True,
            'absolute_move': True,
            'relative_move': True
        }
    
    async def set_ptz_position(
        self, 
        pan: Optional[float] = None, 
        tilt: Optional[float] = None, 
        zoom: Optional[float] = None, 
        speed: float = 0.5
    ) -> None:
        """
        Simulate PTZ movement.
        
        Args:
            pan: Pan position in degrees
            tilt: Tilt position in degrees
            zoom: Zoom level
            speed: Movement speed (0.0 to 1.0)
        
        Raises:
            CameraPTZError: If PTZ operation fails
            CameraConnectionError: If camera is not connected
        """
        if not self._connected:
            raise CameraConnectionError("Camera not connected")
        
        self.logger.info(f"Moving demo camera {self.camera_id} PTZ: pan={pan}, tilt={tilt}, zoom={zoom}, speed={speed}")
        
        # Validate ranges
        if pan is not None:
            if not -180.0 <= pan <= 180.0:
                raise CameraPTZError(f"Pan value {pan} out of range [-180, 180]")
            self._ptz_pan = pan
        
        if tilt is not None:
            if not -90.0 <= tilt <= 90.0:
                raise CameraPTZError(f"Tilt value {tilt} out of range [-90, 90]")
            self._ptz_tilt = tilt
        
        if zoom is not None:
            if not 1.0 <= zoom <= 20.0:
                raise CameraPTZError(f"Zoom value {zoom} out of range [1, 20]")
            self._ptz_zoom = zoom
        
        # Simulate movement time based on distance and speed
        movement_time = (1.0 - speed) * 2.0 + 0.1  # 0.1 to 2.1 seconds
        await asyncio.sleep(movement_time)
        
        self.logger.info(f"Demo camera {self.camera_id} PTZ movement completed")
    
    async def get_current_ptz_position(self) -> Dict[str, float]:
        """
        Get current simulated PTZ position.
        
        Returns:
            Current PTZ position
        
        Raises:
            CameraConnectionError: If camera is not connected
        """
        if not self._connected:
            raise CameraConnectionError("Camera not connected")
        
        return {
            'pan': self._ptz_pan,
            'tilt': self._ptz_tilt,
            'zoom': self._ptz_zoom
        }
    
    async def get_status(self) -> Dict[str, Any]:
        """
        Get simulated camera status.
        
        Returns:
            Camera status dictionary
        """
        return {
            'connected': self._connected,
            'model': self._simulated_model,
            'serial': self._simulated_serial,
            'ip': self._simulated_ip,
            'recording': self._recording,
            'ptz_position': {
                'pan': self._ptz_pan,
                'tilt': self._ptz_tilt,
                'zoom': self._ptz_zoom
            },
            'settings': self._settings.copy(),
            'error_state': None,
            'uptime': time.time() if self._connected else 0
        }
    
    async def configure_setting(self, setting_name: str, value: Any) -> None:
        """
        Configure a simulated camera setting.
        
        Args:
            setting_name: Name of the setting to configure
            value: Value to set
        
        Raises:
            CameraParameterError: If setting is invalid
            CameraConnectionError: If camera is not connected
        """
        if not self._connected:
            raise CameraConnectionError("Camera not connected")
        
        valid_settings = ['resolution', 'quality', 'format', 'exposure', 'white_balance']
        
        if setting_name not in valid_settings:
            raise CameraParameterError(f"Invalid setting: {setting_name}")
        
        self.logger.info(f"Setting {setting_name} = {value} on demo camera {self.camera_id}")
        
        # Simulate setting change delay
        await asyncio.sleep(0.1)
        
        self._settings[setting_name] = value
    
    async def get_setting(self, setting_name: str) -> Any:
        """
        Get a simulated camera setting.
        
        Args:
            setting_name: Name of the setting to get
        
        Returns:
            Setting value
        
        Raises:
            CameraParameterError: If setting is invalid
            CameraConnectionError: If camera is not connected
        """
        if not self._connected:
            raise CameraConnectionError("Camera not connected")
        
        if setting_name not in self._settings:
            raise CameraParameterError(f"Invalid setting: {setting_name}")
        
        return self._settings[setting_name]
    
    async def has_ptz_capabilities(self) -> bool:
        """
        Check if camera has PTZ capabilities.
        
        Returns:
            True (demo camera always has PTZ)
        """
        return True
    
    async def get_device_info(self) -> Dict[str, Any]:
        """
        Get simulated device information.
        
        Returns:
            Device information dictionary
        """
        return {
            'model': self._simulated_model,
            'serial_number': self._simulated_serial,
            'firmware_version': 'Demo 1.0.0',
            'hardware_id': f'demo_{self.camera_id}',
            'manufacturer': 'RedByteAi Demo',
            'capabilities': await self.get_ptz_capabilities()
        }
    
    def _generate_fake_image_data(self, width: int, height: int, quality: int, format_type: str) -> bytes:
        """
        Generate fake image data for simulation.
        
        Args:
            width: Image width
            height: Image height
            quality: Image quality
            format_type: Image format
        
        Returns:
            Fake image data as bytes
        """
        # Create a simple fake JPEG header and data
        fake_header = b'\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00'
        
        # Generate some pseudo-random data based on camera ID and timestamp
        seed = hash(self.camera_id + str(time.time())) % 1000
        data_size = (width * height * quality) // 1000  # Rough size estimation
        
        fake_data = bytes([
            (seed + i) % 256 for i in range(data_size)
        ])
        
        fake_footer = b'\xff\xd9'  # JPEG end marker
        
        return fake_header + fake_data + fake_footer 