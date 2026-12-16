# Backend

The original application: Python, FastAPI and SQL. It reads invoices with a GPT model on Azure OpenAI, or with a simulated one, applies the rules, and stores every invoice, evaluation and decision. The public demo does not run this code. It uses a JavaScript port of the same rules, so it opens at once instead of waiting for a server to wake up.

## Map

| Folder | What it holds |
|---|---|
| `app/domain/` | The rule engine: pure functions, with no database and no network |
| `app/extraction/` | The model call: pages to images, retries, validation of the reply. Also the simulated model |
| `app/db/` | Tables, queries, and the SQL triggers that make the audit trail append-only |
| `app/services/` | The pipeline for one upload: store, extract, evaluate |
| `app/api/` | Endpoints, login and what each role may do |
| `app/static/` | A basic interface on a single page. The demo is its redesign |
| `scripts/` | Load reference data, run the samples, clear invoices |
| `tests/` | 197 tests. None of them calls the real model. `test_js_parity.py` checks that the demo's JavaScript rules still agree with these, and needs Node.js |

Suppliers, purchase orders and sample documents come from `../data`, the same files the demo uses.

## Run it

Python 3.12, from this folder:

```bash
python -m venv .venv
source .venv/bin/activate                 # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest
python -m scripts.process_db --reset      # the 12 samples through the full pipeline, no model needed
```

To use the web interface, copy `.env.example` to `.env`, set the three passwords, and run `uvicorn app.main:app --reload`.

**No key is needed.** By default a simulated model answers with prepared readings of the documents in `../data/invoices`; any other file is reported as unreadable. To read any invoice, set `EXTRACTOR=azure` and the Azure OpenAI settings in `.env`.

The database is SQLite by default. Set `DATABASE_URL` to use PostgreSQL. `render.yaml` describes a deployment on Render with PostgreSQL; it is not deployed at the moment.

## Known limits

- An analyst can approve an invoice that the rules had rejected, such as a duplicate, when its total is under the limit.
- If a correction makes every rule pass, the invoice is paid without a second person.
- Login is HTTP Basic with users in environment variables. Corrections are edited as JSON in the basic interface.
