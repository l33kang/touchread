
FROM python:3.12-slim

WORKDIR /experiment

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir \
    easyocr==1.7.2 \
    opencv-python-headless \
    pillow

CMD ["python", "--version"]
