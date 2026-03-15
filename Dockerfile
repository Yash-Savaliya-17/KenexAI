FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_PORT=8501 \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    HF_HOME=/app/.cache/huggingface \
    PYTHONPATH=/app

WORKDIR /app

# System dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        build-essential \
        libsqlite3-dev \
        curl \
    && rm -rf /var/lib/apt/lists/*

# Upgrade pip to avoid hash-mismatch issues
RUN pip install --no-cache-dir --upgrade pip

# Install PyTorch CPU-only first (avoids ~2 GB CUDA pull)
RUN pip install --no-cache-dir \
    torch --extra-index-url https://download.pytorch.org/whl/cpu

# Install project dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --no-build-isolation -r requirements.txt

# Remove build tools to shrink image
RUN apt-get purge -y build-essential && \
    apt-get autoremove -y && \
    rm -rf /var/lib/apt/lists/*

# Application source code
COPY ui/ ./ui/
COPY config/ ./config/
COPY pipeline/ ./pipeline/
COPY ingestion/ ./ingestion/
COPY matching/ ./matching/
COPY rag/ ./rag/
COPY scripts/ ./scripts/
COPY demo/ ./demo/
COPY evaluation/ ./evaluation/
COPY preprocessing/ ./preprocessing/
COPY layer1_ingestion/ ./layer1_ingestion/
COPY layer2_warehouse/ ./layer2_warehouse/
COPY layer3_intelligence/ ./layer3_intelligence/
COPY layer4_presentation/ ./layer4_presentation/
COPY init_db.py .

# Copy warehouse Python modules only (bronze data is volume-mounted)
COPY warehouse/__init__.py warehouse/database.py warehouse/models.py warehouse/queries.py ./warehouse/

# Streamlit theme config (no secrets)
COPY .streamlit/config.toml .streamlit/config.toml

# Entrypoint: init DB then launch Streamlit
RUN printf '#!/bin/bash\nset -e\npython init_db.py\nexec streamlit run ui/app.py --server.port=${STREAMLIT_SERVER_PORT:-8501} --server.address=0.0.0.0\n' > /app/entrypoint.sh && \
    chmod +x /app/entrypoint.sh

# Create runtime directories (must exist before volume mounts)
RUN mkdir -p /app/.cache/huggingface/hub \
             /app/warehouse/bronze \
             /app/chromadb \
             /app/data

# Non-root user for security
RUN groupadd --gid 1000 appuser && \
    useradd --uid 1000 --gid appuser --create-home appuser && \
    chown -R appuser:appuser /app

USER appuser

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl --fail http://localhost:8501/_stcore/health || exit 1

ENTRYPOINT ["/app/entrypoint.sh"]
