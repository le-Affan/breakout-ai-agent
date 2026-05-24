"""
stages/escalation.py
--------------------
Responsibility: Create structured escalation records when the workflow
determines a conversation needs human intervention. No LLM calls —
purely deterministic record assembly from session state.
"""

from datetime import datetime, timezone

# Max conversation turns included in an escalation excerpt
_EXCERPT_TURNS = 6


class EscalationStage:
    """
    Assembles a structured escalation record from session state.
    No LLM calls, no external I/O — pure data transformation.
    """

    STAGE_NAME = "escalation"

    def __init__(self) -> None:
        pass  # stateless — all inputs supplied per call

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def create_record(
        self,
        reason: str,
        conversation_history: list[dict] | None = None,
        collected_data: dict | None = None,
    ) -> dict:
        """
        Build a complete escalation record ready for logging or handoff.

        Args:
            reason:               Human-readable escalation trigger description.
            conversation_history: Full list of {"role", "content"} message dicts.
            collected_data:       Patient / lead fields gathered so far.

        Returns:
            {
                "escalated": True,
                "reason": str,
                "timestamp": str,          # ISO-8601 UTC
                "conversation_excerpt": list,  # last ≤6 messages
                "collected_data": dict,
            }
        """
        history = conversation_history or []
        data = collected_data or {}

        return {
            "escalated": True,
            "reason": reason.strip() if reason else "Unspecified escalation trigger.",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "conversation_excerpt": history[-_EXCERPT_TURNS:],
            "collected_data": data,
        }
