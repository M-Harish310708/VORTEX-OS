#!/usr/bin/env bash
set -e
sudo apt-get update -y && sudo apt-get install -y python3-pip python3-venv
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
./venv/bin/playwright install chromium
./venv/bin/playwright install-deps chromium
echo "Setup complete! Set GEMINI_API_KEY and run: ./venv/bin/python vortex_cloud.py"
