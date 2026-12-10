import cv2
import numpy as np
import os
from typing import Tuple, List, Optional, Dict
from dataclasses import dataclass
import asyncio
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
    _instance = None
    _lock = Lock()

    def __init__(self):
        self.models: Dict[str, "SAM"] = {}
        self.lock = Lock()
        # Ultralytics predictors keep per-call state, so one inference per model at a time.
        self.infer_locks: Dict[str, Lock] = {}

    @staticmethod
    def get_instance():
        if SAMModelCache._instance is None:
            with SAMModelCache._lock:
                if SAMModelCache._instance is None:
                    SAMModelCache._instance = SAMModelCache()
        return SAMModelCache._instance

    def get_model(self, variant: str = "large"):
        with self.lock:
            if variant not in self.models:
                if not SAM_AVAILABLE:
                    raise RuntimeError("ultralytics not installed")
                model_map = {"large": "sam2_l.pt", "base": "sam2_b.pt", "small": "sam2_s.pt"}
                model_name = model_map.get(variant, "sam2_l.pt")
                print(f"Loading SAM2 {variant} model: {model_name}")
                self.models[variant] = SAM(model_name)
                self.infer_locks[variant] = Lock()
            return self.models[variant], self.infer_locks[variant]

    def clear(self):
        with self.lock:
            self.models.clear()
            self.infer_locks.clear()


class PromptCropper:
    """Crop around the prompt so small objects get more of SAM's 1024px input resolution."""

    MIN_CROP = 256

    @staticmethod
    def crop_region(bbox_px: Optional[List[float]], points_px: List[List[float]],
                    img_w: int, img_h: int) -> Tuple[int, int, int, int]:
        xs, ys = [], []
        if bbox_px:
            xs += [bbox_px[0], bbox_px[2]]
            ys += [bbox_px[1], bbox_px[3]]
        for p in points_px:
            xs.append(p[0])
            ys.append(p[1])

        x1, x2, y1, y2 = min(xs), max(xs), min(ys), max(ys)
        pad = max(16.0, 0.25 * max(x2 - x1, y2 - y1))
        x1, y1, x2, y2 = x1 - pad, y1 - pad, x2 + pad, y2 + pad

        # Give SAM enough surrounding context for tiny objects.
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        half_w = max((x2 - x1) / 2, PromptCropper.MIN_CROP / 2)
        half_h = max((y2 - y1) / 2, PromptCropper.MIN_CROP / 2)

        cx1 = int(max(0, np.floor(cx - half_w)))
        cy1 = int(max(0, np.floor(cy - half_h)))
        cx2 = int(min(img_w, np.ceil(cx + half_w)))
        cy2 = int(min(img_h, np.ceil(cy + half_h)))
        return cx1, cy1, cx2, cy2


class MaskProcessor:

    @staticmethod
    def process_masks(results, offset: Tuple[int, int], img_w: int, img_h: int,
                      smooth: bool = False) -> List[SegmentationResult]:
        if not results or results[0].masks is None:
            return []

        res = results[0]
        masks = res.masks.data.cpu().numpy()
        scores = None
        if res.boxes is not None and res.boxes.conf is not None and len(res.boxes.conf) == len(masks):
            scores = res.boxes.conf.cpu().numpy()

        ox, oy = offset
        processed = []
        for i, m in enumerate(masks):
            mask = (m > 0.5).astype(np.uint8) * 255
            mask = MaskProcessor._clean_mask(mask, smooth)

            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            if not contours:
                continue
            contour = max(contours, key=cv2.contourArea)
            area = float(cv2.contourArea(contour))
            if area < 4:
                continue

            # Tolerance in pixels: tight for small objects, capped so large edges stay accurate.
            perimeter = cv2.arcLength(contour, True)
            epsilon = min(2.0, max(0.5, 0.002 * perimeter))
            poly = cv2.approxPolyDP(contour, epsilon, True).reshape(-1, 2).astype(np.float64)
            if len(poly) < 3:
                poly = contour.reshape(-1, 2).astype(np.float64)

            poly[:, 0] = (poly[:, 0] + ox) / img_w
            poly[:, 1] = (poly[:, 1] + oy) / img_h
            poly = np.clip(poly, 0.0, 1.0)

            processed.append(SegmentationResult(
                polygon=poly.tolist(),
                confidence=float(scores[i]) if scores is not None else 1.0,
                mask_area=area,
            ))

        processed.sort(key=lambda r: r.confidence, reverse=True)
        return processed

    @staticmethod
    def _clean_mask(mask: np.ndarray, smooth: bool) -> np.ndarray:
        """Light cleanup only: keep the main component, drop pixel specks. SAM's edge is the ground truth."""
        num, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
        if num <= 1:
            return mask
        largest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        mask = np.where(labels == largest, 255, 0).astype(np.uint8)

        if smooth:
            area = stats[largest, cv2.CC_STAT_AREA]
            k = 5 if area > 5000 else 3
            mask = cv2.GaussianBlur(mask, (k, k), 0)
            _, mask = cv2.threshold(mask, 127, 255, cv2.THRESH_BINARY)
        return mask


class SegmentationQueue:

    def __init__(self, max_concurrent: int = 3):
        self.max_concurrent = max_concurrent
        self.pending_requests: asyncio.Queue = None
        self.active_requests = {}
        self.lock = Lock()

    async def init_queue(self):
        self.pending_requests = asyncio.Queue()

    async def enqueue_request(self, user_id: str, request_id: str) -> str:
        with self.lock:
            active_count = len(self.active_requests)
        if active_count < self.max_concurrent:
            self.active_requests[request_id] = user_id
            return "processing"
        await self.pending_requests.put((request_id, user_id))
        return "queued"

    async def dequeue_request(self, request_id: str):
        with self.lock:
            self.active_requests.pop(request_id, None)
        if not self.pending_requests.empty():
            req_id, user_id = await self.pending_requests.get()
            self.active_requests[req_id] = user_id


class SegmentationService:

    def __init__(self):
        self.model_cache = SAMModelCache.get_instance()
        self.mask_processor = MaskProcessor()
        self.inference_queue = SegmentationQueue(max_concurrent=3)
        self._init_lock = False

    async def initialize(self):
        if not self._init_lock:
            await self.inference_queue.init_queue()
            self._init_lock = True

    def _run_inference(self, image_path: str, points: Optional[List[List[float]]],
                       bbox: Optional[List[float]], variant: str, smooth: bool) -> List[SegmentationResult]:
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Failed to read image: {image_path}")
        img_h, img_w = img.shape[:2]

        bbox_px = None
        if bbox:
            bbox_px = [bbox[0] * img_w, bbox[1] * img_h, bbox[2] * img_w, bbox[3] * img_h]

        points_px, labels = [], []
        for p in points or []:
            points_px.append([p[0] * img_w, p[1] * img_h])
            labels.append(int(p[2]) if len(p) > 2 else 1)

        # Point-only prompts need full-image context; box prompts get a zoomed crop.
        if bbox_px:
            cx1, cy1, cx2, cy2 = PromptCropper.crop_region(bbox_px, points_px, img_w, img_h)
        else:
            cx1, cy1, cx2, cy2 = 0, 0, img_w, img_h
        source = np.ascontiguousarray(img[cy1:cy2, cx1:cx2])

        kwargs = {"verbose": False}
        if bbox_px:
            kwargs["bboxes"] = [[bbox_px[0] - cx1, bbox_px[1] - cy1, bbox_px[2] - cx1, bbox_px[3] - cy1]]
        if points_px:
            kwargs["points"] = [[[x - cx1, y - cy1] for x, y in points_px]]
            kwargs["labels"] = [labels]

        model, infer_lock = self.model_cache.get_model(variant)
        with infer_lock:
            results = model(source, **kwargs)

        return self.mask_processor.process_masks(results, (cx1, cy1), img_w, img_h, smooth)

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
        if not SAM_AVAILABLE:
            raise RuntimeError("SAM not available - install ultralytics")
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found: {image_path}")
        if not points and not bbox:
            raise ValueError("Either points or bbox must be provided")

        request_id = str(uuid.uuid4())
        status = await self.inference_queue.enqueue_request(user_id or "anonymous", request_id)
        try:
            # Model inference is blocking; run it off the event loop so other requests keep flowing.
            all_masks = await asyncio.to_thread(
                self._run_inference, image_path, points, bbox, variant, smooth_edges
            )
            if not all_masks:
                raise ValueError("SAM failed to generate any masks")

            return {
                "status": "success",
                "queue_status": status,
                "request_id": request_id,
                "results": [
                    {"polygon": m.polygon, "confidence": m.confidence, "mask_area": m.mask_area}
                    for m in all_masks[:return_top_k]
                ],
                "total_candidates": len(all_masks),
            }
        finally:
            await self.inference_queue.dequeue_request(request_id)

    def clear_models(self):
        self.model_cache.clear()

    def get_stats(self) -> Dict:
        with self.inference_queue.lock:
            active = len(self.inference_queue.active_requests)
        pending = self.inference_queue.pending_requests.qsize() if self.inference_queue.pending_requests else 0
        return {
            "active_requests": active,
            "pending_requests": pending,
            "cached_models": list(self.model_cache.models.keys()),
        }
