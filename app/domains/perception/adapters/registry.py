import os

from .computer_agent import ComputerAgentAdapter
from .home_assistant import HomeAssistantAdapter


def get_adapter(name: str):
    if name == "home_assistant":
        url, token = os.getenv("HOME_ASSISTANT_URL", ""), os.getenv("HOME_ASSISTANT_TOKEN", "")
        if not url or not token:
            raise ValueError("Home Assistant adapter is not configured")
        return HomeAssistantAdapter(url, token)
    if name == "computer_agent":
        url = os.getenv("FAMILY_AI_DEVICE_AGENT_URL", "")
        token = os.getenv("FAMILY_AI_DEVICE_AGENT_TOKEN", "")
        if not url or not token:
            raise ValueError("Computer agent adapter is not configured")
        return ComputerAgentAdapter(url, token)
    raise ValueError("Unknown device adapter")
