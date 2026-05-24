"""
stages/summary.py
-----------------
Responsibility: Handle Stage 4 – End-of-session summary generation.
Produces a structured internal support summary via a single LLM call.
Used for CRM logging, staff handoff notes, and audit trails.
Returns a structured dict on every call — never raises.
"""

import json
import re

from app.llm import LLMClient

# Max conversation turns included in the transcript sent to the model
_MAX_TRANSCRIPT_TURNS = 20


class SummaryStage:
    """
    Generates a deterministic structured summary of a completed support
    conversation using one LLM call grounded in the session transcript.
    """

    STAGE_NAME = "summary"

    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def build_system_prompt(self) -> str:
        """Return the system prompt that instructs Claude to produce a summary."""
        return """You are an internal support operations assistant. Your job is to produce structured summaries of completed customer support conversations for CRM logging and staff handoff.

STRICT RULES:
1. Stay completely factual — only report what appears in the transcript.
2. Never invent details, names, numbers, or recommendations not present in the conversation.
3. If a field has no information available, use an empty string or empty list.
4. Identify SOP gaps only when the agent explicitly said information was unavailable or the question was unanswerable.
5. Output ONLY valid JSON — no markdown, no preamble, no trailing text.

OUTPUT SCHEMA (strict):
{
  "customer_intent": "<one sentence describing what the customer wanted>",
  "key_details": {
    "business_type": "<extracted value or empty string>",
    "team_size": "<extracted value or empty string>",
    "current_tools": "<extracted value or empty string>"
  },
  "escalation_reasons": ["<reason 1>", "..."],
  "sop_gaps_identified": ["<gap 1>", "..."],
  "recommended_next_action": "<single clear next step for the human team>"
}"""

    def run(
        self,
        conversation_history: list[dict],
        collected_data: dict | None = None,
        escalation_flags: list[str] | None = None,
    ) -> dict:
        """
        Generate a structured session summary.

        Args:
            conversation_history: Full list of {"role", "content"} dicts.
            collected_data:       Key/value pairs gathered during qualification.
            escalation_flags:     List of escalation reason strings from the session.

        Returns:
            {
                "customer_intent": str,
                "key_details": {"business_type": str, "team_size": str, "current_tools": str},
                "escalation_reasons": list[str],
                "sop_gaps_identified": list[str],
                "recommended_next_action": str,
            }
            Never raises.
        """
        data = collected_data or {}
        flags = escalation_flags or []
        history = conversation_history or []

        transcript = _build_transcript(history)
        escalation_note = (
            f"\nESCALATION FLAGS RAISED: {'; '.join(flags)}" if flags else ""
        )
        collected_note = (
            f"\nCOLLECTED DATA: {json.dumps(data)}" if data else ""
        )

        user_payload = (
            f"Please summarize the following support conversation."
            f"{escalation_note}"
            f"{collected_note}"
            f"\n\nTRANSCRIPT:\n{transcript}"
        )

        system_prompt = self.build_system_prompt()

        # --- LLM call ---
        try:
            raw = self.llm.chat(
                system_prompt=system_prompt,
                messages=[{"role": "user", "content": user_payload}],
            )
        except RuntimeError as exc:
            return _fallback(flags, data, error=str(exc))

        # --- Safe JSON parse ---
        return _parse_response(raw, flags, data)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_transcript(history: list[dict]) -> str:
    """
    Convert message history to a compact labelled string.
    Caps at the last _MAX_TRANSCRIPT_TURNS turns to stay within token budget.
    """
    turns = history[-_MAX_TRANSCRIPT_TURNS:]
    lines = []
    for msg in turns:
        role = "Patient" if msg.get("role") == "user" else "Agent"
        lines.append(f"{role}: {msg.get('content', '').strip()}")
    return "\n".join(lines) if lines else "(no conversation recorded)"


def _parse_response(raw: str, flags: list[str], data: dict) -> dict:
    """Safely parse the model's JSON output with a structured fallback."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE)
    try:
        parsed = json.loads(cleaned)
        kd = parsed.get("key_details") or {}
        return {
            "customer_intent": str(parsed.get("customer_intent", "")).strip(),
            "key_details": {
                "business_type": str(kd.get("business_type", data.get("business_type", ""))).strip(),
                "team_size":     str(kd.get("team_size",     data.get("team_size", ""))).strip(),
                "current_tools": str(kd.get("current_tools", data.get("current_tools", ""))).strip(),
            },
            "escalation_reasons":    [str(r) for r in parsed.get("escalation_reasons", flags)],
            "sop_gaps_identified":   [str(g) for g in parsed.get("sop_gaps_identified", [])],
            "recommended_next_action": str(parsed.get("recommended_next_action", "")).strip(),
        }
    except (json.JSONDecodeError, AttributeError):
        return _fallback(flags, data, error="JSON parse failed")


def _fallback(flags: list[str], data: dict, error: str = "") -> dict:
    """Return a safe minimal summary when the LLM call or parse fails."""
    return {
        "customer_intent": "Unable to determine — summary generation failed.",
        "key_details": {
            "business_type": data.get("business_type", ""),
            "team_size":     data.get("team_size", ""),
            "current_tools": data.get("current_tools", ""),
        },
        "escalation_reasons":    list(flags),
        "sop_gaps_identified":   [],
        "recommended_next_action": "Manual review required.",
        "_error": error,
    }
