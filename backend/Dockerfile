# Use official Python image
FROM python:3.10-slim

# Install required system packages for psycopg2 and Cloud SQL sockets
RUN apt-get update && apt-get install -y \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy everything
COPY . .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Expose port (used by Cloud Run)
EXPOSE 8080

# Environment variables for Cloud Run
ENV PORT 8080
ENV CLOUD_SQL_CONNECTION_NAME=reference-tine-454310-e8:europe-southwest1:fyp
ENV INSTANCE_UNIX_SOCKET=/cloudsql/${CLOUD_SQL_CONNECTION_NAME}

# Create the mount point for Cloud SQL Unix socket (Cloud Run mounts it here)
RUN mkdir -p /cloudsql

# Run the Flask app
CMD ["python", "app.py"]