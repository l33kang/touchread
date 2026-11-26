#!/bin/bash
# Run all checks for Stage 2 pipeline

set -e

echo "=== Stage 2 Pipeline Checks ==="
echo

# 1. Python syntax check
echo "1. Checking Python syntax..."
python -m py_compile backend/app/main.py
python -m py_compile backend/app/ocr_engine.py
python -m py_compile backend/app/reading_order.py
python -m py_compile backend/app/clean_pdf.py
python -m py_compile backend/app/processing.py
python -m py_compile backend/app/tasks.py
python -m py_compile backend/app/upload.py
python -m py_compile backend/app/queue.py
python -m py_compile backend/app/stage2/__init__.py
python -m py_compile backend/app/stage2/normalize.py
python -m py_compile backend/app/stage2/preprocess.py
python -m py_compile backend/app/stage2/sentences.py
python -m py_compile backend/app/stage2/timing.py
python -m py_compile backend/app/stage2/translate.py
python -m py_compile backend/app/stage2/tts.py
python -m py_compile backend/app/stage2/pipeline.py
echo "   ✓ Python syntax OK"
echo

# 2. Type checking (if mypy available)
if command -v mypy &> /dev/null; then
    echo "2. Running mypy type checking..."
    mypy backend/app/ --ignore-missing-imports
    echo "   ✓ Type checking OK"
else
    echo "2. Skipping mypy (not installed)"
fi
echo

# 3. Run unit tests
echo "3. Running backend unit tests..."
cd backend
python -m pytest tests/ -v --tb=short
cd ..
echo "   ✓ Unit tests passed"
echo

# 4. Frontend checks
echo "4. Checking frontend..."
cd frontend
if [ -f "package.json" ]; then
    echo "   Installing dependencies..."
    npm ci --silent
    echo "   Running lint..."
    npm run lint
    echo "   Running type check..."
    npx tsc --noEmit
    echo "   ✓ Frontend checks passed"
else
    echo "   ✗ No package.json found"
    exit 1
fi
cd ..
echo

# 5. Feasibility check
echo "5. Running feasibility check..."
python scripts/feasibility_check.py
echo "   ✓ Feasibility check passed"
echo

# 6. Docker build test
echo "6. Testing Docker build..."
docker build -t readablepdf-stage2-test backend/
docker rmi readablepdf-stage2-test
echo "   ✓ Docker build successful"
echo

echo "=== All checks passed! ==="