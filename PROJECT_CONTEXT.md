# Basketball RAG Platform - Project Context

Use this file as an orientation guide before making changes. It summarizes the repository as it exists now.

## 1. Project purpose

This is a full-stack NBA basketball analytics and scouting thesis platform.

The application combines:

- structured NBA statistics in PostgreSQL/Supabase;
- regular-season, postseason, and play-in scopes;
- game logs, shot charts, player profiles, matchups, pairs, and team summaries;
- similarity and recommendation systems;
- a question-answering RAG pipeline;
- a React/TypeScript analysis and scouting interface;
- evaluation and training scripts for retrieval and similarity features.

The working thesis title is:

> Design and Implementation of a Sports Analytics Platform using Retrieval-Augmented Generation (RAG) and Vector Databases

This is a diploma thesis project and is not affiliated with the NBA.

## 2. Repository layout

```text
basketball-rag-platform/
├── backend/
│   ├── app/
│   │   ├── api/routes/        FastAPI route modules
│   │   ├── core/              Configuration and season/game scope
│   │   ├── schemas/           Pydantic request and response models
│   │   └── services/          Data, analytics, RAG, chat, and similarity logic
│   ├── evaluation/            Retrieval, fact, generation, and live-evaluation scripts/results
│   ├── scripts/               Database schemas and data/index preparation scripts
│   ├── tests/                 Python unittest suite
│   ├── training/              Training scripts for router and similarity models
│   ├── models/                Small generated/model metadata files
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/        Reusable UI components
│   │   ├── pages/             Route-level pages
│   │   ├── App.tsx            Main application shell and route handling
│   │   ├── season.ts          Season and game-kind scope state
│   │   └── useApi.ts          API loading, caching, and mutation helpers
│   └── package.json
├── data/                      Optional local season Parquet snapshots
├── docs/
│   ├── implementation-report.md
│   └── vector-and-rag.md
├── .env.example
└── PROJECT_CONTEXT.md
```

Generated/local directories such as `.venv/`, `frontend/node_modules/`, `frontend/dist/`, `.runtime/`, `backend/models/basketball-minilm/`, and `data/` are not source files.

## 3. Technology stack

### Backend

- Python
- FastAPI
- SQLAlchemy
- psycopg2
- Pydantic
- PostgreSQL/Supabase
- pgvector
- Sentence Transformers
- pandas and PyArrow
- `nba_api`
- OpenRouter-compatible chat-completions API

### Frontend

- React 18
- TypeScript
- Vite
- Plain CSS
- Hash-based application routing
- Browser local storage for signed-out lists and preferences

There is no separate frontend state framework. Shared state is primarily React context plus `useApi`, `usePersisted`, and season-scope helpers.

## 4. Environment configuration

Copy `.env.example` to `.env` and fill in real credentials locally. Never commit `.env`.

Important variables:

```env
DATABASE_URL=postgresql://user:password@host:5432/database

LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=
OPENROUTER_MODEL=openai/gpt-4o-mini
LLM_TIMEOUT_SECONDS=45

SEASONS=2025-26,2024-25,2023-24
CURRENT_SEASON=2025-26
```

Additional supported settings from the code:

- `EMBEDDING_MODEL`: Sentence Transformers model name or a local folder under `backend/models/`.
- `QUESTION_READER`: `llm` or `rules`.
- `ASK_LOG_SOURCE`: labels logged questions, such as `study` or `local`.
- `OPENROUTER_BASE_URL`: OpenRouter API base URL.
- `COOKIE_SECURE`: use `true` when the site is served over HTTPS.

`DATABASE_URL` and a valid `LLM_PROVIDER=openrouter` setting are required for backend startup/configuration. The system can answer without an OpenRouter key by returning source extracts or calculated facts where available.

## 5. Running locally

From the repository root on Windows:

```powershell
cd frontend
npm install
npm run dev
```

The Vite server runs on port 5173 and proxies `/api` to `http://127.0.0.1:8002`.

In a separate terminal:

```powershell
cd backend
python -m uvicorn app.main:app --reload --port 8002
```

The backend health endpoint is:

```text
GET /health
```

Typical build and test commands:

```powershell
cd frontend
npm run build

cd ..\backend
python -m unittest discover -s tests -t .
```

Backend startup checks database connectivity and starts a daemon thread that warms season data, the embedding model, and similarity caches.

## 6. Season and game scope

Season scope is implemented end-to-end in `backend/app/core/scope.py` and `frontend/src/season.ts`.

Three kinds are supported:

| Scope kind | Database behavior |
|---|---|
| `regular` | Uses normal tables such as `player_season_stats` |
| `playoffs` | Uses `postseason_*` tables and `season_type = 'Playoffs'` |
| `playin` | Uses `postseason_*` tables and `season_type = 'PlayIn'` |

Every HTTP request may carry:

```text
?season=2024-25&type=playoffs
```

When neither parameter is present, the backend uses the current season's regular season.

The frontend stores scope in the URL query string, but not in a hash fragment. It carries scope on API requests through `withScope()`. Scope is also part of frontend caches and backend cache keys. Home and several analysis pages intentionally reset to the current regular season.

When editing analytics code, prefer `Scope.table()`, `Scope.where()`, `use_scope()`, and `scope()` rather than hard-coding season tables.

## 7. Backend architecture

FastAPI startup is in `backend/app/main.py`. The route modules are:

- `chat_routes.py`
- `game_routes.py`
- `player_routes.py`
- `rag_routes.py`
- `search_routes.py`
- `season_routes.py`
- `user_routes.py`

Important backend areas:

- `app/core/config.py`: environment-based provider and model configuration.
- `app/core/scope.py`: season and postseason scope.
- `app/db.py`: SQLAlchemy engine/session and database host fallback behavior.
- `app/services/rag_service.py`: top-level question-answer orchestration.
- `app/services/query_executor.py`: executes structured basketball queries.
- `app/services/query_planner.py`: converts questions into filters, rankings, and document kinds.
- `app/services/question_reader.py` and `llm_reader.py`: rules and LLM question readers.
- `app/services/fact_engine.py`: exact computed statistics and rankings.
- `app/services/retrieval.py`: keyword, vector, hybrid, rules, and planned retrieval.
- `app/services/grounding.py`: checks numbers and citations against source evidence.
- `app/services/corpus.py`: turns statistics into indexed documents.
- `app/services/similarity_service.py`: statistical and learned player similarity.
- `app/services/chat_service.py`: chat/conversation state.
- `app/services/feedback_service.py`: answer and similarity feedback/logging.

Database access is primarily SQLAlchemy `text()` queries and service-layer SQL, not an ORM for the analytics features.

## 8. RAG pipeline

The main question flow is:

```text
question
  -> conversation/follow-up resolution
  -> rule reader or OpenRouter-hosted LLM reader
  -> structured StatQuery / query plan
  -> fact engine for exact calculated answers
  -> document retrieval and/or SQL ranking
  -> numbered source records
  -> optional language-model answer
  -> grounding and citation checks
  -> response and optional streaming events
```

The main endpoint is `POST /ask`. It accepts a question, scope, result limit, optional conversation context, edited query, and reader choice.

There is also `POST /ask/stream`, which emits server-sent events:

- `step`: an internal progress step
- `text`: answer text from the model
- `reset`
- `done`: the final structured answer
- `error`

The system supports a fallback: if no API key is configured or generation fails, it may quote relevant source sentences or calculated facts instead of inventing an answer.

## 9. Vector and retrieval design

The database contains three separate vector spaces:

| Table | Vector | Purpose |
|---|---|---|
| `rag_documents.embedding` | 384 dimensions | Text meaning |
| `player_stat_vectors.z` | 12 dimensions | Production-based neighbor search |
| `player_style_vectors` | 24/24 dimensions | Learned overall/style similarity |

Retrieval modes in `app/services/retrieval.py`:

- `keyword`: PostgreSQL full-text search
- `vector`: pgvector cosine search
- `hybrid`: reciprocal-rank fusion of keyword and vector search
- `rules`: structured planner without the semantic skill router
- `planned`: rules plus semantic skill routing

The normal `/ask` flow is grounded around structured facts and planned retrieval rather than blindly ranking every question by embeddings.

Changing `EMBEDDING_MODEL` requires rebuilding the RAG index.

## 10. Data ingestion

The principal ingestion script is `backend/scripts/ingest_season.py`.

Examples:

```powershell
cd backend
python scripts/ingest_teams.py
python scripts/ingest_players.py
python scripts/ingest_season.py --season 2025-26
python scripts/ingest_season.py --season 2024-25 parts
python scripts/ingest_season.py --season 2025-26 --postseason
```

The season script supports these steps:

```text
schema stats rookies shots box teams logs periods parts advanced matchups pairs
```

For local Parquet output:

```powershell
python scripts/ingest_season.py --season 2023-24 --local ../data
```

Data replacement is deliberately scoped to one season/type. The script deletes and reinserts the relevant season rows in a transaction or rewrites the relevant local Parquet file.

Players and teams must already be mapped in the database before season ingestion.

After season ingestion, rebuild or refresh the RAG index:

```powershell
python scripts/build_rag_index.py --season 2025-26
```

Building is additive/change-aware: unchanged document text hashes are not embedded again. Changing the model or changing document content requires updating the index.

Other preparation scripts include:

- `build_style_vectors.py`
- `build_clutch_games.py`
- `build_plays.py`
- `build_rag_index.py`
- `download_pbp.py`
- `simulate_users.py`

## 11. Database schemas

The SQL schema scripts are in `backend/scripts/`:

- `schema_features.sql`: teams, games, box scores, advanced stats, matchups, pairs, accounts, and season features
- `schema_postseason.sql`: postseason copies and season types
- `schema_parts.sql`: quarter, half, overtime, and clutch totals
- `schema_rag.sql`: documents and vector tables
- `schema_audience.sql`: audience/activity features
- `schema_feedback.sql`: question and evaluation feedback
- `schema_audience.sql`, `schema_feedback.sql`, and `schema_features.sql` may be additive/ensure-schema operations

The database uses RLS on several application tables, but backend access goes through the direct database URL rather than Supabase browser REST.

## 12. Frontend architecture

Main shell:

- `frontend/src/App.tsx`
- `frontend/src/AppContext.ts`
- `frontend/src/types.ts`

Routing is hash-based. Examples include:

```text
#players
#player/201939
#team/1610612744
#game/0022400001
#scout
#explorer
#shotlab
#lineup
```

The main API helper is `frontend/src/useApi.ts`:

- `fetchRetry()` retries network/5xx failures
- `load()` caches GET results per URL, including scope
- `useApi()` reloads when scope changes and retains old data while switching
- `send()` makes JSON mutations

Browser-only saved state uses local storage. Signing in merges or replaces the server state according to the account flow.

## 13. Authentication and user state

Routes are under `backend/app/api/routes/user_routes.py`.

The system uses:

- secure password hashing;
- opaque session tokens stored only as hashes;
- HTTP cookies;
- server-side account state in JSONB;
- viewed-player history;
- favorites, groups, notes, and activity.

Frontend account state is synchronized from `/auth/me`. Do not log or print tokens.

## 14. Testing and evaluation

Backend tests are Python `unittest` modules under `backend/tests/`.

The suite covers:

- follow-up questions
- query planning
- fact and stat queries
- seasons and postseason scope
- play parts
- grounding
- live facts
- audience
- conversation
- test library
- play-by-play

Evaluation scripts are under `backend/evaluation/`:

```powershell
cd backend
python evaluation/run_eval.py --split dev
python evaluation/run_facts.py
python evaluation/run_live.py
python evaluation/run_generation.py
python evaluation/bench_index.py
```

Check each script's `--help` before running because individual scripts have different arguments and outputs.

Some evaluation result JSON files are frozen artifacts and should not be overwritten unless a new evaluation run is intentional.

## 15. Documentation status

`docs/vector-and-rag.md` is the more current and detailed technical document. `docs/implementation-report.md` is explicitly a September 2026 progress snapshot and contains older endpoint/script names.

Prefer code and the current route/service names for implementation decisions. Update `docs/vector-and-rag.md` or `docs/implementation-report.md` when changing behavior that affects the thesis.

## 16. Known implementation conventions

- Do not mix regular, postseason, and play-in tables without the scope helpers.
- Include cache scope in any new scope-dependent backend/frontend cache.
- Keep SQL values bound or generated from fixed allowlists, especially in ranking/filter SQL.
- Rebuild RAG documents/vectors after changing season content or `EMBEDDING_MODEL`.
- Use PostgreSQL transactions for full-season replacement.
- Keep API responses and Pydantic schemas aligned.
- Preserve API fallback behavior where database or model failures are recoverable.
- Add focused tests when changing parsing, fact computation, scope, retrieval, or grounding.
- Do not place API keys, database passwords, session tokens, or personal data in source or output files.
- Current generated model/checkpoint folders are intentionally ignored by Git.

## 17. Safe working workflow for another Claude or coding agent

Before editing:

1. State the exact feature or bug and the files likely involved.
2. Read the route, service, schema, and relevant frontend caller.
3. Check existing tests and evaluation coverage.
4. Preserve season-scope behavior.
5. Avoid unrelated cleanup.
6. Make the smallest complete change.
7. Run the smallest relevant test/build command.
8. Report exactly what changed and what remains unverified.

Before an ingestion or destructive database operation:

- confirm `DATABASE_URL`;
- confirm the season;
- confirm regular/postseason scope;
- prefer a transaction or rerunnable script;
- verify that no unrequested data replacement is occurring.
