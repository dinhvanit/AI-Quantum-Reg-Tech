# QuantumRegTech API (deep-demo foundation)

Run from the repository root after generating workbook JSON:

```bash
npm run data
python3 -m venv backend/.venv
source backend/.venv/bin/activate
pip install -r backend/requirements.txt
uvicorn app.main:app --app-dir backend --reload --reload-dir backend/app --port 8000
```

Open `http://localhost:8000/docs`; health check: `http://localhost:8000/health`; Neo4j readiness: `http://localhost:8000/api/v1/graph/status` (`ready_empty` means connected but not seeded).

In a second terminal, start the UI with `npm run dev`, then use:

- `http://localhost:3000/company/VNM` for the original lookup/detail screen and quick ticker navigation.
- `http://localhost:3000/stocks` to browse the four fully populated demo companies or register another symbol with a source reference.

Implemented: paginated/searchable company directory, provenance/version envelope, SQLite registry for newly proposed tickers, duplicate checks, and truthful `pending_data` status. The API does not create financial metrics for registered symbols. Data and methodology version labels are configurable; `as_of_date` remains null because this workbook combines periods. The registry database is local demo state and should not be committed.

The backend is separated into `api/routes`, `domain/contracts`, `repositories`, `services`, and `agents`. `app.main` is only the composition root; HTTP route modules preserve the existing `/api/v1/...` paths.

The signed-in frontend exposes a scoped help chatbot at `/api/chatbot`, proxied to `POST /api/v1/chatbot/chat`. It supports `auto`, Gemini, and Groq. Auto uses `AI_PROVIDER` as its preference and falls back to the other configured provider. Configure the existing `GEMINI_API_KEY`/`GROQ_API_KEY` and model variables in the backend environment; keys never go to the browser. The agent is limited to QuantumRegTech help and general financial education, has no data-fetching or transaction tools, and receives at most ten recent messages per request.

Set `NEXT_PUBLIC_USE_MOCK=false` so public company/ESG/OSINT/methodology reads go through this API. Private PDFs remain browser-local. `GET /api/v1/financial-engine` serves the 36 recalculated company-years used by `/portfolio`; there is no covariance optimizer endpoint.

The OSINT endpoint runs a bounded LangGraph (`discover → graph_enrichment → extract → classify → validate`). Scans are background jobs: `POST /api/v1/osint/scans` returns `202 {scan_id, status: "running"}`; poll `GET /api/v1/osint/scans/{scan_id}` until `completed` (with `result`) or `failed`. Jobs live in process memory (single worker; lost on restart; at most 3 running). The request is `{tickers, year}`. Discovery uses the Firecrawl Agent API only: one job per ticker with the one-sentence prompt "Tìm các sự kiện doanh nghiệp {tên} (mã {mã}) bị cơ quan nhà nước xử phạt, truy thu hoặc kết luận vi phạm trong năm {year}". Workbook events already reviewed for that year (`OSINT_Events`, `Include = 1`) are returned alongside and marked as already counted. Without `FIRECRAWL_API_KEY` only those reviewed events are returned. `OSINT_VERIFY_SOURCES=true` (off by default) re-reads source pages with Firecrawl scrape to check agent quotes and lets Groq/Gemini propose a level; Jina stays in code, disabled by default. Neo4j enrichment uses read-only, parameterized lookups; the model never supplies Cypher. Search findings stay unverified and reviewer actions remain session-local; there is no persistent audit/checkpoint store yet.

## Configuration

Copy `backend/.env.example` to `backend/.env` (ignored by Git). Load order: real process env → `backend/.env` → root `.env.local` (legacy fallback for machines that still keep one shared file); an existing value is never overwritten. Locally, `NEO4J_CREDENTIALS_FILE` can point to the Aura connection file outside the repo so the password is not copied. In production, configure `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`, and `NEO4J_DATABASE` in the FastAPI host's secret manager. Never put them in `NEXT_PUBLIC_*` variables.

## Deploy (separate from the frontend)

```bash
docker build -f backend/Dockerfile -t quantumregtech-api .   # context = repo root, filtered by /.dockerignore
docker run --env-file backend/.env -p 8000:8000 quantumregtech-api
```

- Inject variables from `backend/.env.example` through the host's env/secret manager; the image contains no `.env`. The container listens on `$PORT` (default 8000).
- Set `CORS_ORIGINS` to the frontend origin(s), e.g. `https://<app>.vercel.app`.
- The SQLite registry (`UNIVERSE_DB_PATH`) is lost on redeploy unless it points to a mounted volume.
- The Dockerfile generates `data/generated/*.json` from the workbook in a Node build stage (the folder is gitignored, so Git-based hosts such as Render need this). Workbook changes require a new image. Render: see `render.yaml`.
- Health check: `GET /health`. Full checklist: [`docs/DEPLOY.md`](../docs/DEPLOY.md).

The connected Aura database currently contains no nodes. To deliberately load the four workbook companies and the workbook OSINT event as `demo=true`, run:

```bash
npm run data
NEO4J_ALLOW_DEMO_WRITE=true PYTHONPATH=backend backend/.venv/bin/python -m app.seed_graph
```

This is an external database write and is intentionally not run automatically. The seed command does not import live crawler results. For hosted Aura MCP setup, IDE instructions, and the difference between database credentials and Aura API client credentials, see [Neo4j MCP setup](../docs/NEO4J_MCP.md).

## Tests

```bash
backend/.venv/bin/pip install -r backend/requirements-dev.txt
cd backend && .venv/bin/python -m pytest
```

Tests replace Firecrawl, Jina, Neo4j and the LLM with fakes; no network calls or credits are used.
