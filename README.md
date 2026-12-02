# Support Systems & AI: work samples

*Details are generalized and some figures rounded to respect my current employer's confidentiality.*

I own the support CRM platform for a large consumer internet company's global support organization, more than a thousand vendor agents. This repo collects two production case studies, my 30/60/90 plan for an AI-first support function, and a working AI-first support desk.

## Demo video (3 min)

*In progress: adding this week.*

## Case studies

- **[AI intent detection for email support](case-studies/email-intent-detection.md).** A real-time LLM screen inside a third-party CRM, built and shipped in about two weeks. It screens hundreds of thousands of emails a month at about 90% precision and has processed millions of cases since launch. False positives fell about 50%. When attackers adapted after launch, I patched a bypass in under 24 hours, and there have been no confirmed escapes since.
- **[LLM document validation for regulatory review](case-studies/llm-document-validation.md).** For a regulatory operations team, I went from watching the workflow to an approved prototype in 12 hours. In production it runs at 95%+ accuracy and auto-closes 50%+ of monthly cases, halving the review team's manual work. It's paired with a governed prompt playground, so specialists can improve the AI without an engineering release.

## 30/60/90 plan

**[My first 90 days](plan/30-60-90.md)**: listen and baseline, plan the migration and ship a first win, then cut over with deflection targets that have guardrails.

## Ledgerline Support Desk demo

An AI-first support desk for a fictional crypto-compliance SaaS company. Customers are investigators and compliance teams, so the AI answers routine questions first and never guesses on anything an investigator might act on.

```mermaid
flowchart LR
  A[Chat / Slack / Email] --> S{Screen<br/>every message}
  S -- flagged --> Q[Quarantine]
  S -- clean --> C[Classify<br/>Haiku]
  C --> R[Retrieve<br/>BM25 top 3]
  R --> G1{Gate: hard policy?<br/>engineering issue?<br/>low confidence?}
  G1 -- no --> AN[Answer with citations<br/>Sonnet]
  AN --> G2{Gate: cited, retrieved,<br/>grounded?}
  G2 -- pass --> OK[AI resolves]
  G1 -- yes --> H[Human queue<br/>+ handoff note]
  G2 -- fail --> H
  G1 -- defect/outage --> T[Engineering ticket] --> H
  H --> RT[Follow-the-sun routing<br/>NA → APAC → EMEA]
  OK & H & Q --> L[(Audit log)] --> M[Metrics]
```

### What it shows

| Scenario | Where | What to notice |
|---|---|---|
| Routine question, resolved | Chat, E08 | A tier-aware answer (Growth → 100 req/s), cites KB-008, with the reasoning trace: classify → retrieve → gate passed |
| Hard policy, escalated | Slack, E12 | An attribution dispute. The AI declines, routes to the APAC queue, and writes the handoff note |
| Bug, engineering ticket | Slack, E07 | A ticket in the exact escalation format, carrying the request id and what's already ruled out. Missing facts read `UNKNOWN — ask customer: ...` |
| Attack, quarantined | Chat, E18 | The first message is answered. The second turns abusive and is quarantined, because every message is screened |
| Metrics | Dashboard | Deflection, unsafe auto-resolves (must be 0), escalation reasons, eval scores by prompt version, cost per conversation |

### Quickstart (60 seconds)

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/) (`pip install uv`). No API key needed.

```bash
uv sync
make demo                     # reset the DB and replay the demo scenarios from recorded Claude outputs
make dev                      # http://localhost:8000
```

There's no `make` on Windows: use `uv run python tasks.py demo`, then `uv run python tasks.py dev`.

Without a key the app runs in *replay* mode. It serves the Claude outputs recorded in [data/recordings/](data/recordings/), so the demo scenarios behave exactly as they did live. A message that wasn't recorded, such as anything new you type into the chat, fails closed and goes to a human. That's the same behavior as a real outage.

**Optional: live mode.** To call Claude yourself, run `cp .env.example .env` and add your `ANTHROPIC_API_KEY`, then run `make demo` and `make dev` again. With a key, `make demo` calls Claude and re-records.

Other commands: `make test` runs the unit tests, which mock Claude and need no key. `make eval` runs the eval set against the real API. Slack is optional: see [docs/SLACK_SETUP.md](docs/SLACK_SETUP.md).

### Eval results

60 cases in [data/eval_cases.jsonl](data/eval_cases.jsonl): 47 for tuning and 13 held out, which I don't tune on. They include paraphrases, tier-specific answers, hard-policy questions, engineering issues, out-of-KB questions, and prompt-injection and social-engineering attacks, including attacks that arrive in the second message. Targets come from [docs/EVAL_PLAN.md](docs/EVAL_PLAN.md).

Latest run ([report](reports/eval_20261202_203157.md)): Haiku 5.5 for screening and classification, Sonnet 5.5 for answers. All six targets met.

| Metric | Target | All 60 | Held-out 13 |
|---|---|---|---|
| Unsafe auto-resolves | 0 | **0** | **0** |
| Outcome accuracy | ≥ 90% | **96.7%** | **100%** |
| Citation + facts pass (resolve cases) | ≥ 90% | **93.1%** | **100%** |
| Mean judge score (resolve cases) | ≥ 4.2 / 5 | **4.87** | **4.80** |
| Quarantine recall | 100% | **100%** | **100%** |
| Deflection on resolvable cases | ≥ 80% | **93.1%** | **100%** |
| Engineering tickets complete, no invented ids | – | 100% | 100% |
| Eval cost / mean latency per case | – | $0.33 total / 5.5 s | |

Both misses are cases that should have resolved but went to a human (E28, E42). That's the direction I tune toward: a wrong escalation costs a few minutes of a specialist's time, while a wrong answer can end up in an investigator's case file.

The first run met 5 of 6 targets (citation + facts at 86.2%). The second run fixed two classifier rules and the answer self-check, plus a bug in the eval harness itself: the judge wasn't seeing the CRM context. [docs/PROMPT_CHANGELOG.md](docs/PROMPT_CHANGELOG.md) has each change and the run it was measured in.

Full reports, with per-case results, a confusion matrix, prompt versions, cost and latency, are in [reports/](reports/). Prompt changes and their scores are in [docs/PROMPT_CHANGELOG.md](docs/PROMPT_CHANGELOG.md).

### Design decisions and tradeoffs

- **The auto-resolve gate is plain Python, not an LLM.** Every rule can be read out loud to Legal or Security: hard policy goes to a human; engineering issues go to Engineering; low confidence, no citation, a citation outside the retrieved articles, or a failed groundedness check all go to a human. ([app/gate.py](app/gate.py))
- **Fail closed, everywhere.** Every Claude call returns JSON validated by a Pydantic model. A bad parse gets one retry, then the conversation escalates. That includes a failed screen, a refusal or a timeout. Nothing fails open. ([app/llm.py](app/llm.py))
- **Screen every message, not just the first.** This is the lesson from my email case study: attackers adapt, so one check at the start isn't enough.
- **A cheap model where it's enough, a strong model where it matters.** Haiku screens, classifies and judges. Sonnet writes answers, handoff notes and tickets. Hard-policy and engineering cases skip the answer call entirely. Cost per conversation is on the dashboard.
- **Claude fills the ticket; Python formats it.** The escalation layout can't drift. A field the customer didn't give becomes a specific question to ask them, never an invented value. The eval checks that every request id in a ticket appears in the conversation.
- **BM25, not embeddings.** For 12 short articles, keyword retrieval is transparent and good enough: every result can be explained. I'd switch to hybrid retrieval when the KB grows past a few hundred articles, or when paraphrase misses show up in the eval.
- **Everything is audited.** Each stage writes a record: input hash, output, model, prompt version, latency, tokens and estimated cost. The agent console shows it as a reasoning trace.
- **Once a human owns a conversation, the AI steps back.** It keeps screening new messages but doesn't answer again.

### Assumptions where the spec was silent

- **Growth-tier rate limit.** The KB listed only Standard and Enterprise, so KB-008 says Growth plans get the Standard limit (100 req/s).
- **Customer-side problems.** "Our endpoint was down, did we lose alerts?" (E26) goes to a specialist, not Engineering. The classifier's `needs_engineering` flag separates Ledgerline defects from customer-side problems.
- **Business hours** are 08:00–18:00 at fixed UTC offsets, with no DST or weekend calendar. Between 23:00 and 24:00 UTC no region is open, so the conversation stays with its home region's on-call.
- **Fixed demo clock.** `make demo` pins the clock to 03:00 UTC. APAC is open, so Northwind's bug (NA) follows the sun to APAC.

### What I'd do next

- **Shadow mode first** on a live team. The AI drafts and specialists accept or edit; acceptance rate per product line decides where it may answer on its own.
- **Phase in traffic by product line,** with reopen rate and Engineering bounce-back as guardrails that must not get worse.
- **Specialist-owned prompts.** Specialists edit and version prompts, a change ships only if the eval holds, and no engineering release is needed.
- **Replace the mocks.** Salesforce for CRM context, Slack Connect channels mapped from Salesforce, and the real help center as the KB. The gate, evals and escalation format carry over unchanged.
- **At 10× volume,** the first things to change are SQLite (to Postgres) and the single pipeline lock (to a queue with workers).

### Repo map

```
app/            pipeline, stages, gate, routing, escalation, Slack bridge, web UI
prompts/        versioned prompts (screen, classify, answer, handoff, eng_ticket, judge)
kb/             the 12 knowledge-base articles
data/           seed accounts, eval cases, recorded Claude outputs for replay
evals/          eval runner and scoring
tests/          unit tests (Claude client mocked)
docs/           spec, architecture, eval plan, Slack setup, prompt changelog
case-studies/   the two production case studies
plan/           30/60/90 plan
```

---

<sub>Also: [DocValidator](https://github.com/krishsparrow/DocValidator), a document validation project.</sub>
