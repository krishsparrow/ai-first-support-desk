# AI intent detection for email support

*Details are generalized and some figures rounded to respect my current employer's confidentiality.*

**A large consumer internet company, 2026.** I'm the technical owner of the third-party enterprise CRM behind its support organizations and more than a thousand vendor agents.

## Context

A coordinated wave of scam and abuse attempts hit our support queues through email. Web and chat were already screened before reaching the CRM, and I extended that protection to email.

On day one we put temporary keyword filters on the email channel and added more senior manual review. Both helped in the moment. The filters produced many false positives, and the extra review put real pressure on senior staff.

## Constraints

- **Security review.** Every integration had to pass a formal review.
- **Volume.** The integration had to screen hundreds of thousands of inbound emails a month without slowing ticket routing.
- **No noticeable latency** for agents or customers.

## What I built

I designed, built and shipped a real-time intent-detection integration inside the primary CRM, using an LLM. I did it on my own in about two weeks. It scans each incoming email and moves anything flagged into an isolated review queue before an agent sees it.

```mermaid
flowchart LR
  E[Inbound email] --> C[CRM: new or updated ticket]
  C --> I[Intent-detection integration]
  I --> L[LLM]
  L --> I
  I -- flagged --> Q[Isolated review queue]
  I -- clean --> A[Normal agent queue]
  I --> T[Structured tags + private audit note]
```

From day one, every decision wrote structured tags and a private audit note on the ticket, and the integration handled timeouts explicitly. At the time this looked like housekeeping. Later it turned out to be what made a fast fix possible.

## Rollout

1. **30% of email traffic first.** I watched server load, API load and precision before going further.
2. **Then 100% of email traffic.** The temporary keyword rules were retired.

## After launch

The attackers adapted after launch and found a way around the check. I patched it in under 24 hours, and there have been no confirmed escapes since. The structured tags and audit notes from day one are what made the fast fix possible.

## Results

| Metric | Result |
|---|---|
| Emails screened | hundreds of thousands a month |
| Cases processed since launch | millions |
| Precision | about 90%, up to 93% during peak surges |
| Scam, abuse and spam caught | thousands of confirmed attempts, across multiple coordinated waves |
| False positives | cut about 50% in the primary CRM and about 40% in a secondary CRM |
| Coverage | email brought to the same standard as web and chat |
| Reuse | two partner CRM teams later adopted the reference architecture |

## What I'd do differently

- **Map every event that can update a ticket before launch,** not just creation.
- **Set up on-call escalation before low-staffing periods.**
- **Track false positives and false negatives with data science from day one,** rather than building that view after launch.

## Where this shows up in the Ledgerline demo

The demo's security screen runs on **every** customer message, not only the first one. Eval case E18 asks a normal question, then turns abusive on the second message. The conversation is quarantined on that second message.
