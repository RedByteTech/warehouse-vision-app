"""
Application Logic and Workflows for RedByteAi.

This module provides higher-level application logic, including
the workflow engine, capture operations, and motion control, which coordinate
capabilities for complex RedByteAi automation.

Key components:
- WorkflowEngine: Central workflow orchestration and execution
- CaptureOperations: Synchronized multi-camera capture operations  
- MotionController: Advanced motion control with turntable integration
- WorkflowTemplateRegistry: Pre-built workflow templates (360°, multi-angle, etc.)
- BatchProcessor: Job queuing and automation for multiple workflows
"""

from .workflow_engine import (
    WorkflowEngine,
    WorkflowDefinition,
    WorkflowStep,
    WorkflowExecution,
    WorkflowStatus,
    StepStatus,
    EventType,
    WorkflowEvent
)

from .capture_operations import (
    CaptureOperations,
    CaptureSettings,
    CaptureResult,
    SynchronizedCaptureResult
)

from .motion_control import (
    MotionController,
    MotionSequenceStep,
    MotionPosition,
    MotionPath,
    MotionMode,
    RotationDirection
)

from .workflow_templates import (
    WorkflowTemplateRegistry,
    WorkflowTemplate,
    TemplateParameter
)

from .batch_processor import (
    BatchProcessor,
    BatchJob,
    BatchJobResult,
    BatchConfiguration,
    JobStatus,
    JobPriority
)

__all__ = [
    # Workflow Engine
    "WorkflowEngine",
    "WorkflowDefinition", 
    "WorkflowStep",
    "WorkflowExecution",
    "WorkflowStatus",
    "StepStatus",
    "EventType",
    "WorkflowEvent",
    
    # Capture Operations
    "CaptureOperations",
    "CaptureSettings",
    "CaptureResult", 
    "SynchronizedCaptureResult",
    
    # Motion Control
    "MotionController",
    "MotionSequenceStep",
    "MotionPosition",
    "MotionPath",
    "MotionMode",
    "RotationDirection",
    
    # Workflow Templates
    "WorkflowTemplateRegistry",
    "WorkflowTemplate",
    "TemplateParameter",
    
    # Batch Processing
    "BatchProcessor",
    "BatchJob",
    "BatchJobResult", 
    "BatchConfiguration",
    "JobStatus",
    "JobPriority"
] 