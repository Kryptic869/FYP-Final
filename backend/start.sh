#!/bin/bash

# This script is used to start the backend server for the application.

set -e  # stop on error
# Save service account key to file
echo "$GOOGLE_CLOUD_KEY" > /tmp/key.json

# Downloading Cloud SQL Proxy (Linux version for Render)
curl -o /tmp/cloud_sql_proxy https://dl.google.com/cloudsql/cloud_sql_proxy.linux.amd64
chmod +x /tmp/cloud_sql_proxy
echo "Cloud SQL Proxy downloaded"

# Start the Cloud SQL Proxy in the background
/tmp/cloud_sql_proxy -instances=reference-tine-454310-e8:europe-southwest1:fyp=tcp:5432 -credential_file=/tmp/key.json &
echo "Cloud SQL Proxy started"

# Waiting for the Cloud SQL Proxy to start
sleep 5

# Start backend server (Flask application)
python app.py

echo "App ended!"