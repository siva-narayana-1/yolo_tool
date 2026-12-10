from fastapi import APIRouter, HTTPException, BackgroundTasks, UploadFile, File, Form, Header
from pydantic import BaseModel
from typing import List, Optional, Union
import os
import shutil
import glob
import cv2
import numpy as np
import asyncio
import uuid
from datetime import datetime, timedelta

from segmentation_service import SegmentationService
from label_groups import write_labels, remove_labels, expand_groups

router = APIRouter()

# Global segmentation service
segmentation_service = SegmentationService()

# User session management
class UserSession:
    def __init__(self, user_id: str):
        self.user_id = user_id
        self.created_at = datetime.now()
        self.last_activity = datetime.now()
        self.inferences_count = 0

    def update_activity(self):
        self.last_activity = datetime.now()

class SessionManager:
    def __init__(self, session_timeout_minutes: int = 30):
        self.sessions = {}
        self.session_timeout = timedelta(minutes=session_timeout_minutes)

    def get_or_create_session(self, user_id: Optional[str] = None) -> str:
        """Get existing session or create new one"""
        if user_id is None:
            user_id = str(uuid.uuid4())

        # Cleanup expired sessions
        self._cleanup_expired()

        if user_id not in self.sessions:
            self.sessions[user_id] = UserSession(user_id)

        session = self.sessions[user_id]
        session.update_activity()
        return user_id

    def _cleanup_expired(self):
        """Remove expired sessions"""
        now = datetime.now()
        expired = [
            uid for uid, session in self.sessions.items()
            if now - session.last_activity > self.session_timeout
        ]
        for uid in expired:
            del self.sessions[uid]

    def get_session(self, user_id: str) -> Optional[UserSession]:
        """Get session if exists"""
        return self.sessions.get(user_id)

    def get_stats(self) -> dict:
        """Get session statistics"""
        self._cleanup_expired()
        return {
            "active_sessions": len(self.sessions),
            "sessions": {
                uid: {
                    "created": session.created_at.isoformat(),
                    "last_activity": session.last_activity.isoformat(),
                    "inferences": session.inferences_count
                }
                for uid, session in self.sessions.items()
            }
        }

session_manager = SessionManager(session_timeout_minutes=60)

# Default base directory is the parent directory of backend/
DEFAULT_BASE_DIR = os.path.abspath(os.path.join(os.getcwd(), ".."))
# Remembers the attached dataset folder across backend restarts.
LAST_DATASET_FILE = os.path.join(DEFAULT_BASE_DIR, "backend", ".last_dataset")

class DatasetManager:
    def __init__(self, base_dir: str):
        self.base_dir = os.path.abspath(base_dir)
        self.dataset_dir = os.path.join(self.base_dir, "dataset")
        self.images_dir = os.path.join(self.dataset_dir, "images")
        self.labels_dir = os.path.join(self.dataset_dir, "labels")
        self.models_dir = os.path.join(self.base_dir, "models")
        self._ensure_dirs()

    def _ensure_dirs(self):
        os.makedirs(self.dataset_dir, exist_ok=True)
        os.makedirs(self.images_dir, exist_ok=True)
        os.makedirs(self.labels_dir, exist_ok=True)
        os.makedirs(self.models_dir, exist_ok=True)

    def set_location(self, new_path: str):
        if not new_path or not new_path.strip():
            raise ValueError("Dataset path cannot be empty.")
        
        target_dir = os.path.abspath(os.path.normpath(new_path.strip()))
        if not os.path.exists(target_dir):
            raise ValueError(f"Directory '{target_dir}' does not exist.")
        if not os.path.isdir(target_dir):
            raise ValueError(f"'{target_dir}' is not a directory.")

        self.dataset_dir = target_dir

        # Check if there is an images/ subfolder or if images are in the root of dataset_dir
        sub_images = os.path.join(target_dir, "images")
        sub_labels = os.path.join(target_dir, "labels")

        # Count images in sub_images vs root target_dir
        def count_images_in(path):
            if not os.path.isdir(path):
                return 0
            cnt = 0
            for f in os.listdir(path):
                if f.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp', '.webp')):
                    cnt += 1
            return cnt

        if os.path.isdir(sub_images) and (count_images_in(sub_images) > 0 or not count_images_in(target_dir)):
            self.images_dir = sub_images
        else:
            # If images are in the folder directly
            self.images_dir = target_dir

        if os.path.isdir(sub_labels):
            self.labels_dir = sub_labels
        else:
            # Create labels directory inside target_dir
            labels_path = os.path.join(target_dir, "labels")
            os.makedirs(labels_path, exist_ok=True)
            self.labels_dir = labels_path

        try:
            with open(LAST_DATASET_FILE, "w", encoding="utf-8") as f:
                f.write(target_dir)
        except OSError as e:
            print(f"Could not remember dataset folder: {e}")

    def restore_location(self):
        try:
            with open(LAST_DATASET_FILE, "r", encoding="utf-8") as f:
                self.set_location(f.read())
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as e:
            print(f"Could not reopen last dataset folder: {e}")

    def get_classes_file(self) -> str:
        # Check if classes.txt exists in dataset_dir or in labels_dir or in parent
        candidates = [
            os.path.join(self.dataset_dir, "classes.txt"),
            os.path.join(self.labels_dir, "classes.txt"),
            os.path.join(self.dataset_dir, "notes.json")
        ]
        for c in candidates:
            if os.path.exists(c):
                return c
        return os.path.join(self.dataset_dir, "classes.txt")

    def read_classes(self) -> List[str]:
        classes_file = self.get_classes_file()
        if os.path.exists(classes_file):
            try:
                with open(classes_file, "r", encoding="utf-8") as f:
                    lines = [line.strip() for line in f.readlines() if line.strip()]
                    return lines
            except Exception as e:
                print(f"Failed to read classes.txt: {e}")
        return []

    def save_classes(self, class_names: List[str]):
        classes_file = os.path.join(self.dataset_dir, "classes.txt")
        try:
            with open(classes_file, "w", encoding="utf-8") as f:
                for name in class_names:
                    cleaned = name.strip()
                    if cleaned:
                        f.write(f"{cleaned}\n")
        except Exception as e:
            raise RuntimeError(f"Failed to save classes.txt: {e}")

    def list_images(self):
        images = []
        if os.path.exists(self.images_dir):
            for f in os.listdir(self.images_dir):
                if f.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp', '.webp')):
                    images.append(f)
        
        # Sort naturally or alphabetically
        images.sort()

        annotated = []
        for img in images:
            label_file = os.path.splitext(img)[0] + ".txt"
            if os.path.exists(os.path.join(self.labels_dir, label_file)):
                annotated.append(img)

        return images, annotated

dataset_manager = DatasetManager(DEFAULT_BASE_DIR)
dataset_manager.restore_location()

# Pydantic models
class Point(BaseModel):
    x: float
    y: float
    label: int # 1 for foreground, 0 for background

class InferenceRequestYOLO(BaseModel):
    image_name: str

class InferenceRequestSAM(BaseModel):
    image_name: str
    points: Optional[List[Point]] = None
    bbox: Optional[List[float]] = None # [xmin, ymin, xmax, ymax]
    variant: str = "large"  # "large", "base", or "small"
    return_top_k: int = 1  # Return top K masks ranked by confidence
    user_id: Optional[str] = None  # For multi-user tracking
    smooth_edges: bool = False  # NEW: Enable aggressive edge smoothing for fuzzy boundaries

class SaveLabelRequest(BaseModel):
    image_name: str
    class_id: int
    polygon: List[List[float]] # List of [x, y] coordinates (normalized 0 to 1)

class SaveAllLabelsRequest(BaseModel):
    image_name: str
    polygons: List[dict] # List of {"classId": int, "points": [[x,y],...]}

class LoadModelRequest(BaseModel):
    model_type: str # 'yolo' or 'sam'
    model_name: str

class SetLocationRequest(BaseModel):
    dataset_path: str

class SaveClassesRequest(BaseModel):
    classes: Optional[List[dict]] = None # [{"id": 0, "name": "Plastic", ...}]
    names: Optional[List[str]] = None    # ["Plastic", "Paper", ...]


@router.get("/dataset")
async def get_dataset():
    try:
        images, annotated = dataset_manager.list_images()
        class_names = dataset_manager.read_classes()
        
        return {
            "dataset_path": dataset_manager.dataset_dir,
            "images_path": dataset_manager.images_dir,
            "labels_path": dataset_manager.labels_dir,
            "images": images,
            "annotated": annotated,
            "classes": class_names
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/dataset/set_location")
async def set_dataset_location(req: SetLocationRequest):
    try:
        dataset_manager.set_location(req.dataset_path)
        images, annotated = dataset_manager.list_images()
        class_names = dataset_manager.read_classes()
        return {
            "status": "success",
            "message": f"Dataset attached successfully from {dataset_manager.dataset_dir}",
            "dataset_path": dataset_manager.dataset_dir,
            "images_path": dataset_manager.images_dir,
            "labels_path": dataset_manager.labels_dir,
            "images": images,
            "annotated": annotated,
            "classes": class_names
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

def _run_tkinter_browse(initial_dir: str):
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        selected_dir = filedialog.askdirectory(
            initialdir=initial_dir if os.path.exists(initial_dir) else os.getcwd(),
            title="Select Dataset Main Folder"
        )
        root.destroy()
        return selected_dir
    except Exception as e:
        print(f"Tkinter browse error: {e}")
        return None

@router.post("/dataset/browse")
async def browse_dataset_folder():
    try:
        initial = dataset_manager.dataset_dir
        selected = await asyncio.to_thread(_run_tkinter_browse, initial)
        if selected:
            dataset_manager.set_location(selected)
            images, annotated = dataset_manager.list_images()
            class_names = dataset_manager.read_classes()
            return {
                "status": "success",
                "dataset_path": dataset_manager.dataset_dir,
                "images_path": dataset_manager.images_dir,
                "labels_path": dataset_manager.labels_dir,
                "images": images,
                "annotated": annotated,
                "classes": class_names
            }
        else:
            return {"status": "cancelled", "dataset_path": dataset_manager.dataset_dir}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/classes")
async def get_classes():
    try:
        class_names = dataset_manager.read_classes()
        return {
            "names": class_names,
            "classes": [{"id": idx, "name": name} for idx, name in enumerate(class_names)]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/classes")
async def save_classes(req: SaveClassesRequest):
    try:
        names_to_save = []
        if req.names is not None:
            names_to_save = [n for n in req.names if n and n.strip()]
        elif req.classes is not None:
            # Sort by id or maintain order
            sorted_classes = sorted(req.classes, key=lambda x: x.get('id', 0))
            names_to_save = [c.get('name', '').strip() for c in sorted_classes if c.get('name', '').strip()]
        
        dataset_manager.save_classes(names_to_save)
        return {
            "status": "success",
            "names": names_to_save,
            "classes": [{"id": idx, "name": name} for idx, name in enumerate(names_to_save)]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/images/{image_name}")
async def delete_image(image_name: str):
    """Move an image and its labels into <dataset>/deleted so it can be recovered."""
    if os.path.basename(image_name) != image_name:
        raise HTTPException(status_code=400, detail="Invalid image name")
    image_path = os.path.join(dataset_manager.images_dir, image_name)
    if not os.path.isfile(image_path):
        raise HTTPException(status_code=404, detail="Image not found")

    stem = os.path.splitext(image_name)[0]
    trash = os.path.join(dataset_manager.dataset_dir, "deleted")
    moves = [
        (image_path, os.path.join(trash, "images", image_name)),
        (os.path.join(dataset_manager.labels_dir, stem + ".txt"),
         os.path.join(trash, "labels", stem + ".txt")),
        (os.path.join(dataset_manager.labels_dir, ".groups", stem + ".json"),
         os.path.join(trash, "labels", ".groups", stem + ".json")),
    ]
    moves = [(src, dst) for src, dst in moves if os.path.isfile(src)]
    if any(os.path.exists(dst) for _, dst in moves):
        raise HTTPException(status_code=409, detail="A file with this name is already in the deleted folder")
    try:
        for src, dst in moves:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.move(src, dst)
    except OSError as e:
        raise HTTPException(status_code=500, detail=str(e))
    return {"status": "success"}

@router.post("/upload_image")
async def upload_image(file: UploadFile = File(...)):
    try:
        file_location = os.path.join(dataset_manager.images_dir, file.filename)
        with open(file_location, "wb+") as file_object:
            shutil.copyfileobj(file.file, file_object)
        return {"status": "success", "filename": file.filename}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/upload_model")
async def upload_model(file: UploadFile = File(...)):
    try:
        file_location = os.path.join(dataset_manager.models_dir, file.filename)
        with open(file_location, "wb+") as file_object:
            shutil.copyfileobj(file.file, file_object)
        return {"status": "success", "filename": file.filename}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/models")
async def get_models():
    try:
        models = []
        if os.path.exists(dataset_manager.models_dir):
            for f in os.listdir(dataset_manager.models_dir):
                if f.lower().endswith('.pt'):
                    models.append(f)
        return {"models": models}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/load_model")
async def load_model(req: LoadModelRequest):
    model_path = os.path.join(dataset_manager.models_dir, req.model_name)
    if not os.path.exists(model_path):
        raise HTTPException(status_code=404, detail="Model file not found")
    
    return {"status": "success", "message": f"{req.model_type.upper()} model loaded successfully"}

@router.post("/inference/yolo")
async def run_yolo(req: InferenceRequestYOLO):
    image_path = os.path.join(dataset_manager.images_dir, req.image_name)
    if not os.path.exists(image_path):
        raise HTTPException(status_code=404, detail="Image not found")
    
    # Mock response for now: returning a square polygon
    return {"polygon": [[0.3, 0.3], [0.7, 0.3], [0.7, 0.7], [0.3, 0.7]], "confidence": 0.95, "class_id": 0}

@router.post("/inference/sam")
async def run_sam(req: InferenceRequestSAM):
    """
    Optimized SAM2 inference with:
    - Image preprocessing (1024px max, maintains quality)
    - Model variant selection (large, base, small)
    - Multi-mask ranking and selection
    - Multi-user request queuing
    - Post-processing (hole filling, noise removal)
    """
    request_id = str(uuid.uuid4())
    user_id = "unknown"

    try:
        # Initialize service if needed
        await segmentation_service.initialize()

        # Get or create user session
        user_id = req.user_id or session_manager.get_or_create_session()

        # Get image path
        image_path = os.path.join(dataset_manager.images_dir, req.image_name)
        if not os.path.exists(image_path):
            raise HTTPException(status_code=404, detail="Image not found")

        # Prepare points in correct format
        points_data = None
        if req.points and len(req.points) > 0:
            points_data = [[p.x, p.y, p.label] for p in req.points]

        # Run optimized inference with timeout (60s max to prevent hanging)
        try:
            result = await asyncio.wait_for(
                segmentation_service.infer_sam(
                    image_path=image_path,
                    points=points_data,
                    bbox=req.bbox,
                    variant=req.variant,
                    return_top_k=req.return_top_k,
                    user_id=user_id,
                    smooth_edges=req.smooth_edges
                ),
                timeout=60.0  # 60 second timeout
            )
        except asyncio.TimeoutError:
            print(f"[{request_id}] Inference timeout for user {user_id} on {req.image_name}")
            raise HTTPException(status_code=408, detail="Image processing timeout - took too long")

        # Update user session
        session = session_manager.get_session(user_id)
        if session:
            session.inferences_count += 1

        # Return best result
        if result["results"]:
            best = result["results"][0]
            response = {
                "polygon": best["polygon"],
                "confidence": best["confidence"],
                "mask_area": best["mask_area"],
                "alternatives": len(result["results"]) - 1,  # Other candidate masks available
                "total_candidates": result["total_candidates"],
                "user_id": user_id,
                "queue_status": result["queue_status"]
            }

            # Include alternative masks if requested
            if req.return_top_k > 1:
                response["alternative_masks"] = [
                    {
                        "polygon": m["polygon"],
                        "confidence": m["confidence"]
                    }
                    for m in result["results"][1:]
                ]

            return response
        else:
            raise HTTPException(status_code=500, detail="SAM failed to generate masks")

    except HTTPException as http_err:
        raise http_err
    except asyncio.TimeoutError:
        print(f"[{request_id}] Inference timeout for user {user_id}")
        raise HTTPException(status_code=408, detail="Inference timeout - image processing took too long")
    except MemoryError:
        print(f"[{request_id}] Out of memory - clearing cache")
        segmentation_service.clear_models()
        raise HTTPException(status_code=500, detail="Out of memory - cache cleared, please try again")
    except Exception as e:
        import traceback
        error_msg = f"[{request_id}] Inference error: {str(e)}"
        print(error_msg)
        traceback.print_exc()
        # Return safe error without breaking app
        raise HTTPException(status_code=500, detail=f"Segmentation failed: {str(e)[:100]}")

@router.post("/user/session")
async def create_user_session():
    """Create or get a new user session"""
    try:
        user_id = session_manager.get_or_create_session()
        session = session_manager.get_session(user_id)
        return {
            "status": "success",
            "user_id": user_id,
            "created_at": session.created_at.isoformat() if session else None
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/user/session/{user_id}")
async def get_user_session(user_id: str):
    """Get user session information"""
    try:
        session = session_manager.get_session(user_id)
        if not session:
            raise HTTPException(status_code=404, detail="User session not found")

        return {
            "user_id": user_id,
            "created_at": session.created_at.isoformat(),
            "last_activity": session.last_activity.isoformat(),
            "inferences_count": session.inferences_count
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/stats/sessions")
async def get_sessions_stats():
    """Get all active user sessions and statistics"""
    try:
        stats = session_manager.get_stats()
        return {
            "status": "success",
            "active_sessions": stats["active_sessions"],
            "sessions": stats["sessions"]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/stats/inference")
async def get_inference_stats():
    """Get segmentation service statistics"""
    try:
        stats = segmentation_service.get_stats()
        return {
            "status": "success",
            "active_requests": stats["active_requests"],
            "pending_requests": stats["pending_requests"],
            "cached_models": stats["cached_models"]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/stats/all")
async def get_all_stats():
    """Get comprehensive statistics"""
    try:
        session_stats = session_manager.get_stats()
        inference_stats = segmentation_service.get_stats()

        return {
            "status": "success",
            "sessions": {
                "active": session_stats["active_sessions"],
                "details": session_stats["sessions"]
            },
            "inference": {
                "active_requests": inference_stats["active_requests"],
                "pending_requests": inference_stats["pending_requests"],
                "cached_models": inference_stats["cached_models"]
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/memory/clear")
async def clear_model_memory():
    """Clear cached models to free GPU/CPU memory"""
    try:
        segmentation_service.clear_models()
        return {"status": "success", "message": "Cached models cleared"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/labels/{image_name}")
async def get_labels(image_name: str):
    label_file = os.path.splitext(image_name)[0] + ".txt"
    label_path = os.path.join(dataset_manager.labels_dir, label_file)
    
    if not os.path.exists(label_path):
        return {"labels": []}
        
    try:
        labels = []
        lines = []
        with open(label_path, "r") as f:
            for line in f:
                parts = line.strip().split()
                if not parts:
                    continue
                lines.append(line.strip())
                class_id = int(parts[0])
                coords = [float(x) for x in parts[1:]]
                
                # Convert flat list [x1, y1, x2, y2...] to nested list [[x1, y1], [x2, y2]...]
                points = []
                for i in range(0, len(coords), 2):
                    if i+1 < len(coords):
                        points.append([coords[i], coords[i+1]])
                
                labels.append({
                    "classId": class_id,
                    "points": points
                })
        return {"labels": expand_groups(label_path, lines, labels)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/save")
async def save_label(req: SaveLabelRequest):
    label_file = os.path.splitext(req.image_name)[0] + ".txt"
    label_path = os.path.join(dataset_manager.labels_dir, label_file)
    
    try:
        with open(label_path, "a") as f:
            # YOLO format: class_id x1 y1 x2 y2 ...
            coords_str = " ".join([f"{pt[0]:.6f} {pt[1]:.6f}" for pt in req.polygon])
            f.write(f"{req.class_id} {coords_str}\n")
        return {"status": "success"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/save_all")
async def save_all_labels(req: SaveAllLabelsRequest):
    label_file = os.path.splitext(req.image_name)[0] + ".txt"
    label_path = os.path.join(dataset_manager.labels_dir, label_file)
    
    try:
        # If the polygons list is empty, delete the file to keep directory clean
        if not req.polygons:
            remove_labels(label_path)
            return {"status": "success"}

        write_labels(label_path, req.polygons)
        return {"status": "success"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
