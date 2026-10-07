from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from api.routes import router as api_router, dataset_manager, segmentation_service
import os

app = FastAPI(title="Assimilate Vision Backend - Optimized Multi-User")

# Setup CORS for multi-user support
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API router
app.include_router(api_router, prefix="/api")

# Dynamic image serving route so any attached dataset directory works immediately
@app.get("/images/{image_name:path}")
async def serve_dataset_image(image_name: str):
    image_path = os.path.join(dataset_manager.images_dir, image_name)
    if not os.path.exists(image_path):
        raise HTTPException(status_code=404, detail="Image not found in active dataset")
    return FileResponse(image_path)

@app.on_event("startup")
async def startup_event():
    """Initialize segmentation service on startup"""
    print("Initializing segmentation service...")
    await segmentation_service.initialize()
    print("✓ Segmentation service ready")
    print("✓ Multi-user support enabled")
    print("✓ Request queueing active (max 3 concurrent)")

@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    print("Shutting down segmentation service...")
    segmentation_service.clear_models()
    print("✓ Models cleared")

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "Assimilate Vision Backend",
        "multi_user": True,
        "request_queue": "enabled"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=False)
