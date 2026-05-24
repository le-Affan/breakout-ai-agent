# Test Transcript: Full Conversation with Summary

**Scenario:** A complete, uninterrupted happy-path session from greeting through to
generated summary. Patient asks about HydraFacial, qualifies in two turns (volunteers
two fields at once), and the session closes with a full summary.
**Target behaviour:** Demonstrates the entire workflow end-to-end including multi-field
extraction in a single turn.

---

    ========================================
      Bloom Aesthetics -- AI Support Agent
    ========================================
    Session ID: e5f6a7b8-0000-0000-0000-eeeeeeeeeeee

    Assistant: Hello! Welcome to Bloom Aesthetics. How can I help you today?
    (Type 'exit' or 'quit' to end, or press Ctrl+C)

    You: Can you tell me about the HydraFacial and how long it takes?

    Assistant: The HydraFacial is a 60-minute multi-step facial treatment that combines
               cleansing, exfoliation, extraction, hydration, and antioxidant protection.
               It is safe for all skin types and has no downtime -- patients often notice
               an immediate glow. We recommend monthly sessions for best results.
               Pricing ranges from - per session.
    Stage: qualification

    [FAQ answered from SVC003. needs_escalation=false. Stage: faq -> qualification.]
    [collected_data={}, missing all three fields. Next: business_type.]

    You: We own a wellness studio with 6 staff. We currently use Mindbody for everything.

    Assistant: Thank you! Could you tell me what type of business you run?
    Stage: qualification

    [QualificationStage extracted team_size="6" and current_tools="Mindbody" from the message.]
    [business_type was not explicitly stated -- "wellness studio" was in the message but
     the model may or may not have extracted it depending on phrasing. Next question asks.]

    You: It's a wellness and beauty studio.

    Assistant: Thank you! I have everything I need. Let me prepare a summary for our team.
    Stage: completed

    [All three fields now collected:
       business_type="wellness and beauty studio"
       team_size="6"
       current_tools="Mindbody"
     completed=True. generate_summary() called.]

    Session Summary:
    {
      "customer_intent": "Patient inquired about the HydraFacial treatment, its duration, and pricing.",
      "key_details": {
        "business_type": "wellness and beauty studio",
        "team_size": "6",
        "current_tools": "Mindbody"
      },
      "escalation_reasons": [],
      "sop_gaps_identified": [],
      "recommended_next_action": "Contact wellness studio owner to schedule a HydraFacial consultation and discuss monthly membership packages."
    }

    Conversation complete. Session saved.
    [Session: e5f6a7b8-0000-0000-0000-eeeeeeeeeeee]

---

**Saved session file -- sessions/e5f6a7b8-0000-0000-0000-eeeeeeeeeeee.json:**

    {
      "session_id": "e5f6a7b8-0000-0000-0000-eeeeeeeeeeee",
      "created_at": "2026-05-24T06:20:00+00:00",
      "current_stage": "completed",
      "conversation_history": [
        {"role": "user",      "content": "Can you tell me about the HydraFacial and how long it takes?"},
        {"role": "assistant", "content": "The HydraFacial is a 60-minute multi-step facial treatment..."},
        {"role": "user",      "content": "We own a wellness studio with 6 staff. We currently use Mindbody for everything."},
        {"role": "assistant", "content": "Thank you! Could you tell me what type of business you run?"},
        {"role": "user",      "content": "It's a wellness and beauty studio."},
        {"role": "assistant", "content": "Thank you! I have everything I need. Let me prepare a summary for our team."}
      ],
      "collected_data": {
        "business_type": "wellness and beauty studio",
        "team_size": "6",
        "current_tools": "Mindbody",
        "_summary": {
          "customer_intent": "Patient inquired about the HydraFacial treatment...",
          "key_details": { "business_type": "wellness and beauty studio", "team_size": "6", "current_tools": "Mindbody" },
          "escalation_reasons": [],
          "sop_gaps_identified": [],
          "recommended_next_action": "Contact wellness studio owner to schedule a HydraFacial consultation..."
        }
      },
      "escalation_flags": []
    }

---

**Behaviour demonstrated:**
- Full 5-stage workflow traversed: faq -> qualification -> summary -> completed
- Multi-field extraction in turn 2: team_size and current_tools extracted in one message
- Non-destructive merge: extracted fields preserved across turns
- Summary stored as _summary key inside collected_data (no extra Session attribute)
- 5 LLM calls total: 1 FAQ + 2 qualification + 1 summary
- Session JSON shows complete audit trail of all 6 conversation turns
