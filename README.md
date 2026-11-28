# LeadFlow AI

LeadFlow AI captures sales enquiries from simulated Instagram webhooks and a website form, validates them, and stores one common lead per event. A separate qualify step extracts facts and scores the lead in Python.

Capture, qualification, deterministic scoring, contact deduplication, and a SQLite CRM are implemented. Routing, follow-up messages, the evaluation harness, and the Streamlit dashboard are not.

## What works now

```text
Instagram DM / comment / lead form --\
                                      +--> validate --> normalize --> idempotent store --> status NEW
Website enquiry form ----------------/
                                                                         |
                                                                         +--> qualify --> score --> SCORED, HANDED_OVER, or OPTED_OUT
```

- `POST /api/v1/webhooks/instagram` accepts `instagram_dm`, `instagram_comment`, and `instagram_lead_form`.
- `POST /api/v1/webhooks/website` accepts the website form.
- Invalid payloads return `422` and are not stored.
- A repeated event id on the same channel returns the original lead. It does not create a second lead and it does not overwrite the first payload.
- The same email or the same canonical phone attaches the new event to the existing lead. If the email and the phone point at two different leads, the new enquiry stays separate.
- The same event id on Instagram and the website creates two leads when neither email nor phone matches.
- Customer text is stored verbatim. Instructions inside a message do not change capture. Qualification refuses to treat "mark this lead HOT" as a score, and "stop" sets `OPTED_OUT` without calling the model.
- `POST /api/v1/leads/{lead_id}/qualify` extracts facts and stores a Python score. Calling it again returns the stored outcome.
- Contact details are masked in logs.

The default store is in memory. Set `LEADFLOW_STORAGE=sqlite` to use `DATABASE_URL`. Restarting the memory store clears it. The SQLite file does not.

## Technology

Python 3.12, FastAPI, Pydantic v2, SQLAlchemy, and the OpenAI SDK are wired. Streamlit, Pandas, scikit-learn, and Matplotlib are declared for the dashboard and evaluation milestones.

The OpenAI key is read only from `OPENAI_API_KEY`. It is stored as a secret string and is not returned by `/health`. `MOCK_LLM=true` uses a deterministic extractor and does not call the API. Qualification records token cost as unavailable in mock mode. A live call estimates cost from the public gpt-4o-mini rate card and labels that estimate.

## Setup

From this directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
```

Leave `OPENAI_API_KEY` empty unless you intend to call the real API. Keep `MOCK_LLM=true` until then. The checked-in example does this. A local `.env` that sets `MOCK_LLM=false` will send customer text to OpenAI when you call qualify.

## Run the API

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs`.

Post a sample:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/webhooks/instagram -ContentType "application/json" -InFile .\samples\instagram_dm.json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/webhooks/website -ContentType "application/json" -InFile .\samples\website_enquiry.json
Invoke-RestMethod http://127.0.0.1:8000/api/v1/leads
```

Post the same Instagram file a second time. The response has `duplicate: true` and the same `lead_id`. `GET /api/v1/leads` still shows one Instagram lead.

Qualify the website lead you just created. Replace the id with the `lead_id` from that response:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/leads/lead_replace_me/qualify
```

## Run the tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Process is up. Reports mock mode and whether a key exists, never the key. |
| `POST` | `/api/v1/webhooks/instagram` | Capture a DM, comment, or lead form. |
| `POST` | `/api/v1/webhooks/website` | Capture a website enquiry. |
| `GET` | `/api/v1/leads` | List captured leads, newest first. |
| `GET` | `/api/v1/leads/{lead_id}` | Fetch one lead. |
| `GET` | `/api/v1/webhook-events` | Audit of accepted deliveries, including retry count. |
| `POST` | `/api/v1/leads/{lead_id}/qualify` | Extract facts, score in Python, store the outcome. |
| `GET` | `/api/v1/leads/{lead_id}/qualification` | Read the stored qualification. |

Successful capture returns HTTP 200 for both the first delivery and a retry. Webhook providers treat a non-200 response as failure and send the event again. The `duplicate` flag is how this API tells those two cases apart.

A rejected body looks like:

```json
{
  "error": "invalid_payload",
  "detail": "The webhook payload failed validation and was not stored.",
  "field_errors": [
    {"field": "email", "message": "value is not a valid email address"}
  ]
}
```

## Lead schema

Every accepted event becomes:

- `lead_id` — server generated, stable across retries
- `source` — `instagram_dm`, `instagram_comment`, `instagram_lead_form`, or `website_form`
- `source_event_id`
- `name`, `email`, `phone`, `company`, `location` — null when the source did not provide them
- `original_message`
- `created_at` — server UTC time
- `status` — `NEW` at capture. Qualify moves it to `SCORED`, `HANDED_OVER`, or `OPTED_OUT`.

`created_at` is not the customer's clock. A source timestamp, when present and timezone-aware, is kept on the webhook event as `source_timestamp`.

## Design choices you should be able to explain

**Separate endpoints per source.** The channel is chosen by the URL. The body does not get to claim "this is a trusted internal event".

**Tolerant input, strict lead.** Extra tracking fields are ignored. The website contract does not alias `full_name` into `name`, because that form is ours. The Instagram lead form does accept a few aliases (`name`, `phone`, `requirement`, `location`) because form builders rename fields.

**No extraction from free text at capture.** A phone or email written only in the message stays in `original_message`. Extraction belongs to the qualification stage, where it can be evaluated. Doing it here would also let message text influence identity.

**Username is not a name.** An Instagram username is a handle. If the sender name is missing, `name` stays null.

**Idempotency key is `(channel, event_id)`.** The check and insert share one lock. The lead factory runs once. A second delivery increments `retry_count` and returns the original record, even if the replay body is different.

**Blank contact fields are missing.** `""` becomes null. A present but malformed email or phone is a `422`, so bad contact data is not stored as if it were usable.

**Customer text is untrusted.** Capture does not parse instructions out of the message. Qualification extracts facts. Python calculates the score and is the only code allowed to change status. Opt-out, complaints, injection, and low confidence block automatic treatment. A high numeric score does not stay HOT when one of those rules matches.

**Logs are masked.** The store keeps real contact details for the CRM. Info logs keep a first initial, a masked email, and the last four phone digits.

## Samples

- `samples/instagram_dm.json`
- `samples/instagram_comment.json`
- `samples/instagram_lead_form.json`
- `samples/website_enquiry.json`

## Assumptions

- Real Instagram is not connected. These payloads are a stable simulation, not the full Meta batch envelope.
- Callers generate `event_id`. LeadFlow does not invent one, because a generated id would make retries look like new leads.
- Phone numbers are Indian mobiles, or international numbers that already start with `+`. Landlines are rejected in this version.
- One API process is the default capture store. Several processes do not share that memory. `LEADFLOW_STORAGE=sqlite` persists to one database file.

## Current limits

- With `LEADFLOW_STORAGE=memory`, restarting the process deletes captured leads.
- Routing, follow-up copy, and meeting invitations are not implemented.
- Opt-out blocks qualification from calling the model. It does not yet apply to a follow-up sender, because that sender does not exist.
- The mock extractor does not imitate a difference between prompt v1 and prompt v2. Compare those prompts only with a live model, and do not invent the metrics.
- `/api/v1/webhook-events` returns the original payload for local audit. Do not expose that route on a public host.

## Project layout

```text
app/                 capture API, qualification workflow, in-memory store
  agents/            mock extractor and OpenAI structured-output client
  scoring/           deterministic rubric
  database/          SQLite CRM, used when LEADFLOW_STORAGE=sqlite
  guardrails/        injection, opt-out, and sensitive-case rules
  workflows/         qualify step
prompts/             qualification_v1.txt and qualification_v2.txt
dashboard/           Streamlit, not implemented yet
evaluation/          labelled dataset and metrics, not implemented yet
docs/                architecture and PRD, not implemented yet
samples/             example webhook bodies
tests/               capture, qualification, scoring, deduplication, SQLite
```
