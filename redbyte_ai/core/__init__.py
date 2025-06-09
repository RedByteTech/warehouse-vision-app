"""
Core Control and Synchronization Logic for RedByteAi.

This module handles device management, synchronization (PTP/NTP), discovery,
and orchestration of multiple devices for coordinated operations.

Key components:
- DeviceManager: Manages connections and lifecycle of multiple devices
- AsyncPtpManager/AsyncNtpManager: Handle time synchronization
- Discovery: Network device discovery protocols
- Capture orchestration: Synchronized multi-device operations
"""

from .device_manager import DeviceInfo, DeviceManager, DeviceStatus, DeviceType
from .discovery import discover_all_cameras, discover_onvif_cameras
from .sync_managers import (
    NtpSyncManager,
    PtpSyncManager,
    SyncStats,
    SyncStatus,
    create_ntp_manager,
    create_ptp_manager,
)

__all__ = [
    "DeviceManager",
    "DeviceType",
    "DeviceStatus",
    "DeviceInfo",
    "NtpSyncManager",
    "PtpSyncManager",
    "SyncStatus",
    "SyncStats",
    "create_ntp_manager",
    "create_ptp_manager",
    "discover_onvif_cameras",
    "discover_all_cameras",
]
