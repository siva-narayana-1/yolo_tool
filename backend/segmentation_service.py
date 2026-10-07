import cv2
import numpy as np
import os
from typing import Tuple, List, Optional, Dict
from dataclasses import dataclass
import asyncio
from queue import Queue
from threading import Lock
import uuid

try:
    from ultralytics import SAM
    SAM_AVAILABLE = True
except ImportError:
    SAM_AVAILABLE = False
    print("Warning: ultralytics not installed. SAM inference will fail.")


@dataclass
class SegmentationResult:
    polygon: List[List[float]]
    confidence: float
    mask_area: float


class SAMModelCache:
    """Global SAM model cache with thread-safe access"""
    _instance = None
    _lock = Lock()

    def __init__(self):
        self.models: Dict[str, SAM] = {}  # variant -> model
        self.lock = Lock()

    @staticmethod
    def get_instance():
        if SAMModelCache._instance is None:
            with SAMModelCache._lock:
                if SAMModelCache._instance is None:
                    SAMModelCache._instance = SAMModelCache()
        return SAMModelCache._instance

    def get_model(self, variant: str = "large"):
        """Get or load SAM2 model by variant"""
        with self.lock:
            if variant not in self.models:
                if not SAM_AVAILABLE:
                    raise RuntimeError("ultralytics not installed")

                model_map = {
                    "large": "sam2_l.pt",
                    "base": "sam2_b.pt",
                    "small": "sam2_s.pt",
                }
                model_name = model_map.get(variant, "sam2_l.pt")

                print(f"Loading SAM2 {variant} model: {model_name}")
                self.models[variant] = SAM(model_name)

            return self.models[variant]

    def clear(self):
        """Clear all cached models"""
        with self.lock:
            self.models.clear()


class ImagePreprocessor:
    """Handle image preprocessing and optimization"""

    MAX_DIMENSION = 1024  # SAM2 optimal size

    @staticmethod
    def preprocess_image(image_path: str) -> Tuple[np.ndarray, Tuple[int, int], Tuple[float, float]]:
        """
        Load and preprocess image for SAM2.
        Returns: (preprocessed_image, original_shape, scale_factors)
        """
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Failed to read image: {image_path}")

        original_h, original_w = img.shape[:2]

        # Resize if too large (maintains aspect ratio)
        if max(original_h, original_w) > ImagePreprocessor.MAX_DIMENSION:
            scale = ImagePreprocessor.MAX_DIMENSION / max(original_h, original_w)
            new_w = int(original_w * scale)
            new_h = int(original_h * scale)
            img = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_LINEAR)

        scale_w = img.shape[1] / original_w
        scale_h = img.shape[0] / original_h

        return img, (original_h, original_w), (scale_w, scale_h)

    @staticmethod
    def scale_points(points: List[List[float]], scale_factors: Tuple[float, float]) -> List[List[float]]:
        """Scale normalized points to preprocessed image coordinates"""
        scale_w, scale_h = scale_factors
        return [[p[0] * scale_w, p[1] * scale_h] for p in points]

    @staticmethod
    def scale_bbox(bbox: List[float], original_shape: Tuple[int, int],
                   scale_factors: Tuple[float, float]) -> List[float]:
        """Scale bounding box to preprocessed image coordinates"""
        orig_h, orig_w = original_shape
        scale_w, scale_h = scale_factors

        return [
            bbox[0] * orig_w * scale_w,
            bbox[1] * orig_h * scale_h,
            bbox[2] * orig_w * scale_w,
            bbox[3] * orig_h * scale_h
        ]


class MaskProcessor:
    """Handle mask post-processing and refinement"""

    @staticmethod
    def process_masks(results, original_shape: Tuple[int, int],
                     scale_factors: Tuple[float, float],
                     aggressive_smooth: bool = False) -> List[SegmentationResult]:
        """
        Process SAM2 results and return ranked segmentation results.
        Returns list of SegmentationResult ordered by confidence.

        Args:
            aggressive_smooth: Enable extra smoothing for fuzzy boundaries (water, shadows)
        """
        if not results or not results[0].masks:
            return []

        orig_h, orig_w = original_shape
        scale_w, scale_h = scale_factors

        processed = []

        for i, mask in enumerate(results[0].masks):
            try:
                # Get mask contour
                mask_array = mask.data.cpu().numpy().astype(np.uint8)[0] * 255

                # Fill small holes and smooth (more aggressive if needed)
                mask_array = MaskProcessor._clean_mask(mask_array, aggressive=aggressive_smooth)

                # Get contours
                contours, _ = cv2.findContours(mask_array, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

                if not contours:
                    continue

                # Get largest contour
                largest_contour = max(contours, key=cv2.contourArea)

                # Ultra-aggressive polygon simplification for professional smooth outlines
                contour_length = cv2.arcLength(largest_contour, True)

                # Two-pass aggressive simplification
                epsilon1 = 0.006 * contour_length  # First: aggressive reduction
                simplified = cv2.approxPolyDP(largest_contour, epsilon1, True)

                # Second pass: even more aggressive for fuzzy boundaries
                epsilon2 = max(0.010 * contour_length, 3.0)
                simplified = cv2.approxPolyDP(simplified, epsilon2, True)

                # Ensure valid polygon
                if len(simplified) < 3:
                    # If too aggressive, use moderate epsilon
                    epsilon_moderate = 0.003 * contour_length
                    simplified = cv2.approxPolyDP(largest_contour, epsilon_moderate, True)
                    if len(simplified) < 3:
                        continue

                # Convert to pixel coordinates (undo preprocessing scale)
                polygon_pixels = simplified.reshape(-1, 2)
                polygon_pixels[:, 0] = polygon_pixels[:, 0] / scale_w
                polygon_pixels[:, 1] = polygon_pixels[:, 1] / scale_h

                # Normalize to [0, 1]
                normalized_poly = [
                    [float(pt[0] / orig_w), float(pt[1] / orig_h)]
                    for pt in polygon_pixels
                ]

                # Calculate confidence (mask area ratio + contour smoothness)
                mask_area = cv2.contourArea(largest_contour)
                total_area = mask_array.shape[0] * mask_array.shape[1]
                area_ratio = mask_area / total_area if total_area > 0 else 0

                # Confidence combines area coverage and contour integrity
                confidence = min(1.0, area_ratio * 1.5)

                processed.append(SegmentationResult(
                    polygon=normalized_poly,
                    confidence=confidence,
                    mask_area=mask_area
                ))
            except Exception as e:
                print(f"Error processing mask {i}: {e}")
                continue

        # Sort by confidence (descending)
        processed.sort(key=lambda x: x.confidence, reverse=True)
        return processed

    @staticmethod
    def _clean_mask(mask: np.ndarray, aggressive: bool = False) -> np.ndarray:
        """Ultra-aggressive professional-grade mask cleaning"""
        # Priority: Quality over speed - always use aggressive cleaning

        # Step 1: Remove small noise first
        kernel_denoise = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel_denoise, iterations=2)

        # Step 2: Comprehensive hole filling
        kernel_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel_close, iterations=4)

        # Step 3: Binary thresholding to remove artifacts
        _, mask = cv2.threshold(mask.astype(np.uint8), 128, 255, cv2.THRESH_BINARY)

        # Step 4: Heavy bilateral filtering (edge-preserving blur)
        if mask.max() > 0:
            mask = cv2.bilateralFilter(mask.astype(np.uint8), 17, 200, 200)

        # Step 5: Strong Gaussian blur for smoothness
        mask = cv2.GaussianBlur(mask, (13, 13), 2.0)

        # Step 6: Median filtering removes outliers
        mask = cv2.medianBlur(mask, 9)

        # Step 7: Threshold again for clean binary
        _, mask = cv2.threshold(mask, 120, 255, cv2.THRESH_BINARY)

        # Step 8: Dilate to strengthen weak areas
        kernel_dilate = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        mask = cv2.dilate(mask, kernel_dilate, iterations=1)

        # Step 9: Final aggressive close
        kernel_final = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel_final, iterations=2)

        # Step 10: Contour-based refinement - extract largest contour only
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            mask.fill(0)
            largest = max(contours, key=cv2.contourArea)
            # Draw with anti-aliasing for smooth edges
            cv2.drawContours(mask, [largest], 0, 255, -1, cv2.LINE_AA)

        return mask


class SegmentationQueue:
    """Queue-based inference to handle multi-user requests"""

    def __init__(self, max_concurrent: int = 3):
        self.max_concurrent = max_concurrent
        self.pending_requests: asyncio.Queue = None
        self.active_requests = {}
        self.lock = Lock()

    async def init_queue(self):
        """Initialize async queue"""
        self.pending_requests = asyncio.Queue()

    async def enqueue_request(self, user_id: str, request_id: str) -> str:
        """Add request to queue, return queue position"""
        with self.lock:
            active_count = len(self.active_requests)

        if active_count < self.max_concurrent:
            self.active_requests[request_id] = user_id
            return "processing"
        else:
            await self.pending_requests.put((request_id, user_id))
            return "queued"

    async def dequeue_request(self, request_id: str):
        """Remove request from active"""
        with self.lock:
            self.active_requests.pop(request_id, None)

        # Process next pending
        if not self.pending_requests.empty():
            req_id, user_id = await self.pending_requests.get()
            self.active_requests[req_id] = user_id


class SegmentationService:
    """Main segmentation service with caching and multi-user support"""

    def __init__(self):
        self.model_cache = SAMModelCache.get_instance()
        self.image_preprocessor = ImagePreprocessor()
        self.mask_processor = MaskProcessor()
        self.inference_queue = SegmentationQueue(max_concurrent=3)
        self._init_lock = False

    async def initialize(self):
        """Async initialization"""
        if not self._init_lock:
            await self.inference_queue.init_queue()
            self._init_lock = True

    async def infer_sam(
        self,
        image_path: str,
        points: Optional[List[List[float]]] = None,
        bbox: Optional[List[float]] = None,
        variant: str = "large",
        return_top_k: int = 1,
        user_id: Optional[str] = None,
        smooth_edges: bool = False
    ) -> Dict:
        """
        Run SAM2 inference with optimizations.

        Args:
            image_path: Path to image
            points: List of [x, y] normalized points (0-1)
            bbox: [xmin, ymin, xmax, ymax] normalized bbox
            variant: SAM2 variant - "large", "base", or "small"
            return_top_k: Return top K masks ranked by confidence
            user_id: User ID for multi-user tracking

        Returns:
            Dict with polygons and confidences
        """
        if not SAM_AVAILABLE:
            raise RuntimeError("SAM not available - install ultralytics")

        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found: {image_path}")

        if not points and not bbox:
            raise ValueError("Either points or bbox must be provided")

        # Generate unique request ID for queueing
        request_id = str(uuid.uuid4())
        user_id = user_id or "anonymous"

        # Enqueue and track
        status = await self.inference_queue.enqueue_request(user_id, request_id)

        try:
            # Preprocess image
            img, original_shape, scale_factors = self.image_preprocessor.preprocess_image(image_path)

            # Get or load model
            model = self.model_cache.get_model(variant)

            # Prepare prompts
            pixel_bbox = None
            pixel_points = None
            point_labels = None

            if bbox:
                pixel_bbox = self.image_preprocessor.scale_bbox(bbox, original_shape, scale_factors)

            if points and len(points) > 0:
                # Separate foreground and background points
                pixel_points = []
                point_labels = []
                for p in points:
                    # Denormalize to preprocessed image space
                    px = p[0] * original_shape[1] * scale_factors[0]
                    py = p[1] * original_shape[0] * scale_factors[1]
                    pixel_points.append([px, py])
                    point_labels.append(p[2] if len(p) > 2 else 1)  # 1=foreground, 0=background

            # Run inference with multiple prompts
            if pixel_bbox and pixel_points:
                results = model(
                    image_path,
                    bboxes=[pixel_bbox],
                    points=[pixel_points],
                    labels=[point_labels],
                    verbose=False
                )
            elif pixel_bbox:
                results = model(image_path, bboxes=[pixel_bbox], verbose=False)
            elif pixel_points:
                results = model(image_path, points=[pixel_points], labels=[point_labels], verbose=False)
            else:
                raise ValueError("No valid prompt provided")

            # Process masks
            all_masks = self.mask_processor.process_masks(
                results,
                original_shape,
                scale_factors,
                aggressive_smooth=smooth_edges
            )

            if not all_masks:
                raise ValueError("SAM failed to generate any masks")

            # Return top K results
            top_masks = all_masks[:return_top_k]

            return {
                "status": "success",
                "queue_status": status,
                "request_id": request_id,
                "results": [
                    {
                        "polygon": mask.polygon,
                        "confidence": mask.confidence,
                        "mask_area": mask.mask_area
                    }
                    for mask in top_masks
                ],
                "total_candidates": len(all_masks)
            }

        finally:
            # Dequeue after processing
            await self.inference_queue.dequeue_request(request_id)

    def clear_models(self):
        """Clear cached models to free GPU memory"""
        self.model_cache.clear()

    def get_stats(self) -> Dict:
        """Get service statistics"""
        with self.inference_queue.lock:
            active = len(self.inference_queue.active_requests)
            pending = self.inference_queue.pending_requests.qsize() if self.inference_queue.pending_requests else 0

        return {
            "active_requests": active,
            "pending_requests": pending,
            "cached_models": list(self.model_cache.models.keys())
        }
