#!/bin/bash
while true; do
    echo "Starting Uvicorn at $(date)"
    uvicorn main:app --host 0.0.0.0 --port 8000 --reload
    echo "Uvicorn exited with code $?, restarting in 2 seconds..."
    sleep 2
done
