from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from api.routes import router as api_router, dataset_manager, segmentation_service
from api.auth import router as auth_router
from database import db_manager
import os

app = FastAPI(title="Assimilate Vision Backend - Optimized Multi-User with Auth")

# Setup CORS for multi-user and authentication support
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",      # Frontend dev server
        "http://localhost:3000",      # Alternative frontend
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
        "*"                           # Allow all (change in production)
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=[
        "Accept",
        "Accept-Language",
        "Content-Type",
        "Authorization",
        "Access-Control-Allow-Origin",
        "Access-Control-Allow-Headers",
        "X-Requested-With"
    ],
    expose_headers=["Content-Range", "X-Content-Range"],
    max_age=600
)

# Include routers
app.include_router(auth_router, prefix="/api")      # Authentication routes
app.include_router(api_router, prefix="/api")       # Segmentation routes

# Dynamic image serving route so any attached dataset directory works immediately
@app.get("/images/{image_name:path}")
async def serve_dataset_image(image_name: str):
    image_path = os.path.join(dataset_manager.images_dir, image_name)
    if not os.path.exists(image_path):
        raise HTTPException(status_code=404, detail="Image not found in active dataset")
    return FileResponse(image_path)

@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    print("\n" + "="*60)
    print("Assimilate Vision Backend - Startup")
    print("="*60)

    # Initialize database
    print("\nInitializing database...")
    try:
        if db_manager.pool:
            db_manager.initialize_database()
            print("✓ Database ready")
        else:
            print("⚠ Database connection failed - some features disabled")
    except Exception as e:
        print(f"⚠ Database init error: {e}")

    # Initialize segmentation service
    print("\nInitializing segmentation service...")
    await segmentation_service.initialize()
    print("✓ Segmentation service ready")

    print("\nFeatures enabled:")
    print("✓ Multi-user support with authentication")
    print("✓ Request queueing (max 3 concurrent)")
    print("✓ Database-backed user sessions")
    print("✓ Inference logging & statistics")
    print("✓ CORS enabled for frontend")
    print("="*60 + "\n")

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
