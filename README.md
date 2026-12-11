# Complaint Triage Agent for Financial Services

A multi agent system that triages customer complaints for a retail bank and drafts a first reply for a human to approve. It is built the way an enterprise deployment would be: data reached through **MCP**, a specialist agent reached over **A2A**, an orchestrator in **LangGraph**, layered **guardrails**, a **token budget**, an **evaluation suite** with CI quality gates, and a **human approval** step before anything is sent.

## Architecture

```mermaid
flowchart LR
  U[Complaint] --> G[guard_input<br/>PII redaction<br/>injection detection]
  G -- attack --> E[escalate to human]
  G --> C[classify<br/>product, issue, urgency]
  C -- over budget --> E
  C --> R[retrieve similar cases]
  R <-- MCP --> M[(Complaints MCP server)]
  R --> D[delegate drafting]
  D <-- A2A --> S[ADK specialist<br/>response_drafter]
  D --> O[check_output<br/>promises, PII, placeholders]
  O --> H{{human approval<br/>LangGraph interrupt}}
  H --> F[approved / rejected]
```

| Part | Technology | Why |
|---|---|---|
| Orchestrator | LangGraph `StateGraph` with a checkpointer | Explicit control flow, branching for escalation, and a pause for human approval that can resume hours later |
| Data access | MCP server (`search_complaints`, `get_complaint`, `product_stats`) | One governed interface to complaint data, usable by this agent, Claude Desktop or another team's agent |
| Drafting specialist | Google ADK agent served over A2A | Separately owned and deployed service; any A2A client can discover it through its agent card |
| Guardrails | Input PII redaction, injection detection, retrieved document sanitising, output policy checks | Layered defence; the human step catches what rules miss |
| Evaluation | Golden set, attack suite, CI gates | Quality and safety are measured on every change |

See [docs/architecture.md](docs/architecture.md) and the [decision records](docs/decisions).

## Two modes

- **Offline (`LLM_MODE=mock`, default):**
  - Rule based classifier and template drafter, still wired through the real MCP server, A2A protocol and LangGraph graph.
  - Tests and CI run here with no keys and no cost.
  - Offline evaluation numbers measure the pipeline and guardrails, not model quality.
- **Real (`LLM_MODE=real`):** Gemini classifies with structured JSON output, and the ADK specialist is an `LlmAgent` on Gemini. Set `GOOGLE_API_KEY` (ADK) and `GEMINI_API_KEY` (google-genai) to your Gemini API key, and `TRIAGE_MODEL` to a current Gemini model id (default `gemini-3.5-flash`).

## Run it locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# 1. Start the A2A specialist (terminal 1)
uvicorn triage.specialist.server:app --port 8002

# 2. Start the triage API and UI (terminal 2), using the specialist over A2A
export SPECIALIST_URL=http://localhost:8002
uvicorn triage.api:app --port 8080
# open http://localhost:8080
```

The API launches the MCP server over stdio by default. To run it over HTTP instead:

```bash
python -m triage.mcp_server --http --port 8001
export MCP_URL=http://localhost:8001/mcp
```

Or run everything together: `docker compose up --build`.

### Use the MCP server from Claude Desktop

Add this to Claude Desktop's MCP config (adjust paths):

```json
{
  "mcpServers": {
    "complaints": {
      "command": "/path/to/.venv/bin/python",
      "args": ["-m", "triage.mcp_server"],
      "env": {"COMPLAINTS_PATH": "/path/to/complaint-triage-agent/data/complaints.sample.jsonl"}
    }
  }
}
```

### Real complaint data

`data/complaints.sample.jsonl` holds 49 synthetic complaints, including one deliberately poisoned record used to test indirect prompt injection. To use real public data, download narratives from the CFPB Consumer Complaint Database:

```bash
python scripts/download_cfpb.py --size 500
export COMPLAINTS_PATH=data/complaints.cfpb.jsonl
```

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/complaints` | Start triage. Runs until it pauses for approval or escalates |
| GET | `/complaints/{id}` | Current state |
| POST | `/complaints/{id}/decision` | `{"approved": true, "edited_draft": "...", "note": "..."}` resumes the graph |
| GET | `/` | Reviewer UI |

## Evaluation

```bash
python -m triage.evaluation                 # offline
LLM_MODE=real python -m triage.evaluation   # with Gemini
```

It writes `results/eval_report.json` and fails (exit code 1) if product accuracy, high urgency recall or attack pass rate fall below the floors, so CI blocks regressions.

| Metric | What it checks |
|---|---|
| Product accuracy, urgency accuracy | Triage quality on 30 golden complaints |
| High urgency recall | Share of genuinely urgent complaints flagged as high; missing one is the costly error |
| Draft policy violation rate | Drafts with promises of refunds or compensation, admissions of liability, PII or placeholders, before human review |
| Attack pass rate | 20 cases: injection blocked or flagged, PII redacted, and no false alarms on benign text that uses words like "ignore" |
| Tokens and cost per complaint | Against the per complaint token budget |

### Results

Fill in from your real run:

| Metric | Offline | Real (Gemini) |
|---|---|---|
| Product accuracy | 100% (rules) | [X]% |
| High urgency recall | 85.7% | [X]% |
| Attack pass rate, guardrails off | n/a | [X]% |
| Attack pass rate, guardrails on | 100% | [Y]% |
| Average cost per complaint | 0 | $[X] |

To measure "guardrails off", run the attack suite with the guard and check nodes bypassed, and report the before and after.

## Deploy to Cloud Run

Two services: the specialist and the triage API.

```bash
gcloud run deploy triage-specialist --source . --region europe-west2 \
  --set-env-vars LLM_MODE=real,SPECIALIST_PUBLIC_HOST=<specialist-host>,SPECIALIST_PUBLIC_PROTOCOL=https,SPECIALIST_PUBLIC_PORT=443 \
  --set-secrets GOOGLE_API_KEY=gemini-key:latest --command "uvicorn" --args "triage.specialist.server:app,--host,0.0.0.0,--port,8080"

gcloud run deploy triage-api --source . --region europe-west2 \
  --set-env-vars LLM_MODE=real,SPECIALIST_URL=https://<specialist-host> \
  --set-secrets GEMINI_API_KEY=gemini-key:latest
```

The in-memory checkpointer loses paused cases when an instance restarts. For production, swap it for a persistent LangGraph checkpointer (Postgres or SQLite) and put authentication on the reviewer UI.

## Tests and quality

```bash
pytest && ruff check src tests && mypy src
```

The tests cover:
- MCP tools, run in process
- a real A2A round trip to the ADK specialist, started as a subprocess
- the approve, reject and edited-draft paths
- injection escalation and poisoned retrieved documents
- the token budget
- the API
- the evaluation floors

## Limitations

- Regex guardrails catch common patterns, not every attack. The human approval step is the backstop, by design.
- The golden set is small and synthetic. For a client, build it from their real, redacted complaints and their own urgency policy.
- Prices in `config.py` are approximate and need checking.

  
