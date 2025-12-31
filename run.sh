#!/bin/bash

# Activate virtual environment and run fantasy recap script
# Usage: ./run.sh [week_number]
if [ "$#" -gt 0 ]; then
    source venv/bin/activate && python fantasy-recap-agent.py "$1"
else
    source venv/bin/activate && python fantasy-recap-agent.py
fi