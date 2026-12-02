# ARCHITECTURE

```mermaid
flowchart LR
  A[Chat / Slack / Email] --> B[Intake normalizer]
  B --> C{Screen: injection,<br/>social engineering, abuse}
  C -- flagged --> Q[Quarantine queue]
  C -- clean --> D[Classify: intent, product,<br/>urgency, confidence]
  D --> P{Hard policy?}
  P -- yes --> H[Human queue + handoff summary]
  D --> E[Retrieve: BM25 top-3 KB]
  E --> F[Grounded answer<br/>with KB citations]
  F --> G{Gate: confidence,<br/>citations, groundedness}
  G -- pass --> R[AI resolves]
  G -- fail --> H
  D -- bug / outage --> T[Eng ticket draft]
  T --> H
  H --> RT[Follow-the-sun router<br/>NA / EMEA / APAC + priority]
  R & H & Q --> L[(Audit log)]
  L --> M[Metrics dashboard]
```

## Components

| Module | Responsibility |
|---|---|
| `app/intake.py` | Normalize web chat, simulated email and Slack payloads into an account + conversation |
| `app/pipeline.py` | `handle_message()`: the whole flow above for one customer message. Every channel and the eval call it |
| `app/stages.py` | The LLM stages: screen and classify (Haiku); answer, handoff and engineering ticket (Sonnet) |
| `app/llm.py` | The only code that calls Claude. Pydantic-validated output, one retry, then `LLMFailure` (fail closed). Live / replay / record modes |
| `app/schemas.py` | Pydantic models for every LLM output |
| `app/context.py` | Renders the CRM, conversation and article blocks sent to Claude |
| `app/prompts.py` + `prompts/*.md` | Versioned prompts |
| `app/retrieve.py` + `app/kb.py` | BM25 over paragraph chunks of `kb/*.md`, filtered by product line, falling back to the whole KB |
| `app/gate.py` | Pure-Python auto-resolve rules. No LLM. The threshold comes from config |
| `app/route.py` | Follow-the-sun region, business hours, priority score, paging rule |
| `app/escalate.py` | Renders the SPEC §7 ticket, plus fallbacks when the writer fails |
| `app/audit.py` | One decision record per stage: input hash, output, model, prompt version, latency, tokens, cost |
| `app/slack_adapter.py` | Socket Mode bridge: same pipeline, threaded replies, escalation cards |
| `app/web.py` + `app/templates/` | Customer chat, agent console, metrics, simulated `#support-escalations` feed |
| `app/metrics.py` | Dashboard numbers from conversations and the audit log |
| `evals/run.py`, `evals/scoring.py` | Runs the eval set against the real API, scores it, writes `reports/` |
| `scripts/seed.py` | `make demo`: resets the DB and runs the demo scenarios |

### Screening runs on every message

The screen stage runs on **every** customer message, not just the first. This comes from production: checks that only run when a ticket is created get bypassed by reopens and late replies.

## Per-message flow (`pipeline.handle_message`)

1. Save the customer message.
2. If the conversation is already quarantined, stop. The AI never replies there again.
3. **Screen.** If flagged: quarantine, alert the feed, no reply. If the screen itself fails, escalate (fail closed).
4. If a human already owns the conversation, stop. The AI only screens from here on.
5. **Classify.** A failure here escalates.
6. **Retrieve** the top 3 articles.
7. **Gate, part 1** (no answer needed): hard policy → human; Ledgerline-side defect or outage → engineering; other issues → specialist; low confidence → human, but with an AI draft for the agent.
8. **Answer**, then **gate, part 2**: it must be `answered`, cite at least one article, cite only retrieved articles, and pass its own groundedness self-check.
9. **Resolve:** post the answer with citations. **Escalate:** route, write the handoff note (and the engineering ticket), post a holding reply, and post to the feed. A critical issue on an Enterprise account is marked PAGE.

## Design decisions

- **The gate is deterministic code, not an LLM.** It's easier to audit and explain to Legal and Security.
- **Fail closed.** Any parse error, timeout, refusal or missing citation escalates to a human.
- **A cheap model screens and classifies; a stronger model is used only for answers and write-ups.** Cost per conversation is shown on the dashboard.
- **BM25 over embeddings** for 12 articles. It's transparent and good enough. The README notes when I'd switch.
- **Prompt versions are tracked** alongside eval scores, so deflection gains trace back to a change.
- **Claude fills the ticket fields; Python renders the format.** The SPEC §7 layout can't drift. A missing field becomes `UNKNOWN — ask customer: ...`.
- **Fixed UTC offsets for regions** (NA −5, EMEA 0, APAC +8, no DST). That's enough to show follow-the-sun routing, and it needs no timezone data on Windows.
