# AGENTS.md — RISE 20

Project rules for anyone (human or AI) changing this repository. They add to the workspace-level `AGENTS.md`; where they differ, this file wins.

## What this is

RISE 20 is a mobile-first member-community web app built to the client's PRD (`docs/prd/`). The approved design is `docs/superpowers/specs/2026-11-18-rise20-design.md`.

- `apps/api` — FastAPI (Python 3.14, uv). Owns every rule and all data.
- `apps/web` — Next.js 16 (React 19, TypeScript). Renders pages; calls the API only through the client generated from `docs/api/openapi.yaml`.
- `infra/` — Docker Compose (PostgreSQL 18, Mailpit, Caddy). Caddy serves `/` → web and `/api` → api from one origin.

## Scope

Build what the PRD specifies, nothing more. Anything else goes to `docs/client-questions.md` or a separate proposal, not into the code.

The PRD excludes all money handling. **Stop and do not build** if asked for any of: amounts or contribution fields, currencies, payment references, proof-of-payment uploads, wallets, pay-by timers, automatic board splits, seats filled by accepting an invitation, rewards or counts tied to inviting people, or a confirmation that stands for a payment. A contract test fails if money-related fields appear in the API.

## Commands

```bash
docker compose -f infra/docker-compose.dev.yml up -d     # Postgres 18, Mailpit, Caddy

cd apps/api
uv sync
uv run alembic upgrade head
uv run ruff check . && uv run ruff format --check . && uv run pyright
uv run pytest                          # needs Docker (Testcontainers)
uv run python -m app.contract.build    # regenerate docs/api/openapi.yaml

cd apps/web
pnpm install
pnpm lint && pnpm typecheck && pnpm test
pnpm build
pnpm test:e2e                          # Playwright + axe
```

## Rules

- Run the checks above before calling anything done. No TODOs, stubs or placeholder handlers.
- Test first. One focused commit per slice.
- Every API route declares a Pydantic `response_model`; never return ORM rows or dicts built from them.
- Every query that reads another member's data is scoped to the caller's group and goes through the policy layer.
- Phone, WhatsApp and email are private by default and leave the server only through the member-card projection.
- Sensitive and administrative actions write to `audit_log` with an actor and a reason. The audit table is append-only.
- Fictional data only in seeds, tests and prototypes (`@example.test` addresses).
- Pin exact dependency versions.
