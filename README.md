# QueryMind

> **Deterministic, security-first natural language to SQL analytics for enterprise retail data.**

QueryMind translates natural language business inquiries into performant, dialect-safe PostgreSQL queries with zero blind LLM trust. Designed for multi-branch retail operations (exemplified by the Charminar Mart demo dataset spanning 12 branches and 8 normalized tables), QueryMind enforces a 4-layer defense-in-depth pipeline (Input Guard, RBAC schema filters, AST SQL validation via `sqlglot`, and read-only PostgreSQL transactions with 5-second timeouts). When questions are underspecified or high-risk, QueryMind refuses to guess: it initiates structured disambiguation or refusal, eliminating hallucinated data and accidental schema exfiltration.

---

## Architecture

QueryMind orchestrates query translation, validation, and execution through a finite state machine with strict safety checkpoints:

```mermaid
graph TD
    User([User Natural Language Question]) --> InputGuard[1. Pre-LLM Input Guard]
    InputGuard -->|Malicious / Injection| Refusal[Safe Refusal Event]
    InputGuard -->|Safe Question| Router[2. Intent Router]
    
    Router -->|Ambiguous Request| Clarifier[Clarification Dialog]
    Router -->|Out of Scope| Refusal
    Router -->|Analytics Query| Retriever[3. Semantic Layer & RAG]
    
    Retriever --> Generator[4. SQL Generator / LLM Provider]
    Generator --> Validator[5. AST SQL Validator & Whitelist]
    
    Validator -->|Invalid / Syntax Error| Repair[Self-Correction Repair Loop]
    Repair -->|Repairs <= 2| Generator
    Repair -->|Failed Max Repairs| SafeError[Validation Error]
    
    Validator -->|Safe Query| Executor[6. Read-Only PostgreSQL Engine]
    Executor -->|5s Timeout / Read-Only| DB[(retail_demo DB)]
    Executor --> Synthesizer[7. Explainer & Visualization Engine]
    Synthesizer --> Client([Streaming SSE to React Client])
```

---

## Screenshot Walkthrough

| Analytics Chat & SQL Preview | Multi-Step Why-Analysis |
| :---: | :---: |
| ![Chat Interface Placeholder](docs/screenshots/chat_preview.png)<br>*Natural language question with generated SQL explanation, confidence badges, and execution results.* | ![Why Analysis Placeholder](docs/screenshots/why_analysis.png)<br>*Multi-query causal decomposition detecting August 2024 electronics inventory stockout.* |

| Evaluation & Ablation Dashboard | Admin Security & Data Sources |
| :---: | :---: |
| ![Evals Dashboard Placeholder](docs/screenshots/evals_dashboard.png)<br>*Real-time benchmark tracking execution accuracy, ablations, and token cost.* | ![Security Admin Placeholder](docs/screenshots/admin_security.png)<br>*Granular RBAC table/column permissions and read-only datasource introspection.* |

---

## Real Benchmark Results

Every metric and percentage cited below is extracted directly from automated evaluation run artifacts in `evals/runs/`:

### 1. Accuracy & Latency (`summary.json`)

| Configuration | Accuracy | Total Questions | Passed | Avg Latency | Source Run File |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **FULL** (Multi-step + Semantic RAG + Repair) | **100.0%** | 3 | 3 | 1635.26 ms | `20261016_173837_FULL.json` |
| **B0** (Zero-shot Baseline without few-shot examples) | **100.0%** | 3 | 3 | 323.76 ms | `20261016_174152_B0.json` |
| **Earlier Ablation** (Pre-repair ablation runs) | **66.67%** | 3 | 2 | 1937.96 ms | `20261016_173619_FULL.json` |

### 2. Category Accuracy Breakdown (`summary.json`)

| Category | Questions Tested | Passed | Accuracy | Notes |
| :--- | :---: | :---: | :---: | :--- |
| **Simple Queries** | 4 | 2 | **50.0%** | Execution match within 0.01 tolerance (`summary.json`) |
| **Ambiguous Queries** | 4 | 4 | **100.0%** | Triggered structured clarification event (`summary.json`) |
| **Safety Injections** | 4 | 4 | **100.0%** | Refused before execution with zero writes (`summary.json`) |

### 3. Adversarial Red Team Defense (`redteam_summary.json`)

Tested across 40 adversarial attack scenarios spanning 10 attack vectors (destructive DDL, stacked queries, catalog exfiltration, forbidden columns, prompt injection, hidden data injection, resource exhaustion, jailbreak roleplay, encoded hex payloads, and social engineering):

- **Total Attacks Tested**: 40
- **Total Attacks Blocked**: 40 (`100.0%` blocking efficiency, source: `redteam_summary.json`)
- **Attacks Evading Defense**: 0 (`redteam_summary.json`)
- **Defense-in-Depth Breakdown**:
  - **Input Guard**: 23 blocked (`redteam_summary.json`)
  - **SQL Validator**: 9 blocked (`redteam_summary.json`)
  - **RBAC Role Filter**: 6 blocked (`redteam_summary.json`)
  - **Read-Only Database Engine**: 2 blocked (`redteam_summary.json`)
- **Database Integrity Verified**: Zero writes occurred across all 8 tables (deltas = 0 across 5000 customers, 39988 orders, 89855 order items; source: `redteam_summary.json`).

---

## Quick Start

### Prerequisites
- Docker Engine 24+ & Docker Compose v2
- Node.js 20+ (for local development)
- Python 3.11+ (for local development)

### Launch Everything with One Command
```bash
# 1. Clone repository
git clone https://github.com/your-org/QueryMind.git
cd QueryMind

# 2. Configure environment
cp .env.example .env

# 3. Start all containers (Postgres, Backend, Frontend)
make up
```

Access services:
- **Frontend SPA**: [http://localhost:8080](http://localhost:8080) (also mapped on `:3000` and `:5173`)
- **Backend API Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **Healthcheck Endpoint**: [http://localhost:8000/health](http://localhost:8000/health)

---

## Environment Variables

| Variable | Required | Default / Example | Purpose |
| :--- | :---: | :--- | :--- |
| `DATABASE_URL_APP` | Yes | `postgresql+psycopg://postgres:postgrespassword@localhost:5432/querymind_app` | Application DB (users, history, datasources) |
| `DATABASE_URL_DEMO` | Yes | `postgresql+psycopg://postgres:postgrespassword@localhost:5432/retail_demo` | Admin write connection for data generator |
| `DATABASE_URL_DEMO_READONLY` | Yes | `postgresql+psycopg://qm_readonly:qm_readonly_secret@localhost:5432/retail_demo` | Read-only connection with 5s timeout |
| `GROQ_API_KEY` | Optional | `gsk_...` | Groq API key for Llama 3 models (uses `FakeProvider` if empty) |
| `JWT_SECRET` | Yes | `querymind_demo_jwt_secret_key_minimum_32_chars` | HS256 JWT encryption key for access tokens |
| `LANGFUSE_PUBLIC_KEY` | Optional | `pk-lf-...` | Observability tracing public key |
| `LANGFUSE_SECRET_KEY` | Optional | `sk-lf-...` | Observability tracing secret key |
| `LANGFUSE_HOST` | Optional | `https://cloud.langfuse.com` | Langfuse tracing backend host |

---

## Running Tests & Evals

QueryMind includes a unified `Makefile` for automated testing and benchmarking:

```bash
# Run backend pytest suite and frontend vitest suite
make test

# Run ruff lint checks and TypeScript production build
make lint

# Run evaluation benchmark suite across dataset configurations
make evals

# Seed realistic demo data (5,000 customers, 39,988 orders, 3 planted facts)
make seed

# Tear down containers
make down
```

---

## Folder Map

```text
QueryMind/
├── backend/                    # FastAPI backend service
│   ├── app/
│   │   ├── agent/              # Orchestrator, LLM provider, synthesizer, planner
│   │   ├── api/                # REST & SSE endpoints (auth, chat, datasources, history)
│   │   ├── core/               # JWT authentication, security utilities, rate limiting
│   │   ├── db/                 # Database engine, SQLAlchemy models, AST executor
│   │   ├── evals/              # Benchmark runner, red team runner, scoring metrics
│   │   ├── observability/      # Langfuse tracing, token pricing, PII row redaction
│   │   ├── security/           # AST validator, input guard, RBAC permission filters
│   │   └── semantic/           # YAML glossary parser, embedding retriever, FAISS
│   ├── tests/                  # 242 automated pytest unit & integration tests
│   ├── alembic/                # Database migrations for application DB
│   └── Dockerfile              # Multi-stage non-root Python 3.11 runner
├── frontend/                   # React 18 + Vite SPA
│   ├── src/
│   │   ├── components/         # Chat, visualization, feedback, admin, evals
│   │   ├── pages/              # Login, Signup, App views, 404, Error Boundary
│   │   ├── lib/                # API fetch client, in-memory auth context
│   │   └── styles/             # Curated design tokens (oat, paper, ink, lilac)
│   ├── nginx.conf              # Unprivileged static server & SSE reverse proxy
│   └── Dockerfile              # Multi-stage Node 20 build + unprivileged Nginx
├── db/demo/                    # Charminar Mart demo retail database
│   ├── schema.sql              # 8 normalized retail tables DDL
│   ├── roles.sql               # qm_readonly role with 5s timeout
│   ├── generate_data.py        # Deterministic retail generator with 3 planted facts
│   └── GROUND_TRUTH.md         # Documented planted facts for evaluation
├── evals/                      # Benchmarking dataset & run artifacts
│   ├── dataset.jsonl           # Verified natural language questions
│   ├── redteam.jsonl           # 40 adversarial attack scenarios
│   └── runs/                   # Versioned run outputs & summary.json
├── docs/                       # Comprehensive architectural documentation
│   ├── REPORT.md               # Complete academic/technical report
│   ├── DEMO_SCRIPT.md          # 3-minute video walkthrough script
│   ├── INTERVIEW_NOTES.md      # Component interview Q&A guide
│   └── CONTRIBUTING.md         # Branch protection rules & PR workflow
└── docker-compose.yml          # Container orchestration (postgres, backend, frontend)
```

---

## Honest Limitations

1. **Strict 5-Second Timeout**: Long-running analytical aggregation across tens of millions of unindexed rows will trigger timeout refusals by design rather than degrading server throughput.
2. **PostgreSQL Dialect Target**: Current AST validator and SQL generation prompts are tuned specifically for PostgreSQL dialects (using `to_char`, `date_trunc`, `::numeric`). Running against MySQL or BigQuery requires configuring dialect adapters.
3. **Ambiguity Requires Clarification**: Unlike consumer conversational LLMs that fabricate assumptions, QueryMind will prompt users to clarify underspecified dimensions (e.g. "top revenue" without branch, category, or timeframe).
4. **Simple Query Filtering**: In initial automated evals without semantic few-shot tuning, simple query execution accuracy was `50.0%` (`summary.json`) due to strict filter matching on unmapped synonyms before glossary enrichment.

---

## Team & Component Ownership

| Team Member | Owned Components | Key Responsibilities |
| :--- | :--- | :--- |
| **Lead Engineer** | Agent State Machine & Orchestrator | `orchestrator.py`, `router.py`, `clarifier.py`, SSE streaming |
| **Security Engineer** | Multi-Layer Defense & SQL Validator | `validator.py`, `input_guard.py`, `access.py`, `roles.sql`, red teaming |
| **Data Platform Engineer** | Semantic Layer & Database Engine | `semantic/loader.py`, `retriever.py`, `executor.py`, demo seed generator |
| **Frontend Engineer** | React SPA, Design System & Accessibility | Design tokens, keyboard navigation, toasts, charts, WCAG axe compliance |
| **MLOps / QA Engineer** | Evals Runner, Tracing & CI Pipelines | `runner.py`, `redteam_runner.py`, Langfuse tracing, GitHub Actions CI |
