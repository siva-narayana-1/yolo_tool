"""
Database module for user management and authentication using PostgreSQL.
Handles PostgreSQL connections with SQLAlchemy ORM.
"""

import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime, Float, or_, func
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime, timedelta
import hashlib
import secrets
from typing import Optional, Dict

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env'))

DATABASE_URL = os.getenv('DATABASE_URL')
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is not set. Copy backend/.env.example to backend/.env and fill it in.")

# Use the psycopg v3 driver explicitly so a plain postgresql:// URL works.
if DATABASE_URL.startswith('postgresql://'):
    DATABASE_URL = 'postgresql+psycopg://' + DATABASE_URL[len('postgresql://'):]

engine = create_engine(DATABASE_URL, echo=False, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Database Models
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String(255), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(255))
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    is_active = Column(Boolean, default=True)

class UserSession(Base):
    __tablename__ = "sessions"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False, index=True)
    session_token = Column(String(255), unique=True, nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.now)
    expires_at = Column(DateTime)
    is_active = Column(Boolean, default=True)

class InferenceLog(Base):
    __tablename__ = "inference_logs"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False, index=True)
    image_name = Column(String(255))
    variant = Column(String(50))
    inference_time_ms = Column(Integer)
    mask_quality = Column(Float)
    created_at = Column(DateTime, default=datetime.now, index=True)

class DatabaseManager:
    """Manages database operations with PostgreSQL"""

    _instance = None

    def __init__(self):
        try:
            # Create tables
            Base.metadata.create_all(bind=engine)
            print("✓ PostgreSQL database initialized")
        except Exception as err:
            print(f"✗ Database initialization error: {err}")

    @staticmethod
    def get_instance():
        """Singleton pattern"""
        if DatabaseManager._instance is None:
            DatabaseManager._instance = DatabaseManager()
        return DatabaseManager._instance

    def get_session(self):
        """Get a database session"""
        return SessionLocal()

    @staticmethod
    def hash_password(password: str) -> str:
        """Hash password using SHA-256 + salt"""
        salt = secrets.token_hex(16)
        hash_obj = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000)
        return f"{salt}${hash_obj.hex()}"

    @staticmethod
    def verify_password(password: str, hash_password: str) -> bool:
        """Verify password against hash"""
        try:
            salt, hash_hex = hash_password.split('$')
            hash_obj = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000)
            return hash_obj.hex() == hash_hex
        except:
            return False

    def create_user(self, username: str, email: str, password: str, full_name: str = "") -> Optional[Dict]:
        """Create a new user"""
        try:
            db = self.get_session()
            password_hash = self.hash_password(password)

            user = User(
                username=username,
                email=email,
                password_hash=password_hash,
                full_name=full_name
            )

            db.add(user)
            db.commit()
            db.refresh(user)

            print(f"✓ User created: {username} (ID: {user.id})")
            result = {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'full_name': user.full_name
            }
            db.close()
            return result

        except Exception as err:
            print(f"✗ Error creating user: {err}")
            db.rollback()
            db.close()
            return None

    def authenticate_user(self, username: str, password: str) -> Optional[Dict]:
        """Authenticate user"""
        try:
            db = self.get_session()
            user = db.query(User).filter(
                or_(User.username == username, func.lower(User.email) == username.lower())
            ).first()

            if not user:
                return None

            if not user.is_active:
                print(f"✗ User {username} is inactive")
                db.close()
                return None

            if not self.verify_password(password, user.password_hash):
                print(f"✗ Invalid password for user {username}")
                db.close()
                return None

            print(f"✓ User authenticated: {username}")
            result = {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'full_name': user.full_name
            }
            db.close()
            return result

        except Exception as err:
            print(f"✗ Error authenticating user: {err}")
            db.close()
            return None

    def create_session(self, user_id: int, expires_in_hours: int = 24) -> Optional[str]:
        """Create a new session"""
        try:
            db = self.get_session()
            session_token = secrets.token_urlsafe(32)
            expires_at = datetime.now() + timedelta(hours=expires_in_hours)

            session = UserSession(
                user_id=user_id,
                session_token=session_token,
                expires_at=expires_at,
                is_active=True
            )

            db.add(session)
            db.commit()

            print(f"✓ Session created for user {user_id}")
            db.close()
            return session_token

        except Exception as err:
            print(f"✗ Error creating session: {err}")
            db.rollback()
            db.close()
            return None

    def invalidate_session(self, session_token: str) -> None:
        db = self.get_session()
        try:
            db.query(UserSession).filter(UserSession.session_token == session_token).update({"is_active": False})
            db.commit()
        finally:
            db.close()

    def verify_session(self, session_token: str) -> Optional[Dict]:
        """Verify session token"""
        try:
            db = self.get_session()

            session = db.query(UserSession).filter(
                UserSession.session_token == session_token,
                UserSession.is_active == True
            ).first()

            if not session:
                db.close()
                return None

            # Check if expired
            if datetime.now() > session.expires_at:
                print(f"✗ Session expired for user {session.user_id}")
                db.close()
                return None

            # Get user
            user = db.query(User).filter(User.id == session.user_id).first()
            if not user:
                db.close()
                return None

            result = {
                'user_id': user.id,
                'username': user.username,
                'email': user.email,
                'full_name': user.full_name
            }
            db.close()
            return result

        except Exception as err:
            print(f"✗ Error verifying session: {err}")
            db.close()
            return None

    def log_inference(self, user_id: int, image_name: str, variant: str,
                     inference_time_ms: int, mask_quality: float) -> bool:
        """Log inference operation"""
        try:
            db = self.get_session()

            log = InferenceLog(
                user_id=user_id,
                image_name=image_name,
                variant=variant,
                inference_time_ms=inference_time_ms,
                mask_quality=mask_quality
            )

            db.add(log)
            db.commit()
            db.close()
            return True

        except Exception as err:
            print(f"✗ Error logging inference: {err}")
            db.rollback()
            db.close()
            return False

    def get_user_stats(self, user_id: int) -> Optional[Dict]:
        """Get user statistics"""
        try:
            db = self.get_session()

            logs = db.query(InferenceLog).filter(InferenceLog.user_id == user_id).all()

            if not logs:
                db.close()
                return {
                    'total_inferences': 0,
                    'avg_inference_time_ms': 0,
                    'avg_mask_quality': 0,
                    'first_inference': None
                }

            total = len(logs)
            avg_time = sum(log.inference_time_ms for log in logs) / total
            avg_quality = sum(log.mask_quality for log in logs) / total
            first = min(log.created_at for log in logs)

            result = {
                'total_inferences': total,
                'avg_inference_time_ms': int(avg_time),
                'avg_mask_quality': avg_quality,
                'first_inference': first
            }
            db.close()
            return result

        except Exception as err:
            print(f"✗ Error getting user stats: {err}")
            db.close()
            return None


# Initialize global database manager
db_manager = DatabaseManager.get_instance()
