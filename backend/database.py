"""
Database module for user management and authentication.
Handles MySQL/MariaDB connections and user operations.
"""

import mysql.connector
from mysql.connector import pooling
from datetime import datetime, timedelta
import hashlib
import secrets
from typing import Optional, Dict, List
import os

# Direct database configuration
# Format: mysql://user:password@host:port/database
# Example: mysql://i_track:mypassword123@44.222.126.134:1235/assimilate_seg

DATABASE_URL = os.getenv(
    'DATABASE_URL',
    'mysql://i_track:mypassword123@44.222.126.134:1235/assimilate_seg'
)

# Parse DATABASE_URL
def parse_database_url(url: str) -> dict:
    """Parse MySQL URL format: mysql://user:password@host:port/database"""
    if not url.startswith('mysql://'):
        raise ValueError("DATABASE_URL must start with 'mysql://'")

    # Remove protocol
    url = url.replace('mysql://', '')

    # Split credentials and host
    if '@' not in url:
        raise ValueError("DATABASE_URL must contain @ separator")

    creds, hostdb = url.split('@', 1)
    user, password = creds.split(':', 1)

    # Split host and port/database
    if '/' not in hostdb:
        raise ValueError("DATABASE_URL must contain / before database name")

    host_port, database = hostdb.rsplit('/', 1)

    if ':' in host_port:
        host, port = host_port.rsplit(':', 1)
        port = int(port)
    else:
        host = host_port
        port = 3306

    return {
        'host': host,
        'port': port,
        'user': user,
        'password': password,
        'database': database,
    }

DB_CONFIG = parse_database_url(DATABASE_URL)

class DatabaseManager:
    """Manages database connections and user operations"""

    _instance = None
    _lock = False

    def __init__(self):
        try:
            self.pool = pooling.MySQLConnectionPool(
                pool_name='assimilate_pool',
                pool_size=5,
                pool_reset_session=True,
                **DB_CONFIG
            )
            print("✓ Database pool created successfully")
        except mysql.connector.Error as err:
            print(f"✗ Database connection error: {err}")
            self.pool = None

    @staticmethod
    def get_instance():
        """Singleton pattern for database manager"""
        if DatabaseManager._instance is None:
            DatabaseManager._instance = DatabaseManager()
        return DatabaseManager._instance

    def get_connection(self):
        """Get a connection from the pool"""
        if not self.pool:
            raise RuntimeError("Database pool not initialized")
        return self.pool.get_connection()

    def initialize_database(self):
        """Create tables if they don't exist"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()

            # Users table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(255) UNIQUE NOT NULL,
                    email VARCHAR(255) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    full_name VARCHAR(255),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    is_active BOOLEAN DEFAULT TRUE,
                    INDEX idx_username (username),
                    INDEX idx_email (email)
                )
            """)

            # Sessions table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    session_token VARCHAR(255) UNIQUE NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    expires_at TIMESTAMP,
                    is_active BOOLEAN DEFAULT TRUE,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                    INDEX idx_user_id (user_id),
                    INDEX idx_session_token (session_token)
                )
            """)

            # Inference logs table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS inference_logs (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    image_name VARCHAR(255),
                    variant VARCHAR(50),
                    inference_time_ms INT,
                    mask_quality FLOAT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                    INDEX idx_user_id (user_id),
                    INDEX idx_created_at (created_at)
                )
            """)

            conn.commit()
            cursor.close()
            conn.close()
            print("✓ Database tables initialized")
            return True

        except mysql.connector.Error as err:
            print(f"✗ Error initializing database: {err}")
            return False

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
            conn = self.get_connection()
            cursor = conn.cursor()

            password_hash = self.hash_password(password)

            cursor.execute("""
                INSERT INTO users (username, email, password_hash, full_name)
                VALUES (%s, %s, %s, %s)
            """, (username, email, password_hash, full_name))

            user_id = cursor.lastrowid
            conn.commit()
            cursor.close()
            conn.close()

            print(f"✓ User created: {username} (ID: {user_id})")
            return {
                'id': user_id,
                'username': username,
                'email': email,
                'full_name': full_name
            }

        except mysql.connector.Error as err:
            print(f"✗ Error creating user: {err}")
            return None

    def authenticate_user(self, username: str, password: str) -> Optional[Dict]:
        """Authenticate user and return user data"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()

            cursor.execute("""
                SELECT id, username, email, full_name, password_hash, is_active
                FROM users WHERE username = %s
            """, (username,))

            result = cursor.fetchone()
            cursor.close()
            conn.close()

            if not result:
                return None

            user_id, uname, email, full_name, password_hash, is_active = result

            if not is_active:
                print(f"✗ User {username} is inactive")
                return None

            if not self.verify_password(password, password_hash):
                print(f"✗ Invalid password for user {username}")
                return None

            print(f"✓ User authenticated: {username}")
            return {
                'id': user_id,
                'username': uname,
                'email': email,
                'full_name': full_name
            }

        except mysql.connector.Error as err:
            print(f"✗ Error authenticating user: {err}")
            return None

    def create_session(self, user_id: int, expires_in_hours: int = 24) -> Optional[str]:
        """Create a new session for user"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()

            session_token = secrets.token_urlsafe(32)
            expires_at = datetime.now() + timedelta(hours=expires_in_hours)

            cursor.execute("""
                INSERT INTO sessions (user_id, session_token, expires_at, is_active)
                VALUES (%s, %s, %s, TRUE)
            """, (user_id, session_token, expires_at))

            conn.commit()
            cursor.close()
            conn.close()

            print(f"✓ Session created for user {user_id}")
            return session_token

        except mysql.connector.Error as err:
            print(f"✗ Error creating session: {err}")
            return None

    def verify_session(self, session_token: str) -> Optional[Dict]:
        """Verify session token and return user data"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()

            cursor.execute("""
                SELECT s.user_id, s.expires_at, u.username, u.email, u.full_name
                FROM sessions s
                JOIN users u ON s.user_id = u.id
                WHERE s.session_token = %s AND s.is_active = TRUE
            """, (session_token,))

            result = cursor.fetchone()
            cursor.close()
            conn.close()

            if not result:
                return None

            user_id, expires_at, username, email, full_name = result

            # Check if expired
            if datetime.now() > expires_at:
                print(f"✗ Session expired for user {user_id}")
                return None

            return {
                'user_id': user_id,
                'username': username,
                'email': email,
                'full_name': full_name
            }

        except mysql.connector.Error as err:
            print(f"✗ Error verifying session: {err}")
            return None

    def log_inference(self, user_id: int, image_name: str, variant: str,
                     inference_time_ms: int, mask_quality: float) -> bool:
        """Log inference operation for user"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO inference_logs (user_id, image_name, variant, inference_time_ms, mask_quality)
                VALUES (%s, %s, %s, %s, %s)
            """, (user_id, image_name, variant, inference_time_ms, mask_quality))

            conn.commit()
            cursor.close()
            conn.close()

            return True

        except mysql.connector.Error as err:
            print(f"✗ Error logging inference: {err}")
            return False

    def get_user_stats(self, user_id: int) -> Optional[Dict]:
        """Get user statistics"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()

            cursor.execute("""
                SELECT
                    COUNT(*) as total_inferences,
                    AVG(inference_time_ms) as avg_time,
                    AVG(mask_quality) as avg_quality,
                    MIN(created_at) as first_inference
                FROM inference_logs
                WHERE user_id = %s
            """, (user_id,))

            result = cursor.fetchone()
            cursor.close()
            conn.close()

            if result:
                return {
                    'total_inferences': result[0] or 0,
                    'avg_inference_time_ms': result[1] or 0,
                    'avg_mask_quality': result[2] or 0,
                    'first_inference': result[3]
                }

            return None

        except mysql.connector.Error as err:
            print(f"✗ Error getting user stats: {err}")
            return None


# Initialize global database manager
db_manager = DatabaseManager.get_instance()
