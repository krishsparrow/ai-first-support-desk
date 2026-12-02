# LLM document validation for regulatory review

*Details are generalized and some figures rounded to respect my current employer's confidentiality.*

**A large consumer internet company.** A regulatory operations team reviewed documents by hand. The team worked through thousands of cases a month.

## Context

I started by watching the review workflow as it ran. Using AI-assisted development, I went from those observations to an approved prototype in 12 hours.

## Constraints

- The output had to be accurate enough to close cases without a person checking each one.
- Cases the model couldn't settle had to reach a human reviewer, not be forced through.
- The validation had to fit two different review workflows.

## What I built

An LLM validation flow for the review team's two workflows. Cases that pass are closed automatically. Edge cases route to human reviewers.

```mermaid
flowchart LR
  C[Review case + document] --> V[LLM validation<br/>workflow-specific]
  V -- passes --> A[Auto-close]
  V -- edge case --> H[Human reviewer]
  G[Governed prompt playground<br/>versioning, side-by-side scoring,<br/>role-based activation] --> V
```

I paired it with a governed prompt playground: prompt versioning, side-by-side scoring and role-based activation. Business specialists can build, test and refine AI workflows themselves, without waiting for an engineering release. It is now being opened to all CX teams.

## Results

| Metric | Result |
|---|---|
| Accuracy in production | 95%+ |
| Cases auto-closed | 50%+ of monthly volume |
| Manual workload | halved for the review team |
| Observation to approved prototype | 12 hours |

## Where this shows up in the Ledgerline demo

Prompts in the demo are versioned files. Every eval run records the versions it used, so a change in accuracy or deflection traces back to a specific prompt change. That's the same loop the playground gives specialists: change a prompt, score it, then activate it.
