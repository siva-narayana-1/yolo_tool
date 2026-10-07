# PostgreSQL Setup Guide

## 🚀 Quick Start

### 1. Install PostgreSQL
**Windows:**
```bash
# Download and install from: https://www.postgresql.org/download/windows/
# Or use Chocolatey:
choco install postgresql
```

**Linux (Ubuntu/Debian):**
```bash
sudo apt-get update
sudo apt-get install postgresql postgresql-contrib
```

**macOS:**
```bash
brew install postgresql
```

### 2. Create Database

**Using PostgreSQL Shell (psql):**
```bash
# Connect to PostgreSQL (default: password is empty or "postgres")
psql -U postgres

# In psql shell:
CREATE DATABASE assimilate_seg;
CREATE USER i_track WITH PASSWORD 'mypassword123';
ALTER ROLE i_track SET client_encoding TO 'utf8';
ALTER ROLE i_track SET default_transaction_isolation TO 'read committed';
ALTER ROLE i_track SET default_transaction_deferrable TO on;
ALTER ROLE i_track SET default_transaction_read_only TO off;
ALTER USER i_track CREATEDB;
GRANT ALL PRIVILEGES ON DATABASE assimilate_seg TO i_track;

# Exit psql:
\q
```

**Or using command line (one-liner):**
```bash
psql -U postgres -c "CREATE DATABASE assimilate_seg; CREATE USER i_track WITH PASSWORD 'mypassword123'; GRANT ALL PRIVILEGES ON DATABASE assimilate_seg TO i_track;"
```

### 3. Update .env File

**Edit `backend/.env`:**
```bash
DATABASE_URL=postgresql://i_track:mypassword123@localhost:5432/assimilate_seg
BACKEND_URL=http://127.0.0.1:8000
CORS_ORIGINS=*
```

### 4. Install Python Dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 5. Start Application

```bash
# Backend will auto-create tables on startup
python main.py
```

---

## 📋 Complete Setup Commands

### For Windows (with admin):
```powershell
# Install PostgreSQL via Chocolatey
choco install postgresql

# Start PostgreSQL service
pg_ctl -D "C:\Program Files\PostgreSQL\data" start

# Create database
psql -U postgres -c "CREATE DATABASE assimilate_seg; CREATE USER i_track WITH PASSWORD 'mypassword123'; GRANT ALL PRIVILEGES ON DATABASE assimilate_seg TO i_track;"

# Install Python dependencies
cd C:\Users\sivan\OneDrive\Desktop\seg_tool\backend
pip install -r requirements.txt

# Start backend
python main.py
```

### For Linux/macOS:
```bash
# Install PostgreSQL
sudo apt-get install postgresql postgresql-contrib  # Ubuntu/Debian
brew install postgresql                            # macOS

# Start service
sudo systemctl start postgresql                     # Linux
brew services start postgresql                    # macOS

# Create database
sudo -u postgres psql << EOF
CREATE DATABASE assimilate_seg;
CREATE USER i_track WITH PASSWORD 'mypassword123';
GRANT ALL PRIVILEGES ON DATABASE assimilate_seg TO i_track;
EOF

# Or without sudo (if user can access postgres):
psql postgres << EOF
CREATE DATABASE assimilate_seg;
CREATE USER i_track WITH PASSWORD 'mypassword123';
GRANT ALL PRIVILEGES ON DATABASE assimilate_seg TO i_track;
EOF

# Install Python dependencies
cd /path/to/seg_tool/backend
pip install -r requirements.txt

# Start backend
python main.py
```

---

## 🔧 Database Configuration Options

### Your Setup (Recommended)
```
Host: localhost (or 127.0.0.1)
Port: 5432 (default PostgreSQL port)
Database: assimilate_seg
User: i_track
Password: mypassword123
```

### Remote Database
If using remote PostgreSQL at `44.222.126.134`:
```
DATABASE_URL=postgresql://i_track:mypassword123@44.222.126.134:5432/assimilate_seg
```

### High-Security Setup
```bash
# Use strong password
CREATE USER i_track WITH PASSWORD 'SuperStrongPassword123!@#';

# Restrict to specific privileges
GRANT CONNECT ON DATABASE assimilate_seg TO i_track;
GRANT USAGE ON SCHEMA public TO i_track;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO i_track;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO i_track;
```

---

## 📊 Database Tables (Auto-Created)

The application automatically creates these tables on startup:

### users
```sql
CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    username VARCHAR(255) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN DEFAULT TRUE
);
```

### sessions
```sql
CREATE TABLE sessions (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    session_token VARCHAR(255) UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP,
    is_active BOOLEAN DEFAULT TRUE
);
```

### inference_logs
```sql
CREATE TABLE inference_logs (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    image_name VARCHAR(255),
    variant VARCHAR(50),
    inference_time_ms INTEGER,
    mask_quality FLOAT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

---

## 🧪 Test Connection

**Test your database connection:**
```bash
psql postgresql://i_track:mypassword123@localhost:5432/assimilate_seg

# In psql, check tables:
\dt

# Exit:
\q
```

**Or from Python:**
```python
from sqlalchemy import create_engine

DATABASE_URL = "postgresql://i_track:mypassword123@localhost:5432/assimilate_seg"
engine = create_engine(DATABASE_URL)

# Test connection
with engine.connect() as connection:
    result = connection.execute("SELECT 1")
    print("✓ Database connection successful!")
```

---

## ⚙️ Environment Variables

**Set in `.env` file (backend directory):**
```
DATABASE_URL=postgresql://i_track:mypassword123@localhost:5432/assimilate_seg
BACKEND_URL=http://127.0.0.1:8000
CORS_ORIGINS=*
```

**Or as system environment variables:**
```bash
# Linux/macOS
export DATABASE_URL=postgresql://i_track:mypassword123@localhost:5432/assimilate_seg

# Windows (PowerShell)
$env:DATABASE_URL = 'postgresql://i_track:mypassword123@localhost:5432/assimilate_seg'

# Windows (Command Prompt)
set DATABASE_URL=postgresql://i_track:mypassword123@localhost:5432/assimilate_seg
```

---

## 🐛 Troubleshooting

### Connection Refused
```bash
# Check if PostgreSQL is running
pg_isready -h localhost -p 5432

# Start PostgreSQL service
sudo systemctl start postgresql      # Linux
brew services start postgresql      # macOS
net start postgresql-x64-15         # Windows (adjust version)
```

### Wrong Password
```bash
# Change user password
psql -U postgres -d assimilate_seg -c "ALTER USER i_track WITH PASSWORD 'newpassword';"
```

### Database Already Exists
```bash
# Drop and recreate
psql -U postgres -c "DROP DATABASE IF EXISTS assimilate_seg; CREATE DATABASE assimilate_seg; CREATE USER i_track WITH PASSWORD 'mypassword123'; GRANT ALL PRIVILEGES ON DATABASE assimilate_seg TO i_track;"
```

### Can't Connect to Database
```bash
# Check PostgreSQL logs
tail -f /var/log/postgresql/postgresql.log    # Linux
cat /usr/local/var/log/postgres.log          # macOS

# Check connection from Python
python -c "from database import db_manager; print('✓ Connected')"
```

---

## ✅ Verification Checklist

- [ ] PostgreSQL installed and running
- [ ] Database `assimilate_seg` created
- [ ] User `i_track` created with password
- [ ] `.env` file updated with DATABASE_URL
- [ ] Python dependencies installed (`pip install -r requirements.txt`)
- [ ] Connection tested (`psql` or Python)
- [ ] Application started (`python main.py`)
- [ ] Tables auto-created on startup
- [ ] Login page works

---

## 📚 Additional Resources

- [PostgreSQL Documentation](https://www.postgresql.org/docs/)
- [SQLAlchemy Documentation](https://docs.sqlalchemy.org/)
- [psycopg2 Documentation](https://www.psycopg.org/)

---

**Status**: ✅ Ready for PostgreSQL deployment!

Need help? Check the logs:
```bash
# Backend logs
python main.py

# PostgreSQL logs
psql postgresql://i_track:mypassword123@localhost:5432/assimilate_seg
```
