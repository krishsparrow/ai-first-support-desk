# AI intent detection for email support

**A large consumer internet company, 2026.** I'm the technical owner of the third-party enterprise CRM behind its support organizations and about 1,400 vendor agents.

## Context

A coordinated surge of social-engineering attempts hit our support queues, aimed at manipulating front-line agents.

Web and chat were already covered by an upstream screen. Inbound email was not. It skipped that screen and landed straight in agent queues.

On day one we put temporary keyword filters on the email channel and added more senior manual review. Both helped in the moment. The filters produced many false positives, and the extra review put real pressure on senior staff.

## Constraints

- Every integration had to pass a formal security review.
- **Volume.** The integration had to screen 500,000+ inbound emails a month without slowing ticket routing.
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

The attackers adapted after launch. One bypass went through a ticket state change. I patched it in under 24 hours, and there have been no confirmed escapes since. The structured tags and audit notes from day one are what made the fast fix possible.

## Results

| Metric | Result |
|---|---|
| Emails screened | 500,000+ a month |
| Cases processed since launch | 2.5M+ |
| Precision | about 90%, up to 93% during peak surges |
| Abuse and spam caught | thousands of confirmed attempts, across multiple coordinated waves |
| False positives | cut about 50% in the primary CRM and about 40% in a secondary CRM |
| Coverage | email brought to the same standard as web and chat |
| Reuse | two partner CRM teams later adopted the reference architecture |

## What I'd do differently

- **Map every ticket lifecycle event before launch:** creation, replies, state changes, attachments.
- **Set up on-call escalation before low-staffing periods.**
- **Track false positives and false negatives with data science from day one,** rather than building that view after launch.

## Where this shows up in the Ledgerline demo

The demo's security screen runs on **every** customer message, not only the first one. Eval case E18 asks a normal question, then turns abusive on the second message. The conversation is quarantined on that second message.
