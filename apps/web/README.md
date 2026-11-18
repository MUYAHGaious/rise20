# RISE 20 website

Next.js 16 (App Router), React 19, Tailwind CSS 4. Pages render on the server; only the
board, member card, chat, navigation and forms ship client-side code.

```bash
pnpm install
pnpm dev            # http://localhost:3000 — open / for the list of prototype screens
pnpm lint && pnpm typecheck && pnpm test
pnpm test:e2e       # Playwright + axe at 360 px and 1280 px; screenshots go to docs/evidence/m0
pnpm api:types      # regenerate src/lib/api/schema.d.ts from docs/api/openapi.yaml
```

- `src/components/` — design system: board, member card, navigation, journey, chat, forms
- `src/lib/api/` — types generated from the API contract
- `src/prototype/fixtures.ts` — fictional data for the M0 prototypes (same shapes as the API)
- `src/app/prototype/` — clickable prototype screens
