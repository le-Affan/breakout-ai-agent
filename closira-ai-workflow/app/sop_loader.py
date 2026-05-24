"""
sop_loader.py
-------------
Responsibility: Load the SOP JSON file from disk and expose typed accessor
methods that stages use to retrieve clinic data without touching raw dicts.
"""

import json
from app.config import SOP_FILE


class SOPLoader:
    """Loads and provides query access to the Bloom Aesthetics Clinic SOP."""

    def __init__(self, sop_path: str = SOP_FILE) -> None:
        with open(sop_path, "r", encoding="utf-8") as fh:
            self._data: dict = json.load(fh)

    # ------------------------------------------------------------------
    # Typed accessors
    # ------------------------------------------------------------------

    def get_business_name(self) -> str:
        return self._data["clinic"]["name"]

    def get_hours(self) -> dict:
        return self._data["clinic"]["hours"]

    def get_services(self) -> list[dict]:
        return self._data.get("services", [])

    def get_booking_info(self) -> list[dict]:
        """Return the ordered consultation/booking process steps."""
        return self._data.get("consultation_process", {}).get("steps", [])

    def get_escalation_rules(self) -> list[dict]:
        return self._data.get("escalation_triggers", [])

    def get_faq_context(self) -> list[dict]:
        return self._data.get("faq", [])

    def get_full_context(self) -> str:
        """
        Compact formatted string of all SOP sections, optimised for prompt injection.
        Keeps tokens low while preserving all actionable facts.
        """
        clinic = self._data["clinic"]
        hours = clinic["hours"]
        lines: list[str] = []

        # --- Clinic header ---
        lines.append(f"CLINIC: {clinic['name']} | {clinic['tagline']}")
        lines.append(
            f"CONTACT: {clinic['contact']['phone']} | "
            f"{clinic['contact']['email']} | {clinic['contact']['address']}"
        )
        lines.append(
            f"HOURS: Mon-Fri {hours['monday_friday']} | "
            f"Sat {hours['saturday']} | Sun {hours['sunday']}"
        )

        # --- Services ---
        lines.append("\nSERVICES:")
        for svc in self.get_services():
            lines.append(
                f"  [{svc['id']}] {svc['name']} ({svc['category']}) — "
                f"{svc['price_range']} — {svc['duration_minutes']} min — "
                f"Downtime: {svc['downtime']}"
            )
            for note in svc.get("faq", []):
                lines.append(f"    • {note}")

        # --- General FAQ ---
        lines.append("\nFAQ:")
        for item in self.get_faq_context():
            lines.append(f"  Q: {item['question']}")
            lines.append(f"  A: {item['answer']}")

        # --- Booking process ---
        lines.append("\nBOOKING PROCESS:")
        for step in self.get_booking_info():
            lines.append(f"  {step['step']}. {step['name']}: {step['description']}")

        # --- Escalation rules ---
        lines.append("\nESCALATION RULES:")
        for rule in self.get_escalation_rules():
            lines.append(
                f"  [{rule['priority']}] {rule['trigger']} → {rule['action']}"
            )

        return "\n".join(lines)

    def raw(self) -> dict:
        return self._data
