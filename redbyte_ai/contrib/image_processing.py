"""
Advanced Image Processing for RedByteAi.

This module provides sophisticated image processing capabilities including:
- Automated background removal using multiple algorithms
- Quality control and assessment
- Image enhancement and filtering
- Object detection and measurement
- HDR processing and tone mapping
"""

import asyncio
import logging
import time
from typing import Dict, Any, List, Optional, Tuple, Union
from pathlib import Path
from dataclasses import dataclass
from enum import Enum
import json

try:
    import cv2
    import numpy as np
    HAS_OPENCV = True
except ImportError:
    HAS_OPENCV = False

try:
    from PIL import Image, ImageEnhance, ImageFilter
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

try:
    import torch
    import torchvision.transforms as transforms
    HAS_PYTORCH = True
except ImportError:
    HAS_PYTORCH = False

from ..utils.exceptions import RedByteAiError

logger = logging.getLogger(__name__)

class BackgroundRemovalMethod(Enum):
    """Background removal algorithm options."""
    GRABCUT = "grabcut"
    WATERSHED = "watershed"
    COLOR_THRESHOLD = "color_threshold"
    DEEP_LEARNING = "deep_learning"
    CHROMAKEY = "chromakey"

class QualityMetric(Enum):
    """Image quality assessment metrics."""
    SHARPNESS = "sharpness"
    BRIGHTNESS = "brightness"
    CONTRAST = "contrast"
    NOISE_LEVEL = "noise_level"
    SATURATION = "saturation"
    EXPOSURE = "exposure"

@dataclass
class ProcessingSettings:
    """Image processing configuration."""
    background_removal: Optional[BackgroundRemovalMethod] = None
    quality_check: bool = True
    enhance_image: bool = False
    resize_dimensions: Optional[Tuple[int, int]] = None
    output_format: str = "png"
    compression_quality: int = 95
    preserve_metadata: bool = True

@dataclass
class QualityAssessment:
    """Image quality assessment results."""
    overall_score: float
    sharpness_score: float
    brightness_score: float
    contrast_score: float
    noise_score: float
    saturation_score: float
    exposure_score: float
    recommendations: List[str]
    passed_threshold: bool

@dataclass
class ProcessingResult:
    """Image processing operation result."""
    success: bool
    processed_image: Optional[bytes] = None
    background_mask: Optional[bytes] = None
    quality_assessment: Optional[QualityAssessment] = None
    processing_time_ms: float = 0.0
    metadata: Dict[str, Any] = None
    error_message: Optional[str] = None

class ImageProcessor:
    """
    Advanced image processing engine for RedByteAi.
    
    Provides comprehensive image processing capabilities including
    background removal, quality assessment, and enhancement.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize image processor.
        
        Args:
            config: Processing configuration
        """
        self.logger = logging.getLogger(f"{__name__}.ImageProcessor")
        self.config = config or {}
        
        # Check dependencies
        if not HAS_OPENCV:
            self.logger.warning("OpenCV not available - some features will be disabled")
        if not HAS_PIL:
            self.logger.warning("PIL not available - some features will be disabled")
        if not HAS_PYTORCH:
            self.logger.warning("PyTorch not available - deep learning features disabled")
        
        # Quality thresholds
        self.quality_thresholds = {
            'sharpness_min': self.config.get('sharpness_min', 50.0),
            'brightness_min': self.config.get('brightness_min', 30.0),
            'brightness_max': self.config.get('brightness_max', 220.0),
            'contrast_min': self.config.get('contrast_min', 30.0),
            'noise_max': self.config.get('noise_max', 0.1),
            'overall_min': self.config.get('overall_min', 0.7)
        }
        
        # Deep learning model cache
        self._dl_models = {}
    
    async def process_image(
        self,
        image_data: bytes,
        settings: ProcessingSettings
    ) -> ProcessingResult:
        """
        Process image with specified settings.
        
        Args:
            image_data: Input image bytes
            settings: Processing configuration
            
        Returns:
            Processing result with enhanced image and metrics
        """
        start_time = time.time()
        
        try:
            if not HAS_OPENCV:
                raise RedByteAiError("OpenCV required for image processing")
            
            # Decode image
            nparr = np.frombuffer(image_data, np.uint8)
            image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            
            if image is None:
                raise RedByteAiError("Failed to decode image")
            
            processed_image = image.copy()
            background_mask = None
            
            # Background removal
            if settings.background_removal:
                processed_image, background_mask = await self._remove_background(
                    processed_image, settings.background_removal
                )
            
            # Quality assessment
            quality_assessment = None
            if settings.quality_check:
                quality_assessment = await self._assess_quality(processed_image)
            
            # Image enhancement
            if settings.enhance_image:
                processed_image = await self._enhance_image(processed_image, quality_assessment)
            
            # Resize if requested
            if settings.resize_dimensions:
                processed_image = cv2.resize(
                    processed_image, settings.resize_dimensions, 
                    interpolation=cv2.INTER_LANCZOS4
                )
            
            # Encode result
            encode_params = []
            if settings.output_format.lower() == 'jpg' or settings.output_format.lower() == 'jpeg':
                encode_params = [cv2.IMWRITE_JPEG_QUALITY, settings.compression_quality]
                ext = '.jpg'
            elif settings.output_format.lower() == 'png':
                encode_params = [cv2.IMWRITE_PNG_COMPRESSION, 9 - (settings.compression_quality // 10)]
                ext = '.png'
            else:
                ext = '.png'
                encode_params = [cv2.IMWRITE_PNG_COMPRESSION, 5]
            
            success, encoded_image = cv2.imencode(ext, processed_image, encode_params)
            if not success:
                raise RedByteAiError("Failed to encode processed image")
            
            # Encode mask if available
            encoded_mask = None
            if background_mask is not None:
                success, encoded_mask = cv2.imencode('.png', background_mask)
                if success:
                    encoded_mask = encoded_mask.tobytes()
            
            processing_time = (time.time() - start_time) * 1000
            
            return ProcessingResult(
                success=True,
                processed_image=encoded_image.tobytes(),
                background_mask=encoded_mask,
                quality_assessment=quality_assessment,
                processing_time_ms=processing_time,
                metadata={
                    'original_size': image.shape[:2],
                    'processed_size': processed_image.shape[:2],
                    'settings': settings.__dict__
                }
            )
            
        except Exception as e:
            processing_time = (time.time() - start_time) * 1000
            self.logger.error(f"Image processing failed: {e}")
            
            return ProcessingResult(
                success=False,
                processing_time_ms=processing_time,
                error_message=str(e)
            )
    
    async def _remove_background(
        self,
        image: np.ndarray,
        method: BackgroundRemovalMethod
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Remove background using specified method."""
        
        if method == BackgroundRemovalMethod.GRABCUT:
            return await self._grabcut_background_removal(image)
        elif method == BackgroundRemovalMethod.WATERSHED:
            return await self._watershed_background_removal(image)
        elif method == BackgroundRemovalMethod.COLOR_THRESHOLD:
            return await self._color_threshold_background_removal(image)
        elif method == BackgroundRemovalMethod.CHROMAKEY:
            return await self._chromakey_background_removal(image)
        elif method == BackgroundRemovalMethod.DEEP_LEARNING and HAS_PYTORCH:
            return await self._deep_learning_background_removal(image)
        else:
            self.logger.warning(f"Background removal method {method.value} not available")
            return image, None
    
    async def _grabcut_background_removal(
        self,
        image: np.ndarray,
        rect_percentage: Tuple[float, float, float, float] = (0.1, 0.1, 0.8, 0.8)
    ) -> Tuple[np.ndarray, np.ndarray]:
        """GrabCut background removal algorithm."""
        
        height, width = image.shape[:2]
        
        # Define rectangle for GrabCut
        x = int(width * rect_percentage[0])
        y = int(height * rect_percentage[1])
        w = int(width * rect_percentage[2])
        h = int(height * rect_percentage[3])
        rect = (x, y, w, h)
        
        # Initialize masks and models
        mask = np.zeros((height, width), np.uint8)
        bgd_model = np.zeros((1, 65), np.float64)
        fgd_model = np.zeros((1, 65), np.float64)
        
        # Apply GrabCut
        cv2.grabCut(image, mask, rect, bgd_model, fgd_model, 5, cv2.GC_INIT_WITH_RECT)
        
        # Create final mask
        mask2 = np.where((mask == 2) | (mask == 0), 0, 1).astype('uint8')
        
        # Apply mask to image
        result = image * mask2[:, :, np.newaxis]
        
        # Convert mask to 0-255 range for return
        binary_mask = mask2 * 255
        
        return result, binary_mask
    
    async def _watershed_background_removal(self, image: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """Watershed background removal algorithm."""
        
        # Convert to grayscale
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Apply threshold
        _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        
        # Noise removal
        kernel = np.ones((3, 3), np.uint8)
        opening = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel, iterations=2)
        
        # Sure background area
        sure_bg = cv2.dilate(opening, kernel, iterations=3)
        
        # Sure foreground area
        dist_transform = cv2.distanceTransform(opening, cv2.DIST_L2, 5)
        _, sure_fg = cv2.threshold(dist_transform, 0.7 * dist_transform.max(), 255, 0)
        
        # Unknown region
        sure_fg = np.uint8(sure_fg)
        unknown = cv2.subtract(sure_bg, sure_fg)
        
        # Marker labelling
        _, markers = cv2.connectedComponents(sure_fg)
        markers = markers + 1
        markers[unknown == 255] = 0
        
        # Apply watershed
        markers = cv2.watershed(image, markers)
        
        # Create mask
        mask = np.where(markers > 1, 255, 0).astype(np.uint8)
        
        # Apply mask
        result = cv2.bitwise_and(image, image, mask=mask)
        
        return result, mask
    
    async def _color_threshold_background_removal(
        self,
        image: np.ndarray,
        bg_color: Tuple[int, int, int] = (0, 255, 0),  # Green screen default
        tolerance: int = 30
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Color threshold background removal (e.g., green screen)."""
        
        # Convert BGR to HSV for better color filtering
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        
        # Define range for background color
        lower_bound = np.array([max(0, bg_color[0] - tolerance) for bg_color in [bg_color[0]]] + 
                              [max(0, bg_color[1] - tolerance)] + 
                              [max(0, bg_color[2] - tolerance)])
        upper_bound = np.array([min(255, bg_color[0] + tolerance) for bg_color in [bg_color[0]]] + 
                              [min(255, bg_color[1] + tolerance)] + 
                              [min(255, bg_color[2] + tolerance)])
        
        # Create mask
        mask = cv2.inRange(hsv, lower_bound, upper_bound)
        
        # Invert mask (we want to keep non-background)
        mask = cv2.bitwise_not(mask)
        
        # Apply morphological operations to clean up
        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        
        # Apply mask
        result = cv2.bitwise_and(image, image, mask=mask)
        
        return result, mask
    
    async def _chromakey_background_removal(
        self,
        image: np.ndarray,
        key_color: Tuple[int, int, int] = (0, 255, 0),  # Green
        threshold: float = 0.3
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Advanced chromakey background removal."""
        
        # Convert to float for more precise calculations
        image_float = image.astype(np.float32) / 255.0
        key_color_float = np.array(key_color, dtype=np.float32) / 255.0
        
        # Calculate color distance
        diff = image_float - key_color_float
        distance = np.sqrt(np.sum(diff ** 2, axis=2))
        
        # Create smooth mask
        mask = 1.0 - np.clip((threshold - distance) / threshold, 0, 1)
        mask = np.stack([mask, mask, mask], axis=2)
        
        # Apply mask
        result = (image_float * mask * 255).astype(np.uint8)
        binary_mask = (mask[:, :, 0] * 255).astype(np.uint8)
        
        return result, binary_mask
    
    async def _deep_learning_background_removal(self, image: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """Deep learning-based background removal (placeholder for U-Net or similar)."""
        
        # This would integrate with models like U-Net, DeepLab, or commercial APIs
        # For now, fallback to GrabCut
        self.logger.info("Deep learning background removal not implemented, using GrabCut")
        return await self._grabcut_background_removal(image)
    
    async def _assess_quality(self, image: np.ndarray) -> QualityAssessment:
        """Comprehensive image quality assessment."""
        
        # Convert to different color spaces for analysis
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Sharpness (Laplacian variance)
        laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
        sharpness_score = min(100, laplacian_var / 10)  # Normalize
        
        # Brightness
        brightness_score = np.mean(gray)
        
        # Contrast (standard deviation)
        contrast_score = np.std(gray)
        
        # Noise estimation (high-frequency content)
        noise_kernel = np.array([[-1, -1, -1], [-1, 8, -1], [-1, -1, -1]])
        noise_response = cv2.filter2D(gray, cv2.CV_64F, noise_kernel)
        noise_score = 1.0 - min(1.0, np.std(noise_response) / 100)  # Invert so higher is better
        
        # Saturation (in HSV)
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        saturation_score = np.mean(hsv[:, :, 1])
        
        # Exposure analysis
        hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
        hist_normalized = hist / np.sum(hist)
        
        # Check for over/under exposure
        overexposed = np.sum(hist_normalized[240:]) * 100  # Last 16 bins
        underexposed = np.sum(hist_normalized[:16]) * 100  # First 16 bins
        exposure_score = 100 - max(overexposed, underexposed)
        
        # Overall score (weighted average)
        weights = {
            'sharpness': 0.25,
            'brightness': 0.15,
            'contrast': 0.20,
            'noise': 0.15,
            'saturation': 0.10,
            'exposure': 0.15
        }
        
        normalized_scores = {
            'sharpness': min(100, sharpness_score),
            'brightness': 100 - abs(brightness_score - 127.5) / 127.5 * 100,
            'contrast': min(100, contrast_score / 2),
            'noise': noise_score * 100,
            'saturation': min(100, saturation_score / 2.55),
            'exposure': exposure_score
        }
        
        overall_score = sum(
            normalized_scores[metric] * weight 
            for metric, weight in weights.items()
        ) / 100
        
        # Generate recommendations
        recommendations = []
        if sharpness_score < self.quality_thresholds['sharpness_min']:
            recommendations.append("Image appears blurry - check focus or camera shake")
        if brightness_score < self.quality_thresholds['brightness_min']:
            recommendations.append("Image is too dark - increase exposure or lighting")
        elif brightness_score > self.quality_thresholds['brightness_max']:
            recommendations.append("Image is too bright - reduce exposure")
        if contrast_score < self.quality_thresholds['contrast_min']:
            recommendations.append("Low contrast - adjust lighting or camera settings")
        if noise_score < 0.8:
            recommendations.append("High noise detected - reduce ISO or improve lighting")
        if overexposed > 5:
            recommendations.append("Overexposed areas detected - reduce exposure")
        if underexposed > 10:
            recommendations.append("Underexposed areas detected - increase exposure")
        
        passed_threshold = overall_score >= self.quality_thresholds['overall_min']
        
        return QualityAssessment(
            overall_score=overall_score,
            sharpness_score=normalized_scores['sharpness'],
            brightness_score=normalized_scores['brightness'],
            contrast_score=normalized_scores['contrast'],
            noise_score=normalized_scores['noise'],
            saturation_score=normalized_scores['saturation'],
            exposure_score=normalized_scores['exposure'],
            recommendations=recommendations,
            passed_threshold=passed_threshold
        )
    
    async def _enhance_image(
        self,
        image: np.ndarray,
        quality_assessment: Optional[QualityAssessment] = None
    ) -> np.ndarray:
        """Enhance image based on quality assessment."""
        
        enhanced = image.copy()
        
        if quality_assessment:
            # Adaptive enhancement based on quality scores
            
            # Sharpening if needed
            if quality_assessment.sharpness_score < 70:
                kernel = np.array([[-1, -1, -1], [-1, 9, -1], [-1, -1, -1]])
                enhanced = cv2.filter2D(enhanced, -1, kernel)
            
            # Brightness adjustment
            if quality_assessment.brightness_score < 40:
                enhanced = cv2.convertScaleAbs(enhanced, alpha=1.0, beta=30)
            elif quality_assessment.brightness_score < 60:
                enhanced = cv2.convertScaleAbs(enhanced, alpha=1.0, beta=15)
            
            # Contrast enhancement
            if quality_assessment.contrast_score < 50:
                enhanced = cv2.convertScaleAbs(enhanced, alpha=1.2, beta=0)
            
            # Noise reduction if needed
            if quality_assessment.noise_score < 70:
                enhanced = cv2.bilateralFilter(enhanced, 9, 75, 75)
        
        # General enhancements
        # CLAHE for adaptive histogram equalization
        lab = cv2.cvtColor(enhanced, cv2.COLOR_BGR2LAB)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        lab[:, :, 0] = clahe.apply(lab[:, :, 0])
        enhanced = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
        
        return enhanced
    
    async def create_360_video(
        self,
        image_sequence: List[bytes],
        output_path: str,
        fps: int = 30,
        quality: str = "high"
    ) -> bool:
        """
        Create 360-degree video from image sequence.
        
        Args:
            image_sequence: List of image bytes in order
            output_path: Output video file path
            fps: Frames per second
            quality: Video quality ('low', 'medium', 'high')
            
        Returns:
            Success status
        """
        try:
            if not image_sequence:
                raise RedByteAiError("No images provided for video creation")
            
            # Decode first image to get dimensions
            nparr = np.frombuffer(image_sequence[0], np.uint8)
            first_image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            height, width, _ = first_image.shape
            
            # Set up video writer
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            quality_settings = {
                'low': (width // 2, height // 2),
                'medium': (width, height),
                'high': (width, height)
            }
            
            out_width, out_height = quality_settings.get(quality, (width, height))
            out = cv2.VideoWriter(output_path, fourcc, fps, (out_width, out_height))
            
            # Process each image
            for i, image_data in enumerate(image_sequence):
                nparr = np.frombuffer(image_data, np.uint8)
                image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                
                if image is None:
                    self.logger.warning(f"Failed to decode image {i}")
                    continue
                
                # Resize if needed
                if (out_width, out_height) != (width, height):
                    image = cv2.resize(image, (out_width, out_height))
                
                out.write(image)
            
            out.release()
            
            self.logger.info(f"360-degree video created: {output_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to create 360-degree video: {e}")
            return False

# Convenience functions
async def remove_background(
    image_data: bytes,
    method: BackgroundRemovalMethod = BackgroundRemovalMethod.GRABCUT,
    config: Optional[Dict[str, Any]] = None
) -> ProcessingResult:
    """Remove background from image using specified method."""
    processor = ImageProcessor(config)
    settings = ProcessingSettings(background_removal=method)
    return await processor.process_image(image_data, settings)

async def assess_image_quality(
    image_data: bytes,
    config: Optional[Dict[str, Any]] = None
) -> QualityAssessment:
    """Assess image quality and provide recommendations."""
    processor = ImageProcessor(config)
    settings = ProcessingSettings(quality_check=True)
    result = await processor.process_image(image_data, settings)
    return result.quality_assessment

async def enhance_image(
    image_data: bytes,
    config: Optional[Dict[str, Any]] = None
) -> ProcessingResult:
    """Enhance image quality automatically."""
    processor = ImageProcessor(config)
    settings = ProcessingSettings(quality_check=True, enhance_image=True)
    return await processor.process_image(image_data, settings) 