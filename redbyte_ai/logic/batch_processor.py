"""
Batch Processor for RedByteAi.

This module provides batch processing and automation capabilities for running
multiple workflows, managing job queues, and providing automated operation
of RedByteAi systems.
"""

import asyncio
import logging
import time
import json
from typing import Dict, Any, List, Optional, Tuple, Union, Callable
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
import uuid

from .workflow_engine import (
    WorkflowEngine, WorkflowDefinition, WorkflowExecution, 
    WorkflowStatus, WorkflowEvent, EventType
)
from .workflow_templates import WorkflowTemplateRegistry
from ..core.device_manager import DeviceManager
from ..utils.exceptions import (
    BatchProcessingError,
    WorkflowError,
    QueueError,
    SchedulerError
)

logger = logging.getLogger(__name__)

class JobStatus(Enum):
    """Enumeration of batch job states."""
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    PAUSED = "paused"

class JobPriority(Enum):
    """Enumeration of job priorities."""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    URGENT = 4

@dataclass
class BatchJob:
    """Represents a batch processing job."""
    job_id: str
    job_name: str
    workflow_definition: WorkflowDefinition
    priority: JobPriority = JobPriority.NORMAL
    scheduled_time: Optional[float] = None
    dependencies: List[str] = field(default_factory=list)
    retry_count: int = 0
    max_retries: int = 3
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Runtime state
    status: JobStatus = JobStatus.QUEUED
    created_time: float = field(default_factory=time.time)
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    execution_id: Optional[str] = None
    result: Optional[Any] = None
    error: Optional[str] = None

@dataclass
class BatchJobResult:
    """Result of a batch job execution."""
    job_id: str
    job_name: str
    status: JobStatus
    execution_id: Optional[str]
    start_time: Optional[float]
    end_time: Optional[float]
    duration: Optional[float]
    workflow_results: Optional[Dict[str, Any]]
    error: Optional[str]
    retry_count: int

@dataclass
class BatchConfiguration:
    """Configuration for batch processing."""
    max_concurrent_jobs: int = 3
    max_queue_size: int = 100
    default_retry_count: int = 3
    retry_delay_seconds: float = 60.0
    job_timeout_seconds: Optional[float] = 3600.0  # 1 hour
    enable_scheduler: bool = True
    results_directory: str = "batch_results"
    cleanup_completed_after_hours: int = 24

class BatchProcessor:
    """
    Batch processing and automation system.
    
    Manages job queues, schedules workflows, and provides automation
    capabilities for RedByteAi operations.
    """
    
    def __init__(
        self, 
        device_manager: DeviceManager,
        workflow_engine: WorkflowEngine,
        template_registry: WorkflowTemplateRegistry,
        config: Optional[BatchConfiguration] = None
    ):
        """
        Initialize batch processor.
        
        Args:
            device_manager: Device manager instance
            workflow_engine: Workflow engine for executing workflows
            template_registry: Template registry for creating workflows
            config: Batch processing configuration
        """
        self.logger = logging.getLogger(f"{__name__}.BatchProcessor")
        self.device_manager = device_manager
        self.workflow_engine = workflow_engine
        self.template_registry = template_registry
        self.config = config or BatchConfiguration()
        
        # Job management
        self._job_queue: asyncio.Queue = asyncio.Queue(maxsize=self.config.max_queue_size)
        self._jobs: Dict[str, BatchJob] = {}
        self._job_results: Dict[str, BatchJobResult] = {}
        self._running_jobs: Dict[str, asyncio.Task] = {}
        
        # Scheduler
        self._scheduler_task: Optional[asyncio.Task] = None
        self._scheduled_jobs: List[BatchJob] = []
        
        # State
        self._running = False
        self._paused = False
        self._processor_tasks: List[asyncio.Task] = []
        
        # Results management
        self._results_directory = Path(self.config.results_directory)
        self._results_directory.mkdir(exist_ok=True)
        
        # Event handlers
        self._job_event_handlers: Dict[JobStatus, List[Callable]] = {}
        
        # Statistics
        self._stats = {
            'total_jobs': 0,
            'completed_jobs': 0,
            'failed_jobs': 0,
            'cancelled_jobs': 0,
            'processing_time': 0.0
        }
    
    async def start(self) -> None:
        """Start the batch processor."""
        if self._running:
            self.logger.warning("Batch processor already running")
            return
        
        self.logger.info("Starting RedByteAi Batch Processor")
        self._running = True
        self._paused = False
        
        # Start processor worker tasks
        for i in range(self.config.max_concurrent_jobs):
            task = asyncio.create_task(self._job_processor_worker(i))
            self._processor_tasks.append(task)
        
        # Start scheduler if enabled
        if self.config.enable_scheduler:
            self._scheduler_task = asyncio.create_task(self._scheduler_worker())
        
        self.logger.info(f"Batch processor started with {self.config.max_concurrent_jobs} workers")
    
    async def stop(self) -> None:
        """Stop the batch processor."""
        if not self._running:
            return
        
        self.logger.info("Stopping batch processor")
        self._running = False
        
        # Cancel all running jobs
        for job_id in list(self._running_jobs.keys()):
            await self.cancel_job(job_id)
        
        # Stop scheduler
        if self._scheduler_task and not self._scheduler_task.done():
            self._scheduler_task.cancel()
            try:
                await self._scheduler_task
            except asyncio.CancelledError:
                pass
        
        # Stop processor workers
        for task in self._processor_tasks:
            if not task.done():
                task.cancel()
        
        if self._processor_tasks:
            await asyncio.gather(*self._processor_tasks, return_exceptions=True)
        
        self._processor_tasks.clear()
        self.logger.info("Batch processor stopped")
    
    async def pause(self) -> None:
        """Pause batch processing (complete current jobs but don't start new ones)."""
        self._paused = True
        self.logger.info("Batch processor paused")
    
    async def resume(self) -> None:
        """Resume batch processing."""
        self._paused = False
        self.logger.info("Batch processor resumed")
    
    # Job Management
    
    async def submit_job(
        self,
        workflow_definition: WorkflowDefinition,
        job_name: Optional[str] = None,
        priority: JobPriority = JobPriority.NORMAL,
        scheduled_time: Optional[float] = None,
        dependencies: Optional[List[str]] = None,
        max_retries: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Submit a job to the batch processor.
        
        Args:
            workflow_definition: Workflow to execute
            job_name: Human-readable job name
            priority: Job priority
            scheduled_time: Unix timestamp for scheduled execution
            dependencies: List of job IDs this job depends on
            max_retries: Maximum retry attempts
            metadata: Additional job metadata
        
        Returns:
            Job ID for tracking
        
        Raises:
            QueueError: If job cannot be queued
        """
        if not self._running:
            raise QueueError("Batch processor not running")
        
        if self._job_queue.full():
            raise QueueError("Job queue is full")
        
        # Generate job ID and create job
        job_id = str(uuid.uuid4())
        job = BatchJob(
            job_id=job_id,
            job_name=job_name or f"Job_{job_id[:8]}",
            workflow_definition=workflow_definition,
            priority=priority,
            scheduled_time=scheduled_time,
            dependencies=dependencies or [],
            max_retries=max_retries or self.config.default_retry_count,
            metadata=metadata or {}
        )
        
        self._jobs[job_id] = job
        self._stats['total_jobs'] += 1
        
        # Queue job or schedule it
        if scheduled_time is not None and scheduled_time > time.time():
            self._scheduled_jobs.append(job)
            self._scheduled_jobs.sort(key=lambda j: j.scheduled_time or 0)
            self.logger.info(f"Scheduled job {job_id} ({job.job_name}) for {time.ctime(scheduled_time)}")
        else:
            await self._job_queue.put(job)
            self.logger.info(f"Queued job {job_id} ({job.job_name}) with priority {priority.name}")
        
        return job_id
    
    async def submit_template_job(
        self,
        template_id: str,
        parameters: Dict[str, Any],
        job_name: Optional[str] = None,
        priority: JobPriority = JobPriority.NORMAL,
        scheduled_time: Optional[float] = None,
        max_retries: Optional[int] = None
    ) -> str:
        """
        Submit a job created from a template.
        
        Args:
            template_id: Template to use for workflow creation
            parameters: Template parameters
            job_name: Human-readable job name
            priority: Job priority
            scheduled_time: Unix timestamp for scheduled execution
            max_retries: Maximum retry attempts
        
        Returns:
            Job ID for tracking
        """
        try:
            # Create workflow from template
            workflow = self.template_registry.create_workflow_from_template(
                template_id, parameters
            )
            
            # Submit job
            return await self.submit_job(
                workflow_definition=workflow,
                job_name=job_name or f"{template_id}_{int(time.time())}",
                priority=priority,
                scheduled_time=scheduled_time,
                max_retries=max_retries,
                metadata={"template_id": template_id, "parameters": parameters}
            )
            
        except Exception as e:
            raise QueueError(f"Failed to submit template job {template_id}: {e}") from e
    
    async def cancel_job(self, job_id: str) -> bool:
        """
        Cancel a job.
        
        Args:
            job_id: ID of job to cancel
        
        Returns:
            True if job was cancelled
        """
        if job_id not in self._jobs:
            return False
        
        job = self._jobs[job_id]
        
        # If job is running, cancel the workflow execution
        if job_id in self._running_jobs:
            task = self._running_jobs[job_id]
            task.cancel()
            
            # Cancel workflow execution if it exists
            if job.execution_id:
                await self.workflow_engine.cancel_workflow(job.execution_id)
        
        # Update job status
        job.status = JobStatus.CANCELLED
        job.end_time = time.time()
        
        # Remove from scheduled jobs if applicable
        self._scheduled_jobs = [j for j in self._scheduled_jobs if j.job_id != job_id]
        
        self._stats['cancelled_jobs'] += 1
        await self._emit_job_event(job, JobStatus.CANCELLED)
        
        self.logger.info(f"Cancelled job {job_id} ({job.job_name})")
        return True
    
    def get_job_status(self, job_id: str) -> Optional[BatchJob]:
        """Get status of a specific job."""
        return self._jobs.get(job_id)
    
    def list_jobs(self, status_filter: Optional[JobStatus] = None) -> List[BatchJob]:
        """
        List all jobs, optionally filtered by status.
        
        Args:
            status_filter: Optional status to filter by
        
        Returns:
            List of jobs matching filter
        """
        jobs = list(self._jobs.values())
        if status_filter:
            jobs = [job for job in jobs if job.status == status_filter]
        return jobs
    
    def get_queue_status(self) -> Dict[str, Any]:
        """Get comprehensive queue status."""
        return {
            'running': self._running,
            'paused': self._paused,
            'queue_size': self._job_queue.qsize(),
            'max_queue_size': self.config.max_queue_size,
            'running_jobs': len(self._running_jobs),
            'max_concurrent': self.config.max_concurrent_jobs,
            'scheduled_jobs': len(self._scheduled_jobs),
            'total_jobs': len(self._jobs),
            'statistics': self._stats.copy()
        }
    
    # Batch Operations
    
    async def submit_batch_from_config(self, config_file: Union[str, Path]) -> List[str]:
        """
        Submit multiple jobs from a configuration file.
        
        Args:
            config_file: Path to JSON configuration file
        
        Returns:
            List of job IDs created
        
        Raises:
            BatchProcessingError: If batch submission fails
        """
        try:
            with open(config_file, 'r') as f:
                batch_config = json.load(f)
            
            job_ids = []
            
            for job_config in batch_config.get('jobs', []):
                template_id = job_config.get('template_id')
                parameters = job_config.get('parameters', {})
                job_name = job_config.get('job_name')
                priority = JobPriority[job_config.get('priority', 'NORMAL')]
                
                # Handle scheduled time
                scheduled_time = job_config.get('scheduled_time')
                if isinstance(scheduled_time, str):
                    # Parse ISO format or relative time
                    scheduled_time = self._parse_scheduled_time(scheduled_time)
                
                job_id = await self.submit_template_job(
                    template_id=template_id,
                    parameters=parameters,
                    job_name=job_name,
                    priority=priority,
                    scheduled_time=scheduled_time
                )
                
                job_ids.append(job_id)
            
            self.logger.info(f"Submitted batch of {len(job_ids)} jobs from {config_file}")
            return job_ids
            
        except Exception as e:
            raise BatchProcessingError(f"Failed to submit batch from {config_file}: {e}") from e
    
    async def create_360_batch(
        self,
        camera_ids: List[str],
        turntable_id: str,
        step_counts: List[int],
        job_name_prefix: str = "360_batch"
    ) -> List[str]:
        """
        Create a batch of 360-degree capture jobs with different step counts.
        
        Args:
            camera_ids: List of camera IDs to use
            turntable_id: Turntable device ID
            step_counts: List of step counts for different resolutions
            job_name_prefix: Prefix for job names
        
        Returns:
            List of job IDs created
        """
        job_ids = []
        
        for i, steps in enumerate(step_counts):
            parameters = {
                "camera_ids": camera_ids,
                "turntable_id": turntable_id,
                "steps": steps,
                "speed_rpm": 5.0,
                "capture_settings": {"quality": 95, "format": "jpeg"}
            }
            
            job_id = await self.submit_template_job(
                template_id="360_capture",
                parameters=parameters,
                job_name=f"{job_name_prefix}_{steps}steps",
                priority=JobPriority.NORMAL
            )
            
            job_ids.append(job_id)
        
        self.logger.info(f"Created 360-degree batch with {len(job_ids)} jobs")
        return job_ids
    
    async def create_quality_control_batch(
        self,
        camera_ids: List[str],
        turntable_id: str,
        items: List[Dict[str, Any]],
        job_name_prefix: str = "qc_batch"
    ) -> List[str]:
        """
        Create a batch of quality control jobs for multiple items.
        
        Args:
            camera_ids: List of camera IDs to use
            turntable_id: Turntable device ID
            items: List of item configurations
            job_name_prefix: Prefix for job names
        
        Returns:
            List of job IDs created
        """
        job_ids = []
        
        for i, item in enumerate(items):
            parameters = {
                "camera_ids": camera_ids,
                "turntable_id": turntable_id,
                "standard_angles": item.get("standard_angles", [0, 90, 180, 270]),
                "detail_angles": item.get("detail_angles", []),
                "capture_settings": item.get("capture_settings", {"quality": 95, "format": "jpeg"})
            }
            
            item_name = item.get("name", f"item_{i}")
            
            job_id = await self.submit_template_job(
                template_id="quality_control",
                parameters=parameters,
                job_name=f"{job_name_prefix}_{item_name}",
                priority=JobPriority.NORMAL,
                metadata={"item_config": item}
            )
            
            job_ids.append(job_id)
        
        self.logger.info(f"Created quality control batch with {len(job_ids)} jobs")
        return job_ids
    
    # Event Handling
    
    def register_job_event_handler(self, status: JobStatus, handler: Callable) -> None:
        """
        Register an event handler for job status changes.
        
        Args:
            status: Job status to handle
            handler: Callable to handle the event
        """
        if status not in self._job_event_handlers:
            self._job_event_handlers[status] = []
        self._job_event_handlers[status].append(handler)
    
    async def _emit_job_event(self, job: BatchJob, status: JobStatus) -> None:
        """Emit a job status change event."""
        handlers = self._job_event_handlers.get(status, [])
        for handler in handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(job)
                else:
                    handler(job)
            except Exception as e:
                self.logger.error(f"Error in job event handler: {e}")
    
    # Private Implementation
    
    async def _job_processor_worker(self, worker_id: int) -> None:
        """Worker task for processing jobs from the queue."""
        self.logger.info(f"Job processor worker {worker_id} started")
        
        while self._running:
            try:
                # Wait for a job (with timeout to check running status)
                try:
                    job = await asyncio.wait_for(self._job_queue.get(), timeout=1.0)
                except asyncio.TimeoutError:
                    continue
                
                # Skip if paused
                if self._paused:
                    # Put job back in queue
                    await self._job_queue.put(job)
                    await asyncio.sleep(1.0)
                    continue
                
                # Check dependencies
                if not self._check_job_dependencies(job):
                    # Put job back in queue and wait
                    await self._job_queue.put(job)
                    await asyncio.sleep(5.0)
                    continue
                
                # Process the job
                await self._process_job(job, worker_id)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in job processor worker {worker_id}: {e}")
        
        self.logger.info(f"Job processor worker {worker_id} stopped")
    
    async def _scheduler_worker(self) -> None:
        """Worker task for handling scheduled jobs."""
        self.logger.info("Job scheduler started")
        
        while self._running:
            try:
                current_time = time.time()
                
                # Check for scheduled jobs ready to run
                ready_jobs = []
                remaining_jobs = []
                
                for job in self._scheduled_jobs:
                    if job.scheduled_time and job.scheduled_time <= current_time:
                        ready_jobs.append(job)
                    else:
                        remaining_jobs.append(job)
                
                self._scheduled_jobs = remaining_jobs
                
                # Queue ready jobs
                for job in ready_jobs:
                    try:
                        await self._job_queue.put(job)
                        self.logger.info(f"Queued scheduled job {job.job_id} ({job.job_name})")
                    except asyncio.QueueFull:
                        # Put back in scheduled jobs for later
                        self._scheduled_jobs.append(job)
                        self.logger.warning(f"Queue full, rescheduling job {job.job_id}")
                
                # Sleep before next check
                await asyncio.sleep(10.0)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in job scheduler: {e}")
        
        self.logger.info("Job scheduler stopped")
    
    async def _process_job(self, job: BatchJob, worker_id: int) -> None:
        """Process a single job."""
        self.logger.info(f"Worker {worker_id} processing job {job.job_id} ({job.job_name})")
        
        job.status = JobStatus.RUNNING
        job.start_time = time.time()
        await self._emit_job_event(job, JobStatus.RUNNING)
        
        try:
            # Create task for timeout handling
            task = asyncio.create_task(self._execute_job_workflow(job))
            self._running_jobs[job.job_id] = task
            
            # Wait for completion with timeout
            if self.config.job_timeout_seconds:
                result = await asyncio.wait_for(task, timeout=self.config.job_timeout_seconds)
            else:
                result = await task
            
            # Job completed successfully
            job.status = JobStatus.COMPLETED
            job.end_time = time.time()
            job.result = result
            
            self._stats['completed_jobs'] += 1
            self._stats['processing_time'] += job.end_time - job.start_time
            
            await self._emit_job_event(job, JobStatus.COMPLETED)
            await self._save_job_result(job)
            
            self.logger.info(f"Job {job.job_id} completed successfully")
            
        except asyncio.TimeoutError:
            job.status = JobStatus.FAILED
            job.end_time = time.time()
            job.error = "Job timed out"
            
            self._stats['failed_jobs'] += 1
            await self._emit_job_event(job, JobStatus.FAILED)
            
            self.logger.error(f"Job {job.job_id} timed out")
            
            # Handle retry
            await self._handle_job_retry(job)
            
        except asyncio.CancelledError:
            job.status = JobStatus.CANCELLED
            job.end_time = time.time()
            
            self._stats['cancelled_jobs'] += 1
            await self._emit_job_event(job, JobStatus.CANCELLED)
            
            self.logger.info(f"Job {job.job_id} was cancelled")
            
        except Exception as e:
            job.status = JobStatus.FAILED
            job.end_time = time.time()
            job.error = str(e)
            
            self._stats['failed_jobs'] += 1
            await self._emit_job_event(job, JobStatus.FAILED)
            
            self.logger.error(f"Job {job.job_id} failed: {e}")
            
            # Handle retry
            await self._handle_job_retry(job)
            
        finally:
            # Cleanup
            self._running_jobs.pop(job.job_id, None)
    
    async def _execute_job_workflow(self, job: BatchJob) -> Dict[str, Any]:
        """Execute the workflow for a job."""
        try:
            # Execute workflow
            execution_id = await self.workflow_engine.execute_workflow(
                job.workflow_definition.workflow_id,
                context={"job_id": job.job_id, "job_name": job.job_name}
            )
            
            job.execution_id = execution_id
            
            # Wait for workflow completion
            while True:
                execution = self.workflow_engine.get_execution_status(execution_id)
                if not execution:
                    raise WorkflowError(f"Workflow execution {execution_id} not found")
                
                if execution.status in [WorkflowStatus.COMPLETED, WorkflowStatus.FAILED, WorkflowStatus.CANCELLED]:
                    break
                
                await asyncio.sleep(1.0)
            
            # Return results
            if execution.status == WorkflowStatus.COMPLETED:
                return {
                    'execution_id': execution_id,
                    'status': execution.status.value,
                    'results': execution.results,
                    'completed_steps': execution.completed_steps,
                    'duration': execution.end_time - execution.start_time if execution.end_time else None
                }
            else:
                raise WorkflowError(f"Workflow failed with status: {execution.status.value}")
            
        except Exception as e:
            raise WorkflowError(f"Workflow execution failed: {e}") from e
    
    def _check_job_dependencies(self, job: BatchJob) -> bool:
        """Check if job dependencies are satisfied."""
        for dep_job_id in job.dependencies:
            if dep_job_id not in self._jobs:
                return False
            
            dep_job = self._jobs[dep_job_id]
            if dep_job.status != JobStatus.COMPLETED:
                return False
        
        return True
    
    async def _handle_job_retry(self, job: BatchJob) -> None:
        """Handle job retry logic."""
        if job.retry_count < job.max_retries:
            job.retry_count += 1
            job.status = JobStatus.QUEUED
            job.start_time = None
            job.end_time = None
            job.execution_id = None
            
            self.logger.info(f"Retrying job {job.job_id} (attempt {job.retry_count}/{job.max_retries})")
            
            # Wait before retry
            await asyncio.sleep(self.config.retry_delay_seconds)
            
            # Re-queue job
            await self._job_queue.put(job)
        else:
            self.logger.error(f"Job {job.job_id} failed after {job.max_retries} retries")
    
    async def _save_job_result(self, job: BatchJob) -> None:
        """Save job result to file."""
        try:
            result_data = BatchJobResult(
                job_id=job.job_id,
                job_name=job.job_name,
                status=job.status,
                execution_id=job.execution_id,
                start_time=job.start_time,
                end_time=job.end_time,
                duration=job.end_time - job.start_time if job.end_time and job.start_time else None,
                workflow_results=job.result,
                error=job.error,
                retry_count=job.retry_count
            )
            
            self._job_results[job.job_id] = result_data
            
            # Save to file
            result_file = self._results_directory / f"{job.job_id}.json"
            with open(result_file, 'w') as f:
                json.dump(result_data.__dict__, f, indent=2, default=str)
            
        except Exception as e:
            self.logger.error(f"Failed to save job result for {job.job_id}: {e}")
    
    def _parse_scheduled_time(self, time_str: str) -> float:
        """Parse scheduled time string to Unix timestamp."""
        # Simple implementation - could be extended with more formats
        if time_str.startswith('+'):
            # Relative time in seconds
            offset = float(time_str[1:])
            return time.time() + offset
        else:
            # Assume Unix timestamp
            return float(time_str) 