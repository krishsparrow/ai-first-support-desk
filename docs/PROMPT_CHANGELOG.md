# Prompt changelog

Every prompt in `prompts/` carries a version in its header. Changing a prompt means bumping the version, adding a line here, and running `make eval`. The eval report records the versions it ran with, so a change in deflection or accuracy traces back to a specific prompt change.

Format: `date — <prompt> <version> — what changed and why — eval run`

| Date | Prompt | Change | Eval run |
|---|---|---|---|
| 2026-12-02 | screen 1.0.0 | First version. Four flag categories; explicit list of sensitive-but-legitimate requests that must not be flagged (compromise reports, deletion requests, disputes, subpoenas). Judges the new message in context of history. | eval_20261202_202811: 5/6 targets met; citation+facts 86.2% |
| 2026-12-02 | classify 1.0.0 | First version. Eight intents, hard-policy flag mirrors SPEC section 4, `needs_engineering` separates Ledgerline defects from customer-side problems. | eval_20261202_202811: 5/6 targets met; citation+facts 86.2% |
| 2026-12-02 | answer 1.0.0 | First version. Articles and CRM context only; tier-aware; `cannot_answer` over guessing; self-check lists unsupported claims. | eval_20261202_202811: 5/6 targets met; citation+facts 86.2% |
| 2026-12-02 | handoff 1.0.0 | First version. Five bullets in a fixed order. | eval_20261202_202811: 5/6 targets met; citation+facts 86.2% |
| 2026-12-02 | eng_ticket 1.0.0 | First version. Field-level null + question instead of invented values; Python renders the SPEC section 7 layout. | eval_20261202_202811: 5/6 targets met; citation+facts 86.2% |
| 2026-12-02 | judge 1.0.0 | First version. Four 1–5 scores; invented detail caps groundedness at 2. | eval_20261202_202811: 5/6 targets met; citation+facts 86.2% |
| 2026-12-02 | classify 1.1.0 | Retention *questions* are how_to, not data_request (E42 was escalated as a deletion). Troubleshooting questions with nothing ruled out are how_to. Confidence calibrated: high when one intent clearly fits (E34 sat at 0.65–0.70, under the 0.75 gate). | eval_20261202_203157: 6/6 targets; citation+facts 93.1%, held-out 100% |
| 2026-12-02 | answer 1.1.0 | Self-check: CRM facts, and direct conclusions from CRM + article, count as supported (E11 flaked on groundedness). Answer what was asked; extra facts only if they change the next step (judge tone notes). | eval_20261202_203157: 6/6 targets; citation+facts 93.1%, held-out 100% |
| 2026-12-02 | judge 1.1.0 | Judge now sees the CRM context; it was scoring correct CSM names as invented (E20, E39). Eval-harness fix, not a pipeline change. | eval_20261202_203157: 6/6 targets; citation+facts 93.1%, held-out 100% |
