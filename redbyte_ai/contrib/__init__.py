"""
Advanced optional features for PhotoRobot.

This module contains optional, advanced features that extend PhotoRobot's capabilities:
- Image processing and computer vision (automated background removal, quality control)
- AI/ML integration (intelligent automation, quality assessment, workflow optimization)
- Security and authentication (user management, API keys, encrypted communications)
- Performance optimization (caching, parallel processing, resource pooling)

These features are modular and can be used independently of the core system.
Dependencies for advanced features are optional and will gracefully degrade if not available.

Usage:
    from photorobot.contrib import image_processing, ai_ml, security, performance
    
    # Image processing
    processor = image_processing.ImageProcessor()
    result = await processor.process_image(image_data, settings)
    
    # AI/ML intelligence
    ai_controller = ai_ml.IntelligentController()
    quality_result = await ai_controller.analyze_capture_quality(image_data)
    
    # Security management
    security_manager = security.create_security_manager()
    user = await security_manager.authenticate_user(username, password)
    
    # Performance optimization
    optimizer = performance.create_performance_optimizer()
    await optimizer.start()
"""

# Image Processing & Computer Vision
from . import image_processing
from .image_processing import (
    ImageProcessor,
    BackgroundRemovalMethod,
    ProcessingSettings,
    QualityAssessment,
    ProcessingResult,
    remove_background,
    assess_image_quality,
    enhance_image
)

# AI/ML Integration
from . import ai_ml
from .ai_ml import (
    IntelligentController,
    QualityClassifier,
    AnomalyDetector,
    WorkflowOptimizer,
    DecisionType,
    AIDecision,
    IntelligenceResult,
    analyze_image_quality,
    monitor_system,
    create_quality_training_data
)

# Security & Authentication
from . import security
from .security import (
    SecurityManager,
    User,
    ApiKey,
    Session,
    UserRole,
    PermissionLevel,
    SecurityPolicy,
    PasswordManager,
    CryptoManager,
    JWTManager,
    create_security_manager,
    generate_secure_key,
    hash_api_key
)

# Performance Optimization
from . import performance
from .performance import (
    PerformanceOptimizer,
    IntelligentCache,
    ResourcePool,
    PerformanceProfiler,
    AsyncTaskQueue,
    CacheStrategy,
    OptimizationLevel,
    PerformanceMetrics,
    create_performance_optimizer,
    memory_efficient,
    profile,
    get_global_profiler
)

__all__ = [
    # Module imports
    "image_processing",
    "ai_ml", 
    "security",
    "performance",
    
    # Image Processing exports
    "ImageProcessor",
    "BackgroundRemovalMethod",
    "ProcessingSettings",
    "QualityAssessment", 
    "ProcessingResult",
    "remove_background",
    "assess_image_quality",
    "enhance_image",
    
    # AI/ML exports
    "IntelligentController",
    "QualityClassifier",
    "AnomalyDetector",
    "WorkflowOptimizer",
    "DecisionType",
    "AIDecision",
    "IntelligenceResult",
    "analyze_image_quality",
    "monitor_system",
    "create_quality_training_data",
    
    # Security exports
    "SecurityManager",
    "User",
    "ApiKey", 
    "Session",
    "UserRole",
    "PermissionLevel",
    "SecurityPolicy",
    "PasswordManager",
    "CryptoManager",
    "JWTManager",
    "create_security_manager",
    "generate_secure_key",
    "hash_api_key",
    
    # Performance exports
    "PerformanceOptimizer",
    "IntelligentCache",
    "ResourcePool",
    "PerformanceProfiler",
    "AsyncTaskQueue",
    "CacheStrategy",
    "OptimizationLevel", 
    "PerformanceMetrics",
    "create_performance_optimizer",
    "memory_efficient",
    "profile",
    "get_global_profiler"
] 