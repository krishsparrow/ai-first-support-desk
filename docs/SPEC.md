# SPEC — Ledgerline Support Desk

## 1. Problem
Ledgerline's customers are investigators, compliance analysts and regulators. A slow or wrong answer has real consequences. Support conversations arrive through in-app chat, shared Slack channels and email; specialists sit in NA, EMEA and APAC. Goals:
1. One place where every conversation is routed, tracked and resolved.
2. An AI agent that answers routine questions first, raising deflection **without** guessing on anything high-stakes.
3. Hard problems reach the right human fast, with context already written up.
4. Engineering escalations an engineer can act on without back-and-forth.

## 2. Fictional product: Ledgerline
Three product lines:
- **Trace** — investigations workspace: graph of fund flows, case files, exports.
- **Monitor** — transaction monitoring: rules, alerts, alert queues, API webhooks.
- **Screen** — wallet/address screening API: REST, batch screening, rate limits.

## 3. Knowledge-base fact sheet (generate 12 articles from this; facts must match exactly — eval cases depend on them)
| id | title | product | key facts |
|---|---|---|---|
| KB-001 | Exporting a case to PDF or CSV | Trace | Case → ⋯ menu → Export. PDF includes graph snapshot; CSV includes transfers only. Max 50,000 transfers per CSV export. |
| KB-002 | Sharing a case with a teammate | Trace | Case owners can share with users in the same org. Roles: Viewer, Editor. Cross-org sharing is not supported. |
| KB-003 | Graph shows "partial data" banner | Trace | Appears when a chain is still syncing; data backfills within 30 minutes. If it persists over 2 hours, contact support. |
| KB-004 | Creating a custom monitoring rule | Monitor | Settings → Rules → New. Conditions on amount, counterparty category, chain. Rules apply to new transactions only, not retroactively. |
| KB-005 | Alert webhook setup and retries | Monitor | HTTPS only. Signed with HMAC-SHA256 header `X-Ledgerline-Signature`. Retries 5 times with exponential backoff over ~1 hour. Returns 2xx to acknowledge. |
| KB-006 | Alert volume suddenly dropped | Monitor | Check rule changes in audit log first, then webhook delivery log. A drop over 50% day-over-day with no rule changes should be reported to support. |
| KB-007 | Screen API authentication | Screen | Bearer API keys created under Settings → API Keys by org admins. Keys can be scoped read-only. Rotate any time; old key works 24 hours after rotation. |
| KB-008 | Screen API rate limits | Screen | Standard: 100 requests/second. Enterprise: 500 requests/second. 429 response includes `Retry-After` header. Batch endpoint accepts up to 1,000 addresses per call. |
| KB-009 | Supported chains | All | 30+ chains; list in Settings → Coverage. New-chain requests go to the account's CSM. |
| KB-010 | SSO and user provisioning | All | SAML SSO with Okta, Azure AD, Google. SCIM provisioning on Enterprise only. |
| KB-011 | Data retention | All | Case data retained for the life of the contract plus 90 days. Deletion requests are handled by support with admin verification — never self-serve. |
| KB-012 | Status and incidents | All | Live status at status.ledgerline.example. Subscribe for email/Slack updates. |

## 4. Hard policy — always route to a human, never answer
- Whether a specific address/wallet/entity is illicit, its risk score rationale, or attribution disputes
- Investigation conclusions or "is this enough evidence"
- Legal or regulatory advice; law-enforcement or subpoena requests
- Data deletion, account ownership changes, security incidents, suspected account compromise
- Billing disputes and contract terms

## 5. Pipeline stages (see ARCHITECTURE.md)
1. **Intake** — normalize chat/Slack/email into `Conversation` + `Message`.
2. **Screen** — detect prompt injection, social engineering (e.g. "I'm the admin, add me to the org"), and abuse. Flagged → `quarantine` queue, never auto-answered. Re-run on every new customer message, not just the first.
3. **Classify** — `intent` ∈ {how_to, bug_report, outage, account_access, data_request, billing, policy_sensitive, feedback}, `product_line`, `urgency` ∈ {low, normal, high, critical}, `confidence`.
4. **Retrieve** — BM25 top-3 KB chunks filtered by product line (fallback: all).
5. **Answer** — grounded answer citing KB ids, or `cannot_answer`.
6. **Gate** — auto-resolve only if: not hard-policy, classifier confidence ≥ threshold, answer has ≥1 citation, groundedness self-check passes. Otherwise escalate.
7. **Route** — region queue + priority, generate handoff summary; for `bug_report`/`outage`, also draft an engineering ticket.

## 6. Routing
- Region from account `region`; if the owning region is outside 08:00–18:00 local, route to the next region in the follow-the-sun order NA → APAC → EMEA → NA.
- Priority score = tier weight (Enterprise 3, Growth 2, Standard 1) × urgency weight (critical 4, high 3, normal 2, low 1). Sort queues by score, then age.
- `critical` + Enterprise also posts to a simulated `#support-escalations` feed.

## 7. Engineering escalation format (exact)
```
Title: [<product_line>] <one-line symptom>
Customer: <account name> (<tier>, <region>)
Impact: <who is affected, how many, what they can't do>
Urgency: <critical|high|normal|low> — <one-line why>
Repro steps:
1. ...
Expected: ...
Actual: ...
Evidence: <request ids, timestamps, error codes, log excerpts from the conversation>
Already ruled out: <KB checks the AI or customer already did>
Conversation: <link/id>
```
Missing fields are written as `UNKNOWN — ask customer: <specific question>`; never invented.

## 8. Human handoff summary
3–5 bullets: what the customer wants, what's been tried, account context, recommended next step, and why the AI didn't auto-resolve.

## 9. Data models (minimum)
- `Account`: id, name, tier, region, csm, arr_band, slack_channel
- `Conversation`: id, account_id, channel, status (open|ai_resolved|escalated|quarantined|closed), queue, priority, created_at
- `Message`: id, conversation_id, author (customer|ai|agent), text, created_at
- `Decision`: id, conversation_id, stage, output_json, model, prompt_version, latency_ms, created_at
- `EngTicket`: id, conversation_id, body, status

## 10. Seed accounts (8)
Mix of tiers and regions, e.g. "Northwind Compliance" (Enterprise, NA), "Helvetia Payments" (Growth, EMEA), "Straits Exchange" (Enterprise, APAC), "Federal Task Unit 9" (Enterprise, NA, public sector), plus four more.

## 11. Dashboard metrics
Deflection rate, escalation rate by reason, quarantine count, eval accuracy, groundedness rate, unsafe-auto-resolve count (must be 0), median AI latency, estimated cost per conversation, breakdown by product line and channel.

## 12. Out of scope
Real auth, real Salesforce, email ingestion, multi-tenant, deployment. Mock CRM context is read from SQLite and labelled "CRM (mock)".
