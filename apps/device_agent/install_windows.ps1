$ErrorActionPreference = "Stop"
python -m pip install -r ".\apps\device_agent\requirements.txt"
Write-Host "DEVICE_AGENT_DEPS=PASS"
Write-Host "Windows: allow Python/FamAI through any OS prompts if screen/input control is requested."
