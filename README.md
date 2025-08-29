# Lang Graph Agent – Customer Support (Langie)

Langie is a stage-based customer support agent built with LangGraph and Google's Gemini API. The workflow is modeled as a graph of 11 stages. Each stage runs one or more abilities, persists state, and routes execution via MCP clients to either the Common or Atlas server.

- Deterministic stages: execute abilities in a fixed order
- Non-deterministic stages: orchestrate abilities at runtime (DECIDE)
- MCP routing: Common (no external systems) vs Atlas (external data/systems)

# In Depth Documentation

[Documentation link here](https://deepwiki.com/AyushDhimann/LangGraph-Customer-Care-Agent)

## Quick Start

1) Create and activate a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\activate
```

2) Install dependencies

```powershell
pip install -U pip setuptools wheel
pip install google-genai pydantic pyyaml rich typer langgraph langchain-core python-dotenv
```

3) Configure environment variables

Create a `.env` file in the project root:

```bash
GEMINI_API_KEY=your_actual_api_key_here
GEMINI_MODEL=gemini-2.5-flash-lite
DB_PATH=data/app.db
```

4) Run demo with Gemini API

```powershell
.\.venv\Scripts\python.exe cli.py --input-json samples\input.json
```

## Project Structure

- `config/agent_config.yaml` – Stages, deterministic/non-deterministic modes, prompts, and Atlas/Common routing
- `app/gemini_client.py` – Gemini client using official `google-genai` with text and JSON helpers
- `app/mcp_clients.py` – MCP router and clients (Common/Atlas); routes abilities to appropriate servers
- `app/agent.py` – LangGraph-based agent; runs 11 stages, with non-deterministic DECIDE
- `app/types.py` – Agent state schema and defaults
- `app/config.py` – Config loader and API key guard
- `app/logger.py` – Rich logs for stage/ability execution
- `app/db.py` – SQLite schema, helpers, and seed logic (20+ customers, ~2 orders each)
- `cli.py` – Typer CLI to execute the agent and print final payload
- `samples/input.json` – Sample customer support request input

## Local Database (SQLite)

- Tables: `customers`, `orders`, `tickets`, `notifications`
- Seed data: 20 customers with ~2 orders each (auto-seeded on first run)
- `DB_PATH` can be configured in `.env` (default: `data/app.db`)
- Atlas abilities use the DB directly for entity extraction, enrichment, ticket updates, and notifications

## Input Schema

```json
{
  "customer_name": "Jane Doe",
  "email": "jane.doe@example.com",
  "query": "My order #12345 arrived damaged. I need a replacement ASAP.",
  "priority": "high",
  "ticket_id": "TCK-2025-0001"
}
```

## Stages and Abilities (Appendix-1 Mapping)

- INTAKE (deterministic)
  - accept_payload → COMMON
- UNDERSTAND (deterministic)
  - parse_request_text → COMMON
  - extract_entities → ATLAS
- PREPARE (deterministic)
  - normalize_fields → COMMON
  - enrich_records → ATLAS
  - add_flags_calculations → COMMON
- ASK (deterministic)
  - clarify_question → ATLAS
- WAIT (deterministic)
  - extract_answer → ATLAS
  - store_answer → COMMON
- RETRIEVE (deterministic)
  - knowledge_base_search → ATLAS
  - store_data → COMMON
- DECIDE (non-deterministic)
  - solution_evaluation → COMMON
  - escalation_decision → ATLAS (only if best score < 90)
  - update_payload → COMMON
- UPDATE (deterministic)
  - update_ticket → ATLAS
  - close_ticket → ATLAS
- CREATE (deterministic)
  - response_generation → COMMON
- DO (deterministic)
  - execute_api_calls → ATLAS
  - trigger_notifications → ATLAS
- COMPLETE (deterministic)
  - output_payload → COMMON

## Agent Personality

"You are Langie — a structured and logical Lang Graph Agent. You think in stages, carry forward state, choose deterministic vs non-deterministic execution appropriately, orchestrate MCP clients (Common vs Atlas), and log every decision, producing a final structured payload."

## How DECIDE Works (Non-deterministic)

1. Always run `solution_evaluation`
2. If best score < 90, also run `escalation_decision`
3. Always run `update_payload` to persist outcomes

## Workflow Overview

- INTAKE: Validate and store payload
- UNDERSTAND: Parse intent and extract entities (order id) from the query
- PREPARE: Normalize priority, enrich from DB (account details, previous tickets), compute risk flags
- ASK/WAIT: Draft clarification question and capture response if present
- RETRIEVE: Heuristic KB results (kept minimal to ensure fast runtime)
- DECIDE: Score solutions; escalate if score < 90; persist decision
- UPDATE: Persist ticket updates in DB (status, assignee/queue, remarks)
- CREATE: Draft empathetic customer reply
- DO: Execute API actions (simulated) and record notifications in DB
- COMPLETE: Output final structured payload

## Sample Run (Logs + Final Payload)

```text
INTAKE -> accept_payload via COMMON: Payload accepted and validated. All required fields are present.
UNDERSTAND -> parse_request_text via COMMON: intent='request_replacement', issue_type='damaged_item'.
UNDERSTAND -> extract_entities via ATLAS: Entities extracted order_id=12345
PREPARE -> normalize_fields via COMMON: Normalized priority to HIGH.
PREPARE -> enrich_records via ATLAS: Records enriched from DB
PREPARE -> add_flags_calculations via COMMON: Computed risk and flags.
ASK -> clarify_question via ATLAS: Ask for specific damaged item(s) in order #12345.
WAIT -> extract_answer via ATLAS: No answer present.
WAIT -> store_answer via COMMON: No answer stored.
RETRIEVE -> knowledge_base_search via ATLAS: KB heuristic results
RETRIEVE -> store_data via COMMON: Attached results to state.
DECIDE -> solution_evaluation via COMMON: No retrievals → cannot score.
DECIDE -> escalation_decision via ATLAS: Escalate to Tier 1 Support.
DECIDE -> update_payload via COMMON: Decision recorded.
UPDATE -> update_ticket via ATLAS: Ticket TCK-2025-0001 updated (ESCALATED).
UPDATE -> close_ticket via ATLAS: Not closed (escalated).
CREATE -> response_generation via COMMON: Drafted customer reply.
DO -> execute_api_calls via ATLAS: API actions executed.
DO -> trigger_notifications via ATLAS: Notification recorded in DB.
COMPLETE -> output_payload via COMMON: Final structured payload emitted.
```

Example final payload (truncated):

```json
{
  "customer_name": "Jane Doe",
  "email": "jane.doe@example.com",
  "query": "My order #12345 arrived damaged. I need a replacement ASAP.",
  "priority": "HIGH",
  "ticket_id": "TCK-2025-0001",
  "intent": "request_replacement",
  "issue_type": "damaged_item",
  "order_id": "12345",
  "account_name": "Customer 01",
  "previous_tickets": 0,
  "status": "ESCALATED",
  "decision": "escalate",
  "escalation_details": {
    "suggested_assignee": "Tier 1 Support",
    "suggested_queue": "Customer Support Queue"
  },
  "kb_results": [
    {"title": "Damaged Item Policy", "summary": "Replacement policy and steps."}
  ],
  "customer_reply": "Dear Jane Doe,\n\nWe are very sorry to hear...",
  "logs": [
    "... UPDATE:trigger_notifications:ATLAS - ATLAS: Notification recorded in DB",
    "... COMPLETE:output_payload:COMMON - Final payload output"
  ]
}
```

## Troubleshooting

- Quota/rate limit errors: Wait and retry, or check your Gemini API quota
- Missing API key: Ensure `GEMINI_API_KEY` is set in your `.env` file
- Windows path issues: Always use `\\` or PowerShell-style paths
- Model not found: Ensure `GEMINI_MODEL` is set to a valid Gemini model in your `.env` file
- Token limit errors: The system automatically truncates state to avoid hitting Gemini API token limits

## Performance Notes

- Prompts are kept compact; state sent to Gemini is truncated to essential fields for speed.
- Atlas DB operations are local SQLite queries/updates for fast, deterministic behavior.

## License

MIT

## Submission Checklist

- Config file (`config/agent_config.yaml`) with stage definitions, modes, and MCP routing
- Working agent and CLI that execute all 11 stages end-to-end
- Demo run logs and final structured payload
- README (this file)
