# Contributing to QueryMind

Thank you for contributing to QueryMind. To keep the codebase resilient, auditable, and production-grade, all contributors and pairing agents must adhere to the engineering standards and branch protection rules documented below.

---

## 1. Branch Protection & Pull Request Workflow

### Rule 1: Protected Main Branch
Direct pushes to `main` (or `master`) are strictly blocked. All modifications must arrive via a pull request.

### Rule 2: One Pull Request Per Prompt / Task
Each prompt, feature, or security enhancement must have its own dedicated pull request. Avoid bundled PRs with multiple unrelated objectives. This ensures:
- Clear, granular git history.
- Easy bisecting and rollback if regressions are detected.
- Focused, fast code reviews.

### Rule 3: Mandatory Independent Reviewer
- Every pull request requires **at least one approving review**.
- The reviewer **MUST NOT be the author** of the pull request.
- Automated bots and self-approvals cannot bypass this rule.

### Rule 4: Green CI Checks Required
All automated status checks must pass before a pull request can be merged:
1. **Ruff Linter**: Clean Python syntax and import standards with 0 errors.
2. **Backend Tests**: Complete `pytest` test suite running against a live PostgreSQL service container.
3. **Frontend Vitest**: All component and utility unit tests passing.
4. **Production Build**: Clean TypeScript compilation and Vite bundle output (`npm run build`).

### Rule 5: Merge Strategy
- Pull requests are merged via **Squash and Merge**.
- Commit messages must follow the [Conventional Commits](https://www.conventionalcommits.org/) specification:
  - `feat(scope): ...`
  - `fix(scope): ...`
  - `test(scope): ...`
  - `docs(scope): ...`
  - `refactor(scope): ...`

---

## 2. Security & Operational Guardrails

### No Committed Secrets
- Never commit API keys (`GROQ_API_KEY`, `LANGFUSE_*`), passwords, or secrets to the repository.
- Use `.env.example` as a template for local environment variables.
- Git hooks and CI will block changes containing credential patterns.

### Non-Root Container Execution
- All Docker containers (**backend**, **frontend**, **postgres**) must run as non-root users:
  - **Backend**: Runs as dedicated user `querymind` (`UID 10001`).
  - **Frontend**: Runs as dedicated unprivileged user `nginx` (`UID 101`).
  - **PostgreSQL**: Runs as default `postgres` user (`UID 70`).
- Container definitions must never grant root access (`USER root`) in production stages.

---

## 3. Local Development & Makefile Targets

QueryMind provides a unified `Makefile` for local and containerized workflows:

| Target | Command | Description |
| :--- | :--- | :--- |
| `make up` | `docker compose up -d --build` | Builds and launches Postgres, Backend, and Frontend containers |
| `make down` | `docker compose down` | Stops and cleans up all running containers |
| `make seed` | `docker compose exec backend python db/demo/generate_data.py` | Seeds retail demo database with 5000+ realistic rows and 3 planted facts |
| `make test` | `pytest backend/tests && cd frontend && npm test -- --run` | Runs full backend and frontend automated test suites |
| `make lint` | `ruff check backend && cd frontend && npm run build` | Validates Python code quality and frontend type checking/build |
| `make evals` | `python -m app.evals.runner --config all` | Runs accuracy and ablation evaluation benchmark suite |

### Quick Start: Clean Clone
```bash
# 1. Clone repository
git clone https://github.com/your-org/QueryMind.git
cd QueryMind

# 2. Copy environment template
cp .env.example .env

# 3. Launch entire stack
make up

# 4. (Optional) Seed realistic demo data
make seed
```

The application will be accessible at:
- **Frontend SPA**: [http://localhost:8080](http://localhost:8080) (or `http://localhost:3000` / `http://localhost:5173`)
- **Backend API & Swagger Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **Healthcheck**: [http://localhost:8000/health](http://localhost:8000/health)

---

## 4. Continuous Integration & Scheduled Pipelines

1. **Pull Request CI (`.github/workflows/ci.yml`)**:
   Runs on every pull request and push to `main`/`master`. Validates linting, backend tests with PostgreSQL, and frontend test/build.
2. **Nightly Red Team Suite (`.github/workflows/redteam.yml`)**:
   Runs every night at `02:00 UTC` and via manual trigger (`workflow_dispatch`). Executes 40 adversarial attack scenarios using `FakeProvider` (zero secrets required) to prove defense in depth.
