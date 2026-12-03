FROM python:3.12-slim

WORKDIR /app

# Install dependencies first to leverage Docker layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

# Store the SQLite database inside a dedicated directory for clean volume mounting
RUN mkdir -p /app/data
ENV DB_PATH=/app/data/cs2_stats.db

EXPOSE 5000

CMD ["python", "app.py"]
