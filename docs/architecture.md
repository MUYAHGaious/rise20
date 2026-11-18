# RISE 20 — Architecture

## Overview

```mermaid
flowchart LR
  B[Browser<br/>phone or desktop] -- HTTPS --> C[Caddy<br/>one origin]
  C -- "/" --> W[Website<br/>Next.js]
  C -- "/api/*" --> A[API<br/>FastAPI]
  W -- server-side calls --> A
  A --> P[(PostgreSQL 18)]
  A -. "live updates (SSE)" .-> B
  J[Worker<br/>Procrastinate] --> P
  J -- SMTP --> E[Email provider]
```

- The website and API share one address, so the session cookie is first-party and no cross-site setup is needed.
- The website calls the API only through a client generated from `docs/api/openapi.yaml`. A future mobile app uses the same contract.
- All rules live in the API. The website holds no business logic.

## Request path and safeguards

| Layer | What it enforces |
|---|---|
| Caddy | HTTPS, compression, passes live-update streams through unbuffered |
| API middleware | Session cookie, same-origin check on state-changing requests, rate limits |
| Policy | One `can(actor, action, resource)` decision per request; queries scoped to the caller's group |
| Response model | Every route declares its output; undeclared fields are stripped |
| Database | Constraints, an app role that is not the owner, row-level security on contact details and chat |
| Audit | Append-only, hash-chained log of sensitive actions, verified nightly |

## Data model

```mermaid
erDiagram
  USERS ||--o| USER_CONTACT : has
  USERS ||--|| PROFILE_PRIVACY : has
  USERS ||--o{ USER_SESSION : signs_in
  USERS ||--o{ CONSENT_EVENT : records
  COMMUNITY_LEVEL ||--o{ COMMUNITY_GROUP : contains
  COMMUNITY_GROUP ||--|{ GROUP_POSITION : "15 seats"
  USERS |o--o| GROUP_POSITION : occupies
  COMMUNITY_GROUP ||--o{ GROUP_REVIEWER : authorises
  COMMUNITY_GROUP ||--o{ STATUS_REVIEW : has
  REVIEW_TYPE ||--o{ STATUS_REVIEW : names
  USERS ||--o{ STATUS_EVENT : subject_of
  COMMUNITY_GROUP ||--o{ ASSIGNMENT_PROPOSAL : has
  USERS ||--o{ INVITATION : creates
  COMMUNITY_GROUP ||--|| CHAT_CHANNEL : has
  CHAT_CHANNEL ||--o{ CHAT_MESSAGE : contains
  CHAT_CHANNEL ||--o{ CHAT_READ_STATE : tracks
  USERS ||--o{ REPORT : files
  USERS ||--o{ NOTIFICATION : receives
  USERS ||--o{ AUDIT_LOG : acts_in
```

Key rules held by the database itself:

- A seat index is 1 to 15; role and branch are derived from it (1 Legend, 2–3 Guides, 4–7 Builders, 8–15 Sparks).
- A member holds at most one seat.
- Nobody decides their own review; a declined review needs a reason.
- A seat proposal takes effect only when a different administrator approves it.
- Audit rows cannot be changed or removed by any role; each row carries a hash of the one before it.

## Repository

```
apps/api    FastAPI service: app/ (domain, db, schemas, contract), alembic/, tests/
apps/web    Next.js site: src/app (screens), src/components, messages/ (en, fr), e2e/
docs        PRD, this response pack, API contract, evidence
infra       Docker Compose, Caddy, database role setup
```
