"""
session.py
----------
Responsibility: Manage conversation session state. Tracks conversation
history, collected patient data, escalation flags, and current workflow
stage. Persists to JSON under sessions/{session_id}.json.
"""

import json
import os
import uuid
from datetime import datetime, timezone

# Sessions directory relative to the project root (created at runtime)
_SESSIONS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sessions"
)


class Session:
    """
    Holds all state for a single patient support conversation.

    Attributes:
        session_id:           Unique UUID4 string.
        created_at:           ISO-8601 UTC timestamp of creation.
        current_stage:        Name of the active workflow stage.
        conversation_history: Ordered list of {"role", "content"} dicts.
        collected_data:       Key/value pairs extracted during qualification.
        escalation_flags:     List of escalation reason strings.
    """

    def __init__(self, session_id: str | None = None) -> None:
        self.session_id: str = session_id or str(uuid.uuid4())
        self.created_at: str = datetime.now(timezone.utc).isoformat()
        self.current_stage: str = "faq"
        self.conversation_history: list[dict] = []
        self.collected_data: dict = {}
        self.escalation_flags: list[str] = []

    # ------------------------------------------------------------------
    # Mutation helpers
    # ------------------------------------------------------------------

    def add_message(self, role: str, content: str) -> None:
        """Append a turn to conversation history. role: 'user' | 'assistant'."""
        self.conversation_history.append({"role": role, "content": content})

    def update_data(self, key: str, value: str) -> None:
        """Store or overwrite a collected data field."""
        if value:
            self.collected_data[key] = value

    def add_escalation(self, reason: str) -> None:
        """Record an escalation reason (deduped)."""
        if reason and reason not in self.escalation_flags:
            self.escalation_flags.append(reason)

    def set_stage(self, stage_name: str) -> None:
        """Transition to a new workflow stage."""
        self.current_stage = stage_name

    # ------------------------------------------------------------------
    # Serialisation
    # ------------------------------------------------------------------

    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "created_at": self.created_at,
            "current_stage": self.current_stage,
            "conversation_history": self.conversation_history,
            "collected_data": self.collected_data,
            "escalation_flags": self.escalation_flags,
        }

    def save(self) -> str:
        """Persist session to sessions/{session_id}.json. Returns the file path."""
        os.makedirs(_SESSIONS_DIR, exist_ok=True)
        path = os.path.join(_SESSIONS_DIR, f"{self.session_id}.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(self.to_dict(), fh, indent=2)
        return path

    @classmethod
    def load(cls, session_id: str) -> "Session | None":
        """
        Load a session from disk. Returns None if the file does not exist.
        Never raises on missing or corrupt files.
        """
        path = os.path.join(_SESSIONS_DIR, f"{session_id}.json")
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (FileNotFoundError, json.JSONDecodeError):
            return None

        instance = cls(session_id=data.get("session_id", session_id))
        instance.created_at = data.get("created_at", instance.created_at)
        instance.current_stage = data.get("current_stage", "faq")
        instance.conversation_history = data.get("conversation_history", [])
        instance.collected_data = data.get("collected_data", {})
        instance.escalation_flags = data.get("escalation_flags", [])
        return instance
