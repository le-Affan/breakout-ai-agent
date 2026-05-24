"""
workflow.py
-----------
Responsibility: Orchestrate the multi-stage support conversation.
Routes user messages to the correct stage, manages transitions, persists
session state after every turn, and returns a uniform response envelope.

Stage graph:
    faq ──(escalation)──► escalation ──► summary ──► completed
        ──(clean)───────► qualification ──(complete)─► summary ──► completed
                                        ──(incomplete)─► qualification (stay)
"""

from app.session import Session
from app.stages.escalation import EscalationStage
from app.stages.faq import FAQStage
from app.stages.qualification import QualificationStage
from app.stages.summary import SummaryStage

# Sentinel stage names
_STAGE_FAQ = "faq"
_STAGE_QUAL = "qualification"
_STAGE_ESC = "escalation"
_STAGE_SUMMARY = "summary"
_STAGE_DONE = "completed"

_FALLBACK_ERROR_RESPONSE = (
    "I'm sorry, something went wrong on my end. "
    "Let me connect you with our support team."
)


class WorkflowEngine:
    """
    Routes user input through stages and owns all state transitions.

    All stage objects are injected — the engine itself holds no LLM
    or SOP references directly.
    """

    def __init__(
        self,
        faq_stage: FAQStage,
        qualification_stage: QualificationStage,
        escalation_stage: EscalationStage,
        summary_stage: SummaryStage,
        session: Session,
    ) -> None:
        self.faq = faq_stage
        self.qual = qualification_stage
        self.esc = escalation_stage
        self.summary_stage = summary_stage
        self.session = session

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def process_user_message(self, user_message: str) -> dict:
        """
        Process one patient message through the active stage.

        Always returns:
            {
                "stage":     str,
                "response":  str,
                "completed": bool,
                "escalated": bool,
                "summary":   dict | None,
            }
        Never raises.
        """
        self.session.add_message("user", user_message)

        try:
            stage = self.session.current_stage

            if stage == _STAGE_FAQ:
                return self._handle_faq(user_message)

            if stage == _STAGE_QUAL:
                return self._handle_qualification(user_message)

            # Escalation/summary/completed should not receive new user messages,
            # but handle gracefully if they arrive anyway.
            if stage in (_STAGE_ESC, _STAGE_SUMMARY, _STAGE_DONE):
                return self._envelope(
                    response="Your session has already been completed. Thank you!",
                    completed=True,
                    escalated=bool(self.session.escalation_flags),
                )

        except Exception as exc:  # noqa: BLE001 — broad catch intentional
            self.session.add_escalation(f"Unhandled engine error: {exc}")
            self.session.add_message("assistant", _FALLBACK_ERROR_RESPONSE)
            self.session.save()
            return self._envelope(
                response=_FALLBACK_ERROR_RESPONSE,
                completed=False,
                escalated=True,
            )

        # Unknown stage — should never happen
        return self._envelope(
            response=_FALLBACK_ERROR_RESPONSE,
            completed=False,
            escalated=True,
        )

    def generate_summary(self) -> dict:
        """
        Call SummaryStage, store result on session, persist, return summary dict.
        """
        summary = self.summary_stage.run(
            conversation_history=self.session.conversation_history,
            collected_data=self.session.collected_data,
            escalation_flags=self.session.escalation_flags,
        )
        self.session.collected_data["_summary"] = summary
        self.session.save()
        return summary

    def is_complete(self) -> bool:
        """Return True when the session has reached the completed stage."""
        return self.session.current_stage == _STAGE_DONE

    # ------------------------------------------------------------------
    # Stage handlers
    # ------------------------------------------------------------------

    def _handle_faq(self, user_message: str) -> dict:
        """Run the FAQ stage and branch on escalation vs. clean answer."""
        result = self.faq.run(
            user_message=user_message,
            history=self.session.conversation_history[:-1],  # exclude just-added user msg
        )

        answer = result.get("answer", _FALLBACK_ERROR_RESPONSE)
        self.session.add_message("assistant", answer)

        if result.get("needs_escalation"):
            reason = result.get("escalation_reason", "Escalation triggered in FAQ stage.")
            self.session.add_escalation(reason)
            self.session.set_stage(_STAGE_ESC)

            # Build escalation record (no LLM)
            self.esc.create_record(
                reason=reason,
                conversation_history=self.session.conversation_history,
                collected_data=self.session.collected_data,
            )

            # Generate summary and close
            summary = self.generate_summary()
            self.session.set_stage(_STAGE_DONE)
            self.session.save()

            return self._envelope(
                response=answer,
                completed=True,
                escalated=True,
                summary=summary,
            )

        # Clean answer → move to qualification
        self.session.set_stage(_STAGE_QUAL)
        self.session.save()
        return self._envelope(response=answer, completed=False, escalated=False)

    def _handle_qualification(self, user_message: str) -> dict:
        """Run QualificationStage; stay until all fields collected then summarise."""
        result = self.qual.run(
            user_message=user_message,
            collected_data=dict(self.session.collected_data),
            history=self.session.conversation_history[:-1],
        )

        # Merge extracted fields into session
        for field, value in result.get("extracted_data", {}).items():
            if value:
                self.session.update_data(field, value)

        if result.get("completed"):
            # All fields gathered — generate summary and finish
            closing = "Thank you! I have everything I need. Let me prepare a summary for our team."
            self.session.add_message("assistant", closing)
            self.session.set_stage(_STAGE_SUMMARY)

            summary = self.generate_summary()
            self.session.set_stage(_STAGE_DONE)
            self.session.save()

            return self._envelope(
                response=closing,
                completed=True,
                escalated=False,
                summary=summary,
            )

        # More fields needed — return next question
        next_q = result.get("next_question", "Could you tell me a bit more?")
        self.session.add_message("assistant", next_q)
        self.session.save()
        return self._envelope(response=next_q, completed=False, escalated=False)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _envelope(
        self,
        response: str,
        completed: bool,
        escalated: bool,
        summary: dict | None = None,
    ) -> dict:
        """Construct the standard return dict."""
        return {
            "stage": self.session.current_stage,
            "response": response,
            "completed": completed,
            "escalated": escalated,
            "summary": summary,
        }
