FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# System dependencies for OCR (Tesseract)
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    poppler-utils \
    libmagic1 \
    && rm -rf /var/lib/apt/lists/*

# Install build tools
RUN pip install --upgrade pip build wheel hatchling

# Copy project definition
COPY pyproject.toml README.md ./

# Install project dependencies
# A trick to install dependencies without source code first
RUN pip install pydantic-settings fastapi uvicorn pydantic python-multipart structlog opentelemetry-api opentelemetry-sdk opentelemetry-instrumentation-fastapi opentelemetry-exporter-otlp prometheus-client docling pypdf python-docx pytesseract pdf2image phonenumbers python-magic

# Copy project source
COPY src/ ./src/
COPY data/ ./data/

# Install the app itself
RUN pip install -e .

EXPOSE 8000

CMD ["uvicorn", "resume_ingestion.main:app", "--host", "0.0.0.0", "--port", "8000"]
