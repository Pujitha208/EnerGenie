FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY pyproject.toml README.md ./
COPY src/ ./src/
COPY frontend/ ./frontend/
COPY data/knowledge_base/ ./data/knowledge_base/
COPY data/sample_bills/ ./data/sample_bills/

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir .

EXPOSE 8000 8501

CMD ["uvicorn", "energenie.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
