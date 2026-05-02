# Base Image: Lightweight Python 3.11
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies (needed for some python packages like matplotlib)
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy all project files
COPY . .

# Expose ports for Dashboard (8050) and REST API (5000)
EXPOSE 8050
EXPOSE 5000

# Default command: Run the data ingestion and analysis pipeline
CMD ["python", "main.py"]
