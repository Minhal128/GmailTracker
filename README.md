# BEC-Guard AI

Gmail add-on that scores an opened email for Business Email Compromise risk (0-100) and explains why.

```
addon/        Gmail add-on (Apps Script + Card Service). Sends the open email to the backend, shows the card.
demo-inbox/   Separate Apps Script: inserts the 5 proposal test emails into a test inbox (normal Gmail can't receive from company.com / cornpany.com).
backend/      FastAPI. company.py = fictional company + assumptions, engine.py = features/chain/score/reasons,
              train.py = synthetic data + model, app.py = API + DB, seed.py = demo baseline, test_app.py = 5 scenarios.
```

## Backend (local)

```bash
cd backend
pip install -r requirements.txt
python train.py          # writes model.joblib, prints precision/recall/F1
python test_app.py       # the proposal's 5 scenarios end to end
python seed.py           # reset DB + demo baseline + simulated CEO login (run before every demo)
API_KEY=pick-a-long-random-string uvicorn app:app --port 8000
ngrok http 8000          # Apps Script cannot call localhost; use the https URL ngrok prints
```

`DATABASE_URL` defaults to SQLite (`bec.db`). Set it to the Postgres URL in production.

## Add-on (test deployment, normal @gmail.com)

1. script.google.com → New project → paste `addon/Code.gs`. Project Settings → tick "Show appsscript.json" → paste `addon/appsscript.json`.
2. Project Settings → Script Properties: `API_URL` (ngrok/Render URL, no trailing slash), `API_KEY`.
3. Deploy → Test deployments → Install. Open Gmail, open any email, click the add-on icon on the right.
4. Other testers: share the script project with them (Viewer), they do step 3 themselves. Add their Gmail → role in `backend/company.py` `TESTERS` (unlisted users play Ahmed).

## Demo emails

New Apps Script project → paste `demo-inbox/Seed.gs` + `demo-inbox/appsscript.json` → run `insertScenarios` → allow
the "unverified app" warning (it is your own script). Run `python seed.py` on the backend the same day.

## Deploy (Render)

Web service, root `backend`. Build: `pip install -r requirements.txt && python train.py`.
Start: `uvicorn app:app --host 0.0.0.0 --port $PORT`. Env: `API_KEY`, `DATABASE_URL` (Render Postgres), `PYTHON_VERSION=3.13`.
Free instances sleep after idle and take longer to wake than Gmail waits for an add-on card, so open the URL a minute before a demo.
