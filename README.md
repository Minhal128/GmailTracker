# BEC-Guard AI

Gmail add-on that scores an opened email for Business Email Compromise risk (0-100) and explains why:
context + employee baseline + attack chain + NLP model + per-feature SHAP reasons, shown inside Gmail.

Branches: `fyp1-half` = 7th-semester scope (context + content + ML score with reasons). `main` = full project.

```
addon/        Gmail add-on (Apps Script + Card Service): risk card, reasons, attack chain, Report button.
demo-inbox/   Separate Apps Script: inserts the 5 proposal test emails into a test inbox
              (normal Gmail can't receive from company.com / cornpany.com, so we insert them).
backend/
  company.py     fictional company, testers, assumptions (amounts, hours, chain window)
  nlp.py         text cleaning + text-model score and top words
  engine.py      context / behavior / attack-chain features, risk score, plain-language reasons
  app.py         FastAPI: /analyze /report /alerts (add-on, API key) + /dashboard (admin password)
  data.py        Enron + Nazario loaders          text_model.py  4-model NLP comparison -> text_model.joblib
  train.py       risk model on company scenarios  evaluate.py    objectives 2, 4, 5 -> reports/
  seed.py        demo baseline + simulated login  test_app.py    the proposal's 5 scenarios end to end
  static/        built admin dashboard (committed, so the server needs no Node)
dashboard/     admin dashboard source: React 19 + Vite + Tailwind v4 + Motion + Phosphor icons
reports/       generated results: text_models.md, evaluation.md
```

## Datasets (only needed to retrain the text model; `text_model.joblib` is committed)

```bash
mkdir -p data/enron data/nazario
curl -o data/enron/enron_mail_20150507.tar.gz https://www.cs.cmu.edu/~enron/enron_mail_20150507.tar.gz
for f in phishing-2023 phishing-2024 phishing-2025 LICENSE.txt; do curl -o data/nazario/$f https://monkey.org/~jose/phishing/$f; done
```

- Legit: Enron email corpus (CMU, 443 MB), only the employees' own sent mail. Read straight from the archive.
- Phishing: Nazario phishing corpus 2023-2025, CC BY 4.0 (attribution: Jose Nazario, monkey.org/~jose/phishing).
- BEC + company context: synthetic templates in `train.py` (no public labeled BEC dataset exists).

## Run

```bash
cd backend
pip install -r requirements.txt
python text_model.py     # needs the datasets: compares NB / LogReg / RF / XGBoost, writes reports/text_models.md
python train.py          # risk model (needs text_model.joblib)
python test_app.py       # proposal scenarios 1-5, report, alerts, dashboard login
python evaluate.py       # anomalies, 20 attack chains, latency -> reports/evaluation.md
python seed.py           # reset DB + demo baseline + simulated CEO login (run before every demo)
API_KEY=long-random ADMIN_PASSWORD=another-one uvicorn app:app --port 8000
ngrok http 8000          # Apps Script cannot call localhost
```

Dashboard: open `<backend URL>/dashboard`, user `admin`, password = `ADMIN_PASSWORD`. Without that env var it stays locked.
Change the dashboard: `cd dashboard && npm install && npm run dev` (live reload, uses the backend on :8000), then
`npm run build` (writes `backend/static/`, commit it).
`DATABASE_URL` defaults to SQLite (`bec.db`); set the Postgres URL in production.

## Add-on (test deployment, normal @gmail.com)

1. script.google.com → New project → paste `addon/Code.gs`. Project Settings → tick "Show appsscript.json" → paste `addon/appsscript.json`.
2. Project Settings → Script Properties: `API_URL` (ngrok/Render URL, no trailing slash), `API_KEY`.
3. Deploy → Test deployments → Install. Open Gmail, open any email, click the add-on icon on the right.
4. Other testers: share the script project with them (Viewer), they do step 3. Map their Gmail → role in `backend/company.py` `TESTERS` (unlisted users play Ahmed).

## Demo emails

New Apps Script project → paste `demo-inbox/Seed.gs` + `demo-inbox/appsscript.json` → run `insertScenarios` → allow
the "unverified app" warning (it is your own script). Run `python seed.py` on the backend the same day.

## Deploy (Render)

Web service, root `backend`. Build: `pip install -r requirements.txt && python train.py`.
Start: `uvicorn app:app --host 0.0.0.0 --port $PORT`. Env: `API_KEY`, `ADMIN_PASSWORD`, `DATABASE_URL` (Render Postgres),
`PYTHON_VERSION=3.13`. Free instances sleep when idle and wake slower than Gmail waits for a card: open the URL a minute before a demo.
`text_model.joblib` must be loaded with the pinned scikit-learn/xgboost versions; retrain it if you change them.

## Known limits

- Login events are simulated (`seed.py`): real ones need Google Workspace + Admin SDK Reports API.
- The text model scores wording only; marketing newsletters can look like phishing to it. The risk model weighs it with context.
- One shared API key between add-on and backend; per-user `ScriptApp.getIdentityToken()` verification is the upgrade.
- Full email bodies are stored (client decision). Proposal section 5.3 says they are not: align the two.
