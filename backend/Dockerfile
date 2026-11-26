FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1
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

# Download tessdata_best language models
RUN curl -L \
    -o /usr/share/tesseract-ocr/5/tessdata/eng.traineddata \
    https://github.com/tesseract-ocr/tessdata_best/raw/main/eng.traineddata \
    && curl -L \
    -o /usr/share/tesseract-ocr/5/tessdata/kin.traineddata \
    https://github.com/tesseract-ocr/tessdata_best/raw/main/kin.traineddata \
    && curl -L \
    -o /usr/share/tesseract-ocr/5/tessdata/ara.traineddata \
    https://github.com/tesseract-ocr/tessdata_best/raw/main/ara.traineddata

WORKDIR /app

# Stage 1 dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Stage 2 dependencies
COPY requirements-stage2.txt .
RUN pip install --no-cache-dir -r requirements-stage2.txt

# Download NLTK evaluation data
RUN python -c "import nltk; nltk.download('punkt', quiet=True); nltk.download('punkt_tab', quiet=True)"

# Copy application
COPY . .

# Create application user and data directory
RUN useradd -m appuser && mkdir -p /data && chown -R appuser:appuser /data

RUN mkdir -p /home/appuser/.local/share/tts \
    && chown -R appuser:appuser /home/appuser/.local/share

USER appuser

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
