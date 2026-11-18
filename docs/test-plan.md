# RISE 20 — Test plan

Covers PRD §23 (testing requirements) and maps each acceptance criterion in §20 to the test that proves it. Evidence for each milestone is saved in `docs/evidence/`.

## Test types

| Type (PRD §23) | Tool | Where | Runs |
|---|---|---|---|
| Unit: role labels, seat rules, initials, permissions, status changes | pytest, Vitest | `apps/api/tests`, `apps/web/src/**/*.test.ts` | Every commit |
| Integration: registration, verification, privacy, chat, notifications | pytest against a real PostgreSQL 18 (Testcontainers) | `apps/api/tests` | Every commit |
| Authorisation: a member cannot reach another group's chat or hidden fields | pytest matrix of role × route | `apps/api/tests/authz` | Every commit |
| Contract: the running API matches `docs/api/openapi.yaml` | pytest, Schemathesis | `apps/api/tests/test_contract.py` | Every commit |
| Responsive: phone and desktop sizes | Playwright at 360 px and 1280 px | `apps/web/e2e` | Every commit |
| Accessibility: keyboard, screen-reader names, contrast | axe via Playwright, plus a manual keyboard and screen-reader pass | `apps/web/e2e`, M5 report | Every commit; manual in M5 |
| Security: sign-in, sessions, rate limits, common web flaws | pytest, dependency audit, OWASP ZAP baseline scan | CI and M5 | Every commit; scan in M5 |
| Load: dashboard, board, chat | k6 | `infra/k6` | M5 |
| User acceptance: fictional accounts | Written script walked through with the client | `docs/evidence/uat` | M5 |

## Acceptance criteria (PRD §20)

| # | Criterion | Test | Milestone |
|---|---|---|---|
| 1 | A visitor can register and verify an email address | `ac-01-register-verify` | M1 |
| 2 | A verified member can sign in and reach the dashboard | `ac-02-sign-in-dashboard` | M1 |
| 3 | Dashboard shows the right name, status, level and role | `ac-03-dashboard-content` | M2 |
| 4 | Board shows exactly 15 positions: 1 Legend, 2 Guides, 4 Builders, 8 Sparks | `ac-04-board-hierarchy` | M2 (passing on the prototype) |
| 5 | Each occupied circle shows the right initials and an accessible role and status label | `ac-05-seat-labels` | M2 (passing on the prototype) |
| 6 | Selecting a circle opens the right member card | `ac-06-member-card` | M2 (passing on the prototype) |
| 7 | Private contact details stay hidden unless the member allowed it | `ac-07-contact-privacy`, plus API authorisation tests | M2 |
| 8 | Board chat is reachable only by that group's members and moderators | `ac-08-chat-access` | M3 |
| 9 | Notifications are created for account, group, chat and moderation events | `ac-09-notifications` | M3, completed in M4 |
| 10 | Phone uses a bottom bar; desktop uses a collapsible sidebar | `ac-10-navigation` | M2 (passing on the prototype) |
| 11 | Administrators can review reports and act, with an audit trail | `ac-11-admin-audit` | M4 |
| 12 | A member can change privacy preferences and revoke sharing | `ac-12-privacy-settings` | M1 |
| 13 | No recruitment-funded transfer, payout or payment-triggered progression exists | Contract test that fails on any money-related field or route, plus a scope review | Every commit; M5 |

## Current results (M0)

- API: 58 tests pass, including the migration against PostgreSQL 18 and the audit-log tamper checks.
- Website: 5 unit tests and 64 browser checks pass at phone and desktop sizes, with no serious accessibility findings on any screen in the light or dark theme.
