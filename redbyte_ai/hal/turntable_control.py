"""
Serial Turntable Controller for PhotoRobot HAL.

This module implements turntable control via serial communication with
stepper motor controllers (Arduino, ESP32, etc.) for smooth rotation operations.
"""

import asyncio
import math
import time
from typing import Dict, Any, Optional, Union
import logging

try:
    import serial_asyncio
    SERIAL_ASYNCIO_AVAILABLE = True
except ImportError:
    SERIAL_ASYNCIO_AVAILABLE = False

from ..utils.exceptions import (
    TurntableConnectionError,
    TurntableMotionError,
    TurntableCommunicationError,
    OperationNotSupportedError
)

logger = logging.getLogger(__name__)

class SerialTurntableController:
    """
    Serial turntable controller for stepper motor control.
    
    Communicates with microcontroller-based stepper motor drivers via serial interface.
    Provides high-level motion commands with smooth acceleration/deceleration.
    """
    
    def __init__(self, turntable_id: str):
        """
        Initialize serial turntable controller.
        
        Args:
            turntable_id: Unique identifier for this turntable
        """
        self.turntable_id = turntable_id
        self.logger = logging.getLogger(f"{__name__}.{turntable_id}")
        
        if not SERIAL_ASYNCIO_AVAILABLE:
            raise ImportError(
                "pyserial-asyncio is required for serial turntable support. "
                "Install with: pip install pyserial-asyncio"
            )
        
        self._reader: Optional[asyncio.StreamReader] = None
        self._writer: Optional[asyncio.StreamWriter] = None
        self._connected = False
        self._config: Dict[str, Any] = {}
        
        # Motion parameters
        self._steps_per_revolution = 200
        self._gear_ratio = 1.0
        self._max_speed_rpm = 10.0
        self._current_position_steps = 0
        self._is_moving = False
        self._home_position_steps = 0
        
        # Communication settings
        self._command_timeout = 5.0
        self._response_timeout = 1.0
    
    @property
    def connected(self) -> bool:
        """Return True if turntable is currently connected."""
        return self._connected
    
    @property
    def is_moving(self) -> bool:
        """Return True if turntable is currently moving."""
        return self._is_moving
    
    @property
    def current_position_degrees(self) -> float:
        """Get current position in degrees."""
        return self._steps_to_degrees(self._current_position_steps)
    
    async def connect(self, config: Dict[str, Any]) -> None:
        """
        Connect to turntable via serial port.
        
        Args:
            config: Configuration dictionary with keys:
                   - port: Serial port (required) - e.g., 'COM3', '/dev/ttyUSB0'
                   - baud_rate: Serial baud rate (default: 115200)
                   - timeout: Serial timeout in seconds (default: 1.0)
                   - steps_per_revolution: Motor steps per revolution (default: 200)
                   - gear_ratio: Gear reduction ratio (default: 1.0)
                   - max_speed_rpm: Maximum rotation speed in RPM (default: 10.0)
        
        Raises:
            TurntableConnectionError: If connection fails
        """
        try:
            # Validate required config
            if 'port' not in config:
                raise TurntableConnectionError("Missing required config key: port")
            
            # Store configuration
            self._config = config.copy()
            
            # Extract motion parameters
            self._steps_per_revolution = config.get('steps_per_revolution', 200)
            self._gear_ratio = config.get('gear_ratio', 1.0)
            self._max_speed_rpm = config.get('max_speed_rpm', 10.0)
            
            # Extract serial parameters
            port = config['port']
            baud_rate = config.get('baud_rate', 115200)
            timeout = config.get('timeout', 1.0)
            
            self.logger.info(f"Connecting to turntable at {port} ({baud_rate} baud)")
            
            # Open serial connection
            self._reader, self._writer = await serial_asyncio.open_serial_connection(
                url=port,
                baudrate=baud_rate
            )
            
            # Wait for microcontroller to initialize
            await asyncio.sleep(2.0)
            
            # Test communication
            await self._test_communication()
            
            # Initialize turntable
            await self._initialize_turntable()
            
            self._connected = True
            self.logger.info(f"Successfully connected to turntable at {port}")
            
        except Exception as e:
            self._connected = False
            if self._writer:
                self._writer.close()
                await self._writer.wait_closed()
                self._writer = None
                self._reader = None
            
            if isinstance(e, TurntableConnectionError):
                raise
            else:
                raise TurntableConnectionError(f"Failed to connect to turntable: {e}") from e
    
    async def disconnect(self) -> None:
        """Disconnect from the turntable."""
        self._connected = False
        self._is_moving = False
        
        if self._writer:
            try:
                # Send stop command before disconnecting
                await self._send_command("STOP")
                self._writer.close()
                await self._writer.wait_closed()
            except Exception as e:
                self.logger.warning(f"Error during disconnect: {e}")
            finally:
                self._writer = None
                self._reader = None
        
        self.logger.info(f"Disconnected from turntable {self.turntable_id}")
    
    async def rotate_degrees(
        self, 
        degrees: float, 
        speed_rpm: float, 
        direction: str = 'auto',
        use_acceleration: bool = True
    ) -> None:
        """
        Rotate turntable by specified degrees.
        
        Args:
            degrees: Degrees to rotate (positive or negative)
            speed_rpm: Rotation speed in RPM
            direction: 'cw' (clockwise), 'ccw' (counter-clockwise), or 'auto'
            use_acceleration: Whether to use smooth acceleration/deceleration
        
        Raises:
            TurntableMotionError: If motion fails
        """
        self._validate_connected()
        
        if self._is_moving:
            raise TurntableMotionError("Turntable is already moving")
        
        # Validate parameters
        if speed_rpm <= 0 or speed_rpm > self._max_speed_rpm:
            raise TurntableMotionError(f"Speed must be between 0 and {self._max_speed_rpm} RPM")
        
        try:
            self._is_moving = True
            
            # Calculate steps
            steps = self._degrees_to_steps(abs(degrees))
            
            # Determine direction
            if direction == 'auto':
                actual_direction = 'cw' if degrees >= 0 else 'ccw'
            else:
                actual_direction = direction
                if degrees < 0:
                    actual_direction = 'ccw' if direction == 'cw' else 'cw'
            
            self.logger.info(f"Rotating {degrees}° at {speed_rpm} RPM ({actual_direction})")
            
            # Send motion command
            if use_acceleration:
                command = f"ROTATE_SMOOTH:{steps}:{speed_rpm}:{actual_direction}"
            else:
                command = f"ROTATE:{steps}:{speed_rpm}:{actual_direction}"
            
            response = await self._send_command_with_response(command, timeout=30.0)
            
            if not response.startswith("OK"):
                raise TurntableMotionError(f"Motion command failed: {response}")
            
            # Update position
            step_change = steps if actual_direction == 'cw' else -steps
            self._current_position_steps += step_change
            
            self.logger.info(f"Rotation completed. New position: {self.current_position_degrees:.2f}°")
            
        except Exception as e:
            if isinstance(e, TurntableMotionError):
                raise
            else:
                raise TurntableMotionError(f"Failed to rotate turntable: {e}") from e
        finally:
            self._is_moving = False
    
    async def move_steps(
        self, 
        steps: int, 
        speed_pps: int, 
        direction: str = 'cw'
    ) -> None:
        """
        Move turntable by specified number of steps.
        
        Args:
            steps: Number of steps to move
            speed_pps: Speed in pulses per second
            direction: 'cw' or 'ccw'
        
        Raises:
            TurntableMotionError: If motion fails
        """
        self._validate_connected()
        
        if self._is_moving:
            raise TurntableMotionError("Turntable is already moving")
        
        try:
            self._is_moving = True
            
            self.logger.info(f"Moving {steps} steps at {speed_pps} PPS ({direction})")
            
            command = f"MOVE_STEPS:{steps}:{speed_pps}:{direction}"
            response = await self._send_command_with_response(command, timeout=30.0)
            
            if not response.startswith("OK"):
                raise TurntableMotionError(f"Motion command failed: {response}")
            
            # Update position
            step_change = steps if direction == 'cw' else -steps
            self._current_position_steps += step_change
            
        except Exception as e:
            if isinstance(e, TurntableMotionError):
                raise
            else:
                raise TurntableMotionError(f"Failed to move turntable: {e}") from e
        finally:
            self._is_moving = False
    
    async def set_home(self) -> None:
        """
        Set current position as home position.
        
        Raises:
            TurntableMotionError: If operation fails
        """
        self._validate_connected()
        
        try:
            response = await self._send_command_with_response("SET_HOME")
            
            if response.startswith("OK"):
                self._home_position_steps = self._current_position_steps
                self.logger.info(f"Home position set at {self.current_position_degrees:.2f}°")
            else:
                raise TurntableMotionError(f"Set home failed: {response}")
                
        except Exception as e:
            if isinstance(e, TurntableMotionError):
                raise
            else:
                raise TurntableMotionError(f"Failed to set home position: {e}") from e
    
    async def go_to_home(self, speed_rpm: float = None) -> None:
        """
        Move turntable to home position.
        
        Args:
            speed_rpm: Speed in RPM (uses default if None)
        
        Raises:
            TurntableMotionError: If motion fails
        """
        if speed_rpm is None:
            speed_rpm = self._max_speed_rpm / 2  # Use half max speed as default
        
        # Calculate degrees to move to home
        current_degrees = self.current_position_degrees
        home_degrees = self._steps_to_degrees(self._home_position_steps)
        degrees_to_move = home_degrees - current_degrees
        
        if abs(degrees_to_move) > 0.1:  # Only move if significant difference
            await self.rotate_degrees(degrees_to_move, speed_rpm)
    
    async def get_current_position_degrees(self) -> float:
        """
        Query current position from turntable controller.
        
        Returns:
            Current position in degrees
        
        Raises:
            TurntableCommunicationError: If query fails
        """
        self._validate_connected()
        
        try:
            response = await self._send_command_with_response("GET_POS")
            
            if response.startswith("POS:"):
                steps = int(response.split(":")[1])
                self._current_position_steps = steps
                return self._steps_to_degrees(steps)
            else:
                raise TurntableCommunicationError(f"Invalid position response: {response}")
                
        except Exception as e:
            if isinstance(e, TurntableCommunicationError):
                raise
            else:
                raise TurntableCommunicationError(f"Failed to get position: {e}") from e
    
    async def stop_motion(self) -> None:
        """
        Immediately stop any ongoing motion.
        
        Raises:
            TurntableMotionError: If stop command fails
        """
        self._validate_connected()
        
        try:
            response = await self._send_command_with_response("STOP")
            
            if response.startswith("OK"):
                self._is_moving = False
                self.logger.info("Turntable motion stopped")
            else:
                raise TurntableMotionError(f"Stop command failed: {response}")
                
        except Exception as e:
            if isinstance(e, TurntableMotionError):
                raise
            else:
                raise TurntableMotionError(f"Failed to stop motion: {e}") from e
    
    async def get_status(self) -> Dict[str, Any]:
        """
        Get comprehensive turntable status.
        
        Returns:
            Status dictionary
        """
        status = {
            'connected': self._connected,
            'turntable_id': self.turntable_id,
            'is_moving': self._is_moving,
            'current_position_degrees': self.current_position_degrees,
            'steps_per_revolution': self._steps_per_revolution,
            'gear_ratio': self._gear_ratio,
            'max_speed_rpm': self._max_speed_rpm
        }
        
        if self._connected:
            try:
                # Get live position from controller
                live_position = await self.get_current_position_degrees()
                status['live_position_degrees'] = live_position
            except Exception as e:
                status['position_error'] = str(e)
        
        return status
    
    # Helper methods
    
    def _validate_connected(self) -> None:
        """
        Validate that turntable is connected.
        
        Raises:
            TurntableConnectionError: If not connected
        """
        if not self._connected:
            raise TurntableConnectionError(f"Turntable {self.turntable_id} is not connected")
    
    def _degrees_to_steps(self, degrees: float) -> int:
        """Convert degrees to motor steps."""
        steps_per_degree = (self._steps_per_revolution * self._gear_ratio) / 360.0
        return int(round(degrees * steps_per_degree))
    
    def _steps_to_degrees(self, steps: int) -> float:
        """Convert motor steps to degrees."""
        steps_per_degree = (self._steps_per_revolution * self._gear_ratio) / 360.0
        return steps / steps_per_degree
    
    async def _test_communication(self) -> None:
        """Test communication with turntable controller."""
        try:
            response = await self._send_command_with_response("PING", timeout=5.0)
            if not response.startswith("PONG"):
                raise TurntableCommunicationError(f"Invalid ping response: {response}")
        except asyncio.TimeoutError:
            raise TurntableConnectionError("Communication test timeout - check connection and firmware")
        except Exception as e:
            raise TurntableConnectionError(f"Communication test failed: {e}") from e
    
    async def _initialize_turntable(self) -> None:
        """Initialize turntable controller."""
        try:
            # Send initialization command with parameters
            init_command = f"INIT:{self._steps_per_revolution}:{self._gear_ratio}:{self._max_speed_rpm}"
            response = await self._send_command_with_response(init_command)
            
            if not response.startswith("OK"):
                raise TurntableConnectionError(f"Initialization failed: {response}")
            
            # Get current position
            await self.get_current_position_degrees()
            
        except Exception as e:
            if isinstance(e, TurntableConnectionError):
                raise
            else:
                raise TurntableConnectionError(f"Failed to initialize turntable: {e}") from e
    
    async def _send_command(self, command: str) -> None:
        """Send command to turntable controller without expecting response."""
        if not self._writer:
            raise TurntableCommunicationError("Serial connection not available")
        
        try:
            command_bytes = (command + '\n').encode('utf-8')
            self._writer.write(command_bytes)
            await self._writer.drain()
            
            self.logger.debug(f"Sent command: {command}")
            
        except Exception as e:
            raise TurntableCommunicationError(f"Failed to send command '{command}': {e}") from e
    
    async def _send_command_with_response(self, command: str, timeout: float = None) -> str:
        """Send command and wait for response."""
        if timeout is None:
            timeout = self._command_timeout
        
        try:
            # Send command
            await self._send_command(command)
            
            # Wait for response
            response_bytes = await asyncio.wait_for(
                self._reader.readline(), 
                timeout=timeout
            )
            
            response = response_bytes.decode('utf-8').strip()
            self.logger.debug(f"Received response: {response}")
            
            return response
            
        except asyncio.TimeoutError:
            raise TurntableCommunicationError(f"Command '{command}' timed out after {timeout}s")
        except Exception as e:
            raise TurntableCommunicationError(f"Command '{command}' failed: {e}") from e
    
    # Context manager support
    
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
    
    def __repr__(self) -> str:
        """String representation of the turntable."""
        status = "connected" if self._connected else "disconnected"
        moving = " (moving)" if self._is_moving else ""
        return f"SerialTurntableController(id='{self.turntable_id}', status='{status}{moving}')" 