# RISE 20

Mobile-first member-community web application, built to the client's PRD v1.1 (`docs/prd/`).

| Part | Path | Stack |
|---|---|---|
| API | `apps/api` | FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL 18 (Python 3.14, uv) |
| Website | `apps/web` | Next.js 16, React 19, Tailwind CSS 4 (Node, pnpm) |
| Local stack | `infra/` | Docker Compose: PostgreSQL 18, Mailpit, Caddy |

Start here:

- `docs/developer-response.md` — the developer response the PRD asks for (stack, architecture, estimate, risks, questions)
- `docs/architecture.md` — architecture and data model
- `docs/api/openapi.yaml` — API contract
- `docs/test-plan.md` — test plan
- `AGENTS.md` — commands and project rules
