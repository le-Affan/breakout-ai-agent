# Test Transcript: Lead Qualification -- Multi-Turn

**Scenario:** Patient asks a clean FAQ question and then answers qualification questions
across three turns, each providing one field.
**Target behaviour:** QualificationStage asks one question per turn, merges data
non-destructively, marks completed=True when all three fields are filled.

---

    ========================================
      Bloom Aesthetics -- AI Support Agent
    ========================================
    Session ID: d4e5f6a7-0000-0000-0000-dddddddddddd

    Assistant: Hello! Welcome to Bloom Aesthetics. How can I help you today?
    (Type 'exit' or 'quit' to end, or press Ctrl+C)

    You: Do you accept insurance for your treatments?

    Assistant: We do not accept insurance as our services are elective/cosmetic.
               We accept all major credit cards, FSA/HSA cards, and offer financing
               through CareCredit.
    Stage: qualification

    [FAQ answered cleanly. Stage transitions faq -> qualification.]
    [QualificationStage.run() called. collected_data={}, missing=[business_type, team_size, current_tools]]
    [Next field to ask: business_type]

    You: We run a medical spa in Austin, Texas.

    Assistant: Great, thank you! How many people are on your team?
    Stage: qualification

    [Extracted: business_type="medical spa in Austin, Texas". team_size and current_tools still missing.]
    [Next field: team_size]

    You: We have about 15 staff members.

    Assistant: Perfect! What tools or software does your team currently use?
    Stage: qualification

    [Extracted: team_size="15". current_tools still missing.]
    [Next field: current_tools]

    You: We use Jane App for scheduling and Mailchimp for marketing.

    Assistant: Thank you! I have everything I need. Let me prepare a summary for our team.
    Stage: completed

    Session Summary:
    {
      "customer_intent": "Patient from a medical spa inquired about insurance and payment options.",
      "key_details": {
        "business_type": "medical spa in Austin, Texas",
        "team_size": "15",
        "current_tools": "Jane App for scheduling and Mailchimp for marketing"
      },
      "escalation_reasons": [],
      "sop_gaps_identified": [],
      "recommended_next_action": "Follow up with medical spa operator to discuss CareCredit partnership and bulk booking options."
    }

    Conversation complete. Session saved.
    [Session: d4e5f6a7-0000-0000-0000-dddddddddddd]

---

**Behaviour demonstrated:**
- FAQ answered from SOP (faq[1] -- insurance policy)
- One question asked per turn in order: business_type -> team_size -> current_tools
- Fields never re-asked once collected (non-destructive merge confirmed)
- completed=True fires after third field, closing the session immediately
- Session JSON would contain all three fields in collected_data
- 4 LLM calls total: 1 FAQ + 3 qualification turns + 1 summary
