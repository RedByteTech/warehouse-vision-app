"""
AI/ML Integration for PhotoRobot.

This module provides artificial intelligence and machine learning capabilities:
- Intelligent workflow optimization
- Automated quality control and decision making
- Object detection and scene analysis
- Predictive maintenance and anomaly detection
- Smart parameter adjustment
"""

import asyncio
import logging
import time
import json
from typing import Dict, Any, List, Optional, Tuple, Union, Callable
from pathlib import Path
from dataclasses import dataclass, field
from enum import Enum
import pickle

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

try:
    import cv2
    HAS_OPENCV = True
except ImportError:
    HAS_OPENCV = False

try:
    import torch
    import torch.nn as nn
    import torchvision.transforms as transforms
    import torchvision.models as models
    HAS_PYTORCH = True
except ImportError:
    HAS_PYTORCH = False

try:
    from sklearn.ensemble import IsolationForest, RandomForestClassifier
    from sklearn.preprocessing import StandardScaler
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import accuracy_score, classification_report
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False

from ..utils.exceptions import RedByteAiError

logger = logging.getLogger(__name__)

class MLModelType(Enum):
    """Machine learning model types."""
    QUALITY_CLASSIFIER = "quality_classifier"
    ANOMALY_DETECTOR = "anomaly_detector"
    OBJECT_DETECTOR = "object_detector"
    PARAMETER_OPTIMIZER = "parameter_optimizer"
    WORKFLOW_PREDICTOR = "workflow_predictor"

class DecisionType(Enum):
    """AI decision types."""
    CAPTURE_RETRY = "capture_retry"
    PARAMETER_ADJUSTMENT = "parameter_adjustment"
    WORKFLOW_MODIFICATION = "workflow_modification"
    QUALITY_APPROVAL = "quality_approval"
    MAINTENANCE_ALERT = "maintenance_alert"

@dataclass
class ModelMetrics:
    """Model performance metrics."""
    accuracy: float
    precision: float
    recall: float
    f1_score: float
    confidence: float
    last_updated: float
    training_samples: int

@dataclass
class AIDecision:
    """AI-generated decision."""
    decision_type: DecisionType
    confidence: float
    recommendation: str
    parameters: Dict[str, Any]
    reasoning: List[str]
    timestamp: float

@dataclass
class IntelligenceResult:
    """AI analysis result."""
    success: bool
    decisions: List[AIDecision]
    analysis_time_ms: float
    model_version: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    error_message: Optional[str] = None

class QualityClassifier:
    """
    AI-powered image quality classifier.
    
    Learns from historical quality assessments to make
    intelligent quality decisions.
    """
    
    def __init__(self, model_path: Optional[str] = None):
        """Initialize quality classifier."""
        self.logger = logging.getLogger(f"{__name__}.QualityClassifier")
        self.model = None
        self.scaler = StandardScaler() if HAS_SKLEARN else None
        self.is_trained = False
        self.model_path = model_path
        
        if model_path and Path(model_path).exists():
            self.load_model(model_path)
    
    def extract_features(self, image_data: bytes) -> Optional[np.ndarray]:
        """Extract features from image for classification."""
        if not HAS_OPENCV or not HAS_NUMPY:
            return None
        
        try:
            # Decode image
            nparr = np.frombuffer(image_data, np.uint8)
            image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            
            if image is None:
                return None
            
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            
            # Feature extraction
            features = []
            
            # Basic statistics
            features.extend([
                np.mean(gray),                    # Brightness
                np.std(gray),                     # Contrast
                cv2.Laplacian(gray, cv2.CV_64F).var(),  # Sharpness
            ])
            
            # Histogram features
            hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
            hist_normalized = hist.flatten() / np.sum(hist)
            
            # Statistical moments of histogram
            features.extend([
                np.mean(hist_normalized),
                np.std(hist_normalized),
                self._skewness(hist_normalized),
                self._kurtosis(hist_normalized)
            ])
            
            # Edge density
            edges = cv2.Canny(gray, 50, 150)
            edge_density = np.sum(edges > 0) / (edges.shape[0] * edges.shape[1])
            features.append(edge_density)
            
            # Noise estimation
            noise_kernel = np.array([[-1, -1, -1], [-1, 8, -1], [-1, -1, -1]])
            noise_response = cv2.filter2D(gray, cv2.CV_64F, noise_kernel)
            features.append(np.std(noise_response))
            
            # Color features (if color image)
            if len(image.shape) == 3:
                hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
                features.extend([
                    np.mean(hsv[:, :, 1]),  # Saturation
                    np.std(hsv[:, :, 1]),
                    np.mean(hsv[:, :, 2]),  # Value
                    np.std(hsv[:, :, 2])
                ])
            
            return np.array(features)
            
        except Exception as e:
            self.logger.error(f"Feature extraction failed: {e}")
            return None
    
    def _skewness(self, data: np.ndarray) -> float:
        """Calculate skewness of data."""
        mean = np.mean(data)
        std = np.std(data)
        if std == 0:
            return 0
        return np.mean(((data - mean) / std) ** 3)
    
    def _kurtosis(self, data: np.ndarray) -> float:
        """Calculate kurtosis of data."""
        mean = np.mean(data)
        std = np.std(data)
        if std == 0:
            return 0
        return np.mean(((data - mean) / std) ** 4) - 3
    
    def train(self, training_data: List[Tuple[bytes, bool]]) -> bool:
        """
        Train quality classifier.
        
        Args:
            training_data: List of (image_data, is_good_quality) tuples
        
        Returns:
            Training success
        """
        if not HAS_SKLEARN:
            self.logger.error("scikit-learn required for training")
            return False
        
        try:
            # Extract features
            features = []
            labels = []
            
            for image_data, is_good in training_data:
                feature_vector = self.extract_features(image_data)
                if feature_vector is not None:
                    features.append(feature_vector)
                    labels.append(1 if is_good else 0)
            
            if len(features) < 10:
                self.logger.error("Insufficient training data (need at least 10 samples)")
                return False
            
            X = np.array(features)
            y = np.array(labels)
            
            # Split training data
            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=0.2, random_state=42
            )
            
            # Scale features
            X_train_scaled = self.scaler.fit_transform(X_train)
            X_test_scaled = self.scaler.transform(X_test)
            
            # Train model
            self.model = RandomForestClassifier(
                n_estimators=100,
                random_state=42,
                max_depth=10
            )
            self.model.fit(X_train_scaled, y_train)
            
            # Evaluate
            y_pred = self.model.predict(X_test_scaled)
            accuracy = accuracy_score(y_test, y_pred)
            
            self.is_trained = True
            self.logger.info(f"Quality classifier trained with accuracy: {accuracy:.3f}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Training failed: {e}")
            return False
    
    def predict(self, image_data: bytes) -> Tuple[bool, float]:
        """
        Predict image quality.
        
        Args:
            image_data: Image bytes
            
        Returns:
            (is_good_quality, confidence)
        """
        if not self.is_trained or self.model is None:
            return True, 0.5  # Neutral if not trained
        
        try:
            features = self.extract_features(image_data)
            if features is None:
                return True, 0.5
            
            features_scaled = self.scaler.transform(features.reshape(1, -1))
            
            # Get prediction and probability
            prediction = self.model.predict(features_scaled)[0]
            probabilities = self.model.predict_proba(features_scaled)[0]
            
            confidence = max(probabilities)
            is_good = bool(prediction)
            
            return is_good, confidence
            
        except Exception as e:
            self.logger.error(f"Prediction failed: {e}")
            return True, 0.5
    
    def save_model(self, path: str) -> bool:
        """Save trained model."""
        try:
            if self.model is None or not self.is_trained:
                return False
            
            model_data = {
                'model': self.model,
                'scaler': self.scaler,
                'version': '1.0',
                'timestamp': time.time()
            }
            
            with open(path, 'wb') as f:
                pickle.dump(model_data, f)
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to save model: {e}")
            return False
    
    def load_model(self, path: str) -> bool:
        """Load trained model."""
        try:
            with open(path, 'rb') as f:
                model_data = pickle.load(f)
            
            self.model = model_data['model']
            self.scaler = model_data['scaler']
            self.is_trained = True
            
            self.logger.info(f"Loaded quality classifier model from {path}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to load model: {e}")
            return False

class AnomalyDetector:
    """
    Anomaly detection for system health monitoring.
    
    Detects unusual patterns in system behavior that might
    indicate equipment issues or environmental changes.
    """
    
    def __init__(self, contamination: float = 0.1):
        """Initialize anomaly detector."""
        self.logger = logging.getLogger(f"{__name__}.AnomalyDetector")
        self.contamination = contamination
        self.model = IsolationForest(contamination=contamination) if HAS_SKLEARN else None
        self.scaler = StandardScaler() if HAS_SKLEARN else None
        self.is_trained = False
        self.feature_history = []
    
    def extract_system_features(self, system_data: Dict[str, Any]) -> np.ndarray:
        """Extract features from system state."""
        features = []
        
        # Device status features
        devices = system_data.get('devices', {})
        features.extend([
            len(devices),
            sum(1 for d in devices.values() if d.get('status') == 'connected'),
            sum(1 for d in devices.values() if d.get('status') == 'error'),
        ])
        
        # Performance features
        perf = system_data.get('performance', {})
        features.extend([
            perf.get('cpu_usage', 0),
            perf.get('memory_usage', 0),
            perf.get('network_latency', 0),
            perf.get('disk_usage', 0),
        ])
        
        # Capture statistics
        captures = system_data.get('captures', {})
        features.extend([
            captures.get('success_rate', 1.0),
            captures.get('avg_time_ms', 1000),
            captures.get('failure_count', 0),
        ])
        
        # Environmental factors
        env = system_data.get('environment', {})
        features.extend([
            env.get('temperature', 20),
            env.get('humidity', 50),
            env.get('light_level', 100),
        ])
        
        return np.array(features)
    
    def update(self, system_data: Dict[str, Any]) -> None:
        """Update detector with new system data."""
        features = self.extract_system_features(system_data)
        self.feature_history.append(features)
        
        # Keep only recent history
        if len(self.feature_history) > 1000:
            self.feature_history = self.feature_history[-1000:]
        
        # Retrain periodically
        if len(self.feature_history) >= 50 and len(self.feature_history) % 10 == 0:
            self.train()
    
    def train(self) -> bool:
        """Train anomaly detector."""
        if not HAS_SKLEARN or len(self.feature_history) < 20:
            return False
        
        try:
            X = np.array(self.feature_history)
            X_scaled = self.scaler.fit_transform(X)
            
            self.model.fit(X_scaled)
            self.is_trained = True
            
            return True
            
        except Exception as e:
            self.logger.error(f"Anomaly detector training failed: {e}")
            return False
    
    def detect_anomaly(self, system_data: Dict[str, Any]) -> Tuple[bool, float]:
        """
        Detect if current system state is anomalous.
        
        Returns:
            (is_anomaly, anomaly_score)
        """
        if not self.is_trained:
            return False, 0.0
        
        try:
            features = self.extract_system_features(system_data)
            features_scaled = self.scaler.transform(features.reshape(1, -1))
            
            prediction = self.model.predict(features_scaled)[0]
            score = self.model.decision_function(features_scaled)[0]
            
            is_anomaly = prediction == -1
            anomaly_score = abs(score)  # Higher = more anomalous
            
            return is_anomaly, anomaly_score
            
        except Exception as e:
            self.logger.error(f"Anomaly detection failed: {e}")
            return False, 0.0

class WorkflowOptimizer:
    """
    AI-powered workflow optimization.
    
    Learns from workflow execution patterns to suggest
    optimizations and parameter adjustments.
    """
    
    def __init__(self):
        """Initialize workflow optimizer."""
        self.logger = logging.getLogger(f"{__name__}.WorkflowOptimizer")
        self.execution_history = []
        self.optimization_rules = []
    
    def record_execution(
        self,
        workflow_id: str,
        parameters: Dict[str, Any],
        execution_time: float,
        success: bool,
        quality_score: float
    ) -> None:
        """Record workflow execution for learning."""
        record = {
            'workflow_id': workflow_id,
            'parameters': parameters.copy(),
            'execution_time': execution_time,
            'success': success,
            'quality_score': quality_score,
            'timestamp': time.time()
        }
        
        self.execution_history.append(record)
        
        # Keep only recent history
        if len(self.execution_history) > 500:
            self.execution_history = self.execution_history[-500:]
    
    def suggest_optimization(
        self,
        workflow_id: str,
        current_parameters: Dict[str, Any]
    ) -> List[AIDecision]:
        """Suggest workflow optimizations."""
        decisions = []
        
        # Analyze historical performance
        relevant_executions = [
            ex for ex in self.execution_history 
            if ex['workflow_id'] == workflow_id
        ]
        
        if len(relevant_executions) < 5:
            return decisions
        
        # Find patterns
        successful_executions = [ex for ex in relevant_executions if ex['success']]
        failed_executions = [ex for ex in relevant_executions if not ex['success']]
        
        # Time optimization
        if successful_executions:
            avg_time = np.mean([ex['execution_time'] for ex in successful_executions])
            fast_executions = [ex for ex in successful_executions 
                             if ex['execution_time'] < avg_time * 0.8]
            
            if fast_executions:
                # Analyze parameters of fast executions
                fast_params = self._analyze_parameter_patterns(fast_executions)
                decisions.append(AIDecision(
                    decision_type=DecisionType.PARAMETER_ADJUSTMENT,
                    confidence=0.7,
                    recommendation="Optimize for faster execution",
                    parameters=fast_params,
                    reasoning=[
                        f"Fast executions average {np.mean([ex['execution_time'] for ex in fast_executions]):.1f}s",
                        f"vs overall average {avg_time:.1f}s"
                    ],
                    timestamp=time.time()
                ))
        
        # Quality optimization
        if len(successful_executions) > 3:
            quality_scores = [ex['quality_score'] for ex in successful_executions]
            high_quality = [ex for ex in successful_executions 
                          if ex['quality_score'] > np.mean(quality_scores)]
            
            if high_quality:
                quality_params = self._analyze_parameter_patterns(high_quality)
                decisions.append(AIDecision(
                    decision_type=DecisionType.PARAMETER_ADJUSTMENT,
                    confidence=0.8,
                    recommendation="Optimize for higher quality",
                    parameters=quality_params,
                    reasoning=[
                        f"High quality executions score {np.mean([ex['quality_score'] for ex in high_quality]):.2f}",
                        f"vs average {np.mean(quality_scores):.2f}"
                    ],
                    timestamp=time.time()
                ))
        
        # Failure pattern analysis
        if failed_executions and len(failed_executions) > len(successful_executions) * 0.3:
            decisions.append(AIDecision(
                decision_type=DecisionType.WORKFLOW_MODIFICATION,
                confidence=0.9,
                recommendation="High failure rate detected - review workflow",
                parameters={},
                reasoning=[
                    f"Failure rate: {len(failed_executions) / len(relevant_executions) * 100:.1f}%",
                    "Consider adding error recovery steps"
                ],
                timestamp=time.time()
            ))
        
        return decisions
    
    def _analyze_parameter_patterns(self, executions: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze parameter patterns in execution history."""
        if not executions:
            return {}
        
        # Extract common parameters
        all_params = {}
        for ex in executions:
            for key, value in ex['parameters'].items():
                if key not in all_params:
                    all_params[key] = []
                all_params[key].append(value)
        
        # Calculate optimal values
        optimal_params = {}
        for key, values in all_params.items():
            if isinstance(values[0], (int, float)):
                # Numeric parameters - use median
                optimal_params[key] = float(np.median(values))
            elif isinstance(values[0], bool):
                # Boolean parameters - use mode
                optimal_params[key] = max(set(values), key=values.count)
            elif isinstance(values[0], str):
                # String parameters - use mode
                optimal_params[key] = max(set(values), key=values.count)
        
        return optimal_params

class IntelligentController:
    """
    Main AI/ML controller for PhotoRobot.
    
    Coordinates various AI components to provide intelligent
    automation and decision making.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize intelligent controller."""
        self.logger = logging.getLogger(f"{__name__}.IntelligentController")
        self.config = config or {}
        
        # Initialize AI components
        self.quality_classifier = QualityClassifier()
        self.anomaly_detector = AnomalyDetector()
        self.workflow_optimizer = WorkflowOptimizer()
        
        # Decision thresholds
        self.confidence_threshold = self.config.get('confidence_threshold', 0.7)
        self.anomaly_threshold = self.config.get('anomaly_threshold', 0.8)
        
        # Learning configuration
        self.learning_enabled = self.config.get('learning_enabled', True)
        self.auto_optimization = self.config.get('auto_optimization', False)
    
    async def analyze_capture_quality(
        self,
        image_data: bytes,
        context: Optional[Dict[str, Any]] = None
    ) -> IntelligenceResult:
        """Analyze capture quality using AI."""
        start_time = time.time()
        decisions = []
        
        try:
            # Quality classification
            is_good, confidence = self.quality_classifier.predict(image_data)
            
            if confidence > self.confidence_threshold:
                if not is_good:
                    decisions.append(AIDecision(
                        decision_type=DecisionType.CAPTURE_RETRY,
                        confidence=confidence,
                        recommendation="Retake image - quality below threshold",
                        parameters={'retry_with_adjustments': True},
                        reasoning=[
                            f"Quality classifier confidence: {confidence:.2f}",
                            "Image quality predicted as poor"
                        ],
                        timestamp=time.time()
                    ))
                else:
                    decisions.append(AIDecision(
                        decision_type=DecisionType.QUALITY_APPROVAL,
                        confidence=confidence,
                        recommendation="Image quality approved",
                        parameters={'approved': True},
                        reasoning=[
                            f"Quality classifier confidence: {confidence:.2f}",
                            "Image quality predicted as good"
                        ],
                        timestamp=time.time()
                    ))
            
            analysis_time = (time.time() - start_time) * 1000
            
            return IntelligenceResult(
                success=True,
                decisions=decisions,
                analysis_time_ms=analysis_time,
                model_version="1.0",
                metadata={
                    'quality_prediction': is_good,
                    'confidence': confidence,
                    'context': context
                }
            )
            
        except Exception as e:
            analysis_time = (time.time() - start_time) * 1000
            self.logger.error(f"Quality analysis failed: {e}")
            
            return IntelligenceResult(
                success=False,
                decisions=[],
                analysis_time_ms=analysis_time,
                model_version="1.0",
                error_message=str(e)
            )
    
    async def monitor_system_health(
        self,
        system_data: Dict[str, Any]
    ) -> IntelligenceResult:
        """Monitor system health for anomalies."""
        start_time = time.time()
        decisions = []
        
        try:
            # Update anomaly detector
            self.anomaly_detector.update(system_data)
            
            # Check for anomalies
            is_anomaly, anomaly_score = self.anomaly_detector.detect_anomaly(system_data)
            
            if is_anomaly and anomaly_score > self.anomaly_threshold:
                decisions.append(AIDecision(
                    decision_type=DecisionType.MAINTENANCE_ALERT,
                    confidence=anomaly_score,
                    recommendation="System anomaly detected - check equipment",
                    parameters={'anomaly_score': anomaly_score},
                    reasoning=[
                        f"Anomaly score: {anomaly_score:.2f}",
                        "System behavior deviates from normal patterns"
                    ],
                    timestamp=time.time()
                ))
            
            analysis_time = (time.time() - start_time) * 1000
            
            return IntelligenceResult(
                success=True,
                decisions=decisions,
                analysis_time_ms=analysis_time,
                model_version="1.0",
                metadata={
                    'anomaly_detected': is_anomaly,
                    'anomaly_score': anomaly_score,
                    'system_data': system_data
                }
            )
            
        except Exception as e:
            analysis_time = (time.time() - start_time) * 1000
            self.logger.error(f"Health monitoring failed: {e}")
            
            return IntelligenceResult(
                success=False,
                decisions=[],
                analysis_time_ms=analysis_time,
                model_version="1.0",
                error_message=str(e)
            )
    
    async def optimize_workflow(
        self,
        workflow_id: str,
        current_parameters: Dict[str, Any],
        execution_history: Optional[List[Dict[str, Any]]] = None
    ) -> IntelligenceResult:
        """Provide workflow optimization suggestions."""
        start_time = time.time()
        
        try:
            # Add execution history if provided
            if execution_history:
                for record in execution_history:
                    self.workflow_optimizer.record_execution(**record)
            
            # Get optimization suggestions
            decisions = self.workflow_optimizer.suggest_optimization(
                workflow_id, current_parameters
            )
            
            analysis_time = (time.time() - start_time) * 1000
            
            return IntelligenceResult(
                success=True,
                decisions=decisions,
                analysis_time_ms=analysis_time,
                model_version="1.0",
                metadata={
                    'workflow_id': workflow_id,
                    'current_parameters': current_parameters,
                    'optimization_count': len(decisions)
                }
            )
            
        except Exception as e:
            analysis_time = (time.time() - start_time) * 1000
            self.logger.error(f"Workflow optimization failed: {e}")
            
            return IntelligenceResult(
                success=False,
                decisions=[],
                analysis_time_ms=analysis_time,
                model_version="1.0",
                error_message=str(e)
            )
    
    def train_quality_classifier(
        self,
        training_data: List[Tuple[bytes, bool]]
    ) -> bool:
        """Train the quality classifier with labeled data."""
        if not self.learning_enabled:
            self.logger.warning("Learning is disabled")
            return False
        
        return self.quality_classifier.train(training_data)
    
    def save_models(self, base_path: str) -> bool:
        """Save all trained models."""
        try:
            base_dir = Path(base_path)
            base_dir.mkdir(exist_ok=True)
            
            # Save quality classifier
            quality_path = base_dir / "quality_classifier.pkl"
            self.quality_classifier.save_model(str(quality_path))
            
            # Save other model states
            state_file = base_dir / "ai_state.json"
            state = {
                'config': self.config,
                'execution_history': self.workflow_optimizer.execution_history[-100:],  # Last 100
                'anomaly_history': self.anomaly_detector.feature_history[-100:] if HAS_NUMPY else [],
                'version': '1.0',
                'timestamp': time.time()
            }
            
            with open(state_file, 'w') as f:
                json.dump(state, f, indent=2, default=lambda x: x.tolist() if hasattr(x, 'tolist') else str(x))
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to save models: {e}")
            return False

# Convenience functions
async def analyze_image_quality(
    image_data: bytes,
    config: Optional[Dict[str, Any]] = None
) -> IntelligenceResult:
    """Analyze image quality using AI."""
    controller = IntelligentController(config)
    return await controller.analyze_capture_quality(image_data)

async def monitor_system(
    system_data: Dict[str, Any],
    config: Optional[Dict[str, Any]] = None
) -> IntelligenceResult:
    """Monitor system health for anomalies."""
    controller = IntelligentController(config)
    return await controller.monitor_system_health(system_data)

def create_quality_training_data(
    image_paths: List[str],
    quality_labels: List[bool]
) -> List[Tuple[bytes, bool]]:
    """Helper to create training data from image files."""
    training_data = []
    
    for path, label in zip(image_paths, quality_labels):
        try:
            with open(path, 'rb') as f:
                image_data = f.read()
            training_data.append((image_data, label))
        except Exception as e:
            logger.error(f"Failed to load training image {path}: {e}")
    
    return training_data 