"""
Base Camera Interface for PhotoRobot HAL.

This module defines the abstract base class that all camera controllers must implement,
ensuring a consistent interface for camera operations across different hardware types.
"""

import abc
import asyncio
from typing import Dict, Any, Optional, Union, Tuple
import logging

from ..utils.exceptions import (
    CameraConnectionError,
    CameraCaptureError,
    CameraOperationError,
    CameraPTZError,
    CameraParameterError,
    OperationNotSupportedError
)

logger = logging.getLogger(__name__)

class BaseCamera(abc.ABC):
    """
    Abstract base class for all camera controllers.
    
    This class defines the common interface that all camera implementations must provide,
    ensuring consistent behavior across different camera types (Axis, ONVIF, Allied Vision, etc.).
    
    All methods involving I/O operations are async to support PhotoRobot's asyncio architecture.
    """
    
    def __init__(self, camera_id: str):
        """
        Initialize the base camera controller.
        
        Args:
            camera_id: Unique identifier for this camera instance
        """
        self.camera_id = camera_id
        self.logger = logging.getLogger(f"{__name__}.{camera_id}")
        self._connected = False
        self._config: Dict[str, Any] = {}
    
    @property
    def connected(self) -> bool:
        """Return True if camera is currently connected."""
        return self._connected
    
    @property
    def config(self) -> Dict[str, Any]:
        """Return the current camera configuration."""
        return self._config.copy()
    
    # Core Connection Methods
    
    @abc.abstractmethod
    async def connect(self, config: Dict[str, Any]) -> None:
        """
        Establish connection to the camera.
        
        Args:
            config: Camera configuration dictionary containing connection parameters
                   (ip, username, password, port, etc.)
        
        Raises:
            CameraConnectionError: If connection fails
        """
        pass
    
    @abc.abstractmethod
    async def disconnect(self) -> None:
        """
        Close the connection to the camera.
        
        Should gracefully handle cases where camera is already disconnected.
        """
        pass
    
    # Image Capture Methods
    
    @abc.abstractmethod
    async def capture_still(self, settings: Optional[Dict[str, Any]] = None) -> bytes:
        """
        Trigger a still image capture.
        
        Args:
            settings: Optional capture settings (resolution, format, quality, etc.)
                     If None, uses camera defaults.
        
        Returns:
            Image data as bytes
        
        Raises:
            CameraCaptureError: If capture fails
            CameraConnectionError: If camera is not connected
        """
        pass
    
    @abc.abstractmethod
    async def start_video_recording(self, settings: Optional[Dict[str, Any]] = None) -> str:
        """
        Start video recording.
        
        Args:
            settings: Optional recording settings (resolution, format, bitrate, etc.)
        
        Returns:
            Recording identifier or path
        
        Raises:
            CameraOperationError: If recording start fails
            CameraConnectionError: If camera is not connected
        """
        pass
    
    @abc.abstractmethod
    async def stop_video_recording(self) -> str:
        """
        Stop video recording.
        
        Returns:
            Path or identifier of the recorded video file/stream
        
        Raises:
            CameraOperationError: If recording stop fails
        """
        pass
    
    # PTZ (Pan-Tilt-Zoom) Methods
    
    @abc.abstractmethod
    async def get_ptz_capabilities(self) -> Dict[str, Any]:
        """
        Get the camera's PTZ capabilities.
        
        Returns:
            Dictionary describing PTZ capabilities:
            {
                'pan': {'min': -180, 'max': 180, 'step': 0.1},
                'tilt': {'min': -90, 'max': 90, 'step': 0.1},
                'zoom': {'min': 1, 'max': 20, 'step': 0.1},
                'speeds': {'min': 0.1, 'max': 1.0},
                'presets': True/False,
                'continuous_move': True/False
            }
            
            Returns empty dict {} if camera has no PTZ capabilities.
        """
        pass
    
    @abc.abstractmethod
    async def set_ptz_position(
        self, 
        pan: Optional[float] = None, 
        tilt: Optional[float] = None, 
        zoom: Optional[float] = None, 
        speed: float = 0.5
    ) -> None:
        """
        Move camera to specified absolute PTZ position.
        
        Args:
            pan: Pan position in degrees (-180 to 180). None to leave unchanged.
            tilt: Tilt position in degrees (-90 to 90). None to leave unchanged.
            zoom: Zoom level (camera-specific range). None to leave unchanged.
            speed: Movement speed (0.0 to 1.0, where 1.0 is maximum speed)
        
        Raises:
            CameraPTZError: If PTZ operation fails
            OperationNotSupportedError: If camera doesn't support PTZ
        """
        pass
    
    @abc.abstractmethod
    async def get_current_ptz_position(self) -> Dict[str, float]:
        """
        Get the current PTZ position.
        
        Returns:
            Dictionary with current position:
            {'pan': 0.0, 'tilt': 0.0, 'zoom': 1.0}
        
        Raises:
            CameraPTZError: If position query fails
            OperationNotSupportedError: If camera doesn't support PTZ
        """
        pass
    
    # Status and Information Methods
    
    @abc.abstractmethod
    async def get_status(self) -> Dict[str, Any]:
        """
        Get comprehensive camera status information.
        
        Returns:
            Dictionary with status information:
            {
                'connected': True/False,
                'recording': True/False,
                'error_state': None or error description,
                'temperature': temperature if available,
                'ptp_sync_status': {...} if PTP capable,
                'ntp_sync_status': {...} if NTP configured,
                'storage_info': {...} if applicable,
                'firmware_version': version string,
                'model': camera model,
                'serial_number': device serial if available
            }
        """
        pass
    
    # Configuration Methods
    
    @abc.abstractmethod
    async def configure_setting(self, setting_name: str, value: Any) -> None:
        """
        Configure a specific camera setting.
        
        Args:
            setting_name: Name of the setting to configure. Common settings include:
                         - 'resolution': (width, height) tuple
                         - 'exposure_mode': 'auto', 'manual', 'aperture_priority', etc.
                         - 'white_balance_auto': True/False
                         - 'image_format': 'jpeg', 'png', 'raw', etc.
                         - 'quality': 0-100 for JPEG quality
                         - 'fps': frames per second for video
                         - 'ptp_mode': 'master', 'slave', 'off' (for PTP-capable cameras)
                         - 'ntp_server': NTP server IP/hostname
            value: Value to set for the setting
        
        Raises:
            CameraParameterError: If setting configuration fails
            OperationNotSupportedError: If setting is not supported
        """
        pass
    
    @abc.abstractmethod
    async def get_setting(self, setting_name: str) -> Any:
        """
        Get the current value of a camera setting.
        
        Args:
            setting_name: Name of the setting to query
        
        Returns:
            Current value of the setting
        
        Raises:
            CameraParameterError: If setting query fails
            OperationNotSupportedError: If setting is not supported
        """
        pass
    
    # Utility Methods (with default implementations)
    
    async def get_device_info(self) -> Dict[str, str]:
        """
        Get basic device information.
        
        Returns:
            Dictionary with device info:
            {'model': '', 'manufacturer': '', 'serial_number': '', 'firmware_version': ''}
        
        Default implementation extracts info from get_status().
        Subclasses can override for more efficient implementation.
        """
        try:
            status = await self.get_status()
            return {
                'model': status.get('model', 'Unknown'),
                'manufacturer': status.get('manufacturer', 'Unknown'),
                'serial_number': status.get('serial_number', 'Unknown'),
                'firmware_version': status.get('firmware_version', 'Unknown')
            }
        except Exception as e:
            self.logger.warning(f"Failed to get device info: {e}")
            return {
                'model': 'Unknown',
                'manufacturer': 'Unknown', 
                'serial_number': 'Unknown',
                'firmware_version': 'Unknown'
            }
    
    async def is_recording(self) -> bool:
        """
        Check if camera is currently recording.
        
        Returns:
            True if camera is recording, False otherwise
        """
        try:
            status = await self.get_status()
            return status.get('recording', False)
        except Exception as e:
            self.logger.warning(f"Failed to check recording status: {e}")
            return False
    
    async def has_ptz_capabilities(self) -> bool:
        """
        Check if camera supports PTZ operations.
        
        Returns:
            True if camera supports PTZ, False otherwise
        """
        try:
            capabilities = await self.get_ptz_capabilities()
            return bool(capabilities)
        except OperationNotSupportedError:
            return False
        except Exception as e:
            self.logger.warning(f"Failed to check PTZ capabilities: {e}")
            return False
    
    # Context Manager Support
    
    async def __aenter__(self):
        """Async context manager entry."""
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit - ensures disconnect."""
        if self._connected:
            try:
                await self.disconnect()
            except Exception as e:
                self.logger.error(f"Error during disconnect in context manager: {e}")
    
    # Validation Helpers
    
    def _validate_connected(self) -> None:
        """
        Validate that camera is connected.
        
        Raises:
            CameraConnectionError: If camera is not connected
        """
        if not self._connected:
            raise CameraConnectionError(f"Camera {self.camera_id} is not connected")
    
    def _validate_ptz_parameters(
        self, 
        pan: Optional[float] = None, 
        tilt: Optional[float] = None, 
        zoom: Optional[float] = None,
        speed: float = 0.5
    ) -> None:
        """
        Validate PTZ parameters are within reasonable ranges.
        
        Args:
            pan: Pan angle in degrees
            tilt: Tilt angle in degrees  
            zoom: Zoom level
            speed: Movement speed (0.0 to 1.0)
        
        Raises:
            CameraParameterError: If parameters are invalid
        """
        if speed < 0.0 or speed > 1.0:
            raise CameraParameterError(f"Speed must be between 0.0 and 1.0, got {speed}")
        
        if pan is not None and (pan < -180 or pan > 180):
            raise CameraParameterError(f"Pan must be between -180 and 180 degrees, got {pan}")
        
        if tilt is not None and (tilt < -90 or tilt > 90):
            raise CameraParameterError(f"Tilt must be between -90 and 90 degrees, got {tilt}")
        
        if zoom is not None and zoom < 0:
            raise CameraParameterError(f"Zoom must be positive, got {zoom}")
    
    def __repr__(self) -> str:
        """String representation of the camera."""
        status = "connected" if self._connected else "disconnected"
        return f"{self.__class__.__name__}(id='{self.camera_id}', status='{status}')" 