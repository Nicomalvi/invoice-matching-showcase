# Invoice matching: showcase page

A static page, in English and Spanish, that presents the supplier invoice matching project and lets visitors use it. The rule engine of the original Python backend is ported to JavaScript and runs in the browser. You don't need a server, a database or an API key.

- **Upload** one of the twelve sample documents as the intake user.
- **Review** held invoices as the AP analyst: three-way match, corrections, decisions with comments.
- **Escalate** approvals above the limit to the AP manager, who can also change the rule parameters.
- **Switch rules off** in the rules section to see how outcomes change.
- **Switch language** with the EN / ES buttons at the top. The choice is remembered.

Everything is saved in the visitor's browser (localStorage). *Start over* clears it.

## Run it

ES modules need a web server (opening `index.html` as a file does not work):

```bash
npx serve .            # or: python -m http.server 8000
```

Tests (Node 18 or newer, no dependencies):

```bash
node --test tests/*.test.mjs
```

## Publish it

The site is plain static files. To use GitHub Pages: push this folder to a repository, open **Settings → Pages**, and choose *Deploy from a branch* with the root folder. Netlify, Vercel or Cloudflare Pages also work, with no build command and `.` as the output folder.

## How the code is organised

Each folder has one job, and it only uses the folders listed above it.

```
data/                     Reference data (suppliers, POs, GRNs) and the 12 prepared extractions
  invoices/               The 12 sample documents those extractions describe (8 PDF, 4 PNG)
js/
  domain/                 The business logic. No browser code, so it runs in Node tests too
    engine.js             Runs the rules stage by stage: reject, then hold, else auto-pay
    rules/index.js        The rule registry: which rules run, in which order
    rules/reject/*.js     One file per rejection rule
    rules/hold/*.js       One file per hold rule
    line-matcher.js       Invoice line -> PO line (line number, item code, description, similar)
    context.js            What a rule can look at, computed once per evaluation
    quantities.js         Quantity already approved on earlier invoices
    normalize.js, money.js, similarity.js, reference-data.js
  state/                  The store, the storage adapters and the append-only audit log
  services/               What users do: intake (upload), review (correct, decide), settings
  auth/                   Demo users and what each role may do
  extraction/             Interchangeable extractors (prepared replies, or a backend call)
  i18n/                   i18n.js (t, pick, setLanguage) and one text file per language: en.js, es.js
  data/load-data.js       Loads the JSON files
  content/                Longer page content, written as { en: ..., es: ... }
  ui/
    dom.js, format.js     Template and formatting helpers
    components/           Small presentational pieces: stamp, documents, match table, timeline
    demo/                 The live demo app, one file per view
    sections/             The page sections; sections/index.js sets their order
  main.js                 Wires the pieces together
css/
  tokens.css              Colours, type, spacing: change the look from here
  base.css, layout.css
  components/*.css        One stylesheet per component
tests/                    node:test suites: engine, review workflow, sample documents, and that both languages have every text
```

## Swapping and adding pieces

Each extension point has one shape, so a new piece only has to follow it.

| To... | Do this |
|---|---|
| Add a rule | Copy a file in `js/domain/rules/hold/` (or `reject/`), change `id`, `title` and `check`, and add it to `rules/index.js`. It appears in the rules section automatically. Add its Spanish name under `ruleTitle` in `i18n/es.js`, and a plain sentence for any new reason code under `reason` in both language files. |
| Remove a rule | Delete it from the list in `rules/index.js`. |
| Use a real model | In `main.js`, replace `createSimulatedExtractor()` with `createApiExtractor({ endpoint })` from `extraction/api-extractor.js`, pointing at a backend that holds the API key. |
| Store data elsewhere | Write an adapter with `load()`, `save(state)` and `clear()` (see `state/storage.js`) and pass it to `createStore` in `main.js`. |
| Add, remove or reorder a page section | Write an object `{ id, navKey, render(app) }` in `ui/sections/` and list it in `ui/sections/index.js`. |
| Change the wording | Short texts: `js/i18n/en.js` and `es.js`. Longer content: `js/content/`. |
| Add a language | Copy `i18n/en.js` to a new file, translate it, and add it to `LANGUAGES` in `i18n/i18n.js`. Add the same language to the objects in `js/content/` (missing ones fall back to English). |
| Change the look | Edit `css/tokens.css`. |
| Use other test data | Replace the JSON files in `data/` and the documents in `data/invoices/` (each file is named as in `file_name`), keeping the same fields, and raise `STATE_VERSION` in `state/initial-state.js` so saved demos start again. |

## Sample data

Brumalia Coffee S.L., its six suppliers, the purchase orders, the deliveries and the twelve documents are invented for this page. Tax IDs have the right shape but a wrong check digit, so they belong to nobody. The default parameters are a 3% price tolerance and a 4,000 EUR analyst limit.

## How faithful the port is

The JavaScript engine was compared with the original Python engine, using an earlier data set, on 800 randomly altered invoices: different prices, quantities, dates, POs, tax IDs, descriptions, currencies, unreadable fields and earlier invoices. Outcomes and messages were identical. There are two small differences:

- If an invoice lists the same PO twice, Python reports a reason once per listing and this version reports it once.
- Reasons are grouped by rule rather than by invoice line. The set of reasons is the same.

The parts that depend on a server are simulated:

- **Extraction:** the original app calls GPT on Azure OpenAI. Here the twelve replies are prepared by hand, in the same format.
- **Login:** a user switcher replaces it.
- **Audit trail:** the original app also protects it with database triggers.

The interface is translated. Data the system records stays as it was recorded: the engine's detailed messages (shown under each reason) and the invoices themselves are in English, as in the original system.
