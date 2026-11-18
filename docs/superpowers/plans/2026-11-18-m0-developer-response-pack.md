# M0 — Developer Response Pack Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task (the user asked for no subagents). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce everything PRD §25 and Addendum C ask for before implementation: a running skeleton of both apps, the database schema and first migration, the API contract, clickable screen prototypes on fictional data, and the written developer response.

**Architecture:** `apps/api` is a FastAPI service (Python 3.14, uv) that owns all rules and data; `apps/web` is a Next.js 16 site that renders pages on the server and calls the API through a client generated from `docs/api/openapi.yaml`. Caddy serves both from one origin (`/` → web, `/api` → api). PostgreSQL 18 holds everything, including background jobs.

**Tech Stack:** FastAPI 0.163, Pydantic 2.14, SQLAlchemy 2.1, Alembic 1.20, psycopg 3.3, pytest 9, Testcontainers 4, Ruff, Pyright · Next.js 16.4, React 19, Tailwind CSS 4, next-intl 4, Vitest, Playwright 1.65 with axe · PostgreSQL 18, Mailpit, Caddy, Docker Compose.

**Spec:** `docs/superpowers/specs/2026-11-18-rise20-design.md` (approved build plan) and `docs/prd/RISE20_General_PRD_v1.1_Web_App_First.docx`.

## Global Constraints

- Build only what the PRD specifies; anything else becomes a client question (`docs/client-questions.md`).
- No money-shaped data anywhere: no amounts, currencies, payment references, proof-of-payment uploads, wallets, pay-by timers (PRD §3).
- Fictional seed and prototype data only; email addresses end in `@example.test`.
- Board: exactly 15 seats; seat 1 Legend, 2–3 Guides, 4–7 Builders, 8–15 Sparks; heap layout (children of seat *i* are 2*i* and 2*i*+1); left branch = 2, 4, 5, 8–11; right branch = 3, 6, 7, 12–15.
- Level names exactly: GENESIS, IGNITE, ASCEND, SUMMIT, APEX. Role labels exactly: Legend, Guide, Builder, Spark.
- Colours: background `#101B30`, panel `#22344D`, accent `#E7C16F`; status pending `#F5B942` (dashed ring + clock), confirmed dark fill `#0B1220` + gold ring + check, declined `#F87171` (cross), open `#94A3B8` (dotted ring).
- Phone, WhatsApp and email private by default; never returned by any response unless the owner shared them with that viewer.
- IDs are UUIDv7 (`uuidv7()` in Postgres 18, `uuid.uuid7()` in Python 3.14).
- Every check passes before a task is called done: `ruff`, `pyright`, `pytest`; `pnpm lint`, `pnpm typecheck`, `pnpm test`; no TODOs or stubs (global AGENTS.md §2).

## Review Focus

- Names that are one word, hyphenated, accented, non-Latin or emoji-only must still give sensible initials (Task 2 tests).
- A seat index outside 1–15 must be rejected, not mapped (Task 2 tests).
- The migration must apply to an empty Postgres 18 and the audit table must refuse UPDATE and DELETE (Task 3 tests).
- The contract must not contain any money-related field or route (Task 4 test scans the generated document).
- The board must stay usable at 320 px wide with seats of at least 44 px and status shown by shape and text, not colour alone (Task 5 Playwright + axe).

---

### Task 1: Repository hygiene

**Files:** Create `.gitignore`, `.gitattributes`, `.editorconfig`, `AGENTS.md`, `README.md`.

- [ ] Write the files. `AGENTS.md` holds: stack and commands, verification rules, scope boundaries and stop signs from the spec.
- [ ] Commit: `chore: initialise repository`.

### Task 2: API skeleton and board domain rules

**Files:** Create `apps/api/pyproject.toml`, `apps/api/app/{__init__,main,config}.py`, `apps/api/app/domain/{__init__,board,initials}.py`, `apps/api/tests/test_board.py`, `tests/test_initials.py`, `tests/test_health.py`.

**Interfaces — Produces:**
- `SEAT_COUNT: Final = 15`; `Role = Literal["legend","guide","builder","spark"]`; `Branch = Literal["centre","left","right"]`
- `@dataclass(frozen=True) Seat(index: int, role: Role, branch: Branch, tier: int, position: int, of: int)` — `position` is 1-based within its branch and tier, `of` is the number of seats in that branch and tier.
- `seat(index: int) -> Seat` (raises `ValueError` outside 1–15); `all_seats() -> tuple[Seat, ...]`
- `initials(display_name: str) -> str` — at most 2 graphemes, upper-case; `"?"` when nothing usable.
- `create_app() -> FastAPI`; `GET /api/v1/health` → `{"status": "ok"}`.

- [ ] Tests: `seat(1) == Seat(1,"legend","centre",0,1,1)`; `seat(3) == Seat(3,"guide","right",1,1,1)`; `seat(5) == Seat(5,"builder","left",2,2,2)`; `seat(12) == Seat(12,"spark","right",3,1,4)`; `seat(15).position == 4`; `seat(0)`/`seat(16)` raise; role counts 1/2/4/8.
- [ ] Tests: `"Marie Dupont"→"MD"`, `"Jean-Luc"→"JL"`, `"Émilie Ngo"→"ÉN"`, `"Ludwig van Beethoven"→"LB"`, `"Cher"→"CH"`, `"  ali  "→"AL"`, `"🔥🔥"→"?"`, `"李小龙"→"李"`, `"Zoë 🔥 Ateba"→"ZA"`, `"émile Owona"→"ÉO"` (combining mark kept with its letter).
- [ ] Run, see failures; implement; run `uv run pytest`, `uv run ruff check`, `uv run pyright` clean.
- [ ] Commit: `feat(api): skeleton, board seat rules and initials`.

### Task 3: Database schema, first migration, dev stack

**Files:** Create `apps/api/app/db/{__init__,base,models}.py`, `apps/api/alembic.ini`, `apps/api/alembic/{env.py,script.py.mako,versions/0001_initial.py}`, `apps/api/tests/conftest.py`, `tests/test_migration.py`, `infra/docker-compose.dev.yml`, `infra/Caddyfile.dev`, `.env.example`.

**Interfaces — Produces:** SQLAlchemy models for every table in the spec (PRD §17 plus the spec's additions); `audit_log` with `seq`, `prev_hash`, `hash` filled by trigger under `pg_advisory_xact_lock`, and UPDATE/DELETE blocked by trigger; `group_position` unique `(group_id, seat_index)`, partial unique `user_id WHERE user_id IS NOT NULL`, check `seat_index BETWEEN 1 AND 15`; `status_review` check `decided_by <> subject_user_id`; `assignment_proposal` check `reviewed_by <> proposed_by`; seeded `community_level` rows (5 levels) and `review_type` rows ("Member welcomed", "Profile reviewed").

- [ ] Tests (Testcontainers `postgres:18`): `alembic upgrade head` succeeds on an empty database; five levels in order; inserting two audit rows chains `hash`/`prev_hash` and `verify_audit_chain` (SQL function) returns true; `UPDATE audit_log` and `DELETE FROM audit_log` raise; a second seat for the same user raises; `seat_index = 16` raises; `alembic downgrade base` succeeds.
- [ ] Implement; run tests, ruff, pyright.
- [ ] Commit: `feat(api): database schema and initial migration`.

### Task 4: API contract

**Files:** Create `apps/api/app/schemas/*.py` (Pydantic request/response models per area), `apps/api/app/contract/{__init__,routes,build}.py`, `docs/api/openapi.yaml`, `apps/api/tests/test_contract.py`.

**Interfaces — Produces:** `ROUTES: tuple[RouteSpec, ...]` where `RouteSpec(method, path, operation_id, tag, summary, request: type[BaseModel] | None, response: type[BaseModel] | None, status: int, auth: Literal["public","member","moderator","admin","super_admin"], errors: tuple[int, ...])`; `build_openapi() -> dict`; `python -m app.contract.build` writes `docs/api/openapi.yaml`. Later modules import the same schemas for their `response_model`.

- [ ] Tests: the built document validates as OpenAPI 3.1 (`openapi-spec-validator`); every PRD §21 API group has at least one route; operation IDs unique; the committed YAML equals a fresh build; no property or path matches `amount|currency|payment|payout|wallet|gift|reward|balance|price|fee`.
- [ ] Implement; build the YAML; run tests, ruff, pyright.
- [ ] Commit: `feat(api): OpenAPI contract`.

### Task 5: Web skeleton, design system and prototypes

**Files:** Create `apps/web` (Next.js 16, App Router, `src/`), `src/styles/tokens.css`, `src/components/{board,member-card,nav,journey,ui}/*`, `src/lib/board.ts`, `src/prototype/fixtures.ts`, `src/app/prototype/**/page.tsx`, `e2e/prototype.spec.ts`, `playwright.config.ts`.

**Interfaces — Consumes:** seat layout and status vocabulary from Global Constraints; schema names from `docs/api/openapi.yaml` (types generated with `openapi-typescript` into `src/lib/api/schema.d.ts`).

- [ ] Prototype screens on fictional data: welcome, register, sign-in, dashboard, board (stacked < 600 px, side by side 600–899 px, full tree ≥ 900 px, plus list view), member card dialog, chat, notifications, profile and privacy, admin overview.
- [ ] Playwright: every prototype page has no serious/critical axe violations at 360 and 1280 px; board shows 15 seats; at 320 px each seat button is ≥ 44×44 px; opening a seat opens a dialog that closes with Escape and returns focus; screenshots saved to `docs/evidence/m0/`.
- [ ] `pnpm lint`, `pnpm typecheck`, `pnpm build`, `pnpm test:e2e` clean.
- [ ] Commit: `feat(web): design system and clickable prototypes`.

### Task 6: Developer response documents and CI

**Files:** Create `docs/developer-response.md`, `docs/architecture.md`, `docs/client-questions.md`, `docs/test-plan.md`, `docs/evidence/m0/README.md`, `.github/workflows/ci.yml`, `.github/dependabot.yml`.

- [ ] Write the documents from the spec (stack and reasons, architecture and ER diagram in Mermaid, hosting/domain/email/backup/monitoring needs, supported browsers, PWA features as a separate priced option, estimate, risks, flagged requirements, client questions, test plan mapped to PRD §20 and §23).
- [ ] CI runs both apps' checks and the migration test; record M0 evidence.
- [ ] Commit: `docs: developer response pack`.
