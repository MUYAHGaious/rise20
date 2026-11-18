import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { statePath } from "./global-setup";

async function noSeriousViolations(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  const serious = results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(serious.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`)).toEqual([]);
}

function shotName(path: string): string {
  return path === "/" ? "welcome" : path.replace(/^\//, "").replaceAll("/", "-");
}

const PUBLIC = ["/", "/sign-in", "/register", "/forgot-password", "/reset-password", "/verify-email", "/legal/terms", "/legal/privacy", "/legal/rules"];
const MEMBER = ["/home", "/board", "/journey", "/invitations", "/community", "/chat", "/notifications", "/profile", "/support"];
const ADMIN = [
  "/admin",
  "/admin/members",
  "/admin/moderation",
  "/admin/support",
  "/admin/boards",
  "/admin/proposals",
  "/admin/announcements",
  "/admin/invitations",
  "/admin/closures",
  "/admin/audit",
  "/admin/settings",
  "/admin/demo",
];

test.describe("public screens", () => {
  for (const path of PUBLIC) {
    test(`${path} is accessible`, async ({ page }, info) => {
      await page.goto(path);
      await expect(page.locator("h1").first()).toBeVisible();
      await noSeriousViolations(page);
      await page.screenshot({ path: `../../docs/evidence/app/${shotName(path)}-${info.project.name}.png`, fullPage: true });
    });
  }

  test("signed-out visitors are sent to sign in", async ({ page }) => {
    await page.goto("/home");
    await expect(page).toHaveURL(/\/sign-in/);
  });

  test("sign-up needs an invitation", async ({ page }) => {
    await page.goto("/register");
    await expect(page.getByRole("heading", { name: "You need an invitation" })).toBeVisible();
    await expect(page.locator("form")).toHaveCount(0);
    await page.goto("/join?token=not-a-real-link");
    await expect(page).toHaveURL(/\/register\?token=/);
    await expect(page.getByRole("heading", { name: "This invitation can’t be used" })).toBeVisible();
  });

  test("sign-in shows what to fix before sending", async ({ page }) => {
    await page.goto("/sign-in");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.locator("form").getByRole("alert")).toContainText("Fix the 2 fields");
    await expect(page.getByLabel("Email or username")).toHaveAttribute("aria-invalid", "true");
  });

  test("a wrong password is refused without saying whether the account exists", async ({ page }) => {
    await page.goto("/sign-in");
    await page.getByLabel("Email or username").fill("nobody@example.test");
    await page.getByLabel("Password", { exact: true }).fill("not the password at all");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.locator("form").getByRole("alert")).toBeVisible();
    await expect(page).toHaveURL(/\/sign-in/);
  });

  test("dark theme is remembered and keeps contrast", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: "Switch to dark theme" }).first().click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    await page.reload();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    const results = await new AxeBuilder({ page }).withTags(["wcag2aa"]).analyze();
    expect(results.violations.filter((v) => v.id === "color-contrast").flatMap((v) => v.nodes.map((n) => n.target.join(" ")))).toEqual([]);
  });

  test("switching to French translates the page", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: "Français" }).first().click();
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Votre communauté, organisée autour des personnes.");
    await expect(page.locator("html")).toHaveAttribute("lang", "fr");
  });

  test("an unknown address shows the not-found screen", async ({ page }) => {
    const response = await page.goto("/does-not-exist");
    expect(response?.status()).toBe(404);
    await expect(page.getByRole("heading", { name: "This page doesn’t exist" })).toBeVisible();
  });
});

test.describe("member", () => {
  test.use({ storageState: statePath("member") });

  for (const path of MEMBER) {
    test(`${path} is accessible`, async ({ page }, info) => {
      await page.goto(path);
      await expect(page.locator("h1").first()).toBeAttached();
      await noSeriousViolations(page);
      await page.screenshot({ path: `../../docs/evidence/app/${shotName(path)}-${info.project.name}.png`, fullPage: true });
    });
  }

  test("the board shows exactly 15 positions and every seat is a 44 px target", async ({ page }) => {
    await page.goto("/board");
    const seats = page.locator("main button[data-seat]");
    const open = page.locator("main").getByRole("img", { name: /Open position/ });
    expect((await seats.count()) + (await open.count())).toBe(15);
    for (const box of await seats.evaluateAll((els) => els.map((e) => e.getBoundingClientRect()))) {
      expect(box.width).toBeGreaterThanOrEqual(44);
      expect(box.height).toBeGreaterThanOrEqual(44);
    }
  });

  test("a seat opens the member card, Escape closes it and focus returns", async ({ page }) => {
    await page.goto("/board");
    const seat = page.locator("main button[data-seat]").first();
    await seat.click();
    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(dialog).toBeHidden();
    await expect(seat).toBeFocused();
  });

  test("an invitation link is created, then copied", async ({ page, context }) => {
    await context.grantPermissions(["clipboard-read", "clipboard-write"]);
    await page.goto("/invitations");
    await page.getByRole("button", { name: "Create link" }).click();
    const link = page.locator("#invite-link");
    await expect(link).toHaveValue(/\/join\?token=/);
    await page.getByRole("button", { name: "Copy" }).click();
    await expect(page.getByRole("button", { name: "Copied" })).toBeVisible();
  });

  test("navigation: a bottom bar on phones, a sidebar on desktop", async ({ page }, info) => {
    await page.goto("/home");
    const nav = page.getByRole("navigation", { name: "Main" });
    await expect(nav).toHaveCount(1);
    const box = await nav.boundingBox();
    if (info.project.name === "phone-360") expect(box?.y ?? 0).toBeGreaterThan(600);
    else expect(box?.x).toBe(0);
  });

  test("members can't open the admin console", async ({ page }) => {
    await page.goto("/admin");
    await expect(page).toHaveURL(/\/home$/);
  });
});

test.describe("moderator", () => {
  test.use({ storageState: statePath("moderator") });

  test("sees moderation but not administrator sections", async ({ page }) => {
    await page.goto("/admin/moderation");
    await expect(page.getByRole("heading", { level: 1, name: "Moderation" })).toBeVisible();
    await expect(page.getByRole("navigation", { name: "Administration" }).getByRole("link", { name: "Settings" })).toHaveCount(0);
    await page.goto("/admin/settings");
    await expect(page).toHaveURL(/\/admin$/);
  });
});

test.describe("administrator", () => {
  test.use({ storageState: statePath("admin") });

  for (const path of ADMIN) {
    test(`${path} is accessible`, async ({ page }, info) => {
      await page.goto(path);
      await expect(page.locator("h1").first()).toBeVisible();
      await noSeriousViolations(page);
      await page.screenshot({ path: `../../docs/evidence/app/${shotName(path)}-${info.project.name}.png`, fullPage: true });
    });
  }

  test("the audit log checks out", async ({ page }) => {
    await page.goto("/admin/audit");
    await page.getByRole("button", { name: "Check the log" }).click();
    await expect(page.getByRole("status")).toContainText("check out");
  });
});
