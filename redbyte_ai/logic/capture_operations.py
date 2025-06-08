"""
Synchronized Capture Operations for RedByteAi.

This module provides synchronized capture operations across multiple cameras
with precise timing coordination, batch processing, and result management.
"""

import asyncio
import logging
import time
from typing import Dict, Any, List, Optional, Tuple, Union
from dataclasses import dataclass, field
from pathlib import Path
import uuid

from ..core.device_manager import DeviceManager, DeviceType, DeviceStatus
from ..core.sync_managers import SyncStatus
from ..hal.base_camera import BaseCamera
from ..utils.exceptions import (
    CameraCaptureError,
    DeviceNotFoundError,
    SyncManagerError,
    OperationNotSupportedError
)

logger = logging.getLogger(__name__)

@dataclass
class CaptureSettings:
    """Settings for a capture operation."""
    resolution: Optional[Tuple[int, int]] = None
    quality: int = 95
    format: str = "jpeg"
    exposure_mode: Optional[str] = None
    white_balance_auto: Optional[bool] = None
    iso: Optional[int] = None
    shutter_speed: Optional[float] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for camera configuration."""
        settings = {}
        if self.resolution:
            settings['resolution'] = self.resolution
        if self.quality:
            settings['quality'] = self.quality
        if self.format:
            settings['format'] = self.format
        if self.exposure_mode:
            settings['exposure_mode'] = self.exposure_mode
        if self.white_balance_auto is not None:
            settings['white_balance_auto'] = self.white_balance_auto
        if self.iso:
            settings['iso'] = self.iso
        if self.shutter_speed:
            settings['shutter_speed'] = self.shutter_speed
        return settings

@dataclass
class CaptureResult:
    """Result of a single camera capture."""
    camera_id: str
    success: bool
    timestamp: float
    image_data: Optional[bytes] = None
    file_path: Optional[Path] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    capture_time_ms: Optional[float] = None

@dataclass
class SynchronizedCaptureResult:
    """Result of a synchronized multi-camera capture."""
    capture_id: str
    timestamp: float
    settings: CaptureSettings
    camera_results: Dict[str, CaptureResult] = field(default_factory=dict)
    successful_cameras: List[str] = field(default_factory=list)
    failed_cameras: List[str] = field(default_factory=list)
    sync_offset_ms: Optional[float] = None
    total_time_ms: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

class CaptureOperations:
    """
    Synchronized capture operations coordinator.
    
    Manages synchronized captures across multiple cameras with precise timing,
    handles various capture modes, and provides result management.
    """
    
    def __init__(self, device_manager: DeviceManager):
        """
        Initialize capture operations.
        
        Args:
            device_manager: Device manager for camera access
        """
        self.logger = logging.getLogger(f"{__name__}.CaptureOperations")
        self.device_manager = device_manager
        
        # Configuration
        self._output_directory = Path("captures")
        self._default_timeout = 30.0  # seconds
        self._sync_tolerance_ms = 50.0  # Maximum acceptable sync offset
        
        # State
        self._capture_counter = 0
        self._active_captures: Dict[str, asyncio.Task] = {}
    
    def set_output_directory(self, directory: Union[str, Path]) -> None:
        """Set the output directory for captured images."""
        self._output_directory = Path(directory)
        self._output_directory.mkdir(parents=True, exist_ok=True)
        self.logger.info(f"Set output directory: {self._output_directory}")
    
    async def capture_single(
        self,
        camera_id: str,
        settings: Optional[CaptureSettings] = None,
        save_to_file: bool = True,
        filename: Optional[str] = None
    ) -> CaptureResult:
        """
        Capture a single image from one camera.
        
        Args:
            camera_id: ID of camera to capture from
            settings: Capture settings (uses defaults if None)
            save_to_file: Whether to save image to file
            filename: Custom filename (auto-generated if None)
        
        Returns:
            Capture result
        
        Raises:
            DeviceNotFoundError: If camera not found
            CameraCaptureError: If capture fails
        """
        try:
            camera = self.device_manager.get_camera(camera_id)
            device_info = self.device_manager.get_device_info(camera_id)
            
            if device_info.status != DeviceStatus.CONNECTED:
                raise CameraCaptureError(f"Camera {camera_id} not connected")
            
            settings = settings or CaptureSettings()
            capture_start = time.time()
            
            self.logger.info(f"Capturing single image from camera {camera_id}")
            
            # Capture image
            image_data = await camera.capture_still(settings.to_dict())
            capture_time = (time.time() - capture_start) * 1000  # ms
            
            result = CaptureResult(
                camera_id=camera_id,
                success=True,
                timestamp=capture_start,
                image_data=image_data,
                capture_time_ms=capture_time,
                metadata={
                    'settings': settings.to_dict(),
                    'image_size': len(image_data)
                }
            )
            
            # Save to file if requested
            if save_to_file:
                file_path = await self._save_image(result, filename)
                result.file_path = file_path
            
            self.logger.info(f"Single capture completed: {camera_id} ({len(image_data)} bytes)")
            return result
            
        except Exception as e:
            error_msg = f"Single capture failed for {camera_id}: {e}"
            self.logger.error(error_msg)
            
            return CaptureResult(
                camera_id=camera_id,
                success=False,
                timestamp=time.time(),
                error=str(e)
            )
    
    async def capture_synchronized(
        self,
        camera_ids: List[str],
        settings: Optional[CaptureSettings] = None,
        save_to_files: bool = True,
        capture_id: Optional[str] = None,
        sync_delay_ms: float = 0.0
    ) -> SynchronizedCaptureResult:
        """
        Capture synchronized images from multiple cameras.
        
        Args:
            camera_ids: List of camera IDs to capture from
            settings: Capture settings for all cameras
            save_to_files: Whether to save images to files
            capture_id: Custom capture ID (auto-generated if None)
            sync_delay_ms: Additional delay in milliseconds for synchronization
        
        Returns:
            Synchronized capture result
        
        Raises:
            CameraCaptureError: If synchronized capture fails
        """
        if not camera_ids:
            raise CameraCaptureError("No cameras specified for synchronized capture")
        
        capture_id = capture_id or f"sync_{int(time.time())}_{uuid.uuid4().hex[:8]}"
        settings = settings or CaptureSettings()
        operation_start = time.time()
        
        self.logger.info(f"Starting synchronized capture: {capture_id} with {len(camera_ids)} cameras")
        
        try:
            # Validate all cameras are available
            cameras = {}
            for camera_id in camera_ids:
                try:
                    camera = self.device_manager.get_camera(camera_id)
                    device_info = self.device_manager.get_device_info(camera_id)
                    
                    if device_info.status != DeviceStatus.CONNECTED:
                        raise CameraCaptureError(f"Camera {camera_id} not connected")
                    
                    cameras[camera_id] = camera
                except DeviceNotFoundError:
                    raise CameraCaptureError(f"Camera {camera_id} not found")
            
            # Apply sync delay if specified
            if sync_delay_ms > 0:
                await asyncio.sleep(sync_delay_ms / 1000.0)
            
            # Create synchronized capture tasks
            capture_tasks = {}
            sync_timestamp = time.time()
            
            for camera_id, camera in cameras.items():
                task = asyncio.create_task(
                    self._capture_camera_task(camera_id, camera, settings, sync_timestamp)
                )
                capture_tasks[camera_id] = task
            
            # Wait for all captures to complete
            results = await asyncio.gather(*capture_tasks.values(), return_exceptions=True)
            
            # Process results
            camera_results = {}
            successful_cameras = []
            failed_cameras = []
            
            for camera_id, result in zip(camera_ids, results):
                if isinstance(result, Exception):
                    camera_results[camera_id] = CaptureResult(
                        camera_id=camera_id,
                        success=False,
                        timestamp=sync_timestamp,
                        error=str(result)
                    )
                    failed_cameras.append(camera_id)
                else:
                    camera_results[camera_id] = result
                    if result.success:
                        successful_cameras.append(camera_id)
                    else:
                        failed_cameras.append(camera_id)
            
            # Calculate synchronization statistics
            sync_offset_ms = self._calculate_sync_offset(camera_results)
            total_time_ms = (time.time() - operation_start) * 1000
            
            # Save files if requested
            if save_to_files:
                await self._save_synchronized_capture(capture_id, camera_results)
            
            result = SynchronizedCaptureResult(
                capture_id=capture_id,
                timestamp=sync_timestamp,
                settings=settings,
                camera_results=camera_results,
                successful_cameras=successful_cameras,
                failed_cameras=failed_cameras,
                sync_offset_ms=sync_offset_ms,
                total_time_ms=total_time_ms,
                metadata={
                    'requested_cameras': len(camera_ids),
                    'successful_captures': len(successful_cameras),
                    'failed_captures': len(failed_cameras)
                }
            )
            
            if successful_cameras:
                self.logger.info(f"Synchronized capture completed: {capture_id} "
                               f"({len(successful_cameras)}/{len(camera_ids)} successful, "
                               f"sync offset: {sync_offset_ms:.2f}ms)")
            else:
                self.logger.error(f"Synchronized capture failed: {capture_id} (no successful captures)")
            
            return result
            
        except Exception as e:
            error_msg = f"Synchronized capture failed: {capture_id}: {e}"
            self.logger.error(error_msg)
            raise CameraCaptureError(error_msg) from e
    
    async def capture_sequence(
        self,
        camera_ids: List[str],
        count: int,
        interval_seconds: float,
        settings: Optional[CaptureSettings] = None,
        save_to_files: bool = True,
        sequence_id: Optional[str] = None
    ) -> List[SynchronizedCaptureResult]:
        """
        Capture a sequence of synchronized images at regular intervals.
        
        Args:
            camera_ids: List of camera IDs to capture from
            count: Number of captures to take
            interval_seconds: Time interval between captures
            settings: Capture settings for all cameras
            save_to_files: Whether to save images to files
            sequence_id: Custom sequence ID (auto-generated if None)
        
        Returns:
            List of synchronized capture results
        
        Raises:
            CameraCaptureError: If sequence capture fails
        """
        if count <= 0:
            raise CameraCaptureError("Capture count must be positive")
        
        if interval_seconds < 0:
            raise CameraCaptureError("Interval must be non-negative")
        
        sequence_id = sequence_id or f"seq_{int(time.time())}_{uuid.uuid4().hex[:8]}"
        self.logger.info(f"Starting capture sequence: {sequence_id} "
                        f"({count} captures, {interval_seconds}s interval)")
        
        results = []
        
        try:
            for i in range(count):
                capture_id = f"{sequence_id}_frame_{i:04d}"
                
                # Capture synchronized image
                result = await self.capture_synchronized(
                    camera_ids=camera_ids,
                    settings=settings,
                    save_to_files=save_to_files,
                    capture_id=capture_id
                )
                
                results.append(result)
                
                # Wait for interval (except for last capture)
                if i < count - 1 and interval_seconds > 0:
                    await asyncio.sleep(interval_seconds)
            
            self.logger.info(f"Capture sequence completed: {sequence_id} ({len(results)} captures)")
            return results
            
        except Exception as e:
            self.logger.error(f"Capture sequence failed: {sequence_id}: {e}")
            raise CameraCaptureError(f"Sequence capture failed: {e}") from e
    
    async def capture_burst(
        self,
        camera_ids: List[str],
        count: int,
        settings: Optional[CaptureSettings] = None,
        save_to_files: bool = True,
        burst_id: Optional[str] = None
    ) -> List[SynchronizedCaptureResult]:
        """
        Capture a burst of synchronized images as fast as possible.
        
        Args:
            camera_ids: List of camera IDs to capture from
            count: Number of captures to take
            settings: Capture settings for all cameras
            save_to_files: Whether to save images to files
            burst_id: Custom burst ID (auto-generated if None)
        
        Returns:
            List of synchronized capture results
        """
        return await self.capture_sequence(
            camera_ids=camera_ids,
            count=count,
            interval_seconds=0.0,  # No delay between captures
            settings=settings,
            save_to_files=save_to_files,
            sequence_id=burst_id or f"burst_{int(time.time())}_{uuid.uuid4().hex[:8]}"
        )
    
    async def capture_with_retries(
        self,
        camera_ids: List[str],
        settings: Optional[CaptureSettings] = None,
        max_retries: int = 3,
        retry_delay_seconds: float = 1.0,
        save_to_files: bool = True,
        capture_id: Optional[str] = None
    ) -> SynchronizedCaptureResult:
        """
        Capture with automatic retries for failed cameras.
        
        Args:
            camera_ids: List of camera IDs to capture from
            settings: Capture settings for all cameras
            max_retries: Maximum number of retry attempts
            retry_delay_seconds: Delay between retry attempts
            save_to_files: Whether to save images to files
            capture_id: Custom capture ID (auto-generated if None)
        
        Returns:
            Synchronized capture result with retries
        """
        capture_id = capture_id or f"retry_{int(time.time())}_{uuid.uuid4().hex[:8]}"
        
        for attempt in range(max_retries + 1):
            try:
                result = await self.capture_synchronized(
                    camera_ids=camera_ids,
                    settings=settings,
                    save_to_files=save_to_files,
                    capture_id=f"{capture_id}_attempt_{attempt}"
                )
                
                # If all cameras succeeded, return result
                if not result.failed_cameras:
                    return result
                
                # If this was the last attempt, return partial result
                if attempt == max_retries:
                    self.logger.warning(f"Capture {capture_id} completed with failures after {max_retries} retries")
                    return result
                
                # Retry only failed cameras
                self.logger.info(f"Retrying capture for {len(result.failed_cameras)} failed cameras "
                               f"(attempt {attempt + 1}/{max_retries})")
                camera_ids = result.failed_cameras
                
                # Wait before retry
                if retry_delay_seconds > 0:
                    await asyncio.sleep(retry_delay_seconds)
                
            except Exception as e:
                if attempt == max_retries:
                    raise CameraCaptureError(f"Capture with retries failed: {e}") from e
                
                self.logger.warning(f"Capture attempt {attempt} failed, retrying: {e}")
                if retry_delay_seconds > 0:
                    await asyncio.sleep(retry_delay_seconds)
        
        # Should not reach here
        raise CameraCaptureError("Unexpected end of retry loop")
    
    # Private Implementation Methods
    
    async def _capture_camera_task(
        self,
        camera_id: str,
        camera: BaseCamera,
        settings: CaptureSettings,
        sync_timestamp: float
    ) -> CaptureResult:
        """Task for capturing from a single camera in synchronized operation."""
        try:
            capture_start = time.time()
            
            # Capture image
            image_data = await camera.capture_still(settings.to_dict())
            capture_time = (time.time() - capture_start) * 1000  # ms
            
            return CaptureResult(
                camera_id=camera_id,
                success=True,
                timestamp=sync_timestamp,
                image_data=image_data,
                capture_time_ms=capture_time,
                metadata={
                    'settings': settings.to_dict(),
                    'image_size': len(image_data),
                    'actual_capture_start': capture_start
                }
            )
            
        except Exception as e:
            return CaptureResult(
                camera_id=camera_id,
                success=False,
                timestamp=sync_timestamp,
                error=str(e)
            )
    
    def _calculate_sync_offset(self, camera_results: Dict[str, CaptureResult]) -> Optional[float]:
        """Calculate synchronization offset between cameras."""
        capture_times = []
        
        for result in camera_results.values():
            if result.success and result.metadata and 'actual_capture_start' in result.metadata:
                capture_times.append(result.metadata['actual_capture_start'])
        
        if len(capture_times) < 2:
            return None
        
        # Calculate max offset from mean
        mean_time = sum(capture_times) / len(capture_times)
        max_offset = max(abs(t - mean_time) for t in capture_times)
        
        return max_offset * 1000  # Convert to milliseconds
    
    async def _save_image(
        self,
        result: CaptureResult,
        filename: Optional[str] = None
    ) -> Path:
        """Save a single image to file."""
        if not result.image_data:
            raise CameraCaptureError("No image data to save")
        
        # Generate filename
        if filename is None:
            timestamp_str = time.strftime("%Y%m%d_%H%M%S", time.localtime(result.timestamp))
            filename = f"{result.camera_id}_{timestamp_str}.jpg"
        
        # Ensure output directory exists
        self._output_directory.mkdir(parents=True, exist_ok=True)
        
        file_path = self._output_directory / filename
        
        # Save image data
        with open(file_path, 'wb') as f:
            f.write(result.image_data)
        
        self.logger.debug(f"Saved image: {file_path} ({len(result.image_data)} bytes)")
        return file_path
    
    async def _save_synchronized_capture(
        self,
        capture_id: str,
        camera_results: Dict[str, CaptureResult]
    ) -> None:
        """Save all images from a synchronized capture."""
        save_tasks = []
        
        for camera_id, result in camera_results.items():
            if result.success and result.image_data:
                timestamp_str = time.strftime("%Y%m%d_%H%M%S", time.localtime(result.timestamp))
                filename = f"{capture_id}_{camera_id}_{timestamp_str}.jpg"
                
                task = asyncio.create_task(self._save_image(result, filename))
                save_tasks.append((camera_id, task))
        
        # Wait for all saves to complete
        for camera_id, task in save_tasks:
            try:
                file_path = await task
                camera_results[camera_id].file_path = file_path
            except Exception as e:
                self.logger.error(f"Failed to save image for {camera_id}: {e}")
    
    # Status and Utility Methods
    
    def get_capture_statistics(self) -> Dict[str, Any]:
        """Get capture operation statistics."""
        return {
            'total_captures': self._capture_counter,
            'active_captures': len(self._active_captures),
            'output_directory': str(self._output_directory),
            'default_timeout': self._default_timeout,
            'sync_tolerance_ms': self._sync_tolerance_ms
        }
    
    async def validate_cameras(self, camera_ids: List[str]) -> Dict[str, bool]:
        """
        Validate that cameras are available for capture.
        
        Args:
            camera_ids: List of camera IDs to validate
        
        Returns:
            Dictionary mapping camera_id to availability status
        """
        results = {}
        
        for camera_id in camera_ids:
            try:
                camera = self.device_manager.get_camera(camera_id)
                device_info = self.device_manager.get_device_info(camera_id)
                
                # Check connection status
                available = (device_info.status == DeviceStatus.CONNECTED and 
                           camera.connected)
                
                results[camera_id] = available
                
            except DeviceNotFoundError:
                results[camera_id] = False
            except Exception as e:
                self.logger.warning(f"Error validating camera {camera_id}: {e}")
                results[camera_id] = False
        
        return results 