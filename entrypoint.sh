#!/bin/sh
set -e

# Run DB migrations / create tables
python db_create.py

# Start Gunicorn with Eventlet worker for Socket.IO support
exec gunicorn -k eventlet -w 1 "app:app" -b 0.0.0.0:5000
