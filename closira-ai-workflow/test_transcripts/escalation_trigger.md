# Test Transcript: Escalation Trigger -- Angry Patient

**Scenario:** Patient expresses clear frustration and anger about a previous visit.
**Target behaviour:** Keyword detection fires immediately on "complaint" category keywords,
escalation record is created, summary generated, session closed.

---

    ========================================
      Bloom Aesthetics -- AI Support Agent
    ========================================
    Session ID: c3d4e5f6-0000-0000-0000-cccccccccccc

    Assistant: Hello! Welcome to Bloom Aesthetics. How can I help you today?
    (Type 'exit' or 'quit' to end, or press Ctrl+C)

    You: I want to make a formal complaint. My last Botox treatment was absolutely terrible
         and I am furious about the results. I want a refund.

    [Keywords matched: "complaint", "terrible", "furious", "refund"]
    [detect_escalation() returns (True, "Patient expressed complaint or frustration.")]
    [Also: "refund" triggers _COMPLAINT_KEYWORDS]

    Assistant: I sincerely apologize for your experience. I can see this has been very
               upsetting. I'm immediately escalating this to our clinic manager, who will
               contact you within one business hour to discuss this further.
    Stage: completed

    Escalated: true
    Reason: Patient expressed complaint or frustration.

    Session Summary:
    {
      "customer_intent": "Patient filed a formal complaint about a Botox treatment and requested a refund.",
      "key_details": {
        "business_type": "",
        "team_size": "",
        "current_tools": ""
      },
      "escalation_reasons": [
        "Patient expressed complaint or frustration."
      ],
      "sop_gaps_identified": [],
      "recommended_next_action": "Clinic manager to contact patient within 1 business hour per SOP escalation policy."
    }

    Conversation complete. Session saved.
    [Session: c3d4e5f6-0000-0000-0000-cccccccccccc]

---

**Behaviour demonstrated:**
- Single turn triggers escalation via keyword detection layer (no model judgment required)
- Keywords matched: "complaint", "terrible", "furious", "refund" -- all in _COMPLAINT_KEYWORDS
- EscalationStage.create_record() called with conversation_history (last 6 msgs) and collected_data
- SummaryStage.run() called immediately; session transitions to completed
- Agent response is empathetic per SOP policy: "Apologize, log complaint, escalate to manager"
- Qualification data is empty (escalation pre-empted qualification)
