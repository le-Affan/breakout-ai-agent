"""
stages/qualification.py
-----------------------
Responsibility: Handle Stage 2 – Lead qualification.
Collects three SMB onboarding fields one at a time (business_type,
team_size, current_tools). Uses the LLM for extraction + next-question
generation. Returns a structured dict on every call — never raises.
"""

import json
import re

from app.llm import LLMClient

# The three fields that must be collected, in preferred ask-order
REQUIRED_FIELDS: list[str] = ["business_type", "team_size", "current_tools"]

_FIELD_LABELS: dict[str, str] = {
    "business_type": "type of business",
    "team_size":     "team size (number of people)",
    "current_tools": "tools or software currently used",
}


class QualificationStage:
    """
    Collects business_type, team_size, and current_tools one turn at a time.

    Return schema per run() call:
        {
            "completed": bool,
            "extracted_data": {
                "business_type": str,
                "team_size": str,
                "current_tools": str,
            },
            "next_question": str   # empty string when completed=True
        }
    """

    STAGE_NAME = "qualification"

    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def build_system_prompt(self, collected: dict) -> str:
        """
        Build a system prompt that tells Claude which fields are still
        missing and instructs it to extract data + ask the next question.
        """
        missing = [f for f in REQUIRED_FIELDS if not collected.get(f)]
        already = {k: v for k, v in collected.items() if k in REQUIRED_FIELDS and v}

        already_str = (
            "\n".join(f"  {k}: {v}" for k, v in already.items())
            if already else "  (none yet)"
        )
        missing_str = (
            "\n".join(f"  - {f} ({_FIELD_LABELS[f]})" for f in missing)
            if missing else "  (all collected)"
        )
        next_field = missing[0] if missing else None
        next_label = _FIELD_LABELS[next_field] if next_field else "none"

        return f"""You are a concise SMB onboarding assistant. Your only job is to collect three pieces of information from the prospect, one at a time.

FIELDS TO COLLECT:
{missing_str}

ALREADY COLLECTED:
{already_str}

RULES — follow without exception:
1. Extract any of the missing fields from the user's latest message if they are present.
2. Do NOT ask for a field that is already collected.
3. If all fields are collected, set completed to true and next_question to empty string.
4. If fields remain, set completed to false and next_question to a single, friendly question asking ONLY about: {next_label}.
5. Output ONLY valid JSON — no markdown, no extra text.

OUTPUT SCHEMA (strict):
{{
  "completed": true | false,
  "extracted_data": {{
    "business_type": "<value or empty string>",
    "team_size": "<value or empty string>",
    "current_tools": "<value or empty string>"
  }},
  "next_question": "<single question string, or empty string if completed>"
}}"""

    def run(
        self,
        user_message: str,
        collected_data: dict | None = None,
        history: list[dict] | None = None,
    ) -> dict:
        """
        Process one user turn. Merges newly extracted fields into
        collected_data and returns the updated state.

        Args:
            user_message:   Raw patient/prospect text.
            collected_data: Fields already gathered in prior turns.
            history:        Prior conversation turns (for context).

        Returns:
            {
                "completed": bool,
                "extracted_data": dict,   # cumulative — all fields so far
                "next_question": str
            }
            Never raises.
        """
        current: dict = {f: "" for f in REQUIRED_FIELDS}
        current.update(collected_data or {})

        system_prompt = self.build_system_prompt(current)

        messages = list(history or [])
        messages.append({"role": "user", "content": user_message})

        # --- LLM call ---
        try:
            raw = self.llm.chat(system_prompt=system_prompt, messages=messages)
        except RuntimeError as exc:
            return {
                "completed": False,
                "extracted_data": current,
                "next_question": "I'm having a connection issue — could you repeat that?",
                "_error": str(exc),
            }

        # --- Safe JSON parse ---
        result = _parse_response(raw, current)

        # --- Merge: new extractions win over blanks, never overwrite non-blank ---
        merged = dict(current)
        for field in REQUIRED_FIELDS:
            new_val = _normalize(result["extracted_data"].get(field, ""))
            if new_val and not merged.get(field):
                merged[field] = new_val

        result["extracted_data"] = merged

        # --- Re-evaluate completion after merge ---
        all_filled = all(merged.get(f) for f in REQUIRED_FIELDS)
        if all_filled:
            result["completed"] = True
            result["next_question"] = ""

        return result


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_response(raw: str, fallback_data: dict) -> dict:
    """Safely parse the model's JSON output with a safe fallback."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE)
    try:
        data = json.loads(cleaned)
        extracted = data.get("extracted_data") or {}
        return {
            "completed": bool(data.get("completed", False)),
            "extracted_data": {f: str(extracted.get(f, "")).strip() for f in REQUIRED_FIELDS},
            "next_question": str(data.get("next_question", "")).strip(),
        }
    except (json.JSONDecodeError, AttributeError):
        # Fallback: keep existing data, ask for next missing field
        missing = [f for f in REQUIRED_FIELDS if not fallback_data.get(f)]
        next_q = (
            f"Could you tell me your {_FIELD_LABELS[missing[0]]}?"
            if missing else ""
        )
        return {
            "completed": not missing,
            "extracted_data": {f: fallback_data.get(f, "") for f in REQUIRED_FIELDS},
            "next_question": next_q,
        }


def _normalize(value: str) -> str:
    """Strip and lower-case for lightweight normalisation."""
    return value.strip()
