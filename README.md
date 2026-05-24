# Closira AI Workflow

(Note: The commit history says Antigravity AI Agent because the work was pushed via Google Antigravity's IDE)

An AI-powered customer support CLI prototype for SMB clinics, built with Python 3.11 and the Anthropic Claude API. Demonstrates a deterministic multi-stage conversation workflow: FAQ answering to lead qualification to escalation handling to session summary.

---

## Project Overview

The system acts as a first-line support agent for **Bloom Aesthetics Clinic**. It answers common patient questions grounded in a structured SOP, collects lead qualification data, detects escalation conditions, and generates a structured session summary for CRM or staff handoff.

---

## Architecture Overview

All stage objects are injected into WorkflowEngine -- no global state. Each stage returns a typed dict and never raises; errors surface as structured fallbacks.

    main.py
      WorkflowEngine
        FAQStage           (LLMClient + SOPLoader)
        QualificationStage (LLMClient)
        EscalationStage    (no LLM - pure record assembly)
        SummaryStage       (LLMClient)

    Session   -- persisted to sessions/{uuid}.json after every turn
    SOPLoader -- reads data/sop.json once at startup
    LLMClient -- thin wrapper around anthropic.Anthropic (sync, no streaming)
    config.py -- single source of truth for all env values

---

## Workflow Stages

| Stage | Trigger | Output |
|---|---|---|
| faq | Session start | SOP-grounded answer; escalate or advance |
| qualification | After first clean FAQ answer | Collects business_type, team_size, current_tools one at a time |
| escalation | needs_escalation=True in FAQ | Assembles escalation record (no LLM); jumps to summary |
| summary | Qualification complete or post-escalation | Structured session summary via one LLM call |
| completed | After summary | Terminal state; no further input processed |

Normal path:     faq -> qualification -> summary -> completed
Escalation path: faq -> escalation -> summary -> completed

---

## Setup Instructions

**Prerequisites:** Python 3.11+ and an Anthropic API key (https://console.anthropic.com/)

    # 1. Create virtual environment
    python -m venv .venv
    .venv\Scripts\activate          # Windows
    source .venv/bin/activate       # macOS/Linux

    # 2. Install dependencies
    pip install -r requirements.txt

    # 3. Configure environment
    cp .env.example .env
    # Edit .env -- add your ANTHROPIC_API_KEY

---

## Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| ANTHROPIC_API_KEY | **Yes** | -- | Your Anthropic secret key |
| ANTHROPIC_MODEL | No | claude-3-5-sonnet-latest | Claude model identifier |
| MAX_TOKENS | No | 512 | Max tokens per LLM response |
| TEMPERATURE | No | 0 | Sampling temperature (0 = deterministic) |

---

## How to Run

    python app/main.py

Exit at any time with 'exit', 'quit', or Ctrl+C.
Sessions are auto-saved to sessions/{session_id}.json after every turn.

---

## Example Interaction

    ========================================
      Bloom Aesthetics -- AI Support Agent
    ========================================
    Session ID: f3a2b1c4-7d9e-4a1b-b2c3-8e9f0a1b2c3d

    Assistant: Hello! Welcome to Bloom Aesthetics. How can I help you today?

    You: How much does Botox cost?

    Assistant: Botox at Bloom Aesthetics is priced at - per unit, with a typical
               session requiring 20-50 units. Results last 3-4 months.
    Stage: qualification

    You: We run a dental clinic, team of 8, using Dentrix.

    Assistant: Thank you! I have everything I need. Let me prepare a summary for our team.
    Stage: completed

    Session Summary:
    {
      "customer_intent": "Patient inquired about Botox pricing for a dental clinic.",
      "key_details": {
        "business_type": "dental clinic",
        "team_size": "8",
        "current_tools": "Dentrix"
      },
      "escalation_reasons": [],
      "sop_gaps_identified": [],
      "recommended_next_action": "Schedule initial consultation and send pre-treatment info."
    }

    Conversation complete. Session saved.
    [Session: f3a2b1c4-7d9e-4a1b-b2c3-8e9f0a1b2c3d]

---

## Project Structure

    closira-ai-workflow/
      app/
        main.py              CLI entry point and bootstrap
        config.py            Env loading and typed constants
        llm.py               Anthropic API wrapper
        sop_loader.py        SOP JSON loader with typed accessors
        session.py           Session state + JSON persistence
        workflow.py          Multi-stage orchestration engine
        stages/
          faq.py             Stage 1 - SOP-grounded FAQ handler
          qualification.py   Stage 2 - Lead data collection
          escalation.py      Stage 3 - Escalation record assembly
          summary.py         Stage 4 - Session summary generation
      data/
        sop.json             Bloom Aesthetics Clinic SOP (structured)
      sessions/              Auto-created; stores session JSON files
      test_transcripts/      Sample conversation scenarios
      prompt_design.md       Prompt engineering documentation
      requirements.txt
      .env.example

---

## Limitations and Tradeoffs

**No multi-turn FAQ** -- The engine transitions from faq to qualification after the *first* clean answer. Patients who want to ask several questions before qualifying require modifying the transition condition in workflow.py._handle_faq().

**Qualification fields are fixed** -- Only business_type, team_size, and current_tools are collected. Extending to more fields requires adding to REQUIRED_FIELDS in qualification.py and updating the SOP qualification criteria.

**No appointment booking** -- The SOP defines a booking process (step 3 of consultation_process) but the engine ends at summary. Booking integration would require a new stage and an external calendar API.

**Keyword escalation is heuristic** -- The detect_escalation() safety net in faq.py uses substring matching. It has no understanding of negation (e.g. "I am NOT frustrated"). False positives are preferable to missed escalations for a clinic context.

**Sessions are flat files** -- JSON file storage works for a prototype; production would require a database with indexing, TTL, and concurrency control.

**Single-model, sync only** -- LLMClient has no retry logic, no fallback model, and no async support. For production load, add tenacity retries and httpx async transport.

---

## Safety Features

**SOP Grounding**
The FAQ stage embeds the entire clinic SOP into the system prompt on every call. The model is instructed to answer *only* from that context and to explicitly state when information is unavailable. It has no permission to use prior training knowledge for clinic-specific facts.

**Hallucination Prevention**
Three layers work in combination: (1) the system prompt forbids invention with explicit instructions, (2) the structured JSON output schema forces specific short values rather than prose padding, and (3) the summary stage is constrained to report only what appears in the conversation transcript.

**Escalation Safeguards**
Escalation is detected at two independent layers. The LLM self-reports via needs_escalation=true in its JSON output. A second keyword-scanning layer in detect_escalation() catches complaints, medical queries, pricing negotiation, human requests, and consecutive unanswerable turns -- without an additional API call. Either layer alone can trigger escalation; they cannot suppress each other.

**Deterministic JSON Outputs**
TEMPERATURE=0 removes stochastic sampling. All three LLM stages enforce an exact JSON schema in the system prompt. A regex fence-stripper and json.loads() with a typed fallback dict handle any edge-case formatting. User-facing fallbacks never expose internal error strings or tracebacks.

**Session Persistence**
Session state is written to sessions/{session_id}.json after every single conversation turn. If the process is interrupted, the session file contains a complete audit trail of all messages, collected data, escalation flags, and the final summary. The sessions/ directory is excluded from version control via .gitignore.
