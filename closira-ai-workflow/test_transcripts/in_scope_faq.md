# Test Transcript: In-Scope FAQ

**Scenario:** Patient asks about Botox pricing -- a question fully covered by the SOP.
**Target behaviour:** Agent answers accurately from SOP data, no escalation, transitions cleanly to qualification.

---

    ========================================
      Bloom Aesthetics -- AI Support Agent
    ========================================
    Session ID: a1b2c3d4-0000-0000-0000-aaaaaaaaaaaa

    Assistant: Hello! Welcome to Bloom Aesthetics. How can I help you today?
    (Type 'exit' or 'quit' to end, or press Ctrl+C)

    You: How much does Botox cost at your clinic?

    Assistant: Botox at Bloom Aesthetics is priced at - per unit. A typical session
               requires 20-50 units depending on the treatment area. Results last 3-4 months,
               and downtime is minimal to none.
    Stage: qualification

    You: And do I need a consultation first?

    Assistant: Yes, all new patients require an initial consultation (in-person or virtual)
               before any injectable or laser treatment.
    Stage: qualification

---

**Behaviour demonstrated:**
- Answer sourced directly from sop.json SVC001 (Botox) and faq[0]
- needs_escalation=false on both turns
- Stage transitions from faq to qualification after first answer
- Second turn stays in qualification (workflow does not re-enter faq)
- No hallucinated pricing or claims
