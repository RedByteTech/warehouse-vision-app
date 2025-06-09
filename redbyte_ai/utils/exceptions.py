"""
Custom exception classes for RedByteAi.

This module defines specific exception types for different error conditions
that can occur in the RedByteAi system, providing better error handling
and debugging capabilities.
"""


class RedByteAiError(Exception):
    """Base exception class for all RedByteAi errors."""

    pass


# Camera-related exceptions
class CameraError(RedByteAiError):
    """Base class for camera-related errors."""

    pass


class CameraConnectionError(CameraError):
    """Raised when unable to connect to a camera."""

    pass


class CameraCaptureError(CameraError):
    """Raised when image/video capture fails."""

    pass


class CameraOperationError(CameraError):
    """Raised when a camera operation fails."""

    pass


class CameraPTZError(CameraError):
    """Raised when PTZ (Pan-Tilt-Zoom) operations fail."""

    pass


class CameraParameterError(CameraError):
    """Raised when setting camera parameters fails."""

    pass


class CameraNotFoundError(CameraError):
    """Raised when a specified camera cannot be found."""

    pass


# Turntable-related exceptions
class TurntableError(RedByteAiError):
    """Base class for turntable-related errors."""

    pass


class TurntableConnectionError(TurntableError):
    """Raised when unable to connect to turntable."""

    pass


class TurntableMotionError(TurntableError):
    """Raised when turntable motion commands fail."""

    pass


class TurntableCommunicationError(TurntableError):
    """Raised when serial communication with turntable fails."""

    pass


# Synchronization-related exceptions
class SyncManagerError(RedByteAiError):
    """Base class for synchronization-related errors."""

    pass


class PtpSyncLostError(SyncManagerError):
    """Raised when PTP synchronization is lost."""

    pass


class NtpSyncFailedError(SyncManagerError):
    """Raised when NTP synchronization fails."""

    pass


class SyncTimeoutError(SyncManagerError):
    """Raised when synchronization operations timeout."""

    pass


# Device management exceptions
class DeviceError(RedByteAiError):
    """Base class for device management errors."""

    pass


class DeviceNotFoundError(DeviceError):
    """Raised when a specified device cannot be found."""

    pass


class DeviceManagerError(DeviceError):
    """Raised when device manager operations fail."""

    pass


# Workflow and scripting exceptions
class WorkflowError(RedByteAiError):
    """Base exception for workflow-related errors."""

    pass


class InvalidScriptError(WorkflowError):
    """Raised when a workflow script is invalid."""

    pass


class ScriptExecutionError(WorkflowError):
    """Raised when workflow script execution fails."""

    pass


class WorkflowTimeoutError(WorkflowError):
    """Raised when a workflow step or execution times out."""

    pass


class TemplateError(WorkflowError):
    """Raised when workflow template operations fail."""

    pass


# Configuration exceptions
class ConfigurationError(RedByteAiError):
    """Raised when configuration loading or validation fails."""

    pass


# Network and discovery exceptions
class NetworkError(RedByteAiError):
    """Base class for network-related errors."""

    pass


class DiscoveryError(NetworkError):
    """Raised when device discovery fails."""

    pass


class NetworkTimeoutError(NetworkError):
    """Raised when network operations timeout."""

    pass


# API and interface exceptions
class APIError(RedByteAiError):
    """Base class for API-related errors."""

    pass


class InvalidParameterError(APIError):
    """Raised when invalid parameters are passed to API methods."""

    pass


class OperationNotSupportedError(APIError):
    """Raised when an operation is not supported by the current device/configuration."""

    pass


# File and I/O exceptions
class FileOperationError(RedByteAiError):
    """Raised when file operations fail."""

    pass


class ImageProcessingError(RedByteAiError):
    """Raised when image processing operations fail."""

    pass


class VideoGenerationError(RedByteAiError):
    """Raised when video generation fails."""

    pass


# Add exceptions for Application Logic & Workflows (Phase 4)


class MotionControlError(RedByteAiError):
    """Raised when motion control operations fail."""

    pass


class PositionError(MotionControlError):
    """Raised when position-related operations fail."""

    pass


class BatchProcessingError(RedByteAiError):
    """Raised when batch processing operations fail."""

    pass


class QueueError(BatchProcessingError):
    """Raised when job queue operations fail."""

    pass


class SchedulerError(BatchProcessingError):
    """Raised when job scheduler operations fail."""

    pass


# Utility function for error context
def add_error_context(exception: Exception, context: str) -> Exception:
    """
    Add contextual information to an exception.

    Args:
        exception: The original exception
        context: Additional context string

    Returns:
        New exception with context added
    """
    error_msg = f"{context}: {str(exception)}"

    # Create new exception of the same type with enhanced message
    new_exception = type(exception)(error_msg)

    # Preserve the original traceback
    new_exception.__cause__ = exception

    return new_exception
