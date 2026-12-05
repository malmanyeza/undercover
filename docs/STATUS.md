# Status

The claims pilot. `backend/`, `agent/`, `dashboard/` and `e2e/` build it; `docs/PLAN.md` says what each phase adds.

## Running it

```bash
uv sync && npm install          # once
uv run -m backend.seed          # rebuild the database from data/
npm run dev                     # backend on :8000, dashboard on :5173
```

## Built so far

- `backend/`: the records, the read API and the write operations, seeded from `data/` into SQLite at `backend/undercover.db` (gitignored; the backend seeds it on startup if missing). Reads: claims, policies, customer history (no contact details), plans, policy wording, instructions, handlers, steps. Writes: start, record decision, pay, sign off, reset, add step, and a seed that rebuilds the whole database. The $1,000 rule lives in `pay_claim` and `sign_off`, not in any prompt. The seed and the API never read `data/evals/` or `data/security/`; a test proves it.
- `agent/`: the UnderCover Agent. `run(claim_id, thread_id)` fetches its instructions from the API, starts the claim and works it through tools that each wrap one backend operation; each tool call and model reply is posted as a step. Reads its model and gateway from `.env` (`CAIMEX_*`, falling back to `OPENROUTER_*`). `uv run -m agent` works the waiting queue; `uv run -m agent CLM-1001` works one claim.
- `dashboard/`: the queue page (state counts, the claims table in the brand), the claim page (story, items, documents, policy summary, a live steps panel that polls while the agent works, a handler sign-off on over-limit approvals and the decision panel), and the read-only instructions page. Hash routing and a typed API client. The backend marks its API responses `no-store` so browsers never show a stale claim state.
- `e2e/`: Playwright tests of the queue, a claim page, a decided claim's decision panel, the $1,250.00 sign-off flow and the instructions page, over a freshly seeded database (`POST /api/seed`), with claim states set through the API. No test calls a model.

## Commands

```bash
uv run -m backend.seed                        # rebuild the database; prints what it loaded
npm run dev                                   # run the backend and the dashboard
uv run -m agent                               # work every waiting claim, in queue order
uv run -m agent CLM-1001                      # work one claim
curl -X POST localhost:8000/api/seed          # rebuild the database while the backend runs
curl -X POST localhost:8000/api/claims/CLM-1001/reset   # return a claim to waiting
npm run check                                 # every check: python, typescript, e2e
```
