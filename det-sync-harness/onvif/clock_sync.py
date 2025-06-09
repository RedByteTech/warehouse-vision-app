#!/usr/bin/env python3
"""
PTP Clock Synchronization Module for ONVIF Camera Simulator

This module provides PTP-disciplined time synchronization by monitoring
the local PTP slave clock and providing accurate timestamps for ONVIF services.
"""

import os
import re
import time
import subprocess
import threading
import logging
from datetime import datetime, timezone
from typing import Dict, Optional, Tuple

logger = logging.getLogger(__name__)

class PTClockSync:
    """PTP Clock Synchronization Manager."""
    
    def __init__(self, interface: str = 'eth0'):
        """
        Initialize PTP clock synchronization.
        
        Args:
            interface: Network interface used for PTP
        """
        self.interface = interface
        self.synchronized = False
        self.offset_ns = 0
        self.last_sync_time = 0
        self.sync_count = 0
        self.error_count = 0
        
        # Synchronization thresholds
        self.sync_threshold_ns = 1000  # ±1 µs for "synchronized" status
        self.max_offset_ns = 100000   # 100 µs maximum acceptable offset
        
        # Monitoring thread control
        self.monitoring = False
        self.monitor_thread: Optional[threading.Thread] = None
        
        logger.info(f"PTP Clock Sync initialized for interface {interface}")

    def start_sync_loop(self):
        """Start the PTP synchronization monitoring loop."""
        self.monitoring = True
        logger.info("Starting PTP clock monitoring loop")
        
        while self.monitoring:
            try:
                self._update_sync_status()
                time.sleep(1.0)  # Check every second
            except Exception as e:
                logger.error(f"PTP monitoring error: {e}")
                self.error_count += 1
                time.sleep(5.0)  # Back off on errors

    def stop_sync_loop(self):
        """Stop the PTP synchronization monitoring loop."""
        self.monitoring = False
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=5.0)

    def _update_sync_status(self):
        """Update synchronization status by querying PTP stack."""
        try:
            # Query ptp4l status via management interface
            offset_ns = self._get_ptp_offset()
            
            if offset_ns is not None:
                self.offset_ns = offset_ns
                self.last_sync_time = time.time()
                self.sync_count += 1
                
                # Determine if we're synchronized based on offset
                was_synchronized = self.synchronized
                self.synchronized = abs(offset_ns) <= self.sync_threshold_ns
                
                if self.synchronized != was_synchronized:
                    if self.synchronized:
                        logger.info(f"PTP synchronization achieved: offset {offset_ns} ns")
                    else:
                        logger.warning(f"PTP synchronization lost: offset {offset_ns} ns")
                        
                # Log large offsets
                if abs(offset_ns) > self.max_offset_ns:
                    logger.warning(f"Large PTP offset detected: {offset_ns} ns")
                    
            else:
                # No PTP data available
                if self.synchronized:
                    logger.warning("PTP data unavailable - marking as unsynchronized")
                    self.synchronized = False
                
        except Exception as e:
            logger.error(f"Failed to update PTP status: {e}")
            self.error_count += 1

    def _get_ptp_offset(self) -> Optional[int]:
        """
        Get current PTP offset from grandmaster in nanoseconds.
        
        Returns:
            Current offset in nanoseconds, or None if unavailable
        """
        try:
            # Try to read from ptp4l management interface
            result = subprocess.run(
                ['pmc', '-u', '-b', '0', 'GET CURRENT_DATA_SET'],
                capture_output=True,
                text=True,
                timeout=2.0
            )
            
            if result.returncode == 0:
                offset = self._parse_ptp_offset(result.stdout)
                if offset is not None:
                    return offset
            
            # Fallback: read from system clock comparison
            return self._get_system_clock_offset()
            
        except subprocess.TimeoutExpired:
            logger.debug("PTP management query timeout")
            return None
        except Exception as e:
            logger.debug(f"PTP offset query failed: {e}")
            return None

    def _parse_ptp_offset(self, pmc_output: str) -> Optional[int]:
        """Parse offset from pmc command output."""
        try:
            # Look for offset field in PMC output
            # Format: "offsetFromMaster     <value>"
            for line in pmc_output.split('\n'):
                if 'offsetFromMaster' in line:
                    match = re.search(r'offsetFromMaster\s+(-?\d+)', line)
                    if match:
                        return int(match.group(1))
            return None
        except Exception as e:
            logger.debug(f"Failed to parse PMC output: {e}")
            return None

    def _get_system_clock_offset(self) -> Optional[int]:
        """
        Estimate offset by comparing PHC and system clocks.
        
        This is a fallback method when PMC is not available.
        """
        try:
            # Read PHC time
            phc_path = f'/sys/class/net/{self.interface}/device/ptp/ptp0/clock'
            if os.path.exists(phc_path):
                with open(phc_path, 'r') as f:
                    phc_time_ns = int(f.read().strip())
                
                # Get system time in nanoseconds
                sys_time_ns = time.time_ns()
                
                # Calculate offset (simplified - doesn't account for all factors)
                offset_ns = phc_time_ns - sys_time_ns
                return offset_ns
                
        except Exception as e:
            logger.debug(f"System clock offset calculation failed: {e}")
            
        return None

    def get_current_time(self) -> datetime:
        """
        Get current time with PTP synchronization applied.
        
        Returns:
            Current datetime with PTP offset correction
        """
        if self.synchronized:
            # Apply PTP offset correction
            corrected_time_ns = time.time_ns() + self.offset_ns
            return datetime.fromtimestamp(corrected_time_ns / 1e9, tz=timezone.utc)
        else:
            # Fall back to system time
            return datetime.now(timezone.utc)

    def get_timestamp_ns(self) -> int:
        """
        Get current timestamp in nanoseconds with PTP correction.
        
        Returns:
            Timestamp in nanoseconds since Unix epoch
        """
        if self.synchronized:
            return time.time_ns() + self.offset_ns
        else:
            return time.time_ns()

    def is_synchronized(self) -> bool:
        """
        Check if PTP synchronization is active.
        
        Returns:
            True if synchronized within threshold
        """
        # Consider stale if no update in last 10 seconds
        if (time.time() - self.last_sync_time) > 10.0:
            return False
            
        return self.synchronized

    def get_status(self) -> Dict[str, any]:
        """
        Get comprehensive synchronization status.
        
        Returns:
            Dictionary with sync status details
        """
        current_time = time.time()
        
        return {
            'synchronized': self.is_synchronized(),
            'offset_ns': self.offset_ns,
            'offset_us': self.offset_ns / 1000.0,
            'last_update_age_s': current_time - self.last_sync_time,
            'sync_count': self.sync_count,
            'error_count': self.error_count,
            'interface': self.interface,
            'sync_threshold_ns': self.sync_threshold_ns,
            'max_offset_ns': self.max_offset_ns
        }

    def get_onvif_datetime(self) -> Dict[str, any]:
        """
        Get current time in ONVIF DateTime format.
        
        Returns:
            Dictionary with ONVIF-compatible date/time structure
        """
        current_time = self.get_current_time()
        
        return {
            'Time': {
                'Hour': current_time.hour,
                'Minute': current_time.minute,
                'Second': current_time.second
            },
            'Date': {
                'Year': current_time.year,
                'Month': current_time.month,
                'Day': current_time.day
            }
        }

    def wait_for_sync(self, timeout_seconds: float = 30.0) -> bool:
        """
        Wait for PTP synchronization to be achieved.
        
        Args:
            timeout_seconds: Maximum time to wait
            
        Returns:
            True if synchronized within timeout
        """
        start_time = time.time()
        
        while (time.time() - start_time) < timeout_seconds:
            if self.is_synchronized():
                return True
            time.sleep(0.1)
            
        return False

    def force_step_adjustment(self, offset_ns: int):
        """
        Force a step adjustment of the clock (for testing).
        
        Args:
            offset_ns: Offset to apply in nanoseconds
        """
        try:
            # This would typically interface with phc2sys or adjtimex
            # For simulation purposes, we'll just adjust our offset
            self.offset_ns += offset_ns
            logger.info(f"Applied step adjustment: {offset_ns} ns")
        except Exception as e:
            logger.error(f"Failed to apply step adjustment: {e}")

    def get_sync_metrics(self) -> Dict[str, float]:
        """
        Get metrics suitable for Grafana/Prometheus export.
        
        Returns:
            Dictionary with numeric metrics
        """
        return {
            'ptp_synchronized': 1.0 if self.is_synchronized() else 0.0,
            'ptp_offset_ns': float(self.offset_ns),
            'ptp_offset_us': float(self.offset_ns) / 1000.0,
            'ptp_sync_count': float(self.sync_count),
            'ptp_error_count': float(self.error_count),
            'ptp_last_update_age_s': time.time() - self.last_sync_time
        } 