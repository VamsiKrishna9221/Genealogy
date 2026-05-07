FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code and config
COPY app/ ./app/
COPY config_1.yaml config_2.yaml config_3.yaml ./

# Data files are mounted at runtime via docker-compose volume
EXPOSE 3002

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "3002"]
