FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1
ENV TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata/
ENV DEBIAN_FRONTEND=noninteractive

# Install Tesseract, PDF processing tools, and audio/system libraries
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    fonts-dejavu-core \
    fonts-dejavu-extra \
    fonts-noto \
    ghostscript \
    qpdf \
    unpaper \
    pngquant \
    libgl1 \
    libglib2.0-0 \
    curl \
    ffmpeg \
    libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

# Install Tesseract language data
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        tesseract-ocr-eng \
        tesseract-ocr-ara \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Stage 1 dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install matching CPU-only PyTorch and TorchAudio versions
RUN pip install --no-cache-dir \
    torch==2.10.0 \
    torchaudio==2.10.0 \
    --index-url https://download.pytorch.org/whl/cpu

# Stage 2 dependencies
COPY requirements-stage2.txt .
RUN pip install \
    --no-cache-dir \
    --default-timeout=120 \
    --retries=10 \
    -r requirements-stage2.txt

# Download NLTK evaluation data
RUN python -c "import nltk; nltk.download('punkt', quiet=True); nltk.download('punkt_tab', quiet=True)"

# Copy application
COPY . .

# Create application user and data directory
RUN useradd -m appuser && mkdir -p /data && chown -R appuser:appuser /data

RUN mkdir -p /home/appuser/.local/share/tts /home/appuser/.cache/huggingface \
    && chown -R appuser:appuser /home/appuser/.local/share /home/appuser/.cache

USER appuser

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
