FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MPLCONFIGDIR=/tmp/matplotlib

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY scripts/ ./scripts/
COPY deploy/ ./deploy/
COPY data/Web-Mining/s2st/slr/ ./data/Web-Mining/s2st/slr/
COPY data/Web-Mining/s2st/citations/ ./data/Web-Mining/s2st/citations/
COPY data/Web-Mining/s2st/graphs/ ./data/Web-Mining/s2st/graphs/

EXPOSE 8000

CMD ["uvicorn", "deploy.bibliometric_server:app", "--host", "0.0.0.0", "--port", "8000"]
