#!/usr/bin/env python
"""
Database initialization script for PostgreSQL.
Run this once to create all tables.

Usage:
    python init_db.py
"""

import os
import sys
from database import Base, engine, db_manager

def init_database():
    """Initialize database - create all tables"""
    print("\n" + "="*60)
    print("Database Initialization")
    print("="*60)

    try:
        # Create all tables
        print("\n📝 Creating database tables...")
        Base.metadata.create_all(bind=engine)
        print("✓ Tables created successfully!")

        # List created tables
        print("\n📊 Database tables:")
        inspector_result = engine.inspect(engine)
        tables = inspector_result.get_table_names()

        if tables:
            for table in tables:
                print(f"   ✓ {table}")
        else:
            print("   (no tables found)")

        print("\n✅ Database initialization complete!")
        print("\nYou can now:")
        print("  1. Run: python main.py")
        print("  2. Open: http://127.0.0.1:8000")
        print("  3. Register new user via login page")
        print("="*60 + "\n")

        return True

    except Exception as e:
        print(f"\n❌ Error initializing database: {e}")
        print("\nTroubleshooting:")
        print("  1. Check DATABASE_URL in .env")
        print("  2. Verify PostgreSQL is running")
        print("  3. Verify database exists and user has permissions")
        print("\nExample .env:")
        print("  DATABASE_URL=postgresql://user:password@localhost:5432/database")
        print("="*60 + "\n")
        return False


def create_test_user():
    """Create a test user for development"""
    print("\n📝 Creating test user...")

    try:
        user = db_manager.create_user(
            username="testuser",
            email="test@example.com",
            password="testpassword123",
            full_name="Test User"
        )

        if user:
            print(f"✓ Test user created!")
            print(f"  Username: testuser")
            print(f"  Password: testpassword123")
            print(f"  Email: test@example.com")
            return True
        else:
            print("⚠ Test user already exists or error occurred")
            return False

    except Exception as e:
        print(f"❌ Error creating test user: {e}")
        return False


if __name__ == "__main__":
    print("\n🚀 Assimilate Vision - Database Initialization\n")

    # Initialize database
    success = init_database()

    if success:
        # Ask to create test user
        if len(sys.argv) > 1 and sys.argv[1] == "--with-test-user":
            create_test_user()
        else:
            print("💡 To create a test user, run:")
            print("   python init_db.py --with-test-user")

    sys.exit(0 if success else 1)
