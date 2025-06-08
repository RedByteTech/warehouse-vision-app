"""
Time Synchronization Managers for PhotoRobot.

This module provides NTP and PTP synchronization managers to ensure precise timing
coordination across multiple cameras and devices in the PhotoRobot system.
"""

import asyncio
import logging
import subprocess
import socket
import struct
import time
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import statistics

from ..utils.exceptions import (
    SyncManagerError,
    PtpSyncLostError,
    NtpSyncFailedError,
    SyncTimeoutError,
    NetworkError
)

logger = logging.getLogger(__name__)

class SyncStatus(Enum):
    """Enumeration of synchronization status states."""
    NOT_STARTED = "not_started"
    INITIALIZING = "initializing"
    SYNCING = "syncing"
    SYNCHRONIZED = "synchronized"
    LOST_SYNC = "lost_sync"
    ERROR = "error"

@dataclass
class SyncStats:
    """Statistics for synchronization quality."""
    offset_ms: float
    drift_ppm: float
    jitter_ms: float
    precision_ms: float
    stratum: int
    last_sync: float

class NtpSyncManager:
    """
    NTP (Network Time Protocol) synchronization manager.
    
    Provides NTP-based time synchronization for PhotoRobot devices that support
    NTP synchronization (most IP cameras and networked devices).
    """
    
    def __init__(self, ntp_servers: Optional[List[str]] = None, sync_interval: int = 300):
        """
        Initialize NTP synchronization manager.
        
        Args:
            ntp_servers: List of NTP servers to use (uses defaults if None)
            sync_interval: Sync check interval in seconds
        """
        self.logger = logging.getLogger(f"{__name__}.NtpSyncManager")
        
        # NTP servers
        self._ntp_servers = ntp_servers or [
            'pool.ntp.org',
            'time.google.com', 
            'time.cloudflare.com',
            'time.nist.gov'
        ]
        
        # Configuration
        self._sync_interval = sync_interval
        self._tolerance_ms = 10.0  # Maximum acceptable offset in milliseconds
        
        # State
        self._status = SyncStatus.NOT_STARTED
        self._sync_stats: Optional[SyncStats] = None
        self._running = False
        self._sync_task: Optional[asyncio.Task] = None
        
        # Device registration
        self._managed_devices: Dict[str, Any] = {}  # device_id -> device controller
        self._device_sync_status: Dict[str, SyncStatus] = {}
    
    async def start(self) -> None:
        """
        Start NTP synchronization monitoring.
        
        Raises:
            SyncManagerError: If startup fails
        """
        if self._running:
            self.logger.warning("NTP sync manager already running")
            return
        
        try:
            self.logger.info("Starting NTP synchronization manager")
            self._status = SyncStatus.INITIALIZING
            
            # Test connectivity to NTP servers
            await self._test_ntp_connectivity()
            
            # Start background sync monitoring
            self._running = True
            self._sync_task = asyncio.create_task(self._sync_monitor_loop())
            
            self._status = SyncStatus.SYNCING
            self.logger.info("NTP sync manager started successfully")
            
        except Exception as e:
            self._status = SyncStatus.ERROR
            raise SyncManagerError(f"Failed to start NTP sync manager: {e}") from e
    
    async def stop(self) -> None:
        """Stop NTP synchronization monitoring."""
        if not self._running:
            return
        
        self.logger.info("Stopping NTP synchronization manager")
        self._running = False
        
        if self._sync_task and not self._sync_task.done():
            self._sync_task.cancel()
            try:
                await self._sync_task
            except asyncio.CancelledError:
                pass
        
        self._status = SyncStatus.NOT_STARTED
        self.logger.info("NTP sync manager stopped")
    
    def add_device(self, device_id: str, device_controller: Any) -> None:
        """
        Add a device for NTP synchronization management.
        
        Args:
            device_id: Unique device identifier
            device_controller: Device controller instance
        """
        self._managed_devices[device_id] = device_controller
        self._device_sync_status[device_id] = SyncStatus.NOT_STARTED
        self.logger.info(f"Added device {device_id} for NTP sync management")
    
    def remove_device(self, device_id: str) -> None:
        """
        Remove a device from NTP synchronization management.
        
        Args:
            device_id: Device identifier to remove
        """
        self._managed_devices.pop(device_id, None)
        self._device_sync_status.pop(device_id, None)
        self.logger.info(f"Removed device {device_id} from NTP sync management")
    
    async def sync_device(self, device_id: str, ntp_server: Optional[str] = None) -> bool:
        """
        Configure NTP synchronization for a specific device.
        
        Args:
            device_id: Device to configure
            ntp_server: NTP server to use (uses primary if None)
        
        Returns:
            True if synchronization was configured successfully
        
        Raises:
            SyncManagerError: If device sync configuration fails
        """
        if device_id not in self._managed_devices:
            raise SyncManagerError(f"Device {device_id} not managed by NTP sync manager")
        
        device = self._managed_devices[device_id]
        ntp_server = ntp_server or self._ntp_servers[0]
        
        try:
            self.logger.info(f"Configuring NTP sync for device {device_id} with server {ntp_server}")
            self._device_sync_status[device_id] = SyncStatus.INITIALIZING
            
            # Configure NTP on device (camera-specific)
            if hasattr(device, 'configure_setting'):
                await device.configure_setting('ntp_server', ntp_server)
                await device.configure_setting('ntp_enabled', True)
            
            # Wait for sync to establish
            await asyncio.sleep(5.0)
            
            # Verify synchronization
            sync_verified = await self._verify_device_sync(device_id)
            
            if sync_verified:
                self._device_sync_status[device_id] = SyncStatus.SYNCHRONIZED
                self.logger.info(f"NTP synchronization established for device {device_id}")
                return True
            else:
                self._device_sync_status[device_id] = SyncStatus.ERROR
                self.logger.warning(f"Failed to verify NTP sync for device {device_id}")
                return False
            
        except Exception as e:
            self._device_sync_status[device_id] = SyncStatus.ERROR
            raise SyncManagerError(f"Failed to sync device {device_id}: {e}") from e
    
    async def sync_all_devices(self) -> Dict[str, bool]:
        """
        Configure NTP synchronization for all managed devices.
        
        Returns:
            Dictionary mapping device_id to sync success status
        """
        results = {}
        
        for device_id in self._managed_devices.keys():
            try:
                results[device_id] = await self.sync_device(device_id)
            except Exception as e:
                self.logger.error(f"Failed to sync device {device_id}: {e}")
                results[device_id] = False
        
        return results
    
    async def get_sync_status(self) -> Dict[str, Any]:
        """
        Get comprehensive synchronization status.
        
        Returns:
            Status dictionary with sync information
        """
        # Get system NTP status
        system_stats = await self._get_system_ntp_stats()
        
        status = {
            'manager_status': self._status.value,
            'system_sync': system_stats,
            'managed_devices': len(self._managed_devices),
            'devices': {}
        }
        
        # Get device sync status
        for device_id in self._managed_devices.keys():
            device_status = {
                'status': self._device_sync_status.get(device_id, SyncStatus.NOT_STARTED).value,
                'last_check': time.time()
            }
            
            # Try to get device-specific sync status
            try:
                device = self._managed_devices[device_id]
                if hasattr(device, 'get_status'):
                    device_info = await device.get_status()
                    device_status['ntp_status'] = device_info.get('ntp_sync_status', {})
            except Exception as e:
                device_status['error'] = str(e)
            
            status['devices'][device_id] = device_status
        
        return status
    
    # Private Methods
    
    async def _test_ntp_connectivity(self) -> None:
        """Test connectivity to NTP servers."""
        for server in self._ntp_servers:
            try:
                await self._query_ntp_server(server, timeout=5.0)
                self.logger.info(f"NTP connectivity confirmed with {server}")
                return  # Success with at least one server
            except Exception as e:
                self.logger.warning(f"Failed to connect to NTP server {server}: {e}")
        
        raise NtpSyncFailedError("Unable to connect to any NTP servers")
    
    async def _sync_monitor_loop(self) -> None:
        """Background monitoring loop for sync status."""
        self.logger.info("Starting NTP sync monitoring loop")
        
        while self._running:
            try:
                await asyncio.sleep(self._sync_interval)
                
                if not self._running:
                    break
                
                # Update system NTP stats
                try:
                    self._sync_stats = await self._get_system_ntp_stats()
                    
                    # Check if we're within tolerance
                    if self._sync_stats and abs(self._sync_stats.offset_ms) <= self._tolerance_ms:
                        if self._status != SyncStatus.SYNCHRONIZED:
                            self._status = SyncStatus.SYNCHRONIZED
                            self.logger.info("NTP synchronization achieved")
                    else:
                        if self._status == SyncStatus.SYNCHRONIZED:
                            self._status = SyncStatus.LOST_SYNC
                            self.logger.warning("NTP synchronization lost")
                
                except Exception as e:
                    self.logger.error(f"Error checking system NTP status: {e}")
                
                # Check device sync status
                for device_id in list(self._managed_devices.keys()):
                    try:
                        await self._check_device_sync(device_id)
                    except Exception as e:
                        self.logger.error(f"Error checking device {device_id} sync: {e}")
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in NTP sync monitoring loop: {e}")
        
        self.logger.info("NTP sync monitoring loop stopped")
    
    async def _get_system_ntp_stats(self) -> Optional[SyncStats]:
        """Get system NTP synchronization statistics."""
        try:
            # Try ntpq command first
            result = await asyncio.create_subprocess_exec(
                'ntpq', '-p',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await result.communicate()
            
            if result.returncode == 0:
                return self._parse_ntpq_output(stdout.decode())
            
        except FileNotFoundError:
            pass  # ntpq not available
        except Exception as e:
            self.logger.debug(f"ntpq query failed: {e}")
        
        # Try chrony if available
        try:
            result = await asyncio.create_subprocess_exec(
                'chronyc', 'tracking',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await result.communicate()
            
            if result.returncode == 0:
                return self._parse_chrony_output(stdout.decode())
            
        except FileNotFoundError:
            pass  # chrony not available
        except Exception as e:
            self.logger.debug(f"chrony query failed: {e}")
        
        # Fallback: try to get basic offset via SNTP query
        try:
            offset = await self._get_sntp_offset(self._ntp_servers[0])
            return SyncStats(
                offset_ms=offset * 1000,
                drift_ppm=0.0,
                jitter_ms=0.0,
                precision_ms=1.0,
                stratum=16,  # Unknown
                last_sync=time.time()
            )
        except Exception as e:
            self.logger.debug(f"SNTP offset query failed: {e}")
        
        return None
    
    async def _query_ntp_server(self, server: str, timeout: float = 5.0) -> float:
        """
        Query NTP server and return offset in seconds.
        
        Args:
            server: NTP server hostname/IP
            timeout: Query timeout in seconds
        
        Returns:
            Time offset in seconds
        """
        return await asyncio.wait_for(
            self._get_sntp_offset(server),
            timeout=timeout
        )
    
    async def _get_sntp_offset(self, server: str) -> float:
        """Get SNTP offset from server."""
        # Simple SNTP client implementation
        NTP_PACKET_FORMAT = '!12I'
        NTP_EPOCH_OFFSET = 2208988800  # Offset between NTP and Unix epochs
        
        # Create NTP request packet
        packet = bytearray(48)
        packet[0] = 0x1B  # LI=0, VN=3, Mode=3 (client)
        
        # Send request
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(5.0)
        
        try:
            sock.sendto(packet, (server, 123))
            data, _ = sock.recvfrom(48)
            
            # Parse response
            unpacked = struct.unpack(NTP_PACKET_FORMAT, data)
            transmit_time = unpacked[10] + unpacked[11] / (2**32)
            
            # Calculate offset
            receive_time = time.time()
            ntp_time = transmit_time - NTP_EPOCH_OFFSET
            offset = ntp_time - receive_time
            
            return offset
            
        finally:
            sock.close()
    
    def _parse_ntpq_output(self, output: str) -> Optional[SyncStats]:
        """Parse ntpq command output."""
        lines = output.strip().split('\n')
        
        for line in lines:
            if line.startswith('*') or line.startswith('+'):
                parts = line.split()
                if len(parts) >= 10:
                    try:
                        offset = float(parts[8])  # offset in ms
                        jitter = float(parts[9])  # jitter in ms
                        
                        return SyncStats(
                            offset_ms=offset,
                            drift_ppm=0.0,
                            jitter_ms=jitter,
                            precision_ms=1.0,
                            stratum=int(parts[2]) if parts[2].isdigit() else 16,
                            last_sync=time.time()
                        )
                    except (ValueError, IndexError):
                        continue
        
        return None
    
    def _parse_chrony_output(self, output: str) -> Optional[SyncStats]:
        """Parse chrony tracking output."""
        stats = {}
        
        for line in output.strip().split('\n'):
            if ':' in line:
                key, value = line.split(':', 1)
                key = key.strip().lower()
                value = value.strip()
                
                if 'system time' in key and 'slow' in value:
                    # Parse offset like "0.000123456 seconds slow of NTP time"
                    parts = value.split()
                    if len(parts) >= 1:
                        try:
                            offset = float(parts[0]) * 1000  # Convert to ms
                            if 'slow' in value:
                                offset = -offset
                            stats['offset_ms'] = offset
                        except ValueError:
                            pass
                elif 'frequency' in key:
                    # Parse frequency like "123.456 ppm slow"
                    parts = value.split()
                    if len(parts) >= 1:
                        try:
                            drift = float(parts[0])
                            if 'slow' in value:
                                drift = -drift
                            stats['drift_ppm'] = drift
                        except ValueError:
                            pass
        
        if 'offset_ms' in stats:
            return SyncStats(
                offset_ms=stats.get('offset_ms', 0.0),
                drift_ppm=stats.get('drift_ppm', 0.0),
                jitter_ms=0.0,
                precision_ms=1.0,
                stratum=1,
                last_sync=time.time()
            )
        
        return None
    
    async def _verify_device_sync(self, device_id: str) -> bool:
        """Verify NTP synchronization for a specific device."""
        try:
            device = self._managed_devices[device_id]
            
            if hasattr(device, 'get_status'):
                status = await device.get_status()
                ntp_status = status.get('ntp_sync_status', {})
                
                # Check if device reports NTP sync
                if ntp_status.get('synchronized'):
                    return True
                
                # Check offset if available
                offset = ntp_status.get('offset_ms', float('inf'))
                if abs(offset) <= self._tolerance_ms:
                    return True
            
            return False
            
        except Exception as e:
            self.logger.warning(f"Failed to verify sync for device {device_id}: {e}")
            return False
    
    async def _check_device_sync(self, device_id: str) -> None:
        """Check and update device sync status."""
        if device_id not in self._managed_devices:
            return
        
        current_status = self._device_sync_status.get(device_id, SyncStatus.NOT_STARTED)
        
        if current_status == SyncStatus.SYNCHRONIZED:
            # Verify sync is still good
            sync_ok = await self._verify_device_sync(device_id)
            if not sync_ok:
                self._device_sync_status[device_id] = SyncStatus.LOST_SYNC
                self.logger.warning(f"Device {device_id} lost NTP synchronization")

class PtpSyncManager:
    """
    PTP (Precision Time Protocol) synchronization manager.
    
    Provides IEEE 1588 PTP-based time synchronization for high-precision
    timing requirements. More accurate than NTP but requires PTP-capable devices.
    """
    
    def __init__(self, domain: int = 0, priority1: int = 128):
        """
        Initialize PTP synchronization manager.
        
        Args:
            domain: PTP domain number (0-255)
            priority1: PTP priority1 value for master election
        """
        self.logger = logging.getLogger(f"{__name__}.PtpSyncManager")
        
        # PTP configuration
        self._domain = domain
        self._priority1 = priority1
        self._tolerance_ns = 100000  # 100 microseconds in nanoseconds
        
        # State
        self._status = SyncStatus.NOT_STARTED
        self._running = False
        self._sync_task: Optional[asyncio.Task] = None
        
        # PTP statistics
        self._sync_stats: Optional[SyncStats] = None
        
        # Device management
        self._managed_devices: Dict[str, Any] = {}
        self._device_sync_status: Dict[str, SyncStatus] = {}
        self._master_device: Optional[str] = None
    
    async def start(self, master_device_id: Optional[str] = None) -> None:
        """
        Start PTP synchronization.
        
        Args:
            master_device_id: Device to configure as PTP master (auto-select if None)
        
        Raises:
            SyncManagerError: If startup fails
        """
        if self._running:
            self.logger.warning("PTP sync manager already running")
            return
        
        try:
            self.logger.info("Starting PTP synchronization manager")
            self._status = SyncStatus.INITIALIZING
            
            # Select or configure master device
            if master_device_id:
                if master_device_id not in self._managed_devices:
                    raise SyncManagerError(f"Master device {master_device_id} not found")
                self._master_device = master_device_id
            else:
                self._master_device = await self._select_master_device()
            
            if not self._master_device:
                raise SyncManagerError("No suitable PTP master device found")
            
            # Configure master device
            await self._configure_ptp_master(self._master_device)
            
            # Configure slave devices
            await self._configure_ptp_slaves()
            
            # Start monitoring
            self._running = True
            self._sync_task = asyncio.create_task(self._ptp_monitor_loop())
            
            self._status = SyncStatus.SYNCING
            self.logger.info(f"PTP sync manager started with master: {self._master_device}")
            
        except Exception as e:
            self._status = SyncStatus.ERROR
            raise SyncManagerError(f"Failed to start PTP sync manager: {e}") from e
    
    async def stop(self) -> None:
        """Stop PTP synchronization."""
        if not self._running:
            return
        
        self.logger.info("Stopping PTP synchronization manager")
        self._running = False
        
        if self._sync_task and not self._sync_task.done():
            self._sync_task.cancel()
            try:
                await self._sync_task
            except asyncio.CancelledError:
                pass
        
        # Disable PTP on all devices
        for device_id in self._managed_devices.keys():
            try:
                await self._disable_ptp_device(device_id)
            except Exception as e:
                self.logger.warning(f"Error disabling PTP on device {device_id}: {e}")
        
        self._status = SyncStatus.NOT_STARTED
        self._master_device = None
        self.logger.info("PTP sync manager stopped")
    
    def add_device(self, device_id: str, device_controller: Any) -> None:
        """
        Add a device for PTP synchronization management.
        
        Args:
            device_id: Unique device identifier
            device_controller: Device controller instance
        """
        self._managed_devices[device_id] = device_controller
        self._device_sync_status[device_id] = SyncStatus.NOT_STARTED
        self.logger.info(f"Added device {device_id} for PTP sync management")
    
    def remove_device(self, device_id: str) -> None:
        """
        Remove a device from PTP synchronization management.
        
        Args:
            device_id: Device identifier to remove
        """
        self._managed_devices.pop(device_id, None)
        self._device_sync_status.pop(device_id, None)
        
        if self._master_device == device_id:
            self._master_device = None
            self.logger.warning(f"Master device {device_id} removed - will need new master")
        
        self.logger.info(f"Removed device {device_id} from PTP sync management")
    
    async def get_sync_status(self) -> Dict[str, Any]:
        """
        Get comprehensive PTP synchronization status.
        
        Returns:
            Status dictionary with PTP sync information
        """
        status = {
            'manager_status': self._status.value,
            'domain': self._domain,
            'master_device': self._master_device,
            'managed_devices': len(self._managed_devices),
            'devices': {}
        }
        
        # Get device sync status
        for device_id in self._managed_devices.keys():
            device_status = {
                'status': self._device_sync_status.get(device_id, SyncStatus.NOT_STARTED).value,
                'role': 'master' if device_id == self._master_device else 'slave',
                'last_check': time.time()
            }
            
            # Try to get device-specific PTP status
            try:
                device = self._managed_devices[device_id]
                if hasattr(device, 'get_status'):
                    device_info = await device.get_status()
                    device_status['ptp_status'] = device_info.get('ptp_sync_status', {})
            except Exception as e:
                device_status['error'] = str(e)
            
            status['devices'][device_id] = device_status
        
        return status
    
    # Private Methods
    
    async def _select_master_device(self) -> Optional[str]:
        """Select best device to serve as PTP master."""
        if not self._managed_devices:
            return None
        
        # Simple selection: use first device that supports PTP
        for device_id, device in self._managed_devices.items():
            try:
                if hasattr(device, 'get_status'):
                    status = await device.get_status()
                    if status.get('ptp_capable', False):
                        self.logger.info(f"Selected {device_id} as PTP master")
                        return device_id
            except Exception as e:
                self.logger.warning(f"Error checking PTP capability for {device_id}: {e}")
        
        # Fallback: use first device
        device_id = list(self._managed_devices.keys())[0]
        self.logger.info(f"Using {device_id} as PTP master (fallback)")
        return device_id
    
    async def _configure_ptp_master(self, device_id: str) -> None:
        """Configure device as PTP master."""
        device = self._managed_devices[device_id]
        
        try:
            self.logger.info(f"Configuring {device_id} as PTP master")
            
            if hasattr(device, 'configure_setting'):
                await device.configure_setting('ptp_mode', 'master')
                await device.configure_setting('ptp_domain', self._domain)
                await device.configure_setting('ptp_priority1', self._priority1)
            
            self._device_sync_status[device_id] = SyncStatus.SYNCHRONIZED
            self.logger.info(f"PTP master configured: {device_id}")
            
        except Exception as e:
            self._device_sync_status[device_id] = SyncStatus.ERROR
            raise SyncManagerError(f"Failed to configure PTP master {device_id}: {e}") from e
    
    async def _configure_ptp_slaves(self) -> None:
        """Configure all other devices as PTP slaves."""
        for device_id, device in self._managed_devices.items():
            if device_id == self._master_device:
                continue  # Skip master
            
            try:
                self.logger.info(f"Configuring {device_id} as PTP slave")
                
                if hasattr(device, 'configure_setting'):
                    await device.configure_setting('ptp_mode', 'slave')
                    await device.configure_setting('ptp_domain', self._domain)
                
                # Wait for sync to establish
                await asyncio.sleep(3.0)
                
                self._device_sync_status[device_id] = SyncStatus.SYNCING
                self.logger.info(f"PTP slave configured: {device_id}")
                
            except Exception as e:
                self._device_sync_status[device_id] = SyncStatus.ERROR
                self.logger.error(f"Failed to configure PTP slave {device_id}: {e}")
    
    async def _disable_ptp_device(self, device_id: str) -> None:
        """Disable PTP on a device."""
        device = self._managed_devices[device_id]
        
        try:
            if hasattr(device, 'configure_setting'):
                await device.configure_setting('ptp_mode', 'off')
        except Exception as e:
            self.logger.warning(f"Error disabling PTP on {device_id}: {e}")
    
    async def _ptp_monitor_loop(self) -> None:
        """Background monitoring loop for PTP sync status."""
        self.logger.info("Starting PTP sync monitoring loop")
        
        sync_check_interval = 10.0  # Check sync every 10 seconds
        
        while self._running:
            try:
                await asyncio.sleep(sync_check_interval)
                
                if not self._running:
                    break
                
                # Check all slave devices for sync status
                all_synced = True
                
                for device_id in self._managed_devices.keys():
                    if device_id == self._master_device:
                        continue  # Skip master
                    
                    try:
                        sync_ok = await self._check_ptp_slave_sync(device_id)
                        
                        if sync_ok:
                            if self._device_sync_status[device_id] != SyncStatus.SYNCHRONIZED:
                                self._device_sync_status[device_id] = SyncStatus.SYNCHRONIZED
                                self.logger.info(f"PTP sync established for {device_id}")
                        else:
                            if self._device_sync_status[device_id] == SyncStatus.SYNCHRONIZED:
                                self._device_sync_status[device_id] = SyncStatus.LOST_SYNC
                                self.logger.warning(f"PTP sync lost for {device_id}")
                            all_synced = False
                            
                    except Exception as e:
                        self.logger.error(f"Error checking PTP sync for {device_id}: {e}")
                        all_synced = False
                
                # Update overall status
                if all_synced and len(self._managed_devices) > 1:
                    if self._status != SyncStatus.SYNCHRONIZED:
                        self._status = SyncStatus.SYNCHRONIZED
                        self.logger.info("All devices PTP synchronized")
                elif not all_synced:
                    if self._status == SyncStatus.SYNCHRONIZED:
                        self._status = SyncStatus.LOST_SYNC
                        self.logger.warning("PTP synchronization lost on some devices")
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in PTP sync monitoring loop: {e}")
        
        self.logger.info("PTP sync monitoring loop stopped")
    
    async def _check_ptp_slave_sync(self, device_id: str) -> bool:
        """Check if PTP slave device is synchronized."""
        try:
            device = self._managed_devices[device_id]
            
            if hasattr(device, 'get_status'):
                status = await device.get_status()
                ptp_status = status.get('ptp_sync_status', {})
                
                # Check if device reports PTP sync
                if ptp_status.get('synchronized'):
                    return True
                
                # Check offset if available (in nanoseconds)
                offset_ns = ptp_status.get('offset_ns', float('inf'))
                if abs(offset_ns) <= self._tolerance_ns:
                    return True
            
            return False
            
        except Exception as e:
            self.logger.warning(f"Failed to check PTP sync for device {device_id}: {e}")
            return False

# Convenience functions

async def create_ntp_manager(ntp_servers: Optional[List[str]] = None) -> NtpSyncManager:
    """
    Create and start an NTP synchronization manager.
    
    Args:
        ntp_servers: List of NTP servers (uses defaults if None)
    
    Returns:
        Initialized NTP sync manager
    """
    manager = NtpSyncManager(ntp_servers)
    await manager.start()
    return manager

async def create_ptp_manager(domain: int = 0, master_device_id: Optional[str] = None) -> PtpSyncManager:
    """
    Create and start a PTP synchronization manager.
    
    Args:
        domain: PTP domain number
        master_device_id: Device to use as master (auto-select if None)
    
    Returns:
        Initialized PTP sync manager
    """
    manager = PtpSyncManager(domain)
    await manager.start(master_device_id)
    return manager 