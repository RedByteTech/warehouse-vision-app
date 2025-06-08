"""
Axis VAPIX Camera Controller for PhotoRobot HAL.

This module implements camera control for Axis network cameras using the VAPIX API.
All communication is asynchronous using aiohttp for optimal performance.
"""

import asyncio
import aiohttp
import base64
from typing import Dict, Any, Optional, Tuple
from urllib.parse import urlencode
import xml.etree.ElementTree as ET
import logging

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

class AxisVapixCameraController(BaseCamera):
    """
    Axis camera controller using VAPIX API.
    
    Supports Axis P-series, Q-series, M-series cameras with VAPIX support.
    Communicates over HTTP/HTTPS using asyncio and aiohttp.
    """
    
    def __init__(self, camera_id: str):
        """
        Initialize Axis VAPIX camera controller.
        
        Args:
            camera_id: Unique identifier for this camera
        """
        super().__init__(camera_id)
        self._session: Optional[aiohttp.ClientSession] = None
        self._base_url = ""
        self._auth_header = ""
        self._ptz_capable = None  # Cache PTZ capability detection
    
    async def connect(self, config: Dict[str, Any]) -> None:
        """
        Connect to Axis camera using VAPIX API.
        
        Args:
            config: Configuration dictionary with keys:
                   - ip: Camera IP address (required)
                   - port: HTTP port (default: 80)
                   - username: Authentication username (required)
                   - password: Authentication password (required)
                   - use_https: Use HTTPS instead of HTTP (default: False)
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
            
            # Build base URL
            protocol = "https" if config.get('use_https', False) else "http"
            port = config.get('port', 443 if protocol == 'https' else 80)
            self._base_url = f"{protocol}://{config['ip']}:{port}"
            
            # Create authentication header
            credentials = f"{config['username']}:{config['password']}"
            credentials_b64 = base64.b64encode(credentials.encode()).decode()
            self._auth_header = f"Basic {credentials_b64}"
            
            # Create HTTP session
            timeout = aiohttp.ClientTimeout(total=config.get('timeout', 10))
            self._session = aiohttp.ClientSession(
                timeout=timeout,
                headers={'Authorization': self._auth_header}
            )
            
            # Test connection by getting device info
            await self._test_connection()
            
            self._connected = True
            self.logger.info(f"Successfully connected to Axis camera at {config['ip']}")
            
        except Exception as e:
            self._connected = False
            if self._session:
                await self._session.close()
                self._session = None
            
            if isinstance(e, CameraConnectionError):
                raise
            else:
                raise CameraConnectionError(f"Failed to connect to Axis camera: {e}") from e
    
    async def disconnect(self) -> None:
        """Disconnect from the Axis camera."""
        self._connected = False
        
        if self._session:
            try:
                await self._session.close()
            except Exception as e:
                self.logger.warning(f"Error closing HTTP session: {e}")
            finally:
                self._session = None
        
        self.logger.info(f"Disconnected from Axis camera {self.camera_id}")
    
    async def capture_still(self, settings: Optional[Dict[str, Any]] = None) -> bytes:
        """
        Capture a still image from the Axis camera.
        
        Args:
            settings: Optional capture settings:
                     - resolution: (width, height) tuple or "WxH" string
                     - quality: JPEG quality 0-100 (default: 95)
                     - format: 'jpeg' or 'bitmap' (default: 'jpeg')
                     - camera: Camera number for multi-camera units (default: 1)
        
        Returns:
            Image data as bytes
        
        Raises:
            CameraCaptureError: If capture fails
        """
        self._validate_connected()
        
        try:
            # Build capture URL
            if settings and settings.get('format') == 'bitmap':
                url_path = "/axis-cgi/bitmap/image.bmp"
            else:
                url_path = "/axis-cgi/jpg/image.cgi"
            
            # Build query parameters
            params = {}
            
            if settings:
                # Resolution parameter
                if 'resolution' in settings:
                    resolution = settings['resolution']
                    if isinstance(resolution, (tuple, list)):
                        params['resolution'] = f"{resolution[0]}x{resolution[1]}"
                    else:
                        params['resolution'] = str(resolution)
                
                # Quality parameter (JPEG only)
                if 'quality' in settings and url_path.endswith('.cgi'):
                    quality = max(0, min(100, int(settings['quality'])))
                    params['compression'] = str(quality)
                
                # Camera number
                if 'camera' in settings:
                    params['camera'] = str(settings['camera'])
            
            # Build full URL
            url = self._base_url + url_path
            if params:
                url += "?" + urlencode(params)
            
            self.logger.debug(f"Capturing image from URL: {url} (params hidden for security)")
            
            # Make request
            async with self._session.get(url) as response:
                if response.status == 200:
                    image_data = await response.read()
                    self.logger.info(f"Captured image: {len(image_data)} bytes")
                    return image_data
                elif response.status == 401:
                    raise CameraCaptureError("Authentication failed - check username/password")
                elif response.status == 404:
                    raise CameraCaptureError("VAPIX endpoint not found - camera may not support this feature")
                else:
                    error_text = await response.text()
                    raise CameraCaptureError(f"HTTP {response.status}: {error_text}")
                    
        except aiohttp.ClientError as e:
            raise CameraCaptureError(f"Network error during capture: {e}") from e
        except Exception as e:
            if isinstance(e, CameraCaptureError):
                raise
            else:
                raise CameraCaptureError(f"Unexpected error during capture: {e}") from e
    
    async def start_video_recording(self, settings: Optional[Dict[str, Any]] = None) -> str:
        """
        Start video recording (returns RTSP stream URL for Axis cameras).
        
        Args:
            settings: Optional recording settings:
                     - resolution: Video resolution
                     - fps: Frames per second
                     - format: Video format ('h264', 'mjpeg', etc.)
        
        Returns:
            RTSP stream URL for accessing the video stream
        
        Raises:
            CameraOperationError: If recording start fails
        """
        self._validate_connected()
        
        try:
            # Axis cameras typically provide RTSP streams rather than local recording
            # Build RTSP URL
            rtsp_url = f"rtsp://{self._config['username']}:{self._config['password']}@{self._config['ip']}/axis-media/media.amp"
            
            # Add stream parameters if specified
            if settings:
                params = []
                if 'resolution' in settings:
                    resolution = settings['resolution']
                    if isinstance(resolution, (tuple, list)):
                        params.append(f"resolution={resolution[0]}x{resolution[1]}")
                    else:
                        params.append(f"resolution={resolution}")
                
                if 'fps' in settings:
                    params.append(f"fps={settings['fps']}")
                
                if 'format' in settings:
                    params.append(f"videocodec={settings['format']}")
                
                if params:
                    rtsp_url += "?" + "&".join(params)
            
            self.logger.info(f"Video recording started - RTSP URL: rtsp://{self._config['ip']}/...")
            return rtsp_url
            
        except Exception as e:
            raise CameraOperationError(f"Failed to start video recording: {e}") from e
    
    async def stop_video_recording(self) -> str:
        """
        Stop video recording.
        
        For Axis cameras, this is informational since RTSP streams are controlled by clients.
        
        Returns:
            Message indicating the operation
        """
        self.logger.info("Video recording stop requested - close RTSP client connection")
        return "RTSP stream - close client connection to stop"
    
    async def get_ptz_capabilities(self) -> Dict[str, Any]:
        """
        Get PTZ capabilities from Axis camera.
        
        Returns:
            PTZ capabilities dictionary or empty dict if no PTZ
        """
        if self._ptz_capable is not None:
            return self._ptz_capable
        
        self._validate_connected()
        
        try:
            # Query PTZ capabilities using VAPIX
            url = self._base_url + "/axis-cgi/com/ptz.cgi?query=limits"
            
            async with self._session.get(url) as response:
                if response.status == 200:
                    content = await response.text()
                    capabilities = self._parse_ptz_limits(content)
                    self._ptz_capable = capabilities
                    return capabilities
                else:
                    # Camera doesn't support PTZ
                    self._ptz_capable = {}
                    return {}
                    
        except Exception as e:
            self.logger.warning(f"Failed to query PTZ capabilities: {e}")
            self._ptz_capable = {}
            return {}
    
    async def set_ptz_position(
        self, 
        pan: Optional[float] = None, 
        tilt: Optional[float] = None, 
        zoom: Optional[float] = None, 
        speed: float = 0.5
    ) -> None:
        """
        Set absolute PTZ position on Axis camera.
        
        Args:
            pan: Pan position in degrees (-180 to 180)
            tilt: Tilt position in degrees (-90 to 90)  
            zoom: Zoom level (1 to max zoom)
            speed: Movement speed (0.0 to 1.0)
        """
        self._validate_connected()
        self._validate_ptz_parameters(pan, tilt, zoom, speed)
        
        # Check if camera supports PTZ
        capabilities = await self.get_ptz_capabilities()
        if not capabilities:
            raise OperationNotSupportedError("Camera does not support PTZ operations")
        
        try:
            # Build PTZ command
            params = []
            
            if pan is not None:
                params.append(f"pan={pan}")
            if tilt is not None:
                params.append(f"tilt={tilt}")
            if zoom is not None:
                params.append(f"zoom={int(zoom * 1000)}")  # Axis uses zoom in 1/1000 increments
            
            # Convert speed to Axis format (1-100)
            axis_speed = max(1, min(100, int(speed * 100)))
            params.append(f"speed={axis_speed}")
            
            # Build URL
            url = self._base_url + "/axis-cgi/com/ptz.cgi?" + "&".join(params)
            
            async with self._session.get(url) as response:
                if response.status == 200:
                    self.logger.info(f"PTZ position set: pan={pan}, tilt={tilt}, zoom={zoom}")
                else:
                    error_text = await response.text()
                    raise CameraPTZError(f"PTZ command failed: HTTP {response.status} - {error_text}")
                    
        except Exception as e:
            if isinstance(e, (CameraPTZError, OperationNotSupportedError)):
                raise
            else:
                raise CameraPTZError(f"Failed to set PTZ position: {e}") from e
    
    async def get_current_ptz_position(self) -> Dict[str, float]:
        """
        Get current PTZ position from Axis camera.
        
        Returns:
            Dictionary with current PTZ position
        """
        self._validate_connected()
        
        # Check if camera supports PTZ
        capabilities = await self.get_ptz_capabilities()
        if not capabilities:
            raise OperationNotSupportedError("Camera does not support PTZ operations")
        
        try:
            url = self._base_url + "/axis-cgi/com/ptz.cgi?query=position"
            
            async with self._session.get(url) as response:
                if response.status == 200:
                    content = await response.text()
                    return self._parse_ptz_position(content)
                else:
                    error_text = await response.text()
                    raise CameraPTZError(f"Failed to get PTZ position: HTTP {response.status} - {error_text}")
                    
        except Exception as e:
            if isinstance(e, (CameraPTZError, OperationNotSupportedError)):
                raise
            else:
                raise CameraPTZError(f"Failed to get PTZ position: {e}") from e
    
    async def get_status(self) -> Dict[str, Any]:
        """
        Get comprehensive status from Axis camera.
        
        Returns:
            Status dictionary with camera information
        """
        self._validate_connected()
        
        status = {
            'connected': self._connected,
            'recording': False,  # Axis cameras don't typically record locally
            'error_state': None,
            'camera_id': self.camera_id,
            'manufacturer': 'Axis Communications'
        }
        
        try:
            # Get basic device information
            device_info = await self._get_device_properties()
            status.update(device_info)
            
            # Get PTZ status if available
            if await self.has_ptz_capabilities():
                try:
                    ptz_position = await self.get_current_ptz_position()
                    status['ptz_position'] = ptz_position
                except Exception as e:
                    status['ptz_error'] = str(e)
            
        except Exception as e:
            status['error_state'] = f"Status query failed: {e}"
            self.logger.warning(f"Failed to get complete status: {e}")
        
        return status
    
    async def configure_setting(self, setting_name: str, value: Any) -> None:
        """
        Configure a camera setting via VAPIX.
        
        Args:
            setting_name: Setting name (resolution, quality, etc.)
            value: Setting value
        """
        self._validate_connected()
        
        try:
            if setting_name == 'ntp_server':
                await self._configure_ntp_server(str(value))
            elif setting_name == 'resolution':
                await self._configure_resolution(value)
            else:
                # Generic parameter setting
                await self._set_parameter(setting_name, value)
                
        except Exception as e:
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
            return await self._get_parameter(setting_name)
        except Exception as e:
            raise CameraParameterError(f"Failed to get {setting_name}: {e}") from e
    
    # Private helper methods
    
    async def _test_connection(self) -> None:
        """Test camera connection by getting basic info."""
        try:
            url = self._base_url + "/axis-cgi/basicdeviceinfo.cgi"
            async with self._session.get(url) as response:
                if response.status == 401:
                    raise CameraConnectionError("Authentication failed - check credentials")
                elif response.status != 200:
                    raise CameraConnectionError(f"Connection test failed: HTTP {response.status}")
        except aiohttp.ClientError as e:
            raise CameraConnectionError(f"Network error: {e}") from e
    
    async def _get_device_properties(self) -> Dict[str, Any]:
        """Get device properties from VAPIX."""
        try:
            url = self._base_url + "/axis-cgi/basicdeviceinfo.cgi"
            async with self._session.get(url) as response:
                if response.status == 200:
                    content = await response.text()
                    return self._parse_device_info(content)
                else:
                    return {}
        except Exception as e:
            self.logger.warning(f"Failed to get device properties: {e}")
            return {}
    
    async def _configure_ntp_server(self, ntp_server: str) -> None:
        """Configure NTP server on Axis camera."""
        url = self._base_url + "/axis-cgi/param.cgi"
        params = {
            'action': 'update',
            'Time.NTP.Server': ntp_server,
            'Time.NTP.Enabled': 'yes'
        }
        
        async with self._session.post(url, data=params) as response:
            if response.status != 200:
                error_text = await response.text()
                raise CameraParameterError(f"NTP configuration failed: {error_text}")
    
    async def _configure_resolution(self, resolution: Any) -> None:
        """Configure camera resolution."""
        if isinstance(resolution, (tuple, list)):
            res_str = f"{resolution[0]}x{resolution[1]}"
        else:
            res_str = str(resolution)
        
        await self._set_parameter('Image.I0.Appearance.Resolution', res_str)
    
    async def _set_parameter(self, param_name: str, value: Any) -> None:
        """Set a VAPIX parameter."""
        url = self._base_url + "/axis-cgi/param.cgi"
        params = {
            'action': 'update',
            param_name: str(value)
        }
        
        async with self._session.post(url, data=params) as response:
            if response.status != 200:
                error_text = await response.text()
                raise CameraParameterError(f"Parameter update failed: {error_text}")
    
    async def _get_parameter(self, param_name: str) -> str:
        """Get a VAPIX parameter value."""
        url = self._base_url + f"/axis-cgi/param.cgi?action=list&group={param_name}"
        
        async with self._session.get(url) as response:
            if response.status == 200:
                content = await response.text()
                # Parse parameter response
                for line in content.split('\n'):
                    if '=' in line and param_name in line:
                        return line.split('=', 1)[1].strip()
                raise CameraParameterError(f"Parameter {param_name} not found")
            else:
                error_text = await response.text()
                raise CameraParameterError(f"Parameter query failed: {error_text}")
    
    def _parse_ptz_limits(self, content: str) -> Dict[str, Any]:
        """Parse PTZ limits response."""
        capabilities = {}
        try:
            for line in content.split('\n'):
                if 'MinPan=' in line:
                    capabilities['pan'] = {'min': float(line.split('=')[1])}
                elif 'MaxPan=' in line:
                    capabilities.setdefault('pan', {})['max'] = float(line.split('=')[1])
                elif 'MinTilt=' in line:
                    capabilities['tilt'] = {'min': float(line.split('=')[1])}
                elif 'MaxTilt=' in line:
                    capabilities.setdefault('tilt', {})['max'] = float(line.split('=')[1])
                elif 'MinZoom=' in line:
                    capabilities['zoom'] = {'min': float(line.split('=')[1]) / 1000}
                elif 'MaxZoom=' in line:
                    capabilities.setdefault('zoom', {})['max'] = float(line.split('=')[1]) / 1000
        except Exception as e:
            self.logger.warning(f"Failed to parse PTZ limits: {e}")
        
        return capabilities
    
    def _parse_ptz_position(self, content: str) -> Dict[str, float]:
        """Parse current PTZ position response."""
        position = {'pan': 0.0, 'tilt': 0.0, 'zoom': 1.0}
        try:
            for line in content.split('\n'):
                if 'pan=' in line:
                    position['pan'] = float(line.split('=')[1])
                elif 'tilt=' in line:
                    position['tilt'] = float(line.split('=')[1])
                elif 'zoom=' in line:
                    position['zoom'] = float(line.split('=')[1]) / 1000
        except Exception as e:
            self.logger.warning(f"Failed to parse PTZ position: {e}")
        
        return position
    
    def _parse_device_info(self, content: str) -> Dict[str, Any]:
        """Parse basic device info response."""
        info = {}
        try:
            for line in content.split('\n'):
                if '=' in line:
                    key, value = line.split('=', 1)
                    key = key.strip()
                    value = value.strip()
                    
                    if key == 'ProdFullName':
                        info['model'] = value
                    elif key == 'ProdNbr':
                        info['product_number'] = value
                    elif key == 'SerialNumber':
                        info['serial_number'] = value
                    elif key == 'Version':
                        info['firmware_version'] = value
        except Exception as e:
            self.logger.warning(f"Failed to parse device info: {e}")
        
        return info 