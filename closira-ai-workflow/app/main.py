"""
main.py
-------
Responsibility: CLI entry point. Bootstraps all services and drives the
interactive REPL loop that feeds user input into the WorkflowEngine.
"""

import json
import sys

from app.config import validate_config
from app.llm import LLMClient
from app.session import Session
from app.sop_loader import SOPLoader
from app.stages.escalation import EscalationStage
from app.stages.faq import FAQStage
from app.stages.qualification import QualificationStage
from app.stages.summary import SummaryStage
from app.workflow import WorkflowEngine

_BANNER = """
========================================
  Bloom Aesthetics — AI Support Agent
========================================"""


def _build_engine() -> WorkflowEngine:
    """Initialise all services and wire up the WorkflowEngine."""
    llm = LLMClient()
    sop = SOPLoader()
    session = Session()

    engine = WorkflowEngine(
        faq_stage=FAQStage(llm=llm, sop=sop),
        qualification_stage=QualificationStage(llm=llm),
        escalation_stage=EscalationStage(),
        summary_stage=SummaryStage(llm=llm),
        session=session,
    )
    return engine


def _print_result(result: dict) -> None:
    """Render one engine response turn to stdout."""
    print(f"\nAssistant: {result['response']}")
    print(f"Stage: {result['stage']}")

    if result.get("escalated"):
        flags = result.get("summary", {}) or {}
        reasons = flags.get("escalation_reasons", [])
        reason_str = reasons[0] if reasons else "See session log."
        print(f"\nEscalated: true")
        print(f"Reason: {reason_str}")

    if result.get("summary"):
        print("\nSession Summary:")
        print(json.dumps(result["summary"], indent=2))


def main() -> None:
    # ── Config validation ──────────────────────────────────────────────
    try:
        validate_config()
    except ValueError as exc:
        print(f"Configuration error: {exc}")
        sys.exit(1)

    # ── Bootstrap ─────────────────────────────────────────────────────
    try:
        engine = _build_engine()
    except Exception as exc:  # noqa: BLE001
        print(f"Startup error: {exc}")
        sys.exit(1)

    # ── Banner + session info ──────────────────────────────────────────
    print(_BANNER)
    print(f"Session ID: {engine.session.session_id}")
    print("\nAssistant: Hello! Welcome to Bloom Aesthetics. How can I help you today?")
    print("(Type 'exit' or 'quit' to end, or press Ctrl+C)\n")

    # ── REPL ──────────────────────────────────────────────────────────
    while True:
        try:
            user_input = input("You: ").strip()
        except KeyboardInterrupt:
            print("\n\nAssistant: Thank you for reaching out. Goodbye!")
            break
        except EOFError:
            break

        if not user_input:
            continue

        if user_input.lower() in {"exit", "quit"}:
            print("\nAssistant: Thank you for reaching out. Goodbye!")
            break

        try:
            result = engine.process_user_message(user_input)
        except RuntimeError as exc:
            print(f"\nError: {exc}")
            print("Please try again or type 'exit' to quit.")
            continue

        _print_result(result)

        if result.get("completed"):
            print("\nConversation complete. Session saved.")
            break

    print(f"\n[Session: {engine.session.session_id}]")


if __name__ == "__main__":
    main()
