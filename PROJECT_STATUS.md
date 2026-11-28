# LeadFlow AI — project status

Status date: 26 November 2026

Version `0.1.0`. Default storage is in memory. `LEADFLOW_STORAGE=sqlite` switches the same repository contract to the SQLite CRM.

## Completed

- Phase 1 capture: Instagram DM, comment, and lead form, plus the website form. Validation, one common lead schema, idempotent `(channel, event_id)` retries, masked logs, and `/health` without the API key.
- Phase 2 qualification: mock extractor and an OpenAI structured-output client. Prompt files `prompts/qualification_v1.txt` and `prompts/qualification_v2.txt`. Facts are validated with Pydantic. At most two clarifying questions. Null when a fact is absent.
- Deterministic scoring in Python from the 30/25/20/15/10 rubric. HOT 70–100, WARM 40–69, COLD 0–39. Opt-out, sensitive content, prompt injection, and confidence below 0.60 override a HOT band.
- Status transitions enforced in code: `NEW`, `QUALIFYING`, `SCORED`, `FOLLOW_UP_SENT`, `HANDED_OVER`, `CLOSED`, `OPTED_OUT`.
- SQLite tables: leads, qualifications, scores, activities, follow-ups, human review cases, processing errors, webhook events.
- Contact deduplication on normalized email or phone. A conflict between those two keys does not merge the leads.
- `POST /api/v1/leads/{lead_id}/qualify` and `GET /api/v1/leads/{lead_id}/qualification`. A second qualify call returns the stored outcome.

Tests: `44 passed`.

## Not finished

- Routing, consultation invitations, warm follow-ups, and cold nurture.
- Human-review actions beyond creating an open case (assign owner, mark reviewed).
- A cap on automated messages. No follow-up rows are written yet.
- Evaluation dataset, metrics, prompt comparison, and failure analysis. The mock extractor uses the same rules for prompt v1 and v2, so it must not be used to claim a prompt improvement.
- Streamlit dashboard.
- Docs still missing: architecture diagram, scoring rubric write-up, mini PRD, evaluation report, reflection.

## Known limits

- The local `.env` has `MOCK_LLM=false` and an API key set. Qualify will call OpenAI until that flag is `true`. Tests construct settings with mock mode on and do not use that key.
- Memory mode still drops leads on restart.
- Live-model cost is an estimate from the public gpt-4o-mini rate, not an invoice. Mock runs store cost as unavailable.

## Next phase

Phase 3: routing, templated follow-ups, human handover actions, and the message cap. Keep the model away from prices, discounts, and booking claims.
