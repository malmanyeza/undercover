# Status

The claims pilot. `backend/`, `agent/`, `dashboard/` and `e2e/` build it; `docs/PLAN.md` says what each phase adds.

## Running it

```bash
uv sync && npm install          # once
uv run -m backend.seed          # rebuild the database from data/
npm run dev                     # backend on :8000, dashboard on :5173
```

## Built so far

- `backend/`: the records and the read API, seeded from `data/` into SQLite at `backend/undercover.db` (gitignored; the backend seeds it on startup if missing). Routes: claims, policies, customer history (no contact details), plans, policy wording, instructions, handlers. The seed and the API never read `data/evals/` or `data/security/`; a test proves it.
- `agent/`: still the hello-world skeleton.
- `dashboard/`: still the hello-world skeleton.
- `e2e/`: still the hello-world test.

## Commands

```bash
uv run -m backend.seed          # rebuild the database; prints what it loaded
npm run check                   # every check: python, typescript, e2e
```
