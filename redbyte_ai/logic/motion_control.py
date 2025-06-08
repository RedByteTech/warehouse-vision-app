"""
Motion Control Integration for RedByteAi.

This module provides advanced motion control integration that coordinates
turntable movements with camera operations for complex multi-angle workflows,
360-degree captures, and precise positioning sequences.
"""

import asyncio
import logging
import math
import time
from typing import Dict, Any, List, Optional, Tuple, Union
from dataclasses import dataclass, field
from enum import Enum

from ..core.device_manager import DeviceManager, DeviceType, DeviceStatus
from ..hal.turntable_control import SerialTurntableController
from ..utils.exceptions import (
    TurntableConnectionError,
    MotionControlError,
    DeviceNotFoundError,
    PositionError
)

logger = logging.getLogger(__name__)

class MotionMode(Enum):
    """Enumeration of motion control modes."""
    ABSOLUTE = "absolute"  # Move to absolute position
    RELATIVE = "relative"  # Move relative to current position
    CONTINUOUS = "continuous"  # Continuous motion at specified speed

class RotationDirection(Enum):
    """Enumeration of rotation directions."""
    CLOCKWISE = "cw"
    COUNTER_CLOCKWISE = "ccw"
    SHORTEST = "shortest"  # Take shortest path to target

@dataclass
class MotionSequenceStep:
    """Represents a single step in a motion sequence."""
    step_id: str
    step_type: str  # 'move', 'capture', 'wait', 'home'
    description: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    timeout_seconds: Optional[float] = None
    
    # Runtime state
    completed: bool = False
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    result: Optional[Any] = None
    error: Optional[str] = None

@dataclass
class MotionPosition:
    """Represents a turntable position."""
    angle_degrees: float
    steps: Optional[int] = None
    speed_rpm: Optional[float] = None
    direction: RotationDirection = RotationDirection.SHORTEST
    
    def normalize_angle(self) -> float:
        """Normalize angle to 0-360 degrees range."""
        return self.angle_degrees % 360.0

@dataclass
class MotionPath:
    """Defines a motion path with multiple positions."""
    path_id: str
    positions: List[MotionPosition]
    loop: bool = False
    reverse_on_complete: bool = False
    total_time_estimate: Optional[float] = None

class MotionController:
    """
    Advanced motion control coordinator.
    
    Coordinates turntable movements with camera operations for complex
    multi-angle workflows and precise positioning sequences.
    """
    
    def __init__(self, device_manager: DeviceManager):
        """
        Initialize motion controller.
        
        Args:
            device_manager: Device manager for turntable access
        """
        self.logger = logging.getLogger(f"{__name__}.MotionController")
        self.device_manager = device_manager
        
        # Configuration
        self._default_speed_rpm = 5.0
        self._default_timeout = 60.0  # seconds
        self._position_tolerance_degrees = 0.5
        self._acceleration_time = 2.0  # seconds for speed ramping
        
        # State tracking
        self._current_positions: Dict[str, float] = {}  # turntable_id -> angle
        self._target_positions: Dict[str, float] = {}
        self._motion_tasks: Dict[str, asyncio.Task] = {}
        self._homed: Dict[str, bool] = {}
    
    async def home_turntable(self, turntable_id: str, timeout_seconds: Optional[float] = None) -> bool:
        """
        Home a turntable to its reference position.
        
        Args:
            turntable_id: ID of turntable to home
            timeout_seconds: Operation timeout (uses default if None)
        
        Returns:
            True if homing successful
        
        Raises:
            DeviceNotFoundError: If turntable not found
            MotionControlError: If homing fails
        """
        try:
            turntable = self.device_manager.get_turntable(turntable_id)
            device_info = self.device_manager.get_device_info(turntable_id)
            
            if device_info.status != DeviceStatus.CONNECTED:
                raise MotionControlError(f"Turntable {turntable_id} not connected")
            
            timeout = timeout_seconds or self._default_timeout
            self.logger.info(f"Homing turntable {turntable_id}")
            
            # Perform homing operation
            success = await asyncio.wait_for(
                turntable.home(),
                timeout=timeout
            )
            
            if success:
                self._current_positions[turntable_id] = 0.0
                self._target_positions[turntable_id] = 0.0
                self._homed[turntable_id] = True
                self.logger.info(f"Turntable {turntable_id} homed successfully")
            else:
                self.logger.error(f"Turntable {turntable_id} homing failed")
            
            return success
            
        except asyncio.TimeoutError:
            raise MotionControlError(f"Turntable {turntable_id} homing timed out")
        except Exception as e:
            raise MotionControlError(f"Homing failed for {turntable_id}: {e}") from e
    
    async def move_to_angle(
        self,
        turntable_id: str,
        angle_degrees: float,
        speed_rpm: Optional[float] = None,
        direction: RotationDirection = RotationDirection.SHORTEST,
        timeout_seconds: Optional[float] = None
    ) -> bool:
        """
        Move turntable to specific angle.
        
        Args:
            turntable_id: ID of turntable to move
            angle_degrees: Target angle in degrees (0-360)
            speed_rpm: Rotation speed (uses default if None)
            direction: Rotation direction
            timeout_seconds: Operation timeout (uses default if None)
        
        Returns:
            True if movement successful
        
        Raises:
            DeviceNotFoundError: If turntable not found
            MotionControlError: If movement fails
        """
        try:
            turntable = self.device_manager.get_turntable(turntable_id)
            device_info = self.device_manager.get_device_info(turntable_id)
            
            if device_info.status != DeviceStatus.CONNECTED:
                raise MotionControlError(f"Turntable {turntable_id} not connected")
            
            # Normalize target angle
            target_angle = angle_degrees % 360.0
            current_angle = self._current_positions.get(turntable_id, 0.0)
            
            # Calculate movement parameters
            move_params = self._calculate_movement(
                current_angle, target_angle, direction, speed_rpm or self._default_speed_rpm
            )
            
            timeout = timeout_seconds or self._default_timeout
            
            self.logger.info(f"Moving turntable {turntable_id} to {target_angle:.1f}° "
                           f"({move_params['direction']}, {move_params['distance']:.1f}°)")
            
            # Execute movement
            success = await asyncio.wait_for(
                turntable.rotate_to_angle(
                    target_angle,
                    speed_rpm=move_params['speed'],
                    clockwise=move_params['clockwise']
                ),
                timeout=timeout
            )
            
            if success:
                self._current_positions[turntable_id] = target_angle
                self._target_positions[turntable_id] = target_angle
                self.logger.info(f"Turntable {turntable_id} moved to {target_angle:.1f}°")
            else:
                self.logger.error(f"Movement failed for turntable {turntable_id}")
            
            return success
            
        except asyncio.TimeoutError:
            raise MotionControlError(f"Movement timed out for turntable {turntable_id}")
        except Exception as e:
            raise MotionControlError(f"Movement failed for {turntable_id}: {e}") from e
    
    async def move_relative(
        self,
        turntable_id: str,
        angle_delta: float,
        speed_rpm: Optional[float] = None,
        timeout_seconds: Optional[float] = None
    ) -> bool:
        """
        Move turntable by relative angle.
        
        Args:
            turntable_id: ID of turntable to move
            angle_delta: Relative angle change in degrees (positive = clockwise)
            speed_rpm: Rotation speed (uses default if None)
            timeout_seconds: Operation timeout (uses default if None)
        
        Returns:
            True if movement successful
        """
        current_angle = self._current_positions.get(turntable_id, 0.0)
        target_angle = current_angle + angle_delta
        
        direction = RotationDirection.CLOCKWISE if angle_delta >= 0 else RotationDirection.COUNTER_CLOCKWISE
        
        return await self.move_to_angle(
            turntable_id=turntable_id,
            angle_degrees=target_angle,
            speed_rpm=speed_rpm,
            direction=direction,
            timeout_seconds=timeout_seconds
        )
    
    async def execute_motion_sequence(
        self,
        turntable_id: str,
        sequence: List[MotionSequenceStep],
        sequence_id: Optional[str] = None
    ) -> List[MotionSequenceStep]:
        """
        Execute a sequence of motion commands.
        
        Args:
            turntable_id: ID of turntable to control
            sequence: List of motion sequence steps
            sequence_id: Optional sequence identifier for logging
        
        Returns:
            Updated sequence with execution results
        
        Raises:
            MotionControlError: If sequence execution fails
        """
        sequence_id = sequence_id or f"seq_{int(time.time())}"
        self.logger.info(f"Executing motion sequence {sequence_id} with {len(sequence)} steps")
        
        try:
            for i, step in enumerate(sequence):
                self.logger.info(f"Executing step {i+1}/{len(sequence)}: {step.description}")
                step.start_time = time.time()
                
                try:
                    if step.step_type == 'move':
                        success = await self._execute_move_step(turntable_id, step)
                        step.result = {'success': success}
                        
                    elif step.step_type == 'home':
                        success = await self.home_turntable(turntable_id, step.timeout_seconds)
                        step.result = {'success': success}
                        
                    elif step.step_type == 'wait':
                        wait_time = step.parameters.get('duration_seconds', 1.0)
                        await asyncio.sleep(wait_time)
                        step.result = {'waited_seconds': wait_time}
                        
                    elif step.step_type == 'capture':
                        # This would integrate with capture operations
                        self.logger.info(f"Capture step: {step.parameters}")
                        step.result = {'capture_requested': True}
                        
                    else:
                        raise MotionControlError(f"Unknown step type: {step.step_type}")
                    
                    step.completed = True
                    step.end_time = time.time()
                    
                    self.logger.debug(f"Step {i+1} completed in {step.end_time - step.start_time:.2f}s")
                    
                except Exception as e:
                    step.error = str(e)
                    step.end_time = time.time()
                    self.logger.error(f"Step {i+1} failed: {e}")
                    
                    # Decide whether to continue or abort
                    if step.parameters.get('critical', True):
                        raise MotionControlError(f"Critical step {i+1} failed: {e}")
                    else:
                        self.logger.warning(f"Non-critical step {i+1} failed, continuing")
            
            completed_steps = sum(1 for step in sequence if step.completed)
            self.logger.info(f"Motion sequence {sequence_id} completed: {completed_steps}/{len(sequence)} steps")
            
            return sequence
            
        except Exception as e:
            self.logger.error(f"Motion sequence {sequence_id} failed: {e}")
            raise MotionControlError(f"Sequence execution failed: {e}") from e
    
    async def create_360_degree_sequence(
        self,
        steps: int,
        speed_rpm: Optional[float] = None,
        include_home: bool = True,
        include_captures: bool = True
    ) -> List[MotionSequenceStep]:
        """
        Create a 360-degree motion sequence.
        
        Args:
            steps: Number of positions around 360 degrees
            speed_rpm: Rotation speed (uses default if None)
            include_home: Whether to include homing step at start
            include_captures: Whether to include capture steps at each position
        
        Returns:
            List of motion sequence steps
        """
        if steps <= 0:
            raise MotionControlError("Number of steps must be positive")
        
        angle_step = 360.0 / steps
        speed = speed_rpm or self._default_speed_rpm
        
        sequence = []
        
        # Home position if requested
        if include_home:
            sequence.append(MotionSequenceStep(
                step_id='home',
                step_type='home',
                description='Home turntable to reference position',
                timeout_seconds=self._default_timeout
            ))
        
        # Create steps around 360 degrees
        for i in range(steps):
            angle = i * angle_step
            
            # Move step
            sequence.append(MotionSequenceStep(
                step_id=f'move_{i:03d}',
                step_type='move',
                description=f'Move to position {i+1}/{steps} ({angle:.1f}°)',
                parameters={
                    'angle_degrees': angle,
                    'speed_rpm': speed,
                    'direction': 'shortest'
                },
                timeout_seconds=self._default_timeout
            ))
            
            # Capture step if requested
            if include_captures:
                sequence.append(MotionSequenceStep(
                    step_id=f'capture_{i:03d}',
                    step_type='capture',
                    description=f'Capture at position {angle:.1f}°',
                    parameters={
                        'position_angle': angle,
                        'position_index': i
                    }
                ))
        
        return sequence
    
    async def create_multi_angle_sequence(
        self,
        angles: List[float],
        speed_rpm: Optional[float] = None,
        include_captures: bool = True,
        return_to_start: bool = True
    ) -> List[MotionSequenceStep]:
        """
        Create a multi-angle motion sequence.
        
        Args:
            angles: List of angles to visit (in degrees)
            speed_rpm: Rotation speed (uses default if None)
            include_captures: Whether to include capture steps
            return_to_start: Whether to return to first angle at end
        
        Returns:
            List of motion sequence steps
        """
        if not angles:
            raise MotionControlError("Angle list cannot be empty")
        
        speed = speed_rpm or self._default_speed_rpm
        sequence = []
        
        # Visit each angle
        for i, angle in enumerate(angles):
            # Move step
            sequence.append(MotionSequenceStep(
                step_id=f'move_{i:03d}',
                step_type='move',
                description=f'Move to angle {angle:.1f}° (position {i+1}/{len(angles)})',
                parameters={
                    'angle_degrees': angle,
                    'speed_rpm': speed,
                    'direction': 'shortest'
                },
                timeout_seconds=self._default_timeout
            ))
            
            # Capture step if requested
            if include_captures:
                sequence.append(MotionSequenceStep(
                    step_id=f'capture_{i:03d}',
                    step_type='capture',
                    description=f'Capture at angle {angle:.1f}°',
                    parameters={
                        'position_angle': angle,
                        'position_index': i
                    }
                ))
        
        # Return to start if requested
        if return_to_start and len(angles) > 1:
            sequence.append(MotionSequenceStep(
                step_id='return_home',
                step_type='move',
                description=f'Return to start angle {angles[0]:.1f}°',
                parameters={
                    'angle_degrees': angles[0],
                    'speed_rpm': speed,
                    'direction': 'shortest'
                },
                timeout_seconds=self._default_timeout
            ))
        
        return sequence
    
    # Position Tracking and Status
    
    def get_current_position(self, turntable_id: str) -> Optional[float]:
        """Get current position of turntable in degrees."""
        return self._current_positions.get(turntable_id)
    
    def get_target_position(self, turntable_id: str) -> Optional[float]:
        """Get target position of turntable in degrees."""
        return self._target_positions.get(turntable_id)
    
    def is_homed(self, turntable_id: str) -> bool:
        """Check if turntable has been homed."""
        return self._homed.get(turntable_id, False)
    
    def is_at_position(self, turntable_id: str, angle_degrees: float) -> bool:
        """Check if turntable is at specified position within tolerance."""
        current = self._current_positions.get(turntable_id)
        if current is None:
            return False
        
        # Handle angle wraparound
        diff = abs(current - angle_degrees)
        diff = min(diff, 360.0 - diff)
        
        return diff <= self._position_tolerance_degrees
    
    async def wait_for_position(
        self,
        turntable_id: str,
        angle_degrees: float,
        timeout_seconds: Optional[float] = None
    ) -> bool:
        """
        Wait for turntable to reach specified position.
        
        Args:
            turntable_id: ID of turntable to monitor
            angle_degrees: Target angle in degrees
            timeout_seconds: Wait timeout (uses default if None)
        
        Returns:
            True if position reached within timeout
        """
        timeout = timeout_seconds or self._default_timeout
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            if self.is_at_position(turntable_id, angle_degrees):
                return True
            
            await asyncio.sleep(0.1)  # Check every 100ms
        
        return False
    
    def get_motion_status(self) -> Dict[str, Any]:
        """Get comprehensive motion control status."""
        return {
            'tracked_turntables': list(self._current_positions.keys()),
            'current_positions': self._current_positions.copy(),
            'target_positions': self._target_positions.copy(),
            'homed_status': self._homed.copy(),
            'active_motions': len(self._motion_tasks),
            'default_speed_rpm': self._default_speed_rpm,
            'position_tolerance_degrees': self._position_tolerance_degrees
        }
    
    # Private Helper Methods
    
    def _calculate_movement(
        self,
        current_angle: float,
        target_angle: float,
        direction: RotationDirection,
        speed_rpm: float
    ) -> Dict[str, Any]:
        """Calculate movement parameters for rotation."""
        # Normalize angles
        current = current_angle % 360.0
        target = target_angle % 360.0
        
        # Calculate distances
        cw_distance = (target - current) % 360.0
        ccw_distance = (current - target) % 360.0
        
        # Determine direction and distance
        if direction == RotationDirection.CLOCKWISE:
            clockwise = True
            distance = cw_distance
        elif direction == RotationDirection.COUNTER_CLOCKWISE:
            clockwise = False
            distance = ccw_distance
        else:  # SHORTEST
            if cw_distance <= ccw_distance:
                clockwise = True
                distance = cw_distance
            else:
                clockwise = False
                distance = ccw_distance
        
        return {
            'clockwise': clockwise,
            'distance': distance,
            'speed': speed_rpm,
            'direction': 'CW' if clockwise else 'CCW',
            'estimated_time': distance / (speed_rpm * 6.0)  # rough estimate
        }
    
    async def _execute_move_step(self, turntable_id: str, step: MotionSequenceStep) -> bool:
        """Execute a move step from motion sequence."""
        params = step.parameters
        
        angle = params.get('angle_degrees')
        speed = params.get('speed_rpm', self._default_speed_rpm)
        direction_str = params.get('direction', 'shortest')
        
        # Convert direction string to enum
        direction_map = {
            'cw': RotationDirection.CLOCKWISE,
            'clockwise': RotationDirection.CLOCKWISE,
            'ccw': RotationDirection.COUNTER_CLOCKWISE,
            'counter_clockwise': RotationDirection.COUNTER_CLOCKWISE,
            'shortest': RotationDirection.SHORTEST
        }
        
        direction = direction_map.get(direction_str.lower(), RotationDirection.SHORTEST)
        
        return await self.move_to_angle(
            turntable_id=turntable_id,
            angle_degrees=angle,
            speed_rpm=speed,
            direction=direction,
            timeout_seconds=step.timeout_seconds
        )
    
    async def sync_position_with_hardware(self, turntable_id: str) -> bool:
        """Synchronize position tracking with actual hardware position."""
        try:
            turntable = self.device_manager.get_turntable(turntable_id)
            
            # Get current position from hardware
            status = await turntable.get_status()
            if 'position_degrees' in status:
                actual_angle = status['position_degrees']
                self._current_positions[turntable_id] = actual_angle
                self.logger.debug(f"Synced position for {turntable_id}: {actual_angle:.1f}°")
                return True
            
            return False
            
        except Exception as e:
            self.logger.warning(f"Failed to sync position for {turntable_id}: {e}")
            return False 