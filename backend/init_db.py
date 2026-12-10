"""
Create the PostgreSQL database (if missing), all tables, and a default admin user
when the users table is empty.

Default admin comes from .env: DEFAULT_ADMIN_USERNAME, DEFAULT_ADMIN_EMAIL, DEFAULT_ADMIN_PASSWORD.
If DEFAULT_ADMIN_PASSWORD is not set, a random password is generated and printed once.

Usage:
    python init_db.py
    python init_db.py --create-user <username> <email> <password> [full name]
"""

import os
import secrets
import sys
from dotenv import load_dotenv
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.engine import make_url

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env'))


def ensure_database_exists():
    url = make_url(os.environ['DATABASE_URL']).set(drivername='postgresql+psycopg')
    db_name = url.database
    admin_engine = create_engine(url.set(database='postgres'), isolation_level='AUTOCOMMIT')
    with admin_engine.connect() as conn:
        exists = conn.execute(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": db_name}).scalar()
        if exists:
            print(f"Database '{db_name}' already exists")
        else:
            conn.execute(text(f'CREATE DATABASE "{db_name}"'))
            print(f"Created database '{db_name}'")
    admin_engine.dispose()


def create_default_admin(db_manager, SessionLocal, User):
    db = SessionLocal()
    try:
        has_users = db.query(User.id).first() is not None
    finally:
        db.close()
    if has_users:
        print("Users already exist; skipping default admin")
        return

    username = os.getenv('DEFAULT_ADMIN_USERNAME', 'admin')
    email = os.getenv('DEFAULT_ADMIN_EMAIL', 'admin@assimilate.local')
    password = os.getenv('DEFAULT_ADMIN_PASSWORD')
    generated = not password
    if generated:
        password = secrets.token_urlsafe(12)

    if not db_manager.create_user(username, email, password, 'Administrator'):
        sys.exit("Failed to create default admin user")

    print("\nDefault admin created")
    print(f"  username: {username}")
    print(f"  email:    {email}")
    if generated:
        print(f"  password: {password}   <- generated; save it now, it won't be shown again")
    else:
        print("  password: (from DEFAULT_ADMIN_PASSWORD in .env)")
    print("  Change this password after first login.\n")


def main():
    ensure_database_exists()

    # Imported after the database exists, since importing it connects and creates tables.
    from database import Base, engine, db_manager, SessionLocal, User
    Base.metadata.create_all(bind=engine)
    print("Tables:", ", ".join(inspect(engine).get_table_names()))

    create_default_admin(db_manager, SessionLocal, User)

    if len(sys.argv) >= 5 and sys.argv[1] == '--create-user':
        username, email, password = sys.argv[2], sys.argv[3], sys.argv[4]
        full_name = " ".join(sys.argv[5:])
        user = db_manager.create_user(username, email, password, full_name)
        if not user:
            sys.exit("User not created (username or email may already exist)")
        print(f"Created user '{username}' with id {user['id']}")


if __name__ == "__main__":
    main()
