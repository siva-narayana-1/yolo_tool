"""
Authentication API routes with JWT token support
"""

from fastapi import APIRouter, HTTPException, Depends, Header
from pydantic import BaseModel, EmailStr
from typing import Optional
import os
from dotenv import load_dotenv
from database import db_manager

load_dotenv()

router = APIRouter(prefix="/auth", tags=["authentication"])

# Pydantic models
class UserRegisterRequest(BaseModel):
    username: str
    email: EmailStr
    password: str
    full_name: Optional[str] = ""

class UserLoginRequest(BaseModel):
    username: str
    password: str

class UserLoginResponse(BaseModel):
    status: str
    message: str
    user_id: int
    username: str
    email: str
    full_name: str
    session_token: str


def get_current_user(authorization: Optional[str] = Header(None)):
    """Dependency to get current user from session token"""
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing authorization header")

    # Extract token from "Bearer <token>"
    try:
        scheme, token = authorization.split()
        if scheme.lower() != "bearer":
            raise HTTPException(status_code=401, detail="Invalid authorization scheme")
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid authorization header format")

    # Verify session
    user_data = db_manager.verify_session(token)
    if not user_data:
        raise HTTPException(status_code=401, detail="Invalid or expired session token")

    return user_data


# ============ Authentication Endpoints ============

@router.post("/register", response_model=dict)
async def register_user(req: UserRegisterRequest):
    """Register a new user"""
    try:
        # Validate input
        if len(req.username) < 3:
            raise HTTPException(status_code=400, detail="Username must be at least 3 characters")

        if len(req.password) < 8:
            raise HTTPException(status_code=400, detail="Password must be at least 8 characters")

        # Create user
        user = db_manager.create_user(
            username=req.username,
            email=req.email,
            password=req.password,
            full_name=req.full_name
        )

        if not user:
            raise HTTPException(status_code=400, detail="Username or email already exists")

        return {
            "status": "success",
            "message": f"User {req.username} registered successfully",
            "user_id": user['id'],
            "username": user['username'],
            "email": user['email']
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/login", response_model=UserLoginResponse)
async def login_user(req: UserLoginRequest):
    """Login user and create session"""
    try:
        # Authenticate user
        user = db_manager.authenticate_user(req.username, req.password)
        if not user:
            raise HTTPException(status_code=401, detail="Invalid username or password")

        # Create session
        session_token = db_manager.create_session(user['id'])
        if not session_token:
            raise HTTPException(status_code=500, detail="Failed to create session")

        return UserLoginResponse(
            status="success",
            message=f"User {req.username} logged in successfully",
            user_id=user['id'],
            username=user['username'],
            email=user['email'],
            full_name=user['full_name'],
            session_token=session_token
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/logout")
async def logout_user(current_user: dict = Depends(get_current_user)):
    """Logout user (invalidate session)"""
    try:
        # In a real app, you'd mark the session as inactive
        # For now, just return success
        return {
            "status": "success",
            "message": f"User {current_user['username']} logged out",
            "user_id": current_user['user_id']
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/me")
async def get_current_user_info(current_user: dict = Depends(get_current_user)):
    """Get current user information"""
    try:
        stats = db_manager.get_user_stats(current_user['user_id'])

        return {
            "status": "success",
            "user": {
                "user_id": current_user['user_id'],
                "username": current_user['username'],
                "email": current_user['email'],
                "full_name": current_user['full_name']
            },
            "stats": stats
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/verify")
async def verify_session(current_user: dict = Depends(get_current_user)):
    """Verify session token validity"""
    try:
        return {
            "status": "success",
            "message": "Session is valid",
            "user_id": current_user['user_id'],
            "username": current_user['username'],
            "email": current_user['email']
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
