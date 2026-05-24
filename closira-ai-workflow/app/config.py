"""
config.py
---------
Responsibility: Load and expose typed, application-wide configuration.
All other modules import constants from here — never from os.environ directly.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Typed constants
# ---------------------------------------------------------------------------

ANTHROPIC_API_KEY: str = os.environ.get("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL: str = os.environ.get("ANTHROPIC_MODEL", "claude-haiku-4-5")
MAX_TOKENS: int = int(os.environ.get("MAX_TOKENS", "512"))
TEMPERATURE: float = float(os.environ.get("TEMPERATURE", "0"))

# ---------------------------------------------------------------------------
# File paths
# ---------------------------------------------------------------------------

_BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOP_FILE: str = os.path.join(_BASE_DIR, "data", "sop.json")


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validate_config() -> None:
    """Raise ValueError early if critical configuration is missing."""
    if not ANTHROPIC_API_KEY:
        raise ValueError(
            "ANTHROPIC_API_KEY is not set. "
            "Copy .env.example to .env and add your Anthropic API key."
        )
