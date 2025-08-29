from __future__ import annotations

import os
from typing import Any, Dict

import yaml
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


def load_agent_config(path: str = "config/agent_config.yaml") -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def ensure_api_key(env_key: str = "GEMINI_API_KEY") -> None:
    if not os.getenv(env_key):
        raise RuntimeError(f"Environment variable {env_key} must be set to run the agent.")


