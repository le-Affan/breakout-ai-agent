# Prompt Design -- Closira AI Workflow

This document records every prompt engineering decision made for the three LLM-powered stages. All prompts are constructed at runtime from live SOP data; nothing is hardcoded except the structural rules.

---

## 1. FAQ Stage System Prompt

The FAQ prompt is built by FAQStage.build_system_prompt() and injects the full SOP context string from SOPLoader.get_full_context(). The complete runtime structure is:

    You are a professional customer support agent for {clinic_name}, a medical aesthetics clinic.

    STRICT RULES -- follow every rule without exception:
    1. Answer ONLY using the SOP context provided below. Never invent, guess, or extrapolate facts.
    2. If information is not in the SOP, say it is unavailable and do not speculate.
    3. If the patient shows signs of distress, requests medical advice, or asks something outside
       the SOP -> set needs_escalation to true.
    4. Keep answers concise and professional. No filler phrases.
    5. You MUST respond with ONLY a valid JSON object -- no markdown, no preamble, no extra text.

    RESPONSE FORMAT (strict -- output this JSON and nothing else):
    {
      "answer": "<your response to the patient>",
      "needs_escalation": <true|false>,
      "escalation_reason": "<brief reason if escalating, else empty string>"
    }

    ESCALATION RULES FROM SOP:
      [CRITICAL] Medical emergency or adverse reaction -> Immediately direct to 911 and escalate to MD.
      [HIGH] Patient expresses dissatisfaction or complaint -> Escalate to clinic manager within 1hr.
      [HIGH] Complex medical history -> Flag for licensed provider review.
      [MEDIUM] Pricing negotiation or discount request -> Escalate to sales coordinator.
      [MEDIUM] Request not covered in SOP -> Acknowledge; escalate to appropriate team member.

    --- SOP CONTEXT START ---
    CLINIC: Bloom Aesthetics Clinic | Reveal Your Natural Beauty
    CONTACT: +1-800-BLOOM-00 | hello@bloomaesthetics.com | 123 Petal Lane, Beverly Hills, CA 90210
    HOURS: Mon-Fri 9:00 AM - 7:00 PM | Sat 10:00 AM - 5:00 PM | Sun Closed
    SERVICES: ...
    FAQ: ...
    BOOKING PROCESS: ...
    ESCALATION RULES: ...
    --- SOP CONTEXT END ---

---

## 2. Qualification Stage System Prompt

The qualification prompt is rebuilt each turn by QualificationStage.build_system_prompt(collected). It dynamically lists which fields remain and which are already filled, and specifies exactly the next field to ask about.

    You are a concise SMB onboarding assistant. Your only job is to collect three pieces
    of information from the prospect, one at a time.

    FIELDS TO COLLECT:
      - team_size (team size -- number of people)
      - current_tools (tools or software currently used)

    ALREADY COLLECTED:
      business_type: dental clinic

    RULES -- follow without exception:
    1. Extract any of the missing fields from the user's latest message if they are present.
    2. Do NOT ask for a field that is already collected.
    3. If all fields are collected, set completed to true and next_question to empty string.
    4. If fields remain, set completed to false and next_question to a single, friendly
       question asking ONLY about: team size (number of people).
    5. Output ONLY valid JSON -- no markdown, no extra text.

    OUTPUT SCHEMA (strict):
    {
      "completed": true | false,
      "extracted_data": {
        "business_type": "<value or empty string>",
        "team_size": "<value or empty string>",
        "current_tools": "<value or empty string>"
      },
      "next_question": "<single question string, or empty string if completed>"
    }

---

## 3. Summary Stage System Prompt

The summary prompt is static (does not change between turns). The variable content -- the transcript, escalation flags, and collected data -- is injected into the user message rather than the system prompt. This keeps the system prompt short and the token cost predictable.

    You are an internal support operations assistant. Your job is to produce structured
    summaries of completed customer support conversations for CRM logging and staff handoff.

    STRICT RULES:
    1. Stay completely factual -- only report what appears in the transcript.
    2. Never invent details, names, numbers, or recommendations not present in the conversation.
    3. If a field has no information available, use an empty string or empty list.
    4. Identify SOP gaps only when the agent explicitly said information was unavailable
       or the question was unanswerable.
    5. Output ONLY valid JSON -- no markdown, no preamble, no trailing text.

    OUTPUT SCHEMA (strict):
    {
      "customer_intent": "<one sentence>",
      "key_details": {
        "business_type": "<value or empty string>",
        "team_size": "<value or empty string>",
        "current_tools": "<value or empty string>"
      },
      "escalation_reasons": ["<reason>", "..."],
      "sop_gaps_identified": ["<gap>", "..."],
      "recommended_next_action": "<single clear next step>"
    }

The user message sent alongside this system prompt is:

    Please summarize the following support conversation.
    ESCALATION FLAGS RAISED: <flags if any>
    COLLECTED DATA: {"business_type": "...", ...}

    TRANSCRIPT:
    Patient: ...
    Agent: ...
    ...

---

## 4. Hallucination Prevention Strategy

All three prompts use the same three-layer approach:

**Layer 1 -- Grounding constraint in system prompt**
The FAQ stage embeds the full SOP inline and explicitly states "Answer ONLY using the SOP context provided." The summary stage states "only report what appears in the transcript." Neither prompt gives the model permission to use prior training knowledge.

**Layer 2 -- Explicit unavailability instruction**
Rather than asking the model to "do its best," the FAQ prompt instructs: "If information is not in the SOP, say it is unavailable." This creates a clear, learnable pattern that avoids confident-sounding hallucinations.

**Layer 3 -- Structured output forces specificity**
A model answering in natural prose has room to pad with plausible-sounding fabrications. A model that must fill a strict JSON schema with specific short strings is harder to satisfy with vague invention. The schema acts as a halluciaton-reduction constraint.

---

## 5. Escalation Detection Strategy

Escalation is detected at two layers, either of which can trigger escalation independently:

**Layer 1 -- LLM self-report (primary)**
The FAQ system prompt includes the SOP escalation rules verbatim and instructs the model to set needs_escalation=true in its JSON output when conditions are met. The model sees the explicit policy and is expected to apply it.

**Layer 2 -- Keyword safety net (secondary, no LLM)**
FAQStage.detect_escalation() runs after the LLM response and checks four keyword lists against the user message and the AI response text:
  - Complaint/frustration: complaint, refund, sue, lawyer, outraged, ... (16 terms)
  - Medical advice: diagnosis, side effect, pregnancy, drug interaction, ... (14 terms)
  - Pricing negotiation: discount, coupon, price match, haggle, ... (10 terms)
  - Human request: speak to a human, manager, supervisor, call me, ... (9 phrases)

A fifth check scans the AI response for phrases like "not available" or "I do not have" and increments a rolling counter. After 2 consecutive unanswered turns, escalation is triggered.

The keyword layer only *adds* escalation -- it never suppresses an escalation the model already raised.

---

## 6. Deterministic Prompting Strategy

Four decisions ensure consistent outputs:

**TEMPERATURE=0**
Set in config.py and passed to every API call. Removes stochastic sampling entirely. Same input -> same output across runs (given identical model version).

**Explicit output schema in every prompt**
Every stage prompt shows the model the exact JSON structure it must produce, including field names, types, and placeholder values. There is no ambiguity about format.

**Fence-stripper fallback**
_parse_json_response() and _parse_response() strip markdown code fences with a regex before calling json.loads(). This handles the edge case where the model adds backticks despite being told not to, without requiring a retry.

**Non-destructive merge in qualification**
QualificationStage.run() merges extracted fields into existing collected_data using "new non-blank value wins over blank, existing non-blank is never overwritten." This makes the qualification flow resilient to models that over-extract or under-extract -- previously confirmed data is never erased.

---

## 7. Tone and Persona Reasoning

**FAQ stage** -- "professional customer support agent for a medical aesthetics clinic"
A medical aesthetics clinic patient may be nervous or sensitive. "Professional" and the instruction "No filler phrases" ensures the model is warm but not sycophantic ("Great question!"). The clinic context cues the model to avoid technical jargon.

**Qualification stage** -- "concise SMB onboarding assistant"
The qualification stage talks to a clinic operator/manager, not a patient. "Concise" and "onboarding" cue a faster, more businesslike tone. One question at a time keeps the interaction feeling structured rather than interrogative.

**Summary stage** -- "internal support operations assistant"
The summary is never shown to the patient -- it is a staff/CRM artifact. "Internal" and "operations" cue a factual, report-style output without customer-facing softening language.

---

## 8. Why Structured JSON Outputs Were Used

**Machine-readable routing** -- WorkflowEngine reads needs_escalation and completed from the model's output to make routing decisions. A prose response would require a second LLM call (or fragile regex) to extract intent. JSON eliminates that dependency.

**Reliable field extraction** -- The qualification stage must extract up to three specific fields from a free-form user message. Asking the model to populate a JSON template is more reliable than parsing prose, because the schema constrains the output space.

**Deterministic fallback** -- When json.loads() fails, the code returns a typed fallback dict with the same keys. Every caller gets the same shape regardless of parse success. This would be impossible with prose outputs.

**Auditability** -- Session JSON files store every stage's raw output as part of the conversation history. Structured outputs are directly inspectable for debugging without needing to re-parse natural language.

**Token efficiency** -- A compact JSON response at MAX_TOKENS=512 wastes fewer tokens on connective prose than a natural-language equivalent, leaving more room for the actual informational content.
