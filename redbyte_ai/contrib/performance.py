"""
Performance Optimization for RedByteAi.

This module provides performance enhancement capabilities:
- Intelligent caching and memory management
- Parallel processing and threading optimization
- Resource pooling and connection management
- Performance monitoring and profiling
- Workflow optimization and scheduling
- Database and storage optimization
"""

import asyncio
import concurrent.futures
import logging
import time
import threading
import weakref
from typing import Dict, Any, List, Optional, Tuple, Callable, TypeVar, Generic
from pathlib import Path
from dataclasses import dataclass, field
from enum import Enum
import json
import pickle
import queue
from functools import wraps, lru_cache
from collections import defaultdict, deque
import gc

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False

try:
    import cProfile
    import pstats
    HAS_PROFILING = True
except ImportError:
    HAS_PROFILING = False

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

from ..utils.exceptions import RedByteAiError

logger = logging.getLogger(__name__)

T = TypeVar('T')

class CacheStrategy(Enum):
    """Cache eviction strategies."""
    LRU = "lru"  # Least Recently Used
    LFU = "lfu"  # Least Frequently Used
    TTL = "ttl"  # Time To Live
    FIFO = "fifo"  # First In First Out

class OptimizationLevel(Enum):
    """Performance optimization levels."""
    NONE = "none"
    BASIC = "basic"
    AGGRESSIVE = "aggressive"
    MAXIMUM = "maximum"

@dataclass
class PerformanceMetrics:
    """Performance measurement results."""
    execution_time_ms: float
    memory_usage_mb: float
    cpu_usage_percent: float
    cache_hit_rate: float
    throughput_ops_per_sec: float
    error_rate: float
    concurrent_operations: int
    queue_size: int
    timestamp: float = field(default_factory=time.time)

@dataclass
class CacheStats:
    """Cache performance statistics."""
    hits: int = 0
    misses: int = 0
    evictions: int = 0
    memory_usage_mb: float = 0.0
    item_count: int = 0
    
    @property
    def hit_rate(self) -> float:
        """Calculate cache hit rate."""
        total = self.hits + self.misses
        return self.hits / total if total > 0 else 0.0

@dataclass
class CacheItem(Generic[T]):
    """Cache item with metadata."""
    key: str
    value: T
    access_count: int = 0
    last_accessed: float = field(default_factory=time.time)
    created_at: float = field(default_factory=time.time)
    expires_at: Optional[float] = None
    size_bytes: int = 0

class IntelligentCache(Generic[T]):
    """
    High-performance cache with multiple eviction strategies.
    
    Supports LRU, LFU, TTL, and FIFO cache policies with
    automatic memory management and performance monitoring.
    """
    
    def __init__(
        self,
        max_size: int = 1000,
        max_memory_mb: float = 100.0,
        strategy: CacheStrategy = CacheStrategy.LRU,
        default_ttl: Optional[float] = None
    ):
        """Initialize intelligent cache."""
        self.logger = logging.getLogger(f"{__name__}.IntelligentCache")
        
        self.max_size = max_size
        self.max_memory_mb = max_memory_mb
        self.strategy = strategy
        self.default_ttl = default_ttl
        
        # Storage
        self._items: Dict[str, CacheItem[T]] = {}
        self._access_order: deque = deque()  # For LRU
        self._access_frequency: Dict[str, int] = defaultdict(int)  # For LFU
        
        # Statistics
        self.stats = CacheStats()
        
        # Thread safety
        self._lock = threading.RLock()
        
        # Background cleanup
        self._cleanup_interval = 60.0  # seconds
        self._last_cleanup = time.time()
    
    def get(self, key: str) -> Optional[T]:
        """Get item from cache."""
        with self._lock:
            self._cleanup_expired()
            
            item = self._items.get(key)
            if item is None:
                self.stats.misses += 1
                return None
            
            # Check expiration
            if item.expires_at and time.time() > item.expires_at:
                self._remove_item(key)
                self.stats.misses += 1
                return None
            
            # Update access info
            item.access_count += 1
            item.last_accessed = time.time()
            self._access_frequency[key] += 1
            
            # Update access order for LRU
            if self.strategy == CacheStrategy.LRU:
                self._access_order.remove(key)
                self._access_order.append(key)
            
            self.stats.hits += 1
            return item.value
    
    def put(self, key: str, value: T, ttl: Optional[float] = None) -> None:
        """Put item in cache."""
        with self._lock:
            # Calculate size
            size_bytes = self._estimate_size(value)
            
            # Calculate expiration
            expires_at = None
            if ttl is not None:
                expires_at = time.time() + ttl
            elif self.default_ttl is not None:
                expires_at = time.time() + self.default_ttl
            
            # Create cache item
            item = CacheItem(
                key=key,
                value=value,
                expires_at=expires_at,
                size_bytes=size_bytes
            )
            
            # Check if item already exists
            if key in self._items:
                old_item = self._items[key]
                self.stats.memory_usage_mb -= old_item.size_bytes / (1024 * 1024)
            else:
                # Add to access tracking
                if self.strategy == CacheStrategy.LRU:
                    self._access_order.append(key)
            
            # Add item
            self._items[key] = item
            self.stats.item_count = len(self._items)
            self.stats.memory_usage_mb += size_bytes / (1024 * 1024)
            
            # Enforce size limits
            self._enforce_limits()
    
    def invalidate(self, key: str) -> bool:
        """Remove item from cache."""
        with self._lock:
            return self._remove_item(key)
    
    def clear(self) -> None:
        """Clear all items from cache."""
        with self._lock:
            self._items.clear()
            self._access_order.clear()
            self._access_frequency.clear()
            self.stats = CacheStats()
    
    def _remove_item(self, key: str) -> bool:
        """Remove item and update statistics."""
        if key not in self._items:
            return False
        
        item = self._items[key]
        del self._items[key]
        
        # Update statistics
        self.stats.item_count = len(self._items)
        self.stats.memory_usage_mb -= item.size_bytes / (1024 * 1024)
        
        # Remove from tracking
        if key in self._access_frequency:
            del self._access_frequency[key]
        
        try:
            self._access_order.remove(key)
        except ValueError:
            pass
        
        return True
    
    def _enforce_limits(self) -> None:
        """Enforce cache size and memory limits."""
        # Memory limit
        while (self.stats.memory_usage_mb > self.max_memory_mb and 
               self._items):
            self._evict_item()
        
        # Size limit
        while len(self._items) > self.max_size:
            self._evict_item()
    
    def _evict_item(self) -> None:
        """Evict item based on strategy."""
        if not self._items:
            return
        
        key_to_evict = None
        
        if self.strategy == CacheStrategy.LRU:
            key_to_evict = self._access_order[0] if self._access_order else next(iter(self._items))
        
        elif self.strategy == CacheStrategy.LFU:
            # Find least frequently used
            min_freq = float('inf')
            for key in self._items:
                freq = self._access_frequency[key]
                if freq < min_freq:
                    min_freq = freq
                    key_to_evict = key
        
        elif self.strategy == CacheStrategy.FIFO:
            # First item added (oldest creation time)
            oldest_time = float('inf')
            for key, item in self._items.items():
                if item.created_at < oldest_time:
                    oldest_time = item.created_at
                    key_to_evict = key
        
        elif self.strategy == CacheStrategy.TTL:
            # Item with earliest expiration
            earliest_expiry = float('inf')
            for key, item in self._items.items():
                if item.expires_at and item.expires_at < earliest_expiry:
                    earliest_expiry = item.expires_at
                    key_to_evict = key
        
        if key_to_evict:
            self._remove_item(key_to_evict)
            self.stats.evictions += 1
    
    def _cleanup_expired(self) -> None:
        """Remove expired items."""
        if time.time() - self._last_cleanup < self._cleanup_interval:
            return
        
        current_time = time.time()
        expired_keys = []
        
        for key, item in self._items.items():
            if item.expires_at and current_time > item.expires_at:
                expired_keys.append(key)
        
        for key in expired_keys:
            self._remove_item(key)
        
        self._last_cleanup = current_time
    
    def _estimate_size(self, obj: Any) -> int:
        """Estimate object size in bytes."""
        try:
            return len(pickle.dumps(obj))
        except Exception:
            # Fallback estimation
            if isinstance(obj, str):
                return len(obj.encode('utf-8'))
            elif isinstance(obj, (list, tuple)):
                return sum(self._estimate_size(item) for item in obj)
            elif isinstance(obj, dict):
                return sum(self._estimate_size(k) + self._estimate_size(v) 
                          for k, v in obj.items())
            else:
                return 100  # Default estimate

class ResourcePool(Generic[T]):
    """
    Thread-safe resource pool for expensive objects.
    
    Manages a pool of reusable resources like database connections,
    network clients, or other expensive objects.
    """
    
    def __init__(
        self,
        factory: Callable[[], T],
        max_size: int = 10,
        timeout: float = 30.0,
        validate: Optional[Callable[[T], bool]] = None
    ):
        """Initialize resource pool."""
        self.logger = logging.getLogger(f"{__name__}.ResourcePool")
        
        self.factory = factory
        self.max_size = max_size
        self.timeout = timeout
        self.validate = validate
        
        self._pool: queue.Queue[T] = queue.Queue(maxsize=max_size)
        self._active_count = 0
        self._lock = threading.Lock()
        
        # Statistics
        self.created_count = 0
        self.borrowed_count = 0
        self.returned_count = 0
        self.validation_failures = 0
    
    def acquire(self) -> T:
        """Acquire resource from pool."""
        try:
            # Try to get from pool first
            resource = self._pool.get(timeout=0.1)
            
            # Validate if validator is provided
            if self.validate and not self.validate(resource):
                self.validation_failures += 1
                # Create new resource instead
                resource = self._create_resource()
            
            self.borrowed_count += 1
            return resource
            
        except queue.Empty:
            # No resources available, create new if under limit
            with self._lock:
                if self._active_count < self.max_size:
                    resource = self._create_resource()
                    self._active_count += 1
                    self.borrowed_count += 1
                    return resource
            
            # Wait for resource to become available
            try:
                resource = self._pool.get(timeout=self.timeout)
                
                if self.validate and not self.validate(resource):
                    self.validation_failures += 1
                    resource = self._create_resource()
                
                self.borrowed_count += 1
                return resource
                
            except queue.Empty:
                raise RedByteAiError(f"Timeout waiting for resource (timeout={self.timeout}s)")
    
    def release(self, resource: T) -> None:
        """Return resource to pool."""
        try:
            # Validate before returning
            if self.validate and not self.validate(resource):
                self.validation_failures += 1
                with self._lock:
                    self._active_count -= 1
                return
            
            self._pool.put(resource, timeout=0.1)
            self.returned_count += 1
            
        except queue.Full:
            # Pool is full, discard resource
            with self._lock:
                self._active_count -= 1
    
    def _create_resource(self) -> T:
        """Create new resource."""
        try:
            resource = self.factory()
            self.created_count += 1
            return resource
        except Exception as e:
            self.logger.error(f"Failed to create resource: {e}")
            raise RedByteAiError(f"Resource creation failed: {e}")
    
    def size(self) -> int:
        """Get current pool size."""
        return self._pool.qsize()
    
    def active_count(self) -> int:
        """Get count of active resources."""
        return self._active_count

class PerformanceProfiler:
    """
    Performance profiler for identifying bottlenecks.
    
    Provides function-level and system-level performance monitoring
    with detailed timing and resource usage analysis.
    """
    
    def __init__(self):
        """Initialize performance profiler."""
        self.logger = logging.getLogger(f"{__name__}.PerformanceProfiler")
        
        # Profiling data
        self.function_stats: Dict[str, List[float]] = defaultdict(list)
        self.system_metrics: List[PerformanceMetrics] = []
        
        # Active profilers
        self._active_profilers: Dict[str, cProfile.Profile] = {}
        
        # Timing decorators
        self._timing_data: Dict[str, List[float]] = defaultdict(list)
    
    def profile_function(self, func_name: str = None):
        """Decorator to profile function execution."""
        def decorator(func):
            name = func_name or f"{func.__module__}.{func.__name__}"
            
            @wraps(func)
            def wrapper(*args, **kwargs):
                start_time = time.perf_counter()
                try:
                    result = func(*args, **kwargs)
                    return result
                finally:
                    execution_time = (time.perf_counter() - start_time) * 1000
                    self.function_stats[name].append(execution_time)
                    
                    # Keep only recent measurements
                    if len(self.function_stats[name]) > 1000:
                        self.function_stats[name] = self.function_stats[name][-1000:]
            
            return wrapper
        return decorator
    
    def start_profiling(self, profile_name: str) -> None:
        """Start detailed profiling session."""
        if not HAS_PROFILING:
            self.logger.warning("cProfile not available")
            return
        
        if profile_name in self._active_profilers:
            self.logger.warning(f"Profiling session '{profile_name}' already active")
            return
        
        profiler = cProfile.Profile()
        profiler.enable()
        self._active_profilers[profile_name] = profiler
    
    def stop_profiling(self, profile_name: str, output_file: Optional[str] = None) -> Optional[str]:
        """Stop profiling and return results."""
        if profile_name not in self._active_profilers:
            self.logger.warning(f"No active profiling session: {profile_name}")
            return None
        
        profiler = self._active_profilers[profile_name]
        profiler.disable()
        
        # Generate report
        stats = pstats.Stats(profiler)
        
        if output_file:
            stats.dump_stats(output_file)
        
        # Generate text report
        stats.sort_stats('cumulative')
        
        # Return top functions
        results = []
        for func, (cc, nc, tt, ct, callers) in stats.stats.items():
            filename, line, func_name = func
            results.append(f"{func_name} ({filename}:{line}): {ct:.3f}s cumulative, {cc} calls")
        
        del self._active_profilers[profile_name]
        return "\n".join(results[:20])  # Top 20 functions
    
    def measure_system_performance(self) -> PerformanceMetrics:
        """Measure current system performance."""
        if not HAS_PSUTIL:
            return PerformanceMetrics(
                execution_time_ms=0,
                memory_usage_mb=0,
                cpu_usage_percent=0,
                cache_hit_rate=0,
                throughput_ops_per_sec=0,
                error_rate=0,
                concurrent_operations=0,
                queue_size=0
            )
        
        try:
            # Get system metrics
            cpu_percent = psutil.cpu_percent(interval=0.1)
            memory = psutil.virtual_memory()
            
            # Get process metrics
            process = psutil.Process()
            process_memory = process.memory_info().rss / (1024 * 1024)  # MB
            
            metrics = PerformanceMetrics(
                execution_time_ms=0,  # Set by caller if needed
                memory_usage_mb=process_memory,
                cpu_usage_percent=cpu_percent,
                cache_hit_rate=0,  # Set by cache if available
                throughput_ops_per_sec=0,  # Calculated separately
                error_rate=0,  # Calculated separately
                concurrent_operations=threading.active_count(),
                queue_size=0  # Set by queue manager if available
            )
            
            self.system_metrics.append(metrics)
            
            # Keep only recent metrics
            if len(self.system_metrics) > 1000:
                self.system_metrics = self.system_metrics[-1000:]
            
            return metrics
            
        except Exception as e:
            self.logger.error(f"Failed to measure system performance: {e}")
            return PerformanceMetrics(
                execution_time_ms=0,
                memory_usage_mb=0,
                cpu_usage_percent=0,
                cache_hit_rate=0,
                throughput_ops_per_sec=0,
                error_rate=0,
                concurrent_operations=0,
                queue_size=0
            )
    
    def get_function_report(self) -> Dict[str, Dict[str, float]]:
        """Get detailed function performance report."""
        report = {}
        
        for func_name, times in self.function_stats.items():
            if not times:
                continue
            
            report[func_name] = {
                'count': len(times),
                'total_ms': sum(times),
                'avg_ms': sum(times) / len(times),
                'min_ms': min(times),
                'max_ms': max(times),
                'p95_ms': np.percentile(times, 95) if HAS_NUMPY else max(times),
                'p99_ms': np.percentile(times, 99) if HAS_NUMPY else max(times)
            }
        
        return report

class AsyncTaskQueue:
    """
    High-performance async task queue with priorities and rate limiting.
    
    Provides efficient task scheduling and execution with support for
    priorities, rate limiting, and concurrent execution control.
    """
    
    def __init__(
        self,
        max_workers: int = 10,
        max_queue_size: int = 1000,
        rate_limit: Optional[float] = None
    ):
        """Initialize async task queue."""
        self.logger = logging.getLogger(f"{__name__}.AsyncTaskQueue")
        
        self.max_workers = max_workers
        self.max_queue_size = max_queue_size
        self.rate_limit = rate_limit
        
        # Task queue (priority, task_id, coroutine)
        self._queue: asyncio.PriorityQueue = asyncio.PriorityQueue(maxsize=max_queue_size)
        self._running_tasks: Dict[str, asyncio.Task] = {}
        self._completed_tasks: Dict[str, Any] = {}
        self._failed_tasks: Dict[str, Exception] = {}
        
        # Rate limiting
        self._last_execution = 0.0
        self._execution_count = 0
        
        # Worker management
        self._workers: List[asyncio.Task] = []
        self._running = False
        
        # Statistics
        self.submitted_count = 0
        self.completed_count = 0
        self.failed_count = 0
    
    async def start(self) -> None:
        """Start task queue workers."""
        if self._running:
            return
        
        self._running = True
        
        # Start worker tasks
        for i in range(self.max_workers):
            worker = asyncio.create_task(self._worker(f"worker-{i}"))
            self._workers.append(worker)
        
        self.logger.info(f"Started {self.max_workers} task queue workers")
    
    async def stop(self) -> None:
        """Stop task queue workers."""
        if not self._running:
            return
        
        self._running = False
        
        # Cancel all workers
        for worker in self._workers:
            worker.cancel()
        
        # Wait for workers to finish
        await asyncio.gather(*self._workers, return_exceptions=True)
        
        # Cancel running tasks
        for task in self._running_tasks.values():
            task.cancel()
        
        self._workers.clear()
        self._running_tasks.clear()
        
        self.logger.info("Stopped task queue workers")
    
    async def submit(
        self,
        coro: Callable[..., Any],
        *args,
        priority: int = 5,
        task_id: Optional[str] = None,
        **kwargs
    ) -> str:
        """Submit task to queue."""
        if not self._running:
            raise RedByteAiError("Task queue not running")
        
        if self._queue.qsize() >= self.max_queue_size:
            raise RedByteAiError("Task queue is full")
        
        # Generate task ID if not provided
        if task_id is None:
            task_id = f"task-{self.submitted_count}"
        
        # Create coroutine
        task_coro = coro(*args, **kwargs)
        
        # Add to queue (lower priority number = higher priority)
        await self._queue.put((priority, task_id, task_coro))
        
        self.submitted_count += 1
        return task_id
    
    async def get_result(self, task_id: str, timeout: Optional[float] = None) -> Any:
        """Get task result."""
        start_time = time.time()
        
        while True:
            # Check completed tasks
            if task_id in self._completed_tasks:
                return self._completed_tasks.pop(task_id)
            
            # Check failed tasks
            if task_id in self._failed_tasks:
                exception = self._failed_tasks.pop(task_id)
                raise exception
            
            # Check timeout
            if timeout and (time.time() - start_time) > timeout:
                raise asyncio.TimeoutError(f"Task {task_id} timeout after {timeout}s")
            
            # Wait a bit
            await asyncio.sleep(0.1)
    
    async def _worker(self, worker_name: str) -> None:
        """Worker coroutine."""
        self.logger.debug(f"Worker {worker_name} started")
        
        while self._running:
            try:
                # Get task from queue
                try:
                    priority, task_id, coro = await asyncio.wait_for(
                        self._queue.get(), timeout=1.0
                    )
                except asyncio.TimeoutError:
                    continue
                
                # Rate limiting
                if self.rate_limit:
                    time_since_last = time.time() - self._last_execution
                    min_interval = 1.0 / self.rate_limit
                    
                    if time_since_last < min_interval:
                        await asyncio.sleep(min_interval - time_since_last)
                
                # Execute task
                try:
                    self.logger.debug(f"Worker {worker_name} executing task {task_id}")
                    
                    # Create and track task
                    task = asyncio.create_task(coro)
                    self._running_tasks[task_id] = task
                    
                    # Execute with timeout protection
                    result = await asyncio.wait_for(task, timeout=300)  # 5 minute max
                    
                    # Store result
                    self._completed_tasks[task_id] = result
                    self.completed_count += 1
                    
                    self.logger.debug(f"Task {task_id} completed successfully")
                    
                except Exception as e:
                    self._failed_tasks[task_id] = e
                    self.failed_count += 1
                    self.logger.error(f"Task {task_id} failed: {e}")
                
                finally:
                    # Clean up
                    self._running_tasks.pop(task_id, None)
                    self._last_execution = time.time()
                    self._execution_count += 1
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Worker {worker_name} error: {e}")
        
        self.logger.debug(f"Worker {worker_name} stopped")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get queue statistics."""
        return {
            'queue_size': self._queue.qsize(),
            'running_tasks': len(self._running_tasks),
            'submitted_count': self.submitted_count,
            'completed_count': self.completed_count,
            'failed_count': self.failed_count,
            'success_rate': self.completed_count / max(1, self.submitted_count),
            'workers': len(self._workers),
            'running': self._running
        }

class PerformanceOptimizer:
    """
    Main performance optimization controller.
    
    Coordinates various optimization components to provide
    intelligent performance tuning and monitoring.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize performance optimizer."""
        self.logger = logging.getLogger(f"{__name__}.PerformanceOptimizer")
        self.config = config or {}
        
        # Initialize components
        self.cache = IntelligentCache(
            max_size=self.config.get('cache_max_size', 1000),
            max_memory_mb=self.config.get('cache_max_memory_mb', 100),
            strategy=CacheStrategy(self.config.get('cache_strategy', 'lru'))
        )
        
        self.profiler = PerformanceProfiler()
        
        self.task_queue = AsyncTaskQueue(
            max_workers=self.config.get('max_workers', 10),
            max_queue_size=self.config.get('max_queue_size', 1000),
            rate_limit=self.config.get('rate_limit')
        )
        
        # Resource pools
        self._resource_pools: Dict[str, ResourcePool] = {}
        
        # Optimization level
        self.optimization_level = OptimizationLevel(
            self.config.get('optimization_level', 'basic')
        )
        
        # Monitoring
        self._monitoring_enabled = self.config.get('monitoring_enabled', True)
        self._monitoring_interval = self.config.get('monitoring_interval', 30.0)
        self._monitoring_task: Optional[asyncio.Task] = None
    
    async def start(self) -> None:
        """Start performance optimization."""
        await self.task_queue.start()
        
        if self._monitoring_enabled:
            self._monitoring_task = asyncio.create_task(self._monitoring_loop())
        
        self.logger.info("Performance optimizer started")
    
    async def stop(self) -> None:
        """Stop performance optimization."""
        await self.task_queue.stop()
        
        if self._monitoring_task:
            self._monitoring_task.cancel()
            try:
                await self._monitoring_task
            except asyncio.CancelledError:
                pass
        
        self.logger.info("Performance optimizer stopped")
    
    def create_resource_pool(
        self,
        name: str,
        factory: Callable[[], T],
        max_size: int = 10,
        validate: Optional[Callable[[T], bool]] = None
    ) -> ResourcePool[T]:
        """Create and register resource pool."""
        pool = ResourcePool(factory, max_size=max_size, validate=validate)
        self._resource_pools[name] = pool
        return pool
    
    def get_resource_pool(self, name: str) -> Optional[ResourcePool]:
        """Get resource pool by name."""
        return self._resource_pools.get(name)
    
    def cached(
        self,
        key: Optional[str] = None,
        ttl: Optional[float] = None,
        strategy: Optional[CacheStrategy] = None
    ):
        """Decorator for caching function results."""
        def decorator(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                # Generate cache key
                cache_key = key
                if cache_key is None:
                    cache_key = f"{func.__name__}:{hash((args, tuple(sorted(kwargs.items()))))}"
                
                # Try cache first
                result = self.cache.get(cache_key)
                if result is not None:
                    return result
                
                # Execute function
                result = func(*args, **kwargs)
                
                # Cache result
                self.cache.put(cache_key, result, ttl=ttl)
                
                return result
            
            return wrapper
        return decorator
    
    def optimized(self, level: OptimizationLevel = None):
        """Decorator for applying optimizations to functions."""
        opt_level = level or self.optimization_level
        
        def decorator(func):
            # Apply profiling if enabled
            if opt_level in [OptimizationLevel.AGGRESSIVE, OptimizationLevel.MAXIMUM]:
                func = self.profiler.profile_function()(func)
            
            # Apply other optimizations based on level
            @wraps(func)
            def wrapper(*args, **kwargs):
                # Memory optimization
                if opt_level == OptimizationLevel.MAXIMUM:
                    # Force garbage collection before expensive operations
                    gc.collect()
                
                return func(*args, **kwargs)
            
            return wrapper
        return decorator
    
    async def _monitoring_loop(self) -> None:
        """Background monitoring loop."""
        while True:
            try:
                # Measure performance
                metrics = self.profiler.measure_system_performance()
                
                # Log warnings if performance is poor
                if metrics.memory_usage_mb > 1000:  # 1GB
                    self.logger.warning(f"High memory usage: {metrics.memory_usage_mb:.1f}MB")
                
                if metrics.cpu_usage_percent > 80:
                    self.logger.warning(f"High CPU usage: {metrics.cpu_usage_percent:.1f}%")
                
                # Cache maintenance
                if self.cache.stats.hit_rate < 0.5 and self.cache.stats.hits + self.cache.stats.misses > 100:
                    self.logger.warning(f"Low cache hit rate: {self.cache.stats.hit_rate:.2f}")
                
                await asyncio.sleep(self._monitoring_interval)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Monitoring error: {e}")
                await asyncio.sleep(self._monitoring_interval)
    
    def get_performance_report(self) -> Dict[str, Any]:
        """Get comprehensive performance report."""
        return {
            'cache_stats': {
                'hits': self.cache.stats.hits,
                'misses': self.cache.stats.misses,
                'hit_rate': self.cache.stats.hit_rate,
                'memory_usage_mb': self.cache.stats.memory_usage_mb,
                'item_count': self.cache.stats.item_count,
                'evictions': self.cache.stats.evictions
            },
            'function_performance': self.profiler.get_function_report(),
            'task_queue_stats': self.task_queue.get_stats(),
            'resource_pools': {
                name: {
                    'size': pool.size(),
                    'active_count': pool.active_count(),
                    'created_count': pool.created_count,
                    'borrowed_count': pool.borrowed_count,
                    'returned_count': pool.returned_count,
                    'validation_failures': pool.validation_failures
                }
                for name, pool in self._resource_pools.items()
            },
            'system_metrics': self.profiler.measure_system_performance().__dict__,
            'optimization_level': self.optimization_level.value
        }

# Convenience functions
def create_performance_optimizer(
    config: Optional[Dict[str, Any]] = None
) -> PerformanceOptimizer:
    """Create and configure performance optimizer."""
    return PerformanceOptimizer(config)

def memory_efficient(func):
    """Decorator for memory-efficient function execution."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        # Force garbage collection before
        gc.collect()
        
        try:
            return func(*args, **kwargs)
        finally:
            # Force garbage collection after
            gc.collect()
    
    return wrapper

# Global profiler instance for convenience
_global_profiler = PerformanceProfiler()

def profile(func_name: str = None):
    """Convenience decorator for profiling functions."""
    return _global_profiler.profile_function(func_name)

def get_global_profiler() -> PerformanceProfiler:
    """Get global profiler instance."""
    return _global_profiler 