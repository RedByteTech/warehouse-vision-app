"""PhonePilot exception types."""


class PhonePilotError(Exception):
    """Base error."""


class DeviceConnectionError(PhonePilotError):
    """Cannot connect to device."""


class DeviceDiscoveryError(PhonePilotError):
    """Device discovery failed."""


class DeviceOperationError(PhonePilotError):
    """Action execution failed."""


class DeviceNotFoundError(PhonePilotError):
    """Device is not connected."""


class PlannerError(PhonePilotError):
    """Could not interpret the instruction."""
