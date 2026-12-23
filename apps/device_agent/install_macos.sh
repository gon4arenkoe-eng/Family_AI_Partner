#!/bin/zsh
set -e
python3 -m pip install -r ./apps/device_agent/requirements.txt
echo "DEVICE_AGENT_DEPS=PASS"
echo "macOS: grant Accessibility and Screen Recording permission to the terminal/Python process running FamAI Device Agent."
