# RISE 20 — Developer response to PRD v1.1

Date: 18 November 2026. This answers PRD §25 and Addendum C ("Required developer response before implementation").

## 1. Summary

RISE 20 will be built as a mobile-first responsive web application: a FastAPI server that owns all rules and data, and a Next.js website that talks to it only through a documented API. A future mobile app can reuse that API unchanged.

Already delivered for review:

| Item | Where |
|---|---|
| API contract (94 operations, OpenAPI 3.1) | `docs/api/openapi.yaml` |
| Database schema and first migration | `apps/api/app/db/models.py`, `apps/api/alembic/` |
| Clickable screen prototypes on fictional data, phone and desktop | run `pnpm dev` in `apps/web`, open `/` |
| Screenshots of every screen at 360 px and 1280 px | `docs/evidence/m0/` |
| Architecture and data model | `docs/architecture.md` |
| Test plan | `docs/test-plan.md` |
| Questions that need the product owner's answer | `docs/client-questions.md` |

No financial-transfer, payout or recruitment-reward functionality is built or planned. An automated test fails the build if money-related fields or routes appear in the API contract.

## 2. Technology stack and why

| Part | Choice | Reason |
|---|---|---|
| Server | Python 3.14, FastAPI, Pydantic | Generates the API document from the code; strips any field a route does not declare, which protects private contact details |
| Database | PostgreSQL 18, SQLAlchemy, Alembic | Relational integrity for seats, reviews and the audit log; constraints enforced in the database, not only in code |
| Website | Next.js 16, React 19, TypeScript, Tailwind CSS 4 | Pages render on the server for fast first load on low-end phones |
| Live updates | Server-Sent Events | Reconnects cleanly on unstable mobile networks; no extra service to run |
| Background jobs | Procrastinate (jobs stored in PostgreSQL) | Email retries and clean-up without adding another database |
| Sign-in | Server-side sessions, Argon2id password hashing, HttpOnly cookie | Follows the OWASP session and password guidance |
| Languages | next-intl; English and French message files | PRD §18: English first, French to follow |
| Tests | pytest, Vitest, Playwright with axe, k6 | Covers every test type in PRD §23 |
| Running it | Docker Compose: Caddy, website, API, worker, PostgreSQL | One small server is enough at the expected scale |

All libraries are open source under MIT, ISC, BSD or Apache licences. Animations from LottieFiles are used under the Lottie Simple License and credited in `apps/web/public/lottie/LICENSE.md`.

## 3. How the board adapts to phones (Addendum C)

- The board is drawn as real buttons in the page, not an image, so it works with keyboards and screen readers.
- It keeps its 1-2-4-8 landscape shape at every size. On a phone held upright it scrolls sideways and opens centred on the Legend; turned sideways, the whole board fits.
- A "List" view shows the same 15 positions as a table.
- Status is shown by ring style, an icon and text as well as colour: confirmed (solid gold ring, check), pending (dashed ring, clock), declined (red ring, cross), open (dotted ring).
- Tapping an occupied seat opens the member card. Phone, WhatsApp and email appear only if that member chose to share them with the viewer. Open seats reveal nothing.

## 4. Requirements we want to flag (PRD §25)

| # | Requirement | Issue | Proposal |
|---|---|---|---|
| 1 | §6 "premium dark navy interface" | The prototypes offer both a light and a dark theme, switchable by the member, both in navy and gold | Confirm that offering both is acceptable, and which is the default |
| 2 | §6 "confirmed = black/dark" | A black circle on navy has a contrast of 1.2:1; the minimum for a status indicator is 3:1 | Navy fill with a gold ring and a check icon |
| 3 | §5 nine destinations in a bottom bar | Platform guidance is 3 to 5 items | Four items plus "More"; all nine remain reachable |
| 4 | §8 "Legend confirmation" | The event being confirmed is undefined | Built as a named, non-financial review type; see client question 1 |
| 5 | §9 level progression | Criteria undefined | Levels are set by an administrator with a reason, until criteria are supplied |
| 6 | §10 board reorganisation | Must not be automatic | A demo on fictional data, plus an administrator tool that needs a second administrator's approval |
| 7 | §14 push notifications | Not available without a PWA | In-app and email in the base build; push listed under section 7 |
| 8 | Cover page | Says version 1.0 and points to "Section 18" for open decisions | The file and addendum say 1.1; open decisions are in Section 24 |
| 9 | Data protection | Cameroon's Law 2024/017 is in force; the PRD does not cover registration, hosting abroad, minimum age or data export | Needs the client's lawyer; see client question 9 |

## 5. Hosting, domain, email, backup, monitoring, security (Addendum C)

| Need | Proposal |
|---|---|
| Hosting | One virtual server (2 vCPU, 4 GB RAM to start) in Western Europe, running Docker Compose. Portable to another host if hosting in Cameroon is required |
| Domain and HTTPS | Client-owned domain; Caddy issues and renews certificates automatically |
| Email | A transactional provider over SMTP (for example Resend or Brevo), with SPF, DKIM and DMARC records on the client's domain |
| Backups | Nightly database backup to off-site storage, with a restore test before launch and then quarterly |
| Monitoring | Health endpoint, uptime monitor, structured logs, alerts on failed email and audit-log verification |
| Security | HTTPS only; strict Content Security Policy; rate limits on sign-in, reset, invitations and chat; least-privilege database role; append-only audit log with a tamper check |
| Supported browsers | The last two versions of Chrome, Edge, Firefox, Safari and Opera. Opera Mini's data-saving mode is not supported for live features |

All accounts (hosting, domain, email) should be in the client's name.

## 6. Estimate and milestones

Working days for one developer. Calendar time also depends on how quickly questions and designs are approved.

| Milestone | Deliverables | Days |
|---|---|---|
| M0 Response pack | This document, contract, schema, prototypes | done |
| M1 Foundation | Registration, verification, sign-in, password recovery, sessions, profile, privacy settings | 6–8 |
| M2 Dashboard and board | Dashboard, journey, board, member card, status reviews | 4–6 |
| M3 Communication | Board chat, notifications, announcements, directory, invitations, reports | 5–7 |
| M4 Administration | Admin console, moderation, seat assignment with approval, audit log, configuration | 5–7 |
| M5 QA and launch readiness | Security, accessibility, performance and load testing; backup and restore; user acceptance | 4–6 |
| **Remaining** | | **24–34** |

Dependencies: answers to the client questions (1–3 before M2), brand assets, legal texts, and hosting, domain and email accounts before M5.

## 7. Optional PWA features (listed separately, as Addendum A requires)

| Feature | Benefit | Limitation | Extra effort |
|---|---|---|---|
| Install to home screen | Opens like an app, full screen | Members must add it themselves | 1 day |
| Push notifications | Alerts when the site is closed | On iPhone, works only after the site is added to the Home Screen; members who refuse the prompt are not asked again | 3–4 days |
| Offline shell | Last-seen board and unsent chat messages survive a dropped connection | Live data still needs a connection; adds testing for stale versions | 3–4 days |

None of these is in the base estimate.

## 8. Risks

| Risk | Effect | Mitigation |
|---|---|---|
| Open product decisions (§24) stay open | Review workflow and group tools built on defaults, then reworked | Answers to questions 1–3 before M2 starts |
| Legal review not completed | Launch blocked (PRD §19) | Client starts the review now; draft outlines are in the prototype |
| Private contact details exposed | Loss of member trust | Server-side field stripping, a single code path for member cards, access tests for every route |
| Slow or unstable mobile networks | Poor experience | Server-rendered pages, small downloads, reconnecting live updates, testing on a real low-end phone |
| Scope growth toward financial features | Legal exposure for all parties | Excluded by the PRD and by this response; any such request is declined |
