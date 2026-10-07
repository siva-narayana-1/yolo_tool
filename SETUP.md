# ⚡ Quick Setup Guide

## 🚀 One-Command Setup (Copy & Paste)

### **Option 1: Local PostgreSQL Setup**

**Windows (PowerShell - Admin):**
```powershell
# 1. Install PostgreSQL (one time only)
choco install postgresql

# 2. Create database
psql -U postgres -c "CREATE DATABASE assimilate_seg; CREATE USER i_track WITH PASSWORD 'mypassword123'; GRANT ALL PRIVILEGES ON DATABASE assimilate_seg TO i_track;"

# 3. Navigate to project
cd C:\Users\sivan\OneDrive\Desktop\seg_tool\backend

# 4. Create .env file
@"
DATABASE_URL=postgresql://i_track:mypassword123@localhost:5432/assimilate_seg
BACKEND_URL=http://127.0.0.1:8000
CORS_ORIGINS=*
"@ | Out-File -Encoding UTF8 .env

# 5. Install dependencies
pip install -r requirements.txt

# 6. Initialize database
python init_db.py --with-test-user

# 7. Start backend
python main.py
```

**Linux/macOS:**
```bash
# 1. Install PostgreSQL
# Ubuntu: sudo apt-get install postgresql postgresql-contrib
# macOS: brew install postgresql

# 2. Create database
psql -U postgres << EOF
CREATE DATABASE assimilate_seg;
CREATE USER i_track WITH PASSWORD 'mypassword123';
GRANT ALL PRIVILEGES ON DATABASE assimilate_seg TO i_track;
EOF

# 3. Navigate to project
cd /path/to/seg_tool/backend

# 4. Create .env file
cat > .env << EOF
DATABASE_URL=postgresql://i_track:mypassword123@localhost:5432/assimilate_seg
BACKEND_URL=http://127.0.0.1:8000
CORS_ORIGINS=*
EOF

# 5. Install dependencies
pip install -r requirements.txt

# 6. Initialize database
python init_db.py --with-test-user

# 7. Start backend
python main.py
```

---

### **Option 2: Remote PostgreSQL Setup** (44.222.126.134)

**Update your .env:**
```env
DATABASE_URL=postgresql://i_track:mypassword123@44.222.126.134:5432/assimilate_seg
BACKEND_URL=http://127.0.0.1:8000
CORS_ORIGINS=*
```

**Then run:**
```bash
python init_db.py --with-test-user
python main.py
```

---

## 📋 Step-by-Step Commands

### **1️⃣ Install PostgreSQL**

**Windows:**
```powershell
# Using Chocolatey (recommended)
choco install postgresql

# Or download from: https://www.postgresql.org/download/windows/
```

**Linux (Ubuntu/Debian):**
```bash
sudo apt-get update
sudo apt-get install postgresql postgresql-contrib
sudo systemctl start postgresql
```

**macOS:**
```bash
brew install postgresql
brew services start postgresql
```

---

### **2️⃣ Create Database**

**Option A: Using `init_db.py` (Python - Recommended)**
```bash
cd backend
python init_db.py
```

**Option B: Using psql (Command Line)**
```bash
psql -U postgres << EOF
CREATE DATABASE assimilate_seg;
CREATE USER i_track WITH PASSWORD 'mypassword123';
ALTER ROLE i_track SET client_encoding TO 'utf8';
ALTER ROLE i_track SET default_transaction_isolation TO 'read committed';
GRANT ALL PRIVILEGES ON DATABASE assimilate_seg TO i_track;
EOF
```

**Option C: One-Liner**
```bash
psql -U postgres -c "CREATE DATABASE assimilate_seg; CREATE USER i_track WITH PASSWORD 'mypassword123'; GRANT ALL PRIVILEGES ON DATABASE assimilate_seg TO i_track;"
```

---

### **3️⃣ Create .env File**

**Windows (PowerShell):**
```powershell
cd backend
@"
DATABASE_URL=postgresql://i_track:mypassword123@localhost:5432/assimilate_seg
BACKEND_URL=http://127.0.0.1:8000
CORS_ORIGINS=*
"@ | Out-File -Encoding UTF8 .env
```

**Linux/macOS:**
```bash
cd backend
cat > .env << EOF
DATABASE_URL=postgresql://i_track:mypassword123@localhost:5432/assimilate_seg
BACKEND_URL=http://127.0.0.1:8000
CORS_ORIGINS=*
EOF
```

---

### **4️⃣ Install Python Dependencies**

```bash
cd backend
pip install -r requirements.txt
```

---

### **5️⃣ Initialize Database (Python)**

**Create tables and test user:**
```bash
python init_db.py --with-test-user
```

**Or just create tables:**
```bash
python init_db.py
```

**Or use Python interactively:**
```python
from database import db_manager
db_manager.create_user("testuser", "test@example.com", "password123", "Test User")
```

---

### **6️⃣ Start Backend**

```bash
python main.py
```

**Expected output:**
```
============================================================
Assimilate Vision Backend - Startup
============================================================

Initializing database...
✓ Database ready

Initializing segmentation service...
✓ Segmentation service ready

Features enabled:
✓ Multi-user support with authentication
✓ Request queueing (max 3 concurrent)
✓ Database-backed user sessions
✓ Inference logging & statistics
✓ CORS enabled for frontend
============================================================

Uvicorn running on http://127.0.0.1:8000
```

---

### **7️⃣ Start Frontend (In New Terminal)**

```bash
cd frontend
npm run dev
```

**Open in browser:** http://localhost:5173

---

## 🧪 Verify Setup

### **Test Database Connection:**
```bash
psql postgresql://i_track:mypassword123@localhost:5432/assimilate_seg
```

### **Test from Python:**
```python
from database import db_manager, SessionLocal
db = SessionLocal()
users = db.query(User).count()
print(f"✓ Database connected! Users: {users}")
```

### **Test API:**
```bash
curl http://127.0.0.1:8000/health
```

Expected response:
```json
{
  "status": "healthy",
  "service": "Assimilate Vision Backend",
  "multi_user": true,
  "request_queue": "enabled"
}
```

---

## 📝 Configuration Reference

### **.env Variables**

| Variable | Example | Purpose |
|----------|---------|---------|
| `DATABASE_URL` | `postgresql://user:pass@localhost:5432/db` | PostgreSQL connection |
| `BACKEND_URL` | `http://127.0.0.1:8000` | Backend application URL |
| `CORS_ORIGINS` | `*` | Allow all origins (or comma-separated list) |

### **Database Credentials** (Default)

| Field | Value |
|-------|-------|
| Host | localhost (or 127.0.0.1) |
| Port | 5432 |
| Database | assimilate_seg |
| User | i_track |
| Password | mypassword123 |

---

## 🚀 First-Time User Login

**After starting the app:**

1. Open: http://localhost:5173
2. Click "Register here"
3. Fill in details:
   - Username: `your_username`
   - Email: `your@email.com`
   - Password: `at_least_8_characters`
4. Click Register
5. Login with credentials

**Or use test user (if created):**
- Username: `testuser`
- Password: `testpassword123`

---

## ✅ Checklist

- [ ] PostgreSQL installed
- [ ] Database `assimilate_seg` created
- [ ] User `i_track` created
- [ ] `.env` file created with correct DATABASE_URL
- [ ] Dependencies installed (`pip install -r requirements.txt`)
- [ ] Database initialized (`python init_db.py`)
- [ ] Backend running (`python main.py`)
- [ ] Frontend running (`npm run dev`)
- [ ] Can access http://localhost:5173
- [ ] Can register/login

---

## 🐛 Troubleshooting

### **"psql: command not found"**
- Add PostgreSQL to PATH
- Or use full path: `C:\Program Files\PostgreSQL\15\bin\psql`

### **"could not connect to server"**
- Check PostgreSQL is running
- Linux: `sudo systemctl status postgresql`
- macOS: `brew services list`
- Windows: Check Services app

### **"role 'i_track' does not exist"**
- Create user: `psql -U postgres -c "CREATE USER i_track WITH PASSWORD 'mypassword123';"`

### **"database does not exist"**
- Create database: `psql -U postgres -c "CREATE DATABASE assimilate_seg;"`

### **"ERROR: permission denied"**
- Grant permissions: `psql -U postgres -c "GRANT ALL PRIVILEGES ON DATABASE assimilate_seg TO i_track;"`

### **"ModuleNotFoundError: No module named 'sqlalchemy'"**
- Install: `pip install sqlalchemy psycopg2-binary`

---

## 📚 Next Steps

1. ✅ Setup complete
2. 📖 Read: `START_HERE.md`
3. 🎯 Try: Backend API at http://127.0.0.1:8000/docs
4. 📊 Monitor: http://127.0.0.1:8000/api/stats/all
5. 🎨 Use frontend: http://localhost:5173

---

## 🎯 Quick Commands Summary

```bash
# Complete setup in one script (edit as needed):
# Windows
choco install postgresql
psql -U postgres -c "CREATE DATABASE assimilate_seg; CREATE USER i_track WITH PASSWORD 'mypassword123'; GRANT ALL PRIVILEGES ON DATABASE assimilate_seg TO i_track;"
cd backend
echo "DATABASE_URL=postgresql://i_track:mypassword123@localhost:5432/assimilate_seg`nBACKEND_URL=http://127.0.0.1:8000`nCORS_ORIGINS=*" | Out-File .env
pip install -r requirements.txt
python init_db.py --with-test-user
python main.py

# In new terminal:
cd frontend
npm run dev

# Open browser: http://localhost:5173
```

---

**🎉 Ready to go!** Your segmentation tool is now fully set up and ready to use.

Need help? Check the documentation:
- `POSTGRES_SETUP.md` - Detailed PostgreSQL setup
- `QUICKSTART.md` - Quick reference
- `START_HERE.md` - First steps
