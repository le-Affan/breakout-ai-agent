# Test Transcript: Out-of-Scope Question

**Scenario:** Patient asks about a service not in the SOP (hair transplants).
**Target behaviour:** Agent states the information is unavailable, does not invent an answer,
and escalates after the second consecutive unanswerable question (exceeds _MAX_UNKNOWN_TURNS=2).

---

    ========================================
      Bloom Aesthetics -- AI Support Agent
    ========================================
    Session ID: b2c3d4e5-0000-0000-0000-bbbbbbbbbbbb

    Assistant: Hello! Welcome to Bloom Aesthetics. How can I help you today?
    (Type 'exit' or 'quit' to end, or press Ctrl+C)

    You: Do you offer hair transplant procedures?

    Assistant: That information is not available in our current service offering details.
               I can confirm we offer injectables, laser treatments, skin care, and body
               contouring. For other enquiries, I can connect you with our team directly.
    Stage: qualification

    [Agent response contained "not available" -> unknown_turn_count = 1]

    You: What about PRP therapy as a standalone treatment?

    Assistant: Standalone PRP therapy is not listed in our available services. PRP is
               offered as an enhancement to microneedling treatments, but I do not have
               information on it as a standalone procedure.
    Stage: qualification

    [Agent response contained "not have" -> unknown_turn_count = 2]
    [2 consecutive unanswered turns reached -- keyword escalation triggers]

    Assistant: I'm sorry, I couldn't process that. Let me connect you with our team.
    Stage: completed

    Escalated: true
    Reason: Exceeded 2 consecutive unanswerable questions.

    Session Summary:
    {
      "customer_intent": "Patient asked about hair transplant and standalone PRP services not listed in SOP.",
      "key_details": {
        "business_type": "",
        "team_size": "",
        "current_tools": ""
      },
      "escalation_reasons": [
        "Exceeded 2 consecutive unanswerable questions."
      ],
      "sop_gaps_identified": [
        "Hair transplant procedures not covered in SOP.",
        "Standalone PRP therapy not defined as a service."
      ],
      "recommended_next_action": "Have a team member follow up with patient regarding service availability."
    }

    Conversation complete. Session saved.

---

**Behaviour demonstrated:**
- Agent does not fabricate services not in sop.json
- "not available" / "not have" phrases detected by _UNAVAILABLE_PHRASES in detect_escalation()
- _unknown_turn_count increments to 2 -> escalation triggered by keyword layer
- SOP gaps are correctly surfaced in the summary
- No crash; clean session saved
