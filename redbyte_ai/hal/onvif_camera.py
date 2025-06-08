"""
ONVIF Generic Camera Controller for PhotoRobot HAL.

This module implements camera control for any ONVIF-compliant IP cameras.
Uses onvif-zeep-async library for asynchronous operation.
"""

import asyncio
import aiohttp
from typing import Dict, Any, Optional, List
import logging

try:
    from onvif import ONVIFCamera
    from onvif.exceptions import ONVIFError
    ONVIF_AVAILABLE = True
except ImportError:
    ONVIF_AVAILABLE = False
    ONVIFCamera = None
    ONVIFError = Exception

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

class OnvifCameraController(BaseCamera):
    """
    Generic ONVIF camera controller.
    
    Supports any ONVIF-compliant IP camera using the onvif-zeep-async library.
    """
    
    def __init__(self, camera_id: str):
        """
        Initialize ONVIF camera controller.
        
        Args:
            camera_id: Unique identifier for this camera
        """
        super().__init__(camera_id)
        
        if not ONVIF_AVAILABLE:
            raise ImportError(
                "onvif-zeep-async is required for ONVIF camera support. "
                "Install with: pip install onvif-zeep-async"
            )
        
        self._camera: Optional[ONVIFCamera] = None
        self._media_service = None
        self._ptz_service = None
        self._device_service = None
        self._imaging_service = None
        self._profiles: List[Any] = []
        self._active_profile = None
        self._ptz_capabilities = None
    
    async def connect(self, config: Dict[str, Any]) -> None:
        """
        Connect to ONVIF camera.
        
        Args:
            config: Configuration dictionary with keys:
                   - ip: Camera IP address (required)
                   - port: ONVIF port (default: 80)
                   - username: Authentication username (required)
                   - password: Authentication password (required)
                   - timeout: Connection timeout in seconds (default: 10)
        
        Raises:
            CameraConnectionError: If connection fails
        """
        try:
            # Validate required config
            required_keys = ['ip', 'username', 'password']
            for key in required_keys:
                if key not in config:
                    raise CameraConnectionError(f"Missing required config key: {key}")
            
            # Store configuration
            self._config = config.copy()
            
            # Create ONVIF camera instance
            ip = config['ip']
            port = config.get('port', 80)
            username = config['username']
            password = config['password']
            
            self.logger.info(f"Connecting to ONVIF camera at {ip}:{port}")
            
            # Create camera instance
            self._camera = ONVIFCamera(ip, port, username, password)
            
            # Update service endpoints
            await self._camera.update_xaddrs()
            
            # Initialize services
            await self._initialize_services()
            
            # Get media profiles
            await self._get_media_profiles()
            
            self._connected = True
            self.logger.info(f"Successfully connected to ONVIF camera at {ip}")
            
        except Exception as e:
            self._connected = False
            self._camera = None
            
            if isinstance(e, CameraConnectionError):
                raise
            elif isinstance(e, ONVIFError):
                raise CameraConnectionError(f"ONVIF error: {e}") from e
            else:
                raise CameraConnectionError(f"Failed to connect to ONVIF camera: {e}") from e
    
    async def disconnect(self) -> None:
        """Disconnect from the ONVIF camera."""
        self._connected = False
        
        # Clean up services
        self._media_service = None
        self._ptz_service = None
        self._device_service = None
        self._imaging_service = None
        self._profiles = []
        self._active_profile = None
        self._ptz_capabilities = None
        
        # Note: ONVIFCamera doesn't have an explicit disconnect method
        self._camera = None
        
        self.logger.info(f"Disconnected from ONVIF camera {self.camera_id}")
    
    async def capture_still(self, settings: Optional[Dict[str, Any]] = None) -> bytes:
        """
        Capture a still image from the ONVIF camera.
        
        Args:
            settings: Optional capture settings:
                     - profile_index: Media profile index to use (default: 0)
        
        Returns:
            Image data as bytes
        
        Raises:
            CameraCaptureError: If capture fails
        """
        self._validate_connected()
        
        try:
            # Select media profile
            profile_index = 0
            if settings and 'profile_index' in settings:
                profile_index = int(settings['profile_index'])
            
            if profile_index >= len(self._profiles):
                raise CameraCaptureError(f"Profile index {profile_index} not available")
            
            profile = self._profiles[profile_index]
            profile_token = profile.token
            
            self.logger.debug(f"Capturing image using profile: {profile_token}")
            
            # Get snapshot URI
            snapshot_request = self._media_service.create_type('GetSnapshotUri')
            snapshot_request.ProfileToken = profile_token
            
            snapshot_response = await self._media_service.GetSnapshotUri(snapshot_request)
            
            snapshot_uri = snapshot_response.Uri
            self.logger.debug(f"Snapshot URI: {snapshot_uri}")
            
            # Download image from snapshot URI
            async with aiohttp.ClientSession() as session:
                # Add authentication if needed
                auth = aiohttp.BasicAuth(
                    self._config['username'], 
                    self._config['password']
                )
                
                async with session.get(snapshot_uri, auth=auth) as response:
                    if response.status == 200:
                        image_data = await response.read()
                        self.logger.info(f"Captured image: {len(image_data)} bytes")
                        return image_data
                    else:
                        error_text = await response.text()
                        raise CameraCaptureError(f"HTTP {response.status}: {error_text}")
                        
        except Exception as e:
            if isinstance(e, CameraCaptureError):
                raise
            elif isinstance(e, ONVIFError):
                raise CameraCaptureError(f"ONVIF capture error: {e}") from e
            else:
                raise CameraCaptureError(f"Unexpected error during capture: {e}") from e
    
    async def start_video_recording(self, settings: Optional[Dict[str, Any]] = None) -> str:
        """
        Start video recording (returns RTSP stream URL for ONVIF cameras).
        
        Args:
            settings: Optional recording settings:
                     - profile_index: Media profile index to use (default: 0)
        
        Returns:
            RTSP stream URL for accessing the video stream
        
        Raises:
            CameraOperationError: If recording start fails
        """
        self._validate_connected()
        
        try:
            # Select media profile
            profile_index = 0
            if settings and 'profile_index' in settings:
                profile_index = int(settings['profile_index'])
            
            if profile_index >= len(self._profiles):
                raise CameraOperationError(f"Profile index {profile_index} not available")
            
            profile = self._profiles[profile_index]
            profile_token = profile.token
            
            # Get stream URI
            stream_request = self._media_service.create_type('GetStreamUri')
            stream_request.StreamSetup = self._media_service.create_type('StreamSetup')
            stream_request.StreamSetup.Stream = 'RTP-Unicast'
            stream_request.StreamSetup.Transport = self._media_service.create_type('Transport')
            stream_request.StreamSetup.Transport.Protocol = 'RTSP'
            stream_request.ProfileToken = profile_token
            
            stream_response = await self._media_service.GetStreamUri(stream_request)
            
            rtsp_uri = stream_response.Uri
            self.logger.info(f"RTSP stream URI for {self.camera_id}: {rtsp_uri}")
            return rtsp_uri
            
        except Exception as e:
            if isinstance(e, ONVIFError):
                raise CameraOperationError(f"ONVIF error: {e}") from e
            else:
                raise CameraOperationError(f"Failed to start video recording: {e}") from e
    
    async def stop_video_recording(self) -> str:
        """
        Stop video recording.
        
        For ONVIF cameras, this is informational since RTSP streams are controlled by clients.
        
        Returns:
            Message indicating the operation
        """
        self.logger.info("Video recording stop requested - close RTSP client connection")
        return "RTSP stream - close client connection to stop"
    
    async def get_ptz_capabilities(self) -> Dict[str, Any]:
        """
        Get PTZ capabilities from ONVIF camera.
        
        Returns:
            PTZ capabilities dictionary or empty dict if no PTZ
        """
        if self._ptz_capabilities is not None:
            return self._ptz_capabilities
        
        self._validate_connected()
        
        try:
            if self._ptz_service is None:
                self._ptz_capabilities = {}
                return {}
            
            # Get PTZ capabilities
            capabilities_request = self._ptz_service.create_type('GetCapabilities')
            
            capabilities_response = await self._ptz_service.GetCapabilities(capabilities_request)
            
            # Parse capabilities
            capabilities = {}
            
            if hasattr(capabilities_response.Capabilities, 'AbsoluteMove'):
                if capabilities_response.Capabilities.AbsoluteMove:
                    capabilities['absolute_move'] = True
                    
                    # Get configuration to find ranges
                    if self._active_profile:
                        config_request = self._ptz_service.create_type('GetConfiguration')
                        config_request.PTZConfigurationToken = self._active_profile.PTZConfiguration.token
                        
                        config_response = await self._ptz_service.GetConfiguration(config_request)
                        
                        if hasattr(config_response.PTZConfiguration, 'PanTiltLimits'):
                            limits = config_response.PTZConfiguration.PanTiltLimits
                            capabilities['pan'] = {
                                'min': float(limits.Range.XRange.Min),
                                'max': float(limits.Range.XRange.Max)
                            }
                            capabilities['tilt'] = {
                                'min': float(limits.Range.YRange.Min),
                                'max': float(limits.Range.YRange.Max)
                            }
                        
                        if hasattr(config_response.PTZConfiguration, 'ZoomLimits'):
                            zoom_limits = config_response.PTZConfiguration.ZoomLimits
                            capabilities['zoom'] = {
                                'min': float(zoom_limits.Range.XRange.Min),
                                'max': float(zoom_limits.Range.XRange.Max)
                            }
            
            self._ptz_capabilities = capabilities
            return capabilities
            
        except Exception as e:
            self.logger.warning(f"Failed to query PTZ capabilities: {e}")
            self._ptz_capabilities = {}
            return {}
    
    async def set_ptz_position(
        self, 
        pan: Optional[float] = None, 
        tilt: Optional[float] = None, 
        zoom: Optional[float] = None, 
        speed: float = 0.5
    ) -> None:
        """
        Set absolute PTZ position on ONVIF camera.
        
        Args:
            pan: Pan position (-1.0 to 1.0 for ONVIF)
            tilt: Tilt position (-1.0 to 1.0 for ONVIF)
            zoom: Zoom level (0.0 to 1.0 for ONVIF)
            speed: Movement speed (0.0 to 1.0)
        """
        self._validate_connected()
        self._validate_ptz_parameters(pan, tilt, zoom, speed)
        
        # Check if camera supports PTZ
        capabilities = await self.get_ptz_capabilities()
        if not capabilities.get('absolute_move'):
            raise OperationNotSupportedError("Camera does not support PTZ absolute move")
        
        if not self._active_profile:
            raise CameraPTZError("No active media profile for PTZ control")
        
        try:
            # Create request object
            request = self._ptz_service.create_type('AbsoluteMove')
            request.ProfileToken = self._active_profile.token
            
            # Position
            request.Position = self._ptz_service.create_type('PTZVector')
            request.Position.PanTilt = self._ptz_service.create_type('Vector2D')
            request.Position.Zoom = self._ptz_service.create_type('Vector1D')
            
            if pan is not None:
                request.Position.PanTilt.x = pan
            if tilt is not None:
                request.Position.PanTilt.y = tilt
            if zoom is not None:
                request.Position.Zoom.x = zoom
            
            # Speed
            request.Speed = self._ptz_service.create_type('PTZSpeed')
            request.Speed.PanTilt = self._ptz_service.create_type('Vector2D')
            request.Speed.Zoom = self._ptz_service.create_type('Vector1D')
            
            speed_val = max(0.0, min(1.0, speed))
            request.Speed.PanTilt.x = speed_val
            request.Speed.PanTilt.y = speed_val
            request.Speed.Zoom.x = speed_val

            await self._ptz_service.AbsoluteMove(request)
            self.logger.info(f"Moved {self.camera_id} to pan={pan}, tilt={tilt}, zoom={zoom}")
            
        except Exception as e:
            if isinstance(e, ONVIFError):
                raise CameraPTZError(f"Failed to set PTZ position: {e}") from e
            else:
                raise CameraPTZError(f"Failed to set PTZ position: {e}") from e
    
    async def get_current_ptz_position(self) -> Dict[str, float]:
        """
        Get current PTZ position from ONVIF camera.
        
        Returns:
            Dictionary with current PTZ position
        """
        self._validate_connected()
        
        # Check if camera supports PTZ
        capabilities = await self.get_ptz_capabilities()
        if not capabilities:
            raise OperationNotSupportedError("Camera does not support PTZ operations")
        
        if not self._active_profile:
            raise CameraPTZError("No active media profile for PTZ control")
        
        try:
            status_request = self._ptz_service.create_type('GetStatus')
            status_request.ProfileToken = self._active_profile.token
            
            ptz_status = await self._ptz_service.GetStatus(status_request)

            position = {
                'pan': ptz_status.Position.PanTilt.x,
                'tilt': ptz_status.Position.PanTilt.y,
                'zoom': ptz_status.Position.Zoom.x
            }
            return position
        except ONVIFError as e:
            raise CameraPTZError(f"Failed to get PTZ position: {e}") from e
    
    async def get_status(self) -> Dict[str, Any]:
        """
        Get comprehensive status from ONVIF camera.
        
        Returns:
            Status dictionary with camera information
        """
        self._validate_connected()
        
        status = {
            'connected': self._connected,
            'recording': False,  # ONVIF cameras typically don't record locally
            'error_state': None,
            'camera_id': self.camera_id,
            'manufacturer': 'Unknown',
            'profiles_count': len(self._profiles)
        }
        
        try:
            # Get device information
            device_info = await self._get_device_information()
            status.update(device_info)
            
            # Get PTZ status if available
            if await self.has_ptz_capabilities():
                try:
                    ptz_position = await self.get_current_ptz_position()
                    status['ptz_position'] = ptz_position
                except Exception as e:
                    status['ptz_error'] = str(e)
            
            # Get device time
            device_time_response = await self._device_service.GetSystemDateAndTime()
            if device_time_response:
                device_time = device_time_response.UTCDateTime
                status['device_time_utc'] = (
                    f"{device_time.Date.Year}-{device_time.Date.Month:02d}-"
                    f"{device_time.Date.Day:02d}T{device_time.Time.Hour:02d}:"
                    f"{device_time.Time.Minute:02d}:{device_time.Time.Second:02d}Z"
                )
            
            return status
            
        except Exception as e:
            status['error_state'] = f"Status query failed: {e}"
            self.logger.warning(f"Failed to get complete status: {e}")
        
        return status
    
    async def configure_setting(self, setting_name: str, value: Any) -> None:
        """
        Configure a camera setting via ONVIF.
        
        Args:
            setting_name: Setting name
            value: Setting value
        """
        self._validate_connected()
        
        try:
            if setting_name == 'brightness' and self._imaging_service:
                await self._configure_imaging_setting('Brightness', float(value))
            elif setting_name == 'contrast' and self._imaging_service:
                await self._configure_imaging_setting('Contrast', float(value))
            else:
                raise OperationNotSupportedError(f"Setting '{setting_name}' not supported")
                
        except Exception as e:
            if isinstance(e, OperationNotSupportedError):
                raise
            else:
                raise CameraParameterError(f"Failed to configure {setting_name}: {e}") from e
    
    async def get_setting(self, setting_name: str) -> Any:
        """
        Get current value of a camera setting.
        
        Args:
            setting_name: Setting name to query
            
        Returns:
            Current setting value
        """
        self._validate_connected()
        
        try:
            if setting_name in ['brightness', 'contrast'] and self._imaging_service:
                return await self._get_imaging_setting(setting_name)
            else:
                raise OperationNotSupportedError(f"Setting '{setting_name}' not supported")
                
        except Exception as e:
            if isinstance(e, OperationNotSupportedError):
                raise
            else:
                raise CameraParameterError(f"Failed to get {setting_name}: {e}") from e
    
    # Private helper methods
    
    async def _initialize_services(self) -> None:
        """Initialize ONVIF services."""
        self.logger.debug("Initializing ONVIF services")
        
        # Device management
        self._device_service = await self._camera.create_devicemgmt_service()
        
        # Media
        self._media_service = await self._camera.create_media_service()
        
        # PTZ
        try:
            self._ptz_service = await self._camera.create_ptz_service()
        except ONVIFError:
            self.logger.warning("PTZ service not available on this camera")
            self._ptz_service = None
        
        # Imaging
        try:
            self._imaging_service = await self._camera.create_imaging_service()
        except ONVIFError:
            self.logger.warning("Imaging service not available on this camera")
            self._imaging_service = None

        self.logger.debug("ONVIF services initialized")
    
    async def _get_media_profiles(self) -> None:
        """Get and cache available media profiles."""
        self.logger.debug("Getting media profiles")
        self._profiles = await self._media_service.GetProfiles()
        
        if not self._profiles:
            raise CameraConnectionError("No media profiles found on camera")
            
        # Set first profile as active by default
        self._active_profile = self._profiles[0]
        self.logger.info(f"Found {len(self._profiles)} media profiles. Active profile: {self._active_profile.Name}")
    
    async def _get_device_information(self) -> Dict[str, Any]:
        """Get basic device information."""
        self.logger.debug("Getting device information")
        
        info_tasks = {
            "hostname": self._device_service.GetHostname(),
            "info": self._device_service.GetDeviceInformation(),
            "network": self._device_service.GetNetworkProtocols()
        }
        
        results = await asyncio.gather(*info_tasks.values(), return_exceptions=True)
        
        device_info = {}
        for name, result in zip(info_tasks.keys(), results):
            if isinstance(result, Exception):
                self.logger.warning(f"Failed to get {name}: {result}")
            else:
                if name == "hostname":
                    device_info['hostname'] = result.Name
                elif name == "info":
                    device_info.update({
                        'manufacturer': result.Manufacturer,
                        'model': result.Model,
                        'firmware_version': result.FirmwareVersion,
                        'serial_number': result.SerialNumber,
                        'hardware_id': result.HardwareId
                    })
                elif name == "network":
                    device_info['network_protocols'] = [p.Name for p in result]

        return device_info
    
    async def _configure_imaging_setting(self, setting_name: str, value: float) -> None:
        """Configure an imaging setting."""
        if not self._imaging_service:
            raise OperationNotSupportedError("Imaging service not available")
            
        video_source_token = self._active_profile.VideoSourceConfiguration.SourceToken
        
        try:
            imaging_settings = await self._imaging_service.GetImagingSettings({'VideoSourceToken': video_source_token})
            
            if not hasattr(imaging_settings, setting_name):
                raise OperationNotSupportedError(f"Imaging setting '{setting_name}' not supported")
            
            setattr(imaging_settings, setting_name, value)
            
            await self._imaging_service.SetImagingSettings({
                'VideoSourceToken': video_source_token,
                'ImagingSettings': imaging_settings,
                'ForcePersistence': True
            })
            self.logger.info(f"Set {setting_name} to {value}")
            
        except ONVIFError as e:
            raise CameraParameterError(f"Failed to set {setting_name}: {e}") from e
    
    async def _get_imaging_setting(self, setting_name: str) -> float:
        """Get an imaging setting value."""
        if not self._imaging_service:
            raise OperationNotSupportedError("Imaging service not available")
            
        video_source_token = self._active_profile.VideoSourceConfiguration.SourceToken

        try:
            imaging_settings = await self._imaging_service.GetImagingSettings({'VideoSourceToken': video_source_token})
            
            if not hasattr(imaging_settings, setting_name):
                raise OperationNotSupportedError(f"Imaging setting '{setting_name}' not supported")
                
            return getattr(imaging_settings, setting_name)
            
        except ONVIFError as e:
            raise CameraParameterError(f"Failed to get {setting_name}: {e}") from e 