"""
stages/faq.py
-------------
Responsibility: Handle Stage 1 – FAQ / basic inquiry handling.
Answers patient questions strictly from SOP context. Signals escalation
when keywords, frustration, or unanswerable content is detected.

Returns a structured dict on every call — never raises.
Transitions to: qualification (signalled via needs_escalation=False and
                caller inspects patient intent; escalation otherwise).
"""

import json
import re

from app.llm import LLMClient
from app.sop_loader import SOPLoader

# ---------------------------------------------------------------------------
# Escalation keyword lists (lightweight, no extra LLM call)
# ---------------------------------------------------------------------------

_COMPLAINT_KEYWORDS = [
    "complaint", "complain", "unhappy", "dissatisfied", "terrible", "awful",
    "disgusting", "outraged", "horrible", "worst", "angry", "furious",
    "frustrated", "unacceptable", "refund", "sue", "lawyer",
]

_MEDICAL_KEYWORDS = [
    "diagnosis", "diagnose", "medical advice", "prescription", "prescribe",
    "side effect", "allergic reaction", "adverse reaction", "emergency",
    "medication", "drug interaction", "pregnant", "pregnancy", "autoimmune",
    "blood disorder", "keloid", "isotretinoin", "accutane",
]

_PRICING_NEGOTIATION_KEYWORDS = [
    "discount", "negotiate", "cheaper", "lower the price", "price match",
    "coupon", "promo code", "deal", "haggle", "reduce the cost",
]

_HUMAN_REQUEST_KEYWORDS = [
    "speak to a human", "talk to a person", "real person", "human agent",
    "manager", "supervisor", "representative", "speak to someone",
    "talk to staff", "call me", "contact me",
]

_UNAVAILABLE_PHRASES = [
    "not available", "unavailable", "i don't have", "i do not have",
    "not in my information", "cannot find", "not covered", "outside my knowledge",
    "i'm unable to", "i am unable to",
]

# Threshold: if this many turns in a row produced "unavailable" signals → escalate
_MAX_UNKNOWN_TURNS = 2


class FAQStage:
    """
    SOP-grounded FAQ handler. Returns a structured dict on every call.

    Return schema:
        {
            "answer": str,
            "needs_escalation": bool,
            "escalation_reason": str   # empty string when False
        }
    """

    STAGE_NAME = "faq"

    def __init__(self, llm: LLMClient, sop: SOPLoader) -> None:
        self.llm = llm
        self.sop = sop
        self._unknown_turn_count: int = 0   # rolling counter for unanswered Qs

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def build_system_prompt(self) -> str:
        """Construct the grounded system prompt injecting full SOP context."""
        context = self.sop.get_full_context()
        escalation_rules = "\n".join(
            f"  [{r['priority']}] {r['trigger']} → {r['action']}"
            for r in self.sop.get_escalation_rules()
        )
        return f"""You are a professional customer support agent for {self.sop.get_business_name()}, a medical aesthetics clinic.

STRICT RULES — follow every rule without exception:
1. Answer ONLY using the SOP context provided below. Never invent, guess, or extrapolate facts.
2. If information is not in the SOP, say it is unavailable and do not speculate.
3. If the patient shows signs of distress, requests medical advice, or asks something outside the SOP → set needs_escalation to true.
4. Keep answers concise and professional. No filler phrases.
5. You MUST respond with ONLY a valid JSON object — no markdown, no preamble, no extra text.

RESPONSE FORMAT (strict — output this JSON and nothing else):
{{
  "answer": "<your response to the patient>",
  "needs_escalation": <true|false>,
  "escalation_reason": "<brief reason if escalating, else empty string>"
}}

ESCALATION RULES FROM SOP:
{escalation_rules}

--- SOP CONTEXT START ---
{context}
--- SOP CONTEXT END ---"""

    def detect_escalation(self, user_message: str, ai_response: str) -> tuple[bool, str]:
        """
        Secondary keyword-based escalation safety net.
        Runs AFTER the LLM response to catch anything the model missed.

        Args:
            user_message: Raw patient input.
            ai_response:  The answer text returned by the model.

        Returns:
            (should_escalate: bool, reason: str)
        """
        msg = user_message.lower()
        resp = ai_response.lower()

        # 1. Complaint / frustration
        if any(kw in msg for kw in _COMPLAINT_KEYWORDS):
            return True, "Patient expressed complaint or frustration."

        # 2. Medical advice requested
        if any(kw in msg for kw in _MEDICAL_KEYWORDS):
            return True, "Patient requested medical advice or mentioned a medical condition."

        # 3. Pricing negotiation
        if any(kw in msg for kw in _PRICING_NEGOTIATION_KEYWORDS):
            return True, "Patient attempted pricing negotiation or discount request."

        # 4. Explicit human request
        if any(kw in msg for kw in _HUMAN_REQUEST_KEYWORDS):
            return True, "Patient explicitly requested a human agent."

        # 5. AI said info was unavailable
        if any(phrase in resp for phrase in _UNAVAILABLE_PHRASES):
            self._unknown_turn_count += 1
        else:
            self._unknown_turn_count = 0  # reset on successful answer

        if self._unknown_turn_count > _MAX_UNKNOWN_TURNS:
            return True, f"Exceeded {_MAX_UNKNOWN_TURNS} consecutive unanswerable questions."

        return False, ""

    def run(self, user_message: str, history: list[dict] | None = None) -> dict:
        """
        Process one patient message and return a structured response dict.

        Args:
            user_message: The raw text from the patient.
            history:      Optional prior turns as [{"role": ..., "content": ...}].

        Returns:
            {
                "answer": str,
                "needs_escalation": bool,
                "escalation_reason": str
            }
            Never raises — always returns a safe fallback on failure.
        """
        messages = list(history or [])
        messages.append({"role": "user", "content": user_message})

        system_prompt = self.build_system_prompt()

        # --- LLM call ---
        try:
            raw = self.llm.chat(system_prompt=system_prompt, messages=messages)
        except RuntimeError:
            return {
                "answer": "I'm sorry, I'm having trouble connecting right now. Please try again in a moment.",
                "needs_escalation": True,
                "escalation_reason": "System could not confidently answer from SOP.",
            }

        # --- Safe JSON parse ---
        result = _parse_json_response(raw)

        # --- Secondary escalation safety layer ---
        kw_escalate, kw_reason = self.detect_escalation(user_message, result["answer"])
        if kw_escalate and not result["needs_escalation"]:
            result["needs_escalation"] = True
            result["escalation_reason"] = kw_reason

        return result


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_json_response(raw: str) -> dict:
    """
    Safely parse the model's JSON output.
    Falls back to a safe dict if parsing fails for any reason.
    """
    # Strip markdown code fences if the model added them despite instructions
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE)
    try:
        data = json.loads(cleaned)
        return {
            "answer": str(data.get("answer", "")).strip(),
            "needs_escalation": bool(data.get("needs_escalation", False)),
            "escalation_reason": str(data.get("escalation_reason", "")).strip(),
        }
    except (json.JSONDecodeError, AttributeError):
        return {
            "answer": "I'm sorry, I couldn't process that. Let me connect you with our team.",
            "needs_escalation": True,
            "escalation_reason": "System could not confidently answer from SOP.",
        }
