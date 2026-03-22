# Docker Deployment Guide - Resume Screening RAG Pipeline

## Table of Contents
1. [Overview](#1-overview)
2. [Prerequisites](#2-prerequisites)
3. [Quick Start](#3-quick-start)
4. [Detailed Setup Instructions](#4-detailed-setup-instructions)
5. [Environment Configuration](#5-environment-configuration)
6. [Volume Management](#6-volume-management)
7. [Operations Guide](#7-operations-guide)
8. [Troubleshooting](#8-troubleshooting)
9. [Security Best Practices](#9-security-best-practices)
10. [Backup & Data Persistence](#10-backup--data-persistence)
11. [Advanced Configuration](#11-advanced-configuration)

---

## 1. Overview

### What is This Project?
The Resume Screening RAG Pipeline is an AI-powered system that assists hiring managers with resume screening using Large Language Models (LLMs) and Retrieval-Augmented Generation (RAG). The system intelligently matches resumes to job descriptions, analyzes candidate profiles, and provides data-driven hiring insights.

### Architecture
The system consists of three core layers:
- **Layer 1 (Ingestion)**: Resume data ingestion from PDFs, Word docs, or CSV files with PII anonymization
- **Layer 2 (Warehouse)**: Bronze/Silver/Gold data architecture with SQLite/PostgreSQL support
- **Layer 3 (Intelligence)**: RAG pipeline with FAISS vector search and LLM-powered analysis

### Why Docker?
- **Isolation**: Runs in a self-contained environment without affecting your system
- **Portability**: Works consistently across Windows, macOS, and Linux
- **Consistency**: Same environment in development and production
- **Easy Setup**: One command to build and run everything

### Resource Requirements
- **Memory**: 4GB maximum, 1GB reserved (configurable in docker-compose.yml)
- **Disk Space**: ~5GB total
  - Docker image: ~2GB
  - Application data: ~200MB (database + vectorstores + resumes)
  - HuggingFace cache: ~80MB
  - Buffer: ~3GB
- **CPU**: 2+ cores recommended for optimal performance

---

## 2. Prerequisites

### Required Software
- **Docker Engine**: Version 20.10 or higher
- **Docker Compose**: Version 2.0 or higher

**Installation guides:**
- [Docker Desktop for Windows](https://docs.docker.com/desktop/install/windows-install/)
- [Docker Desktop for Mac](https://docs.docker.com/desktop/install/mac-install/)
- [Docker Engine for Linux](https://docs.docker.com/engine/install/)

**Verify installation:**
```bash
docker --version            # Should show 20.10+
docker compose version      # Should show 2.0+
```

### API Key
You need an API key from one of these providers:
- **Nebius Token Factory** (recommended): https://tokenfactory.nebius.com
- **OpenAI**: https://platform.openai.com/api-keys

The default configuration uses Nebius, which provides access to open-source LLMs like `openai/gpt-oss-120b`.

### Disk Space
Verify you have at least 5GB available:
```bash
# Windows (PowerShell)
Get-PSDrive C | Select-Object Free

# macOS/Linux
df -h .
```

---

## 3. Quick Start

Get up and running in 5 steps:

```bash
# 1. Clone the repository
git clone https://github.com/Yash-Savaliya-17/KenexAI.git
cd KenexAI

# 2. Copy environment template
cp .env.example .env

# 3. Edit .env and add your API key
# Windows: notepad .env
# macOS: open -e .env
# Linux: nano .env

# 4. Build and start the application
docker compose up --build

# 5. Access the application
# Open http://localhost:8501 in your browser
```

**That's it!** The application should now be running.

To stop: Press `Ctrl+C` or run `docker compose down`

---

## 4. Detailed Setup Instructions

### Step 1: Clone the Repository

```bash
git clone https://github.com/Yash-Savaliya-17/KenexAI.git
cd KenexAI
```

### Step 2: Configure Environment Variables

1. **Copy the template:**
   ```bash
   cp .env.example .env
   ```

2. **Edit .env file:**
   Open `.env` in your preferred text editor and configure:

   **Required (must configure):**
   - `NEBIUS_API_KEY`: Your Nebius API key (format: `v1.xxxxx...`)

   **Optional (can use defaults):**
   - `LLM_BASE_URL`: API endpoint (default: Nebius)
   - `LLM_MODEL`: Model name (default: openai/gpt-oss-120b)
   - `MATCH_TOP_K`: Number of top matches (default: 10)

3. **Get your API key:**
   - **Nebius**: Go to https://tokenfactory.nebius.com → Sign up → Create API key
   - **OpenAI**: Go to https://platform.openai.com/api-keys → Create key

   If using OpenAI instead of Nebius:
   ```bash
   OPENAI_API_KEY = "sk-proj-xxxxx"
   LLM_BASE_URL = "https://api.openai.com/v1"
   LLM_MODEL = "gpt-4o-mini"
   ```

### Step 3: Verify Data Files

The repository includes pre-populated data (no setup needed):
- Resume dataset: 147MB (CSV + PDF files)
- FAISS vector index: 23MB (pre-built embeddings)
- SQLite database: 28MB (auto-initializes on first run)

**Verify data exists:**
```bash
ls -lh data/supplementary-data/pdf-resumes.csv    # Resume metadata
ls -lh vectorstore-pdf/                            # FAISS index
ls -lh warehouse.db                                # Database (if exists)
```

### Step 4: Build the Docker Image

Build the application container:
```bash
docker compose build
```

This will:
- Download Python 3.11-slim base image (~150MB)
- Install PyTorch CPU-only version (~200MB)
- Install project dependencies from requirements.txt
- Copy application source code
- Configure Streamlit and create entrypoint script

**Build time**: 5-10 minutes on first build (subsequent builds use cache)

### Step 5: Start the Application

**Option A: Foreground mode (recommended for first run)**
```bash
docker compose up
```
- Shows logs in real-time
- Press `Ctrl+C` to stop
- Good for debugging

**Option B: Background mode (detached)**
```bash
docker compose up -d
```
- Runs in background
- Use `docker compose logs -f resume` to view logs
- Use `docker compose down` to stop

### Step 6: Wait for Initialization

The application takes ~30-60 seconds to initialize:
1. Database initialization (creates tables)
2. HuggingFace model download (~80MB, one-time)
3. Streamlit server startup

**Check initialization status:**
```bash
# View logs
docker compose logs -f resume

# Wait for this message:
# "You can now view your Streamlit app in your browser."
```

### Step 7: Access the Application

Open your browser and navigate to:
- **Main UI**: http://localhost:8501
- **Health check**: http://localhost:8501/_stcore/health

The landing page shows the architecture overview with navigation to:
- **Chatbot**: AI-powered resume screening assistant
- **Analytics**: Recruitment metrics and visualizations
- **Matching**: Resume-to-job matching engine
- **Data Pipeline**: Data ingestion and processing
- **Dashboard**: Overview and statistics

---

## 5. Environment Configuration

Complete reference for all environment variables:

### Data Configuration

| Variable | Default | Required | Description |
|----------|---------|----------|-------------|
| `DATA_PATH` | `./data/supplementary-data/pdf-resumes.csv` | Yes | Path to resume metadata CSV |
| `FAISS_PATH` | `./vectorstore-pdf` | Yes | Path to FAISS vector index |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Yes | Sentence transformer for embeddings |

### LLM Configuration

| Variable | Default | Required | Description |
|----------|---------|----------|-------------|
| `NEBIUS_API_KEY` | (none) | **YES** | Nebius API key (format: `v1.xxxxx`) |
| `NIBUS_API_KEY` | `""` | No | Alternative spelling (deprecated) |
| `OPENAI_API_KEY` | `""` | Alternative | OpenAI API key if not using Nebius |
| `LLM_BASE_URL` | `https://api.tokenfactory.nebius.com/v1/` | Yes | LLM API endpoint |
| `LLM_MODEL` | `openai/gpt-oss-120b` | Yes | Model identifier |

### Vector Database Configuration

| Variable | Default | Required | Description |
|----------|---------|----------|-------------|
| `CHROMA_PATH` | `./chromadb` | Yes | ChromaDB storage path |
| `CHROMA_COLLECTION` | `resumes` | Yes | Collection name in ChromaDB |

### Relational Database Configuration

| Variable | Default | Required | Description |
|----------|---------|----------|-------------|
| `DB_URL` | `sqlite:///./warehouse.db` | Yes | Database connection string |

**Example PostgreSQL:**
```bash
DB_URL=postgresql://user:password@localhost:5432/resume_db
```

### Data Warehouse Configuration

| Variable | Default | Required | Description |
|----------|---------|----------|-------------|
| `BRONZE_PATH` | `./warehouse/bronze` | Yes | Bronze layer (raw data) storage |

### PII and Synthetic Data

| Variable | Default | Required | Description |
|----------|---------|----------|-------------|
| `PII_ENABLED` | `true` | No | Enable synthetic data for missing contact info |
| `PII_SEED` | `42` | No | Random seed for reproducible generation |

### Data Simulator

| Variable | Default | Required | Description |
|----------|---------|----------|-------------|
| `SIMULATOR_INTERVAL_SEC` | `2.0` | No | Streaming data simulator interval |

### Matching Configuration

| Variable | Default | Required | Description |
|----------|---------|----------|-------------|
| `MATCH_TOP_K` | `10` | No | Number of top candidates to return |

---

## 6. Volume Management

### Persistent Volumes (Bind Mounts)

Docker preserves data across container restarts using volume mounts:

| Host Path | Container Path | Size | Purpose |
|-----------|----------------|------|---------|
| `./warehouse.db` | `/app/warehouse.db` | ~28MB | SQLite database (applicants, jobs, matches) |
| `./chromadb/` | `/app/chromadb/` | ~442KB | ChromaDB vector database |
| `./vectorstore-pdf/` | `/app/vectorstore-pdf/` | ~23MB | FAISS index for PDF resumes |
| `./vectorstore-synthetic/` | `/app/vectorstore-synthetic/` | ~5MB | FAISS index for synthetic data |
| `./vectorstore/` | `/app/vectorstore/` | ~5MB | Generic vectorstore |
| `./data/` | `/app/data/` | ~147MB | Resume source data (CSV + PDFs) |
| `./warehouse/bronze/` | `/app/warehouse/bronze/` | Variable | Raw data layer ingestion |

### Named Volumes

| Volume Name | Container Path | Size | Purpose |
|-------------|----------------|------|---------|
| `resume-hf-cache` | `/app/.cache/huggingface` | ~80MB | HuggingFace model cache (persists across rebuilds) |

### Data Persistence Behavior

**What persists:**
- All bind-mounted data (databases, vectorstores, resume files)
- Named volumes (HuggingFace cache)
- Data survives `docker compose down` and `docker compose restart`

**What gets deleted:**
- Container state (logs, temporary files inside container)
- Data is **NOT** deleted unless you use `docker compose down -v` (dangerous!)

**Reset data to clean state:**
```bash
# ⚠️ WARNING: Deletes ALL data
docker compose down
rm -rf warehouse.db chromadb/ vectorstore-pdf/
docker volume rm resume-hf-cache

# Restart fresh
docker compose up --build
```

---

## 7. Operations Guide

### Starting the Application

**First time (build required):**
```bash
docker compose up --build
```

**Subsequent starts (faster):**
```bash
docker compose up
```

**Background mode (detached):**
```bash
docker compose up -d
```

**Rebuild after code changes:**
```bash
docker compose up --build
```

### Stopping the Application

**Graceful shutdown (preserves data):**
```bash
docker compose down
```

**Stop but keep containers (faster restart):**
```bash
docker compose stop
```

**Start stopped containers:**
```bash
docker compose start
```

**⚠️ DESTRUCTIVE: Delete everything including data:**
```bash
# WARNING: This deletes all volumes including your database!
docker compose down -v
```

### Monitoring & Logs

**View all logs:**
```bash
docker compose logs
```

**Follow logs in real-time:**
```bash
docker compose logs -f resume
```

**View last 100 lines:**
```bash
docker compose logs --tail=100 resume
```

**Check container status:**
```bash
docker compose ps
```

**View resource usage (CPU, memory, I/O):**
```bash
docker stats resume-screening-app
```

**Watch logs for errors:**
```bash
docker compose logs -f resume | grep -i error
```

### Accessing the Application

**Web UI:**
- Main page: http://localhost:8501
- Chatbot: http://localhost:8501/Chatbot
- Analytics: http://localhost:8501/Analytics
- Matching: http://localhost:8501/Matching

**Health check endpoint:**
```bash
curl http://localhost:8501/_stcore/health
```

**Container shell access:**
```bash
docker compose exec resume bash
```

**Run Python commands inside container:**
```bash
docker compose exec resume python -c "from warehouse.database import get_session; print('DB connected')"
```

---

## 8. Troubleshooting

### Issue 1: Port 8501 Already in Use

**Symptoms:**
```
Error: Bind for 0.0.0.0:8501 failed: port is already allocated
```

**Solutions:**

**Option A: Find and stop the conflicting process**
```bash
# Windows
netstat -ano | findstr :8501

# macOS/Linux
lsof -i :8501

# Kill the process (replace PID)
kill <PID>
```

**Option B: Use a different port**

Edit `docker-compose.yml`:
```yaml
ports:
  - "8502:8501"  # Host port 8502 → Container port 8501
```

Then access: http://localhost:8502

### Issue 2: Container Starts But UI Not Loading

**Symptoms:**
- Browser shows "connection refused" or loading forever
- Container is running but no web interface

**Diagnosis:**
```bash
# Check container status
docker compose ps

# View logs for errors
docker compose logs resume

# Test health endpoint
curl http://localhost:8501/_stcore/health

# Check if Streamlit is listening
docker compose exec resume netstat -tln | grep 8501
```

**Solutions:**
1. **Wait 60 seconds** - Initialization takes time (model download, DB setup)
2. **Check API key** - Invalid keys cause startup failures
3. **Restart container** - `docker compose restart resume`
4. **Rebuild image** - `docker compose up --build`

### Issue 3: API Key Error / LLM Not Responding

**Symptoms:**
```
Error: Invalid authentication credentials
Error: API key not found
```

**Solutions:**

1. **Verify API key in .env:**
   ```bash
   grep NEBIUS_API_KEY .env
   ```
   Should show: `NEBIUS_API_KEY = "v1.xxxxx..."`

2. **Check API key format:**
   - Nebius keys start with `v1.`
   - OpenAI keys start with `sk-`

3. **Test API endpoint:**
   ```bash
   # Nebius
   curl -H "Authorization: Bearer v1.xxxxx" https://api.tokenfactory.nebius.com/v1/models

   # OpenAI
   curl -H "Authorization: Bearer sk-xxxxx" https://api.openai.com/v1/models
   ```

4. **Verify environment inside container:**
   ```bash
   docker compose exec resume env | grep -E "NEBIUS|LLM"
   ```

5. **Restart with fresh .env:**
   ```bash
   docker compose down
   docker compose up -d
   ```

### Issue 4: Out of Memory Errors

**Symptoms:**
```
Container killed
Memory allocation failed
Process died with exit code 137
```

**Solutions:**

**Increase memory limit** in `docker-compose.yml`:
```yaml
deploy:
  resources:
    limits:
      memory: 8G  # Increase from 4G
    reservations:
      memory: 2G  # Increase from 1G
```

**Check current memory usage:**
```bash
docker stats resume-screening-app --no-stream
```

**Free up system memory:**
- Close unnecessary applications
- Docker Desktop: Increase memory allocation in Settings → Resources

### Issue 5: Database Locked Errors

**Symptoms:**
```
sqlite3.OperationalError: database is locked
```

**Solutions:**

1. **Ensure single container access:**
   ```bash
   docker compose ps  # Should show only one resume container
   ```

2. **Kill orphaned processes:**
   ```bash
   docker compose down
   docker compose up -d
   ```

3. **Check file permissions:**
   ```bash
   # Linux/macOS
   chmod 644 warehouse.db
   ```

4. **Switch to PostgreSQL** for multi-instance deployments (see Advanced Configuration)

### Issue 6: Vector Index Not Found

**Symptoms:**
```
Error: FAISS index not found at ./vectorstore-pdf/index.faiss
```

**Solutions:**

1. **Verify index files exist:**
   ```bash
   ls -lh vectorstore-pdf/
   # Should show: index.faiss, index.pkl
   ```

2. **Check volume mounts:**
   ```bash
   docker compose config
   # Verify vectorstore-pdf is mounted correctly
   ```

3. **Rebuild vector index:**
   ```bash
   docker compose exec resume python scripts/build_index.py
   ```

4. **Ensure correct FAISS_PATH in .env:**
   ```bash
   FAISS_PATH = "./vectorstore-pdf"  # Must match your data
   ```

### Issue 7: Permission Denied on Volumes

**Symptoms:**
```
Permission denied: '/app/warehouse.db'
Cannot write to /app/chromadb
```

**Solutions:**

**Linux/macOS:**
```bash
# Set correct permissions
chmod -R 755 warehouse.db chromadb vectorstore-pdf data/

# Or change ownership to Docker user (UID 1000)
sudo chown -R 1000:1000 warehouse.db chromadb vectorstore-pdf data/
```

**Windows/macOS with Docker Desktop:**
- Open Docker Desktop → Settings → Resources → File Sharing
- Ensure project directory is shared with Docker
- Restart Docker Desktop

### General Debugging Commands

```bash
# Inspect container configuration
docker inspect resume-screening-app

# Check volume mounts
docker compose config

# View environment variables inside container
docker compose exec resume env

# Test database connection
docker compose exec resume python -c "from warehouse.database import init_db; init_db()"

# Check Python packages installed
docker compose exec resume pip list

# View Streamlit logs only
docker compose logs resume | grep streamlit
```

---

## 9. Security Best Practices

### Environment Variables & Secrets

**DO:**
- ✅ Use `.env.example` as template (no real secrets)
- ✅ Keep `.env` file local only (gitignored)
- ✅ Rotate API keys every 90 days
- ✅ Use minimum required permissions for API keys
- ✅ Use Docker secrets for production deployments

**DON'T:**
- ❌ Never commit `.env` to version control
- ❌ Never hardcode API keys in source code
- ❌ Never share `.env` file via email/chat
- ❌ Never use production keys in development

### Network Security

**Local Development (Current Setup):**
- Application binds to `0.0.0.0:8501` inside container
- Port mapped to `localhost:8501` on host
- Not exposed to external network by default

**Production Deployment:**

1. **Use HTTPS with reverse proxy:**
   ```yaml
   # docker-compose.prod.yml
   services:
     nginx:
       image: nginx:alpine
       ports:
         - "443:443"
       volumes:
         - ./nginx.conf:/etc/nginx/nginx.conf:ro
         - ./ssl:/etc/nginx/ssl:ro

     resume:
       expose:
         - "8501"  # Internal only, not published
   ```

2. **Configure firewall rules:**
   ```bash
   # Only allow localhost access
   sudo ufw deny 8501/tcp
   ```

3. **Add authentication layer** (Streamlit doesn't have built-in auth)

### Container Security

**Current security features:**
- ✅ Runs as non-root user (`appuser`, UID 1000, GID 1000)
- ✅ Minimal base image (Python 3.11-slim)
- ✅ Build tools removed after installation (smaller attack surface)
- ✅ Health checks enabled (auto-restart on failures)
- ✅ Resource limits enforced (4GB memory cap)

**Additional hardening (optional):**
```yaml
# docker-compose.yml
services:
  resume:
    read_only: true  # Read-only root filesystem
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    cap_add:
      - NET_BIND_SERVICE
```

**Scan image for vulnerabilities:**
```bash
docker scan resume-screening-app
```

### Data Protection

**Resume data contains Personally Identifiable Information (PII):**
- Full names, contact information, work history
- Must comply with GDPR (EU), CCPA (California), and other privacy laws

**Best practices:**
1. **Use synthetic data for demos:**
   ```bash
   PII_ENABLED = true  # Generates fake emails/phones for missing data
   ```

2. **Encrypt sensitive data at rest** (production):
   - Use encrypted volumes
   - Enable database encryption
   - Store backups encrypted

3. **Minimize data retention:**
   - Delete old resume data regularly
   - Implement data retention policies
   - Provide data deletion on request (GDPR "right to be forgotten")

4. **Access controls:**
   - Limit who can access the application
   - Audit logs for data access
   - Use authentication and authorization

### API Key Management

**Security checklist:**
- ✅ API keys stored in `.env` (not in code)
- ✅ `.env` is gitignored
- ✅ Use service accounts with least privilege
- ✅ Monitor API usage for anomalies
- ✅ Set spending limits on API accounts
- ✅ Implement rate limiting to prevent abuse

**Rotate API keys regularly:**
```bash
# 1. Generate new key at provider website
# 2. Update .env
nano .env

# 3. Restart container
docker compose restart resume
```

---

## 10. Backup & Data Persistence

### What to Backup

**Critical data (required for recovery):**
```bash
./warehouse.db          # SQLite database - 28MB
./vectorstore-pdf/      # FAISS vector index - 23MB
./chromadb/             # ChromaDB vector store - 442KB
```

**Optional data (can be regenerated):**
```bash
./data/                 # Source resume data - 147MB
./vectorstore-synthetic/ # Alternative index - 5.2MB
```

### Backup Script

Create `backup.sh` in project root:

```bash
#!/bin/bash
set -e

BACKUP_DIR="backup_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"

echo "Creating backup: $BACKUP_DIR"

# Backup critical data
echo "Backing up database..."
cp warehouse.db "$BACKUP_DIR/" 2>/dev/null || echo "Skip: warehouse.db not found"

echo "Backing up FAISS index..."
cp -r vectorstore-pdf "$BACKUP_DIR/" 2>/dev/null || echo "Skip: vectorstore-pdf not found"

echo "Backing up ChromaDB..."
cp -r chromadb "$BACKUP_DIR/" 2>/dev/null || echo "Skip: chromadb not found"

# Optional: backup source data
echo "Backing up source data..."
cp -r data "$BACKUP_DIR/" 2>/dev/null || echo "Skip: data not found"

# Compress backup
echo "Compressing backup..."
tar -czf "${BACKUP_DIR}.tar.gz" "$BACKUP_DIR"
rm -rf "$BACKUP_DIR"

echo "✓ Backup created: ${BACKUP_DIR}.tar.gz"
ls -lh "${BACKUP_DIR}.tar.gz"
```

**Usage:**
```bash
chmod +x backup.sh
./backup.sh
```

### Restore Procedure

```bash
# 1. Stop the application
docker compose down

# 2. Extract backup
tar -xzf backup_YYYYMMDD_HHMMSS.tar.gz

# 3. Restore files
cp backup_YYYYMMDD_HHMMSS/warehouse.db ./
cp -r backup_YYYYMMDD_HHMMSS/vectorstore-pdf ./
cp -r backup_YYYYMMDD_HHMMSS/chromadb ./
# Optional: restore source data
cp -r backup_YYYYMMDD_HHMMSS/data ./

# 4. Restart application
docker compose up -d

# 5. Verify data restored
curl http://localhost:8501/_stcore/health
```

### Automated Backup Schedule (Optional)

**Using cron (Linux/macOS):**
```bash
# Edit crontab
crontab -e

# Add daily backup at 2 AM
0 2 * * * cd /path/to/resume && ./backup.sh

# Add weekly backup every Sunday
0 2 * * 0 cd /path/to/resume && ./backup.sh
```

**Using Windows Task Scheduler:**
- Create a scheduled task to run `backup.sh` via Git Bash

### Volume Inspection

**List all Docker volumes:**
```bash
docker volume ls | grep resume
```

**Inspect named volume:**
```bash
docker volume inspect resume-hf-cache
```

**Check volume disk usage:**
```bash
docker system df -v
```

---

## 11. Advanced Configuration

### Custom Port Mapping

Change the host port (useful if 8501 is in use):

**Edit `docker-compose.yml`:**
```yaml
services:
  resume:
    ports:
      - "80:8501"      # Access on http://localhost
      - "3000:8501"    # Or any other port
```

### PostgreSQL Instead of SQLite

For production or multi-instance deployments:

**Add PostgreSQL service to `docker-compose.yml`:**
```yaml
services:
  postgres:
    image: postgres:15-alpine
    container_name: resume-postgres
    environment:
      POSTGRES_DB: resume_db
      POSTGRES_USER: resume_user
      POSTGRES_PASSWORD: secure_password_change_me
    volumes:
      - pgdata:/var/lib/postgresql/data
    ports:
      - "5432:5432"
    restart: unless-stopped

  resume:
    depends_on:
      - postgres
    # ... rest of resume service config

volumes:
  pgdata:
    name: resume-postgres-data
  hf_cache:
    name: resume-hf-cache
```

**Update `.env`:**
```bash
DB_URL=postgresql://resume_user:secure_password_change_me@postgres:5432/resume_db
```

### Development Mode (Auto-Reload)

Mount source code as volumes for live editing:

**Create `docker-compose.dev.yml`:**
```yaml
services:
  resume:
    volumes:
      # Mount source code for hot reload
      - ./ui:/app/ui:ro
      - ./config:/app/config:ro
      - ./rag:/app/rag:ro
      - ./pipeline:/app/pipeline:ro
      - ./matching:/app/matching:ro
      - ./warehouse:/app/warehouse:ro

    # Enable Streamlit auto-reload
    environment:
      - STREAMLIT_SERVER_FILE_WATCHER_TYPE=poll
```

**Usage:**
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up
```

Now code changes trigger automatic reloads!

### Multi-Container Scaling (Load Balancing)

For high-traffic deployments:

**Add nginx load balancer:**
```yaml
services:
  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      - resume

  resume:
    deploy:
      replicas: 3  # Run 3 instances
    ports: []  # Don't expose directly
    expose:
      - "8501"
```

**Create `nginx.conf`:**
```nginx
upstream streamlit {
    server resume:8501 max_fails=3 fail_timeout=30s;
}

server {
    listen 80;

    location / {
        proxy_pass http://streamlit;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
    }
}
```

### Resource Constraints

Fine-tune CPU and memory allocation:

**Edit `docker-compose.yml`:**
```yaml
deploy:
  resources:
    limits:
      cpus: '2.0'      # Maximum 2 CPU cores
      memory: 8G       # Maximum 8GB RAM
    reservations:
      cpus: '0.5'      # Minimum 0.5 CPU cores
      memory: 1G       # Minimum 1GB RAM
```

### Custom Dockerfile Modifications

**Add system packages:**
```dockerfile
# In Dockerfile, after line 14
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        build-essential \
        libsqlite3-dev \
        curl \
        git \              # Add git
        vim \              # Add editor
    && rm -rf /var/lib/apt/lists/*
```

**Use GPU acceleration (if available):**
```dockerfile
# Replace line 25-26 with CUDA-enabled PyTorch
RUN pip install --no-cache-dir \
    torch torchvision --index-url https://download.pytorch.org/whl/cu118
```

### HTTPS with Self-Signed Certificate

**Generate certificate:**
```bash
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout ssl/key.pem -out ssl/cert.pem \
  -subj "/CN=localhost"
```

**Update Dockerfile entrypoint (line 61):**
```dockerfile
RUN printf '#!/bin/bash\nset -e\npython init_db.py\nexec streamlit run ui/app.py --server.port=8501 --server.address=0.0.0.0 --server.sslCertFile=/app/ssl/cert.pem --server.sslKeyFile=/app/ssl/key.pem\n' > /app/entrypoint.sh
```

**Mount SSL certificates:**
```yaml
volumes:
  - ./ssl:/app/ssl:ro
```

**Access via:** https://localhost:8501

### Environment-Specific Configurations

**Create multiple compose files:**
```bash
docker-compose.yml       # Base configuration
docker-compose.dev.yml   # Development overrides
docker-compose.prod.yml  # Production overrides
```

**Run with specific environment:**
```bash
# Development
docker compose -f docker-compose.yml -f docker-compose.dev.yml up

# Production
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

---

## Appendix: Quick Reference

### Essential Commands
```bash
# Start
docker compose up -d

# Stop
docker compose down

# Logs
docker compose logs -f resume

# Rebuild
docker compose up --build

# Shell access
docker compose exec resume bash

# Health check
curl http://localhost:8501/_stcore/health

# Restart
docker compose restart resume

# Clean everything (⚠️ deletes data)
docker compose down -v
docker system prune -a
```

### Useful Docker Commands
```bash
# List running containers
docker ps

# List all containers (including stopped)
docker ps -a

# Remove stopped containers
docker container prune

# View images
docker images

# Remove unused images
docker image prune -a

# Disk usage
docker system df

# Clean up everything (⚠️ removes all unused Docker data)
docker system prune -a --volumes
```

### File Locations Inside Container
```
/app/                           # Application root
/app/ui/app.py                  # Main Streamlit app
/app/warehouse.db               # SQLite database
/app/vectorstore-pdf/           # FAISS index
/app/chromadb/                  # ChromaDB
/app/data/                      # Resume data
/app/.cache/huggingface/        # Model cache
/app/entrypoint.sh              # Startup script
```

---

## Support & Contributions

- **Issues**: https://github.com/Yash-Savaliya-17/KenexAI/issues
- **Original Project**: https://github.com/Hungreeee/Resume-Screening-RAG-Pipeline
- **Documentation**: See README.md for project overview

For questions or contributions, please open an issue on GitHub.
