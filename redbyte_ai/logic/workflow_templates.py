"""
Workflow Templates for RedByteAi.

This module provides pre-built workflow templates for common RedByteAi operations
including 360-degree captures, multi-angle photography, time-lapse sequences,
and other automated workflows.
"""

import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union

from ..core.device_manager import DeviceManager
from ..utils.exceptions import TemplateError
from .capture_operations import CaptureOperations
from .motion_control import MotionController
from .workflow_engine import WorkflowDefinition, WorkflowStep

logger = logging.getLogger(__name__)


@dataclass
class WorkflowTemplate:
    """Base class for workflow templates."""

    template_id: str
    name: str
    description: str
    category: str
    version: str = "1.0"
    parameters: Dict[str, Any] = field(default_factory=dict)
    default_settings: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TemplateParameter:
    """Definition of a template parameter."""

    name: str
    parameter_type: str  # 'int', 'float', 'str', 'bool', 'list'
    description: str
    default_value: Any
    required: bool = True
    min_value: Optional[Union[int, float]] = None
    max_value: Optional[Union[int, float]] = None
    choices: Optional[List[Any]] = None


class WorkflowTemplateRegistry:
    """
    Registry for workflow templates.

    Provides pre-built workflow templates for common RedByteAi operations
    and allows creation of custom workflows from templates.
    """

    def __init__(self, device_manager: DeviceManager):
        """
        Initialize template registry.

        Args:
            device_manager: Device manager for hardware access
        """
        self.logger = logging.getLogger(f"{__name__}.WorkflowTemplateRegistry")
        self.device_manager = device_manager

        # Template registry
        self._templates: Dict[str, WorkflowTemplate] = {}
        self._template_builders: Dict[str, callable] = {}

        # Components
        self.capture_ops = CaptureOperations(device_manager)
        self.motion_ctrl = MotionController(device_manager)

        # Register built-in templates
        self._register_builtin_templates()

    def register_template(
        self, template: WorkflowTemplate, builder_func: callable
    ) -> None:
        """
        Register a new workflow template.

        Args:
            template: Template definition
            builder_func: Function that builds workflow from template
        """
        self._templates[template.template_id] = template
        self._template_builders[template.template_id] = builder_func
        self.logger.info(f"Registered workflow template: {template.template_id}")

    def get_template(self, template_id: str) -> Optional[WorkflowTemplate]:
        """Get a template by ID."""
        return self._templates.get(template_id)

    def list_templates(self) -> List[WorkflowTemplate]:
        """Get list of all registered templates."""
        return list(self._templates.values())

    def list_templates_by_category(self, category: str) -> List[WorkflowTemplate]:
        """Get templates in a specific category."""
        return [t for t in self._templates.values() if t.category == category]

    def create_workflow_from_template(
        self,
        template_id: str,
        parameters: Dict[str, Any],
        workflow_id: Optional[str] = None,
    ) -> WorkflowDefinition:
        """
        Create a workflow definition from a template.

        Args:
            template_id: ID of template to use
            parameters: Parameters for template instantiation
            workflow_id: Custom workflow ID (auto-generated if None)

        Returns:
            Workflow definition ready for execution

        Raises:
            TemplateError: If template creation fails
        """
        if template_id not in self._templates:
            raise TemplateError(f"Template {template_id} not found")

        template = self._templates[template_id]
        builder = self._template_builders[template_id]

        try:
            # Merge parameters with defaults
            merged_params = template.default_settings.copy()
            merged_params.update(parameters)

            # Generate workflow ID
            workflow_id = (
                workflow_id
                or f"{template_id}_{int(time.time())}_{uuid.uuid4().hex[:8]}"
            )

            # Build workflow using template builder
            workflow = builder(workflow_id, merged_params)

            self.logger.info(
                f"Created workflow from template {template_id}: {workflow_id}"
            )
            return workflow

        except Exception as e:
            raise TemplateError(
                f"Failed to create workflow from template {template_id}: {e}"
            ) from e

    # Built-in Template Builders

    def _register_builtin_templates(self) -> None:
        """Register built-in workflow templates."""

        # 360-Degree Capture Template
        self.register_template(
            WorkflowTemplate(
                template_id="360_capture",
                name="360-Degree Capture",
                description="Automated 360-degree photography with turntable rotation",
                category="photography",
                parameters={
                    "steps": TemplateParameter(
                        "steps",
                        "int",
                        "Number of positions around 360°",
                        36,
                        True,
                        4,
                        360,
                    ),
                    "turntable_id": TemplateParameter(
                        "turntable_id", "str", "Turntable device ID", "turntable1", True
                    ),
                    "camera_ids": TemplateParameter(
                        "camera_ids", "list", "List of camera IDs", [], True
                    ),
                    "speed_rpm": TemplateParameter(
                        "speed_rpm",
                        "float",
                        "Turntable rotation speed",
                        5.0,
                        False,
                        0.1,
                        30.0,
                    ),
                    "capture_settings": TemplateParameter(
                        "capture_settings", "dict", "Camera capture settings", {}, False
                    ),
                    "include_home": TemplateParameter(
                        "include_home",
                        "bool",
                        "Home turntable before start",
                        True,
                        False,
                    ),
                    "return_home": TemplateParameter(
                        "return_home",
                        "bool",
                        "Return to home after completion",
                        True,
                        False,
                    ),
                },
                default_settings={
                    "steps": 36,
                    "speed_rpm": 5.0,
                    "include_home": True,
                    "return_home": True,
                    "capture_settings": {"quality": 95, "format": "jpeg"},
                },
            ),
            self._build_360_capture_workflow,
        )

        # Multi-Angle Capture Template
        self.register_template(
            WorkflowTemplate(
                template_id="multi_angle_capture",
                name="Multi-Angle Capture",
                description="Capture images at specific angles",
                category="photography",
                parameters={
                    "angles": TemplateParameter(
                        "angles", "list", "List of angles in degrees", [], True
                    ),
                    "turntable_id": TemplateParameter(
                        "turntable_id", "str", "Turntable device ID", "turntable1", True
                    ),
                    "camera_ids": TemplateParameter(
                        "camera_ids", "list", "List of camera IDs", [], True
                    ),
                    "speed_rpm": TemplateParameter(
                        "speed_rpm",
                        "float",
                        "Turntable rotation speed",
                        5.0,
                        False,
                        0.1,
                        30.0,
                    ),
                    "capture_settings": TemplateParameter(
                        "capture_settings", "dict", "Camera capture settings", {}, False
                    ),
                    "return_to_start": TemplateParameter(
                        "return_to_start", "bool", "Return to first angle", True, False
                    ),
                },
                default_settings={
                    "speed_rpm": 5.0,
                    "return_to_start": True,
                    "capture_settings": {"quality": 95, "format": "jpeg"},
                },
            ),
            self._build_multi_angle_workflow,
        )

        # Time-lapse Template
        self.register_template(
            WorkflowTemplate(
                template_id="timelapse",
                name="Time-lapse Capture",
                description="Capture images at regular time intervals",
                category="photography",
                parameters={
                    "camera_ids": TemplateParameter(
                        "camera_ids", "list", "List of camera IDs", [], True
                    ),
                    "interval_seconds": TemplateParameter(
                        "interval_seconds",
                        "float",
                        "Time between captures",
                        30.0,
                        True,
                        1.0,
                        3600.0,
                    ),
                    "total_captures": TemplateParameter(
                        "total_captures",
                        "int",
                        "Total number of captures",
                        100,
                        True,
                        1,
                        10000,
                    ),
                    "capture_settings": TemplateParameter(
                        "capture_settings", "dict", "Camera capture settings", {}, False
                    ),
                    "include_motion": TemplateParameter(
                        "include_motion",
                        "bool",
                        "Include turntable motion",
                        False,
                        False,
                    ),
                    "motion_angle_per_frame": TemplateParameter(
                        "motion_angle_per_frame",
                        "float",
                        "Degrees to rotate per frame",
                        1.0,
                        False,
                        0.1,
                        180.0,
                    ),
                },
                default_settings={
                    "interval_seconds": 30.0,
                    "total_captures": 100,
                    "include_motion": False,
                    "motion_angle_per_frame": 1.0,
                    "capture_settings": {"quality": 95, "format": "jpeg"},
                },
            ),
            self._build_timelapse_workflow,
        )

        # HDR Bracket Capture Template
        self.register_template(
            WorkflowTemplate(
                template_id="hdr_bracket",
                name="HDR Bracket Capture",
                description="Capture HDR brackets at multiple exposures",
                category="photography",
                parameters={
                    "camera_ids": TemplateParameter(
                        "camera_ids", "list", "List of camera IDs", [], True
                    ),
                    "exposure_stops": TemplateParameter(
                        "exposure_stops",
                        "list",
                        "EV stops for brackets",
                        [-2, 0, 2],
                        True,
                    ),
                    "base_iso": TemplateParameter(
                        "base_iso", "int", "Base ISO value", 100, False, 50, 6400
                    ),
                    "positions": TemplateParameter(
                        "positions", "list", "Turntable positions for HDR", [0], False
                    ),
                    "turntable_id": TemplateParameter(
                        "turntable_id",
                        "str",
                        "Turntable device ID",
                        "turntable1",
                        False,
                    ),
                },
                default_settings={
                    "exposure_stops": [-2, 0, 2],
                    "base_iso": 100,
                    "positions": [0],
                },
            ),
            self._build_hdr_bracket_workflow,
        )

        # Focus Stack Template
        self.register_template(
            WorkflowTemplate(
                template_id="focus_stack",
                name="Focus Stack Capture",
                description="Capture focus stack for extended depth of field",
                category="photography",
                parameters={
                    "camera_ids": TemplateParameter(
                        "camera_ids", "list", "List of camera IDs", [], True
                    ),
                    "focus_steps": TemplateParameter(
                        "focus_steps",
                        "int",
                        "Number of focus positions",
                        10,
                        True,
                        3,
                        100,
                    ),
                    "focus_range": TemplateParameter(
                        "focus_range",
                        "tuple",
                        "Focus range (near, far)",
                        (0.1, 1.0),
                        True,
                    ),
                    "capture_settings": TemplateParameter(
                        "capture_settings", "dict", "Camera capture settings", {}, False
                    ),
                    "positions": TemplateParameter(
                        "positions", "list", "Turntable positions", [0], False
                    ),
                },
                default_settings={
                    "focus_steps": 10,
                    "focus_range": (0.1, 1.0),
                    "positions": [0],
                    "capture_settings": {"quality": 95, "format": "jpeg"},
                },
            ),
            self._build_focus_stack_workflow,
        )

        # Quality Control Template
        self.register_template(
            WorkflowTemplate(
                template_id="quality_control",
                name="Quality Control Capture",
                description="Standardized quality control photography",
                category="industrial",
                parameters={
                    "camera_ids": TemplateParameter(
                        "camera_ids", "list", "List of camera IDs", [], True
                    ),
                    "standard_angles": TemplateParameter(
                        "standard_angles",
                        "list",
                        "Standard QC angles",
                        [0, 90, 180, 270],
                        True,
                    ),
                    "detail_angles": TemplateParameter(
                        "detail_angles", "list", "Detail view angles", [], False
                    ),
                    "capture_settings": TemplateParameter(
                        "capture_settings", "dict", "Camera capture settings", {}, False
                    ),
                    "include_measurements": TemplateParameter(
                        "include_measurements",
                        "bool",
                        "Include measurement captures",
                        False,
                        False,
                    ),
                },
                default_settings={
                    "standard_angles": [0, 90, 180, 270],
                    "detail_angles": [],
                    "include_measurements": False,
                    "capture_settings": {
                        "quality": 95,
                        "format": "jpeg",
                        "resolution": [1920, 1080],
                    },
                },
            ),
            self._build_quality_control_workflow,
        )

    def _build_360_capture_workflow(
        self, workflow_id: str, params: Dict[str, Any]
    ) -> WorkflowDefinition:
        """Build 360-degree capture workflow."""
        steps = []

        # Initialize workflow
        steps.append(
            WorkflowStep(
                step_id="init",
                step_type="initialize",
                description="Initialize 360-degree capture workflow",
                parameters={
                    "camera_ids": params["camera_ids"],
                    "turntable_id": params["turntable_id"],
                },
            )
        )

        # Home turntable if requested
        if params.get("include_home", True):
            steps.append(
                WorkflowStep(
                    step_id="home_turntable",
                    step_type="motion_home",
                    description="Home turntable to reference position",
                    parameters={"turntable_id": params["turntable_id"]},
                    dependencies=["init"],
                )
            )

        # Create capture positions
        num_steps = params["steps"]
        angle_step = 360.0 / num_steps

        for i in range(num_steps):
            angle = i * angle_step

            # Move to position
            move_deps = ["home_turntable"] if params.get("include_home") else ["init"]
            if i > 0:
                move_deps = [f"capture_{i - 1:03d}"]

            steps.append(
                WorkflowStep(
                    step_id=f"move_{i:03d}",
                    step_type="motion_move",
                    description=f"Move to position {i + 1}/{num_steps} ({angle:.1f}°)",
                    parameters={
                        "turntable_id": params["turntable_id"],
                        "angle_degrees": angle,
                        "speed_rpm": params["speed_rpm"],
                    },
                    dependencies=move_deps,
                )
            )

            # Capture at position
            steps.append(
                WorkflowStep(
                    step_id=f"capture_{i:03d}",
                    step_type="synchronized_capture",
                    description=f"Capture at position {angle:.1f}°",
                    parameters={
                        "camera_ids": params["camera_ids"],
                        "capture_settings": params["capture_settings"],
                        "position_angle": angle,
                        "position_index": i,
                    },
                    dependencies=[f"move_{i:03d}"],
                )
            )

        # Return home if requested
        if params.get("return_home", True):
            steps.append(
                WorkflowStep(
                    step_id="return_home",
                    step_type="motion_move",
                    description="Return turntable to home position",
                    parameters={
                        "turntable_id": params["turntable_id"],
                        "angle_degrees": 0.0,
                        "speed_rpm": params["speed_rpm"],
                    },
                    dependencies=[f"capture_{num_steps - 1:03d}"],
                )
            )

        return WorkflowDefinition(
            workflow_id=workflow_id,
            name=f"360° Capture ({num_steps} positions)",
            description=f"360-degree capture with {num_steps} positions at {angle_step:.1f}° intervals",
            steps=steps,
            metadata={
                "template": "360_capture",
                "parameters": params,
                "total_positions": num_steps,
                "angle_step": angle_step,
            },
        )

    def _build_multi_angle_workflow(
        self, workflow_id: str, params: Dict[str, Any]
    ) -> WorkflowDefinition:
        """Build multi-angle capture workflow."""
        angles = params["angles"]
        steps = []

        # Initialize workflow
        steps.append(
            WorkflowStep(
                step_id="init",
                step_type="initialize",
                description="Initialize multi-angle capture workflow",
                parameters={
                    "camera_ids": params["camera_ids"],
                    "turntable_id": params["turntable_id"],
                },
            )
        )

        # Capture at each angle
        for i, angle in enumerate(angles):
            # Move to angle
            move_deps = ["init"] if i == 0 else [f"capture_{i - 1:03d}"]

            steps.append(
                WorkflowStep(
                    step_id=f"move_{i:03d}",
                    step_type="motion_move",
                    description=f"Move to angle {angle:.1f}° (position {i + 1}/{len(angles)})",
                    parameters={
                        "turntable_id": params["turntable_id"],
                        "angle_degrees": angle,
                        "speed_rpm": params["speed_rpm"],
                    },
                    dependencies=move_deps,
                )
            )

            # Capture at angle
            steps.append(
                WorkflowStep(
                    step_id=f"capture_{i:03d}",
                    step_type="synchronized_capture",
                    description=f"Capture at angle {angle:.1f}°",
                    parameters={
                        "camera_ids": params["camera_ids"],
                        "capture_settings": params["capture_settings"],
                        "position_angle": angle,
                        "position_index": i,
                    },
                    dependencies=[f"move_{i:03d}"],
                )
            )

        # Return to start if requested
        if params.get("return_to_start", True) and len(angles) > 1:
            steps.append(
                WorkflowStep(
                    step_id="return_start",
                    step_type="motion_move",
                    description=f"Return to start angle {angles[0]:.1f}°",
                    parameters={
                        "turntable_id": params["turntable_id"],
                        "angle_degrees": angles[0],
                        "speed_rpm": params["speed_rpm"],
                    },
                    dependencies=[f"capture_{len(angles) - 1:03d}"],
                )
            )

        return WorkflowDefinition(
            workflow_id=workflow_id,
            name=f"Multi-Angle Capture ({len(angles)} positions)",
            description=f"Multi-angle capture at specified positions: {angles}",
            steps=steps,
            metadata={
                "template": "multi_angle_capture",
                "parameters": params,
                "angles": angles,
            },
        )

    def _build_timelapse_workflow(
        self, workflow_id: str, params: Dict[str, Any]
    ) -> WorkflowDefinition:
        """Build time-lapse workflow."""
        total_captures = params["total_captures"]
        interval = params["interval_seconds"]
        include_motion = params.get("include_motion", False)
        motion_per_frame = params.get("motion_angle_per_frame", 1.0)

        steps = []

        # Initialize workflow
        steps.append(
            WorkflowStep(
                step_id="init",
                step_type="initialize",
                description="Initialize time-lapse workflow",
                parameters={
                    "camera_ids": params["camera_ids"],
                    "total_captures": total_captures,
                    "interval_seconds": interval,
                },
            )
        )

        # Create time-lapse sequence
        for i in range(total_captures):
            # Motion step if enabled
            if include_motion and "turntable_id" in params:
                angle = i * motion_per_frame

                move_deps = ["init"] if i == 0 else [f"capture_{i - 1:04d}"]

                steps.append(
                    WorkflowStep(
                        step_id=f"move_{i:04d}",
                        step_type="motion_move",
                        description=f"Move to frame {i + 1} position ({angle:.1f}°)",
                        parameters={
                            "turntable_id": params["turntable_id"],
                            "angle_degrees": angle,
                            "speed_rpm": params.get("speed_rpm", 5.0),
                        },
                        dependencies=move_deps,
                    )
                )
                capture_deps = [f"move_{i:04d}"]
            else:
                capture_deps = ["init"] if i == 0 else [f"wait_{i - 1:04d}"]

            # Capture step
            steps.append(
                WorkflowStep(
                    step_id=f"capture_{i:04d}",
                    step_type="synchronized_capture",
                    description=f"Time-lapse frame {i + 1}/{total_captures}",
                    parameters={
                        "camera_ids": params["camera_ids"],
                        "capture_settings": params["capture_settings"],
                        "frame_number": i,
                        "timestamp_offset": i * interval,
                    },
                    dependencies=capture_deps,
                )
            )

            # Wait step (except for last capture)
            if i < total_captures - 1:
                steps.append(
                    WorkflowStep(
                        step_id=f"wait_{i:04d}",
                        step_type="wait",
                        description=f"Wait {interval}s for next frame",
                        parameters={"duration_seconds": interval},
                        dependencies=[f"capture_{i:04d}"],
                    )
                )

        total_time = (total_captures - 1) * interval

        return WorkflowDefinition(
            workflow_id=workflow_id,
            name=f"Time-lapse ({total_captures} frames)",
            description=f"Time-lapse capture: {total_captures} frames at {interval}s intervals",
            steps=steps,
            global_timeout_seconds=total_time + 600,  # Add 10 minutes buffer
            metadata={
                "template": "timelapse",
                "parameters": params,
                "total_captures": total_captures,
                "total_time_estimate": total_time,
            },
        )

    def _build_hdr_bracket_workflow(
        self, workflow_id: str, params: Dict[str, Any]
    ) -> WorkflowDefinition:
        """Build HDR bracket workflow."""
        exposure_stops = params["exposure_stops"]
        positions = params.get("positions", [0])
        base_iso = params.get("base_iso", 100)

        steps = []

        # Initialize workflow
        steps.append(
            WorkflowStep(
                step_id="init",
                step_type="initialize",
                description="Initialize HDR bracket workflow",
                parameters={
                    "camera_ids": params["camera_ids"],
                    "exposure_stops": exposure_stops,
                    "positions": positions,
                },
            )
        )

        # For each position
        for pos_idx, position in enumerate(positions):
            # Move to position (if turntable available)
            if "turntable_id" in params and len(positions) > 1:
                move_deps = (
                    ["init"] if pos_idx == 0 else [f"hdr_complete_{pos_idx - 1:02d}"]
                )

                steps.append(
                    WorkflowStep(
                        step_id=f"move_pos_{pos_idx:02d}",
                        step_type="motion_move",
                        description=f"Move to HDR position {position:.1f}°",
                        parameters={
                            "turntable_id": params["turntable_id"],
                            "angle_degrees": position,
                            "speed_rpm": params.get("speed_rpm", 5.0),
                        },
                        dependencies=move_deps,
                    )
                )
                bracket_deps = [f"move_pos_{pos_idx:02d}"]
            else:
                bracket_deps = (
                    ["init"] if pos_idx == 0 else [f"hdr_complete_{pos_idx - 1:02d}"]
                )

            # Capture HDR brackets at this position
            for exp_idx, stop in enumerate(exposure_stops):
                # Calculate exposure settings
                iso = max(50, min(6400, int(base_iso * (2**stop))))

                exp_deps = (
                    bracket_deps
                    if exp_idx == 0
                    else [f"bracket_{pos_idx:02d}_{exp_idx - 1:02d}"]
                )

                steps.append(
                    WorkflowStep(
                        step_id=f"bracket_{pos_idx:02d}_{exp_idx:02d}",
                        step_type="synchronized_capture",
                        description=f"HDR bracket {stop:+.1f}EV at position {position:.1f}°",
                        parameters={
                            "camera_ids": params["camera_ids"],
                            "capture_settings": {
                                "iso": iso,
                                "exposure_compensation": stop,
                                "quality": 95,
                                "format": "raw",
                            },
                            "position_angle": position,
                            "exposure_stop": stop,
                            "bracket_index": exp_idx,
                        },
                        dependencies=exp_deps,
                    )
                )

            # Mark position complete
            steps.append(
                WorkflowStep(
                    step_id=f"hdr_complete_{pos_idx:02d}",
                    step_type="marker",
                    description=f"HDR bracket complete for position {position:.1f}°",
                    parameters={"position": position},
                    dependencies=[
                        f"bracket_{pos_idx:02d}_{len(exposure_stops) - 1:02d}"
                    ],
                )
            )

        return WorkflowDefinition(
            workflow_id=workflow_id,
            name=f"HDR Bracket ({len(exposure_stops)} exposures)",
            description=f"HDR bracket capture at {len(positions)} positions with {len(exposure_stops)} exposures",
            steps=steps,
            metadata={
                "template": "hdr_bracket",
                "parameters": params,
                "total_brackets": len(positions) * len(exposure_stops),
            },
        )

    def _build_focus_stack_workflow(
        self, workflow_id: str, params: Dict[str, Any]
    ) -> WorkflowDefinition:
        """Build focus stack workflow."""
        focus_steps = params["focus_steps"]
        focus_range = params["focus_range"]
        positions = params.get("positions", [0])

        steps = []

        # Initialize workflow
        steps.append(
            WorkflowStep(
                step_id="init",
                step_type="initialize",
                description="Initialize focus stack workflow",
                parameters={
                    "camera_ids": params["camera_ids"],
                    "focus_steps": focus_steps,
                    "focus_range": focus_range,
                },
            )
        )

        # Calculate focus positions
        near_focus, far_focus = focus_range
        focus_positions = []
        for i in range(focus_steps):
            focus_pos = near_focus + (far_focus - near_focus) * i / (focus_steps - 1)
            focus_positions.append(focus_pos)

        # For each turntable position
        for pos_idx, position in enumerate(positions):
            # Move to position (if turntable available)
            if "turntable_id" in params and len(positions) > 1:
                move_deps = (
                    ["init"] if pos_idx == 0 else [f"stack_complete_{pos_idx - 1:02d}"]
                )

                steps.append(
                    WorkflowStep(
                        step_id=f"move_pos_{pos_idx:02d}",
                        step_type="motion_move",
                        description=f"Move to focus stack position {position:.1f}°",
                        parameters={
                            "turntable_id": params["turntable_id"],
                            "angle_degrees": position,
                            "speed_rpm": params.get("speed_rpm", 5.0),
                        },
                        dependencies=move_deps,
                    )
                )
                stack_deps = [f"move_pos_{pos_idx:02d}"]
            else:
                stack_deps = (
                    ["init"] if pos_idx == 0 else [f"stack_complete_{pos_idx - 1:02d}"]
                )

            # Capture focus stack at this position
            for focus_idx, focus_pos in enumerate(focus_positions):
                focus_deps = (
                    stack_deps
                    if focus_idx == 0
                    else [f"focus_{pos_idx:02d}_{focus_idx - 1:02d}"]
                )

                steps.append(
                    WorkflowStep(
                        step_id=f"focus_{pos_idx:02d}_{focus_idx:02d}",
                        step_type="synchronized_capture",
                        description=f"Focus stack {focus_idx + 1}/{focus_steps} at position {position:.1f}°",
                        parameters={
                            "camera_ids": params["camera_ids"],
                            "capture_settings": {
                                **params["capture_settings"],
                                "focus_position": focus_pos,
                                "manual_focus": True,
                            },
                            "position_angle": position,
                            "focus_position": focus_pos,
                            "focus_index": focus_idx,
                        },
                        dependencies=focus_deps,
                    )
                )

            # Mark position complete
            steps.append(
                WorkflowStep(
                    step_id=f"stack_complete_{pos_idx:02d}",
                    step_type="marker",
                    description=f"Focus stack complete for position {position:.1f}°",
                    parameters={"position": position},
                    dependencies=[f"focus_{pos_idx:02d}_{focus_steps - 1:02d}"],
                )
            )

        return WorkflowDefinition(
            workflow_id=workflow_id,
            name=f"Focus Stack ({focus_steps} positions)",
            description=f"Focus stack capture: {focus_steps} focus positions at {len(positions)} angles",
            steps=steps,
            metadata={
                "template": "focus_stack",
                "parameters": params,
                "total_captures": len(positions) * focus_steps,
            },
        )

    def _build_quality_control_workflow(
        self, workflow_id: str, params: Dict[str, Any]
    ) -> WorkflowDefinition:
        """Build quality control workflow."""
        standard_angles = params["standard_angles"]
        detail_angles = params.get("detail_angles", [])
        all_angles = standard_angles + detail_angles

        steps = []

        # Initialize workflow
        steps.append(
            WorkflowStep(
                step_id="init",
                step_type="initialize",
                description="Initialize quality control workflow",
                parameters={
                    "camera_ids": params["camera_ids"],
                    "turntable_id": params.get("turntable_id"),
                    "standard_angles": standard_angles,
                    "detail_angles": detail_angles,
                },
            )
        )

        # Capture standard angles
        for i, angle in enumerate(standard_angles):
            # Move to angle
            move_deps = ["init"] if i == 0 else [f"standard_capture_{i - 1:02d}"]

            steps.append(
                WorkflowStep(
                    step_id=f"standard_move_{i:02d}",
                    step_type="motion_move",
                    description=f"Move to standard QC angle {angle:.1f}°",
                    parameters={
                        "turntable_id": params.get("turntable_id"),
                        "angle_degrees": angle,
                        "speed_rpm": params.get("speed_rpm", 5.0),
                    },
                    dependencies=move_deps,
                )
            )

            # Capture at angle
            steps.append(
                WorkflowStep(
                    step_id=f"standard_capture_{i:02d}",
                    step_type="synchronized_capture",
                    description=f"Standard QC capture at {angle:.1f}°",
                    parameters={
                        "camera_ids": params["camera_ids"],
                        "capture_settings": params["capture_settings"],
                        "position_angle": angle,
                        "capture_type": "standard",
                        "angle_index": i,
                    },
                    dependencies=[f"standard_move_{i:02d}"],
                )
            )

        # Capture detail angles if specified
        for i, angle in enumerate(detail_angles):
            detail_deps = (
                [f"standard_capture_{len(standard_angles) - 1:02d}"]
                if i == 0
                else [f"detail_capture_{i - 1:02d}"]
            )

            steps.append(
                WorkflowStep(
                    step_id=f"detail_move_{i:02d}",
                    step_type="motion_move",
                    description=f"Move to detail angle {angle:.1f}°",
                    parameters={
                        "turntable_id": params.get("turntable_id"),
                        "angle_degrees": angle,
                        "speed_rpm": params.get("speed_rpm", 5.0),
                    },
                    dependencies=detail_deps,
                )
            )

            steps.append(
                WorkflowStep(
                    step_id=f"detail_capture_{i:02d}",
                    step_type="synchronized_capture",
                    description=f"Detail QC capture at {angle:.1f}°",
                    parameters={
                        "camera_ids": params["camera_ids"],
                        "capture_settings": params["capture_settings"],
                        "position_angle": angle,
                        "capture_type": "detail",
                        "angle_index": i,
                    },
                    dependencies=[f"detail_move_{i:02d}"],
                )
            )

        return WorkflowDefinition(
            workflow_id=workflow_id,
            name=f"Quality Control ({len(all_angles)} angles)",
            description=f"Quality control photography: {len(standard_angles)} standard + {len(detail_angles)} detail angles",
            steps=steps,
            metadata={
                "template": "quality_control",
                "parameters": params,
                "total_captures": len(all_angles),
                "standard_angles": standard_angles,
                "detail_angles": detail_angles,
            },
        )
