import { chromium, type FullConfig } from "@playwright/test";
import { mkdirSync } from "node:fs";

/** Fictional seed accounts (apps/api/app/seed.py). Signing in once per role keeps the run under the sign-in rate limit. */
export const ACCOUNTS = {
  member: "prisca@example.test",
  moderator: "moderator@example.test",
  admin: "superadmin@example.test",
} as const;

export const SEED_PASSWORD = "rise20 demo pass phrase";

export function statePath(role: keyof typeof ACCOUNTS): string {
  return `e2e/.auth/${role}.json`;
}

export default async function globalSetup(config: FullConfig) {
  const baseURL = config.projects[0]?.use.baseURL ?? "http://localhost:3000";
  mkdirSync("e2e/.auth", { recursive: true });
  const browser = await chromium.launch();
  for (const [role, email] of Object.entries(ACCOUNTS) as [keyof typeof ACCOUNTS, string][]) {
    const context = await browser.newContext({ baseURL });
    const page = await context.newPage();
    await page.goto("/sign-in");
    await page.getByLabel("Email or username").fill(email);
    await page.getByLabel("Password", { exact: true }).fill(SEED_PASSWORD);
    await page.getByRole("button", { name: "Sign in" }).click();
    await page.waitForURL("**/home");
    await context.storageState({ path: statePath(role) });
    await context.close();
  }
  await browser.close();
}
