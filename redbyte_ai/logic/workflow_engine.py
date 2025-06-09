"""
Workflow Engine for RedByteAi Application Logic.

This module provides the central workflow orchestration system that coordinates
complex multi-device operations, manages workflow execution, and handles
event-driven coordination between cameras, turntables, and other devices.
"""

import asyncio
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from ..core.device_manager import DeviceManager
from ..utils.exceptions import (
    InvalidScriptError,
    ScriptExecutionError,
    WorkflowError,
    WorkflowTimeoutError,
)

logger = logging.getLogger(__name__)


class WorkflowStatus(Enum):
    """Enumeration of workflow execution states."""

    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class StepStatus(Enum):
    """Enumeration of workflow step states."""

    WAITING = "waiting"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class EventType(Enum):
    """Enumeration of workflow event types."""

    WORKFLOW_STARTED = "workflow_started"
    WORKFLOW_COMPLETED = "workflow_completed"
    WORKFLOW_FAILED = "workflow_failed"
    STEP_STARTED = "step_started"
    STEP_COMPLETED = "step_completed"
    STEP_FAILED = "step_failed"
    DEVICE_ERROR = "device_error"
    SYNC_LOST = "sync_lost"


@dataclass
class WorkflowEvent:
    """Represents a workflow event."""

    event_type: EventType
    timestamp: float
    workflow_id: str
    step_id: Optional[str] = None
    device_id: Optional[str] = None
    data: Dict[str, Any] = field(default_factory=dict)
    message: Optional[str] = None


@dataclass
class WorkflowStep:
    """Represents a single step in a workflow."""

    step_id: str
    step_type: str
    description: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    dependencies: List[str] = field(default_factory=list)
    timeout_seconds: Optional[float] = None
    retry_count: int = 0
    critical: bool = True  # If False, failure won't stop workflow

    # Runtime state
    status: StepStatus = StepStatus.WAITING
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    result: Optional[Any] = None
    error: Optional[str] = None
    attempts: int = 0


@dataclass
class WorkflowDefinition:
    """Defines a complete workflow with steps and metadata."""

    workflow_id: str
    name: str
    description: str
    version: str = "1.0"
    steps: List[WorkflowStep] = field(default_factory=list)
    global_timeout_seconds: Optional[float] = None
    cleanup_on_failure: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class WorkflowExecution:
    """Represents a running workflow instance."""

    execution_id: str
    workflow_def: WorkflowDefinition
    status: WorkflowStatus = WorkflowStatus.PENDING
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    current_step: Optional[str] = None
    completed_steps: List[str] = field(default_factory=list)
    failed_steps: List[str] = field(default_factory=list)
    results: Dict[str, Any] = field(default_factory=dict)
    events: List[WorkflowEvent] = field(default_factory=list)
    context: Dict[str, Any] = field(default_factory=dict)


class WorkflowEngine:
    """
    Central workflow execution engine for RedByteAi.

    Orchestrates complex multi-device workflows with event-driven coordination,
    dependency management, error handling, and result tracking.
    """

    def __init__(self, device_manager: DeviceManager):
        """
        Initialize the workflow engine.

        Args:
            device_manager: Device manager instance for hardware control
        """
        self.logger = logging.getLogger(f"{__name__}.WorkflowEngine")
        self.device_manager = device_manager

        # Workflow management
        self._workflows: Dict[str, WorkflowDefinition] = {}
        self._executions: Dict[str, WorkflowExecution] = {}
        self._execution_tasks: Dict[str, asyncio.Task] = {}

        # Event system
        self._event_handlers: Dict[EventType, List[Callable]] = {}
        self._event_queue: asyncio.Queue = asyncio.Queue()
        self._event_processor_task: Optional[asyncio.Task] = None

        # Step handlers registry
        self._step_handlers: Dict[str, Callable] = {}

        # Configuration
        self._default_timeout = 300.0  # 5 minutes
        self._max_concurrent_workflows = 5
        self._results_directory = Path("workflow_results")

        # State
        self._running = False

        # Register built-in step handlers
        self._register_builtin_handlers()

    async def start(self) -> None:
        """Start the workflow engine."""
        if self._running:
            self.logger.warning("Workflow engine already running")
            return

        self.logger.info("Starting RedByteAi Workflow Engine")
        self._running = True

        # Create results directory
        self._results_directory.mkdir(exist_ok=True)

        # Start event processor
        self._event_processor_task = asyncio.create_task(self._process_events())

        self.logger.info("Workflow engine started successfully")

    async def stop(self) -> None:
        """Stop the workflow engine and cancel all running workflows."""
        if not self._running:
            return

        self.logger.info("Stopping workflow engine")
        self._running = False

        # Cancel all running workflows
        for execution_id in list(self._execution_tasks.keys()):
            await self.cancel_workflow(execution_id)

        # Stop event processor
        if self._event_processor_task and not self._event_processor_task.done():
            self._event_processor_task.cancel()
            try:
                await self._event_processor_task
            except asyncio.CancelledError:
                pass

        self.logger.info("Workflow engine stopped")

    # Workflow Management

    def register_workflow(self, workflow: WorkflowDefinition) -> None:
        """
        Register a workflow definition.

        Args:
            workflow: Workflow definition to register

        Raises:
            WorkflowError: If workflow is invalid
        """
        try:
            self._validate_workflow(workflow)
            self._workflows[workflow.workflow_id] = workflow
            self.logger.info(
                f"Registered workflow: {workflow.workflow_id} ({workflow.name})"
            )
        except Exception as e:
            raise WorkflowError(
                f"Failed to register workflow {workflow.workflow_id}: {e}"
            ) from e

    def get_workflow(self, workflow_id: str) -> Optional[WorkflowDefinition]:
        """Get a registered workflow definition."""
        return self._workflows.get(workflow_id)

    def list_workflows(self) -> List[str]:
        """Get list of registered workflow IDs."""
        return list(self._workflows.keys())

    async def execute_workflow(
        self,
        workflow_id: str,
        context: Optional[Dict[str, Any]] = None,
        execution_id: Optional[str] = None,
    ) -> str:
        """
        Execute a workflow.

        Args:
            workflow_id: ID of workflow to execute
            context: Optional context data for workflow
            execution_id: Optional custom execution ID

        Returns:
            Execution ID for tracking

        Raises:
            WorkflowError: If workflow execution fails to start
        """
        if workflow_id not in self._workflows:
            raise WorkflowError(f"Workflow {workflow_id} not found")

        if len(self._execution_tasks) >= self._max_concurrent_workflows:
            raise WorkflowError("Maximum concurrent workflows reached")

        execution_id = execution_id or str(uuid.uuid4())

        if execution_id in self._executions:
            raise WorkflowError(f"Execution {execution_id} already exists")

        try:
            # Create execution instance
            workflow_def = self._workflows[workflow_id]
            execution = WorkflowExecution(
                execution_id=execution_id,
                workflow_def=workflow_def,
                context=context or {},
            )

            self._executions[execution_id] = execution

            # Start execution task
            task = asyncio.create_task(self._execute_workflow_task(execution))
            self._execution_tasks[execution_id] = task

            self.logger.info(
                f"Started workflow execution: {execution_id} ({workflow_id})"
            )
            return execution_id

        except Exception as e:
            # Cleanup on error
            self._executions.pop(execution_id, None)
            self._execution_tasks.pop(execution_id, None)
            raise WorkflowError(f"Failed to start workflow execution: {e}") from e

    async def cancel_workflow(self, execution_id: str) -> bool:
        """
        Cancel a running workflow.

        Args:
            execution_id: Execution ID to cancel

        Returns:
            True if cancelled successfully
        """
        if execution_id not in self._executions:
            return False

        execution = self._executions[execution_id]

        if execution.status in [
            WorkflowStatus.COMPLETED,
            WorkflowStatus.FAILED,
            WorkflowStatus.CANCELLED,
        ]:
            return False

        # Cancel execution task
        task = self._execution_tasks.get(execution_id)
        if task and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

        # Update execution status
        execution.status = WorkflowStatus.CANCELLED
        execution.end_time = time.time()

        # Emit event
        await self._emit_event(
            WorkflowEvent(
                event_type=EventType.WORKFLOW_FAILED,
                timestamp=time.time(),
                workflow_id=execution.workflow_def.workflow_id,
                message="Workflow cancelled",
            )
        )

        self.logger.info(f"Cancelled workflow execution: {execution_id}")
        return True

    def get_execution_status(self, execution_id: str) -> Optional[WorkflowExecution]:
        """Get status of a workflow execution."""
        return self._executions.get(execution_id)

    def list_executions(self) -> List[str]:
        """Get list of all execution IDs."""
        return list(self._executions.keys())

    def get_running_executions(self) -> List[str]:
        """Get list of currently running execution IDs."""
        return [
            execution_id
            for execution_id, execution in self._executions.items()
            if execution.status == WorkflowStatus.RUNNING
        ]

    # Step Handler Registration

    def register_step_handler(self, step_type: str, handler: Callable) -> None:
        """
        Register a step handler function.

        Args:
            step_type: Type of step this handler processes
            handler: Async function that handles the step
        """
        self._step_handlers[step_type] = handler
        self.logger.debug(f"Registered step handler for type: {step_type}")

    # Event System

    def register_event_handler(self, event_type: EventType, handler: Callable) -> None:
        """
        Register an event handler.

        Args:
            event_type: Type of event to handle
            handler: Function to call when event occurs
        """
        if event_type not in self._event_handlers:
            self._event_handlers[event_type] = []
        self._event_handlers[event_type].append(handler)
        self.logger.debug(f"Registered event handler for: {event_type.value}")

    async def _emit_event(self, event: WorkflowEvent) -> None:
        """Emit a workflow event."""
        await self._event_queue.put(event)

    # Private Implementation

    async def _execute_workflow_task(self, execution: WorkflowExecution) -> None:
        """Main workflow execution task."""
        try:
            execution.status = WorkflowStatus.RUNNING
            execution.start_time = time.time()

            # Emit start event
            await self._emit_event(
                WorkflowEvent(
                    event_type=EventType.WORKFLOW_STARTED,
                    timestamp=execution.start_time,
                    workflow_id=execution.workflow_def.workflow_id,
                )
            )

            # Execute workflow steps
            await self._execute_workflow_steps(execution)

            # Mark as completed
            execution.status = WorkflowStatus.COMPLETED
            execution.end_time = time.time()

            # Save results
            await self._save_execution_results(execution)

            # Emit completion event
            await self._emit_event(
                WorkflowEvent(
                    event_type=EventType.WORKFLOW_COMPLETED,
                    timestamp=execution.end_time,
                    workflow_id=execution.workflow_def.workflow_id,
                    message=f"Workflow completed in {execution.end_time - execution.start_time:.2f}s",
                )
            )

            self.logger.info(
                f"Workflow {execution.execution_id} completed successfully"
            )

        except asyncio.CancelledError:
            execution.status = WorkflowStatus.CANCELLED
            execution.end_time = time.time()
            self.logger.info(f"Workflow {execution.execution_id} was cancelled")

        except Exception as e:
            execution.status = WorkflowStatus.FAILED
            execution.end_time = time.time()

            # Emit failure event
            await self._emit_event(
                WorkflowEvent(
                    event_type=EventType.WORKFLOW_FAILED,
                    timestamp=execution.end_time,
                    workflow_id=execution.workflow_def.workflow_id,
                    message=str(e),
                )
            )

            self.logger.error(f"Workflow {execution.execution_id} failed: {e}")

            # Cleanup on failure if requested
            if execution.workflow_def.cleanup_on_failure:
                await self._cleanup_workflow(execution)

        finally:
            # Remove from active executions
            self._execution_tasks.pop(execution.execution_id, None)

    async def _execute_workflow_steps(self, execution: WorkflowExecution) -> None:
        """Execute all workflow steps with dependency management."""
        workflow = execution.workflow_def
        step_map = {step.step_id: step for step in workflow.steps}

        # Track completed steps
        completed = set()

        while len(completed) < len(workflow.steps):
            # Find steps ready to execute
            ready_steps = []

            for step in workflow.steps:
                if (
                    step.step_id not in completed
                    and step.status != StepStatus.RUNNING
                    and all(dep in completed for dep in step.dependencies)
                ):
                    ready_steps.append(step)

            if not ready_steps:
                # Check if we're waiting for running steps
                running_steps = [
                    s for s in workflow.steps if s.status == StepStatus.RUNNING
                ]
                if running_steps:
                    await asyncio.sleep(0.1)  # Brief wait
                    continue
                else:
                    # Deadlock or all remaining steps failed
                    remaining = [
                        s.step_id for s in workflow.steps if s.step_id not in completed
                    ]
                    raise WorkflowError(
                        f"Cannot proceed: remaining steps {remaining} have unmet dependencies"
                    )

            # Execute ready steps
            step_tasks = []
            for step in ready_steps:
                task = asyncio.create_task(self._execute_step(execution, step))
                step_tasks.append((step, task))

            # Wait for at least one step to complete
            if step_tasks:
                done, pending = await asyncio.wait(
                    [task for _, task in step_tasks],
                    return_when=asyncio.FIRST_COMPLETED,
                )

                # Process completed steps
                for step, task in step_tasks:
                    if task in done:
                        try:
                            await task  # Get result/exception
                            if step.status == StepStatus.COMPLETED:
                                completed.add(step.step_id)
                                execution.completed_steps.append(step.step_id)
                            elif step.status == StepStatus.FAILED:
                                execution.failed_steps.append(step.step_id)
                                if step.critical:
                                    # Cancel remaining tasks
                                    for _, pending_task in step_tasks:
                                        if (
                                            pending_task != task
                                            and not pending_task.done()
                                        ):
                                            pending_task.cancel()
                                    raise ScriptExecutionError(
                                        f"Critical step {step.step_id} failed: {step.error}"
                                    )
                                else:
                                    # Non-critical step, mark as completed so dependents can continue
                                    completed.add(step.step_id)
                        except Exception as e:
                            step.status = StepStatus.FAILED
                            step.error = str(e)
                            execution.failed_steps.append(step.step_id)
                            if step.critical:
                                raise

    async def _execute_step(
        self, execution: WorkflowExecution, step: WorkflowStep
    ) -> None:
        """Execute a single workflow step."""
        step.status = StepStatus.RUNNING
        step.start_time = time.time()
        step.attempts += 1
        execution.current_step = step.step_id

        # Emit step start event
        await self._emit_event(
            WorkflowEvent(
                event_type=EventType.STEP_STARTED,
                timestamp=step.start_time,
                workflow_id=execution.workflow_def.workflow_id,
                step_id=step.step_id,
                message=step.description,
            )
        )

        try:
            # Check for step handler
            if step.step_type not in self._step_handlers:
                raise WorkflowError(
                    f"No handler registered for step type: {step.step_type}"
                )

            handler = self._step_handlers[step.step_type]

            # Execute step with timeout
            timeout = step.timeout_seconds or self._default_timeout

            result = await asyncio.wait_for(
                handler(execution, step, self.device_manager), timeout=timeout
            )

            # Step completed successfully
            step.status = StepStatus.COMPLETED
            step.end_time = time.time()
            step.result = result
            execution.results[step.step_id] = result

            # Emit completion event
            await self._emit_event(
                WorkflowEvent(
                    event_type=EventType.STEP_COMPLETED,
                    timestamp=step.end_time,
                    workflow_id=execution.workflow_def.workflow_id,
                    step_id=step.step_id,
                    message=f"Step completed in {step.end_time - step.start_time:.2f}s",
                )
            )

            self.logger.debug(f"Step {step.step_id} completed successfully")

        except asyncio.TimeoutError:
            step.status = StepStatus.FAILED
            step.end_time = time.time()
            step.error = f"Step timed out after {timeout}s"

            await self._emit_event(
                WorkflowEvent(
                    event_type=EventType.STEP_FAILED,
                    timestamp=step.end_time,
                    workflow_id=execution.workflow_def.workflow_id,
                    step_id=step.step_id,
                    message=step.error,
                )
            )

            # Retry if configured
            if step.attempts <= step.retry_count:
                self.logger.warning(
                    f"Step {step.step_id} timed out, retrying ({step.attempts}/{step.retry_count + 1})"
                )
                await asyncio.sleep(1.0)  # Brief delay before retry
                await self._execute_step(execution, step)
            else:
                self.logger.error(f"Step {step.step_id} failed: {step.error}")
                raise WorkflowTimeoutError(step.error)

        except Exception as e:
            step.status = StepStatus.FAILED
            step.end_time = time.time()
            step.error = str(e)

            await self._emit_event(
                WorkflowEvent(
                    event_type=EventType.STEP_FAILED,
                    timestamp=step.end_time,
                    workflow_id=execution.workflow_def.workflow_id,
                    step_id=step.step_id,
                    message=step.error,
                )
            )

            # Retry if configured
            if step.attempts <= step.retry_count:
                self.logger.warning(
                    f"Step {step.step_id} failed, retrying ({step.attempts}/{step.retry_count + 1}): {e}"
                )
                await asyncio.sleep(1.0)  # Brief delay before retry
                await self._execute_step(execution, step)
            else:
                self.logger.error(f"Step {step.step_id} failed: {step.error}")
                raise

    async def _process_events(self) -> None:
        """Background task to process workflow events."""
        self.logger.info("Starting workflow event processor")

        while self._running:
            try:
                event = await asyncio.wait_for(self._event_queue.get(), timeout=1.0)

                # Add event to execution history
                if event.workflow_id:
                    for execution in self._executions.values():
                        if execution.workflow_def.workflow_id == event.workflow_id:
                            execution.events.append(event)
                            break

                # Call registered handlers
                handlers = self._event_handlers.get(event.event_type, [])
                for handler in handlers:
                    try:
                        if asyncio.iscoroutinefunction(handler):
                            await handler(event)
                        else:
                            handler(event)
                    except Exception as e:
                        self.logger.error(f"Event handler error: {e}")

            except asyncio.TimeoutError:
                continue  # No events to process
            except Exception as e:
                self.logger.error(f"Error processing events: {e}")

        self.logger.info("Workflow event processor stopped")

    def _validate_workflow(self, workflow: WorkflowDefinition) -> None:
        """Validate a workflow definition."""
        if not workflow.workflow_id:
            raise InvalidScriptError("Workflow must have an ID")

        if not workflow.steps:
            raise InvalidScriptError("Workflow must have at least one step")

        # Check for duplicate step IDs
        step_ids = [step.step_id for step in workflow.steps]
        if len(step_ids) != len(set(step_ids)):
            raise InvalidScriptError("Workflow contains duplicate step IDs")

        # Validate step dependencies
        for step in workflow.steps:
            for dep in step.dependencies:
                if dep not in step_ids:
                    raise InvalidScriptError(
                        f"Step {step.step_id} has invalid dependency: {dep}"
                    )

    def _register_builtin_handlers(self) -> None:
        """Register built-in step handlers."""
        # These will be implemented in the next components
        pass

    async def _save_execution_results(self, execution: WorkflowExecution) -> None:
        """Save workflow execution results to file."""
        try:
            results_file = self._results_directory / f"{execution.execution_id}.json"

            results_data = {
                "execution_id": execution.execution_id,
                "workflow_id": execution.workflow_def.workflow_id,
                "workflow_name": execution.workflow_def.name,
                "status": execution.status.value,
                "start_time": execution.start_time,
                "end_time": execution.end_time,
                "duration": execution.end_time - execution.start_time
                if execution.end_time
                else None,
                "completed_steps": execution.completed_steps,
                "failed_steps": execution.failed_steps,
                "results": execution.results,
                "context": execution.context,
            }

            with open(results_file, "w") as f:
                json.dump(results_data, f, indent=2, default=str)

            self.logger.info(f"Saved execution results: {results_file}")

        except Exception as e:
            self.logger.error(f"Failed to save execution results: {e}")

    async def _cleanup_workflow(self, execution: WorkflowExecution) -> None:
        """Cleanup resources after workflow failure."""
        try:
            self.logger.info(f"Cleaning up failed workflow: {execution.execution_id}")
            # Cleanup implementation would go here
            # - Stop any ongoing captures
            # - Return turntables to home position
            # - Release device locks
        except Exception as e:
            self.logger.error(f"Error during workflow cleanup: {e}")

    # Context Manager Support

    async def __aenter__(self):
        """Async context manager entry."""
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.stop()
