# Invoice matching

**[Live demo](https://nicomalvi.github.io/invoice-matching-showcase/)** · English and Spanish

Before a company pays a supplier invoice, someone has to check it against what was ordered and what actually arrived. This project automates that check and leaves the doubtful cases to people, with a record of every step.

I built it first in Python, with FastAPI and a SQL database. That code is in [`backend/`](./backend/), with its tests. The live demo does not run it: it uses a JavaScript port of the same rules, so it opens at once instead of waiting for a free server to wake up.

## What it does

- **Matches** each invoice line to its purchase order line and to the goods received.
- **Decides** with deterministic rules: auto-pay, rejected or held for review, always with the reasons.
- **Separates roles:** intake uploads, an analyst corrects and decides, and a manager handles approvals above a limit and sets the tolerances.
- **Records** every action in an append-only audit trail, with the data before and after each correction.

The twelve sample documents cover clean matches, price differences, a partial delivery, a duplicate, a quotation sent as an invoice, an unknown purchase order and two documents with a coffee stain over a key field.

## Design

- **The model reads, the rules decide.** AI only turns a document into data. The decision is plain code, so it can be tested and reproduced.
- **The model is a replaceable part.** The backend runs with a simulated model by default, so it needs no key. Changing to GPT on Azure OpenAI is one environment variable, and another provider is one new function.
- **Unreadable is not missing.** A stained purchase order number is held for a person; a missing one is rejected.
- **Nothing is paid on a guess.** A line that only resembles the purchase order is proposed, then confirmed by a person.
- **One file per rule.** The engine runs whatever rules it is given, and the page can switch them off to show the effect of each one.

## Structure

```
backend/         Python application: rule engine, API, database and 197 tests
data/            Suppliers, purchase orders, goods received, and the sample documents
js/domain/       Rule engine, line matcher and one file per rule (no browser code)
js/state/        Store, storage adapters and audit log
js/services/     Intake, review and settings: what each role may do
js/extraction/   Interchangeable extractors
js/ui/           Components, demo views and page sections
js/i18n/         Texts in English and Spanish
tests/           Rule engine, review workflow, sample documents and translations
```

The demo is plain JavaScript modules and CSS, with no framework, no dependencies and no build step. The backend and the demo read the same files in `data/`.

## Demo and backend compared

- A test runs both engines on the sample invoices and on 800 altered ones, and fails if their outcomes or reasons stop matching. One difference is allowed: when the purchase order is unreadable, the JavaScript engine may also report a possible duplicate.
- The demo always uses prepared readings of the sample documents. The backend uses the same ones by default, and can read any invoice with a real model.
- A user switcher replaces the login, and data is saved only in the visitor's browser.

## Known limits

These apply to both versions.

- If a correction makes every rule pass, the invoice is paid without a second person.
- An analyst can approve an invoice that the rules had rejected, such as a duplicate, when its total is under the limit. That approval does not repeat the quantity check.

## Run locally

```bash
npx serve .                      # the page
node --test tests/*.test.mjs     # the tests, Node 18 or newer
```

For the Python application, see [`backend/README.md`](./backend/README.md).

Brumalia Coffee, its suppliers and all the documents are fictional.
