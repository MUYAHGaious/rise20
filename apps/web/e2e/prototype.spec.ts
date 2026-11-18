import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const SCREENS = [
  "/",
  "/prototype",
  "/prototype/register",
  "/prototype/sign-in",
  "/prototype/home",
  "/prototype/board",
  "/prototype/journey",
  "/prototype/invitations",
  "/prototype/community",
  "/prototype/chat",
  "/prototype/notifications",
  "/prototype/profile",
  "/prototype/support",
  "/prototype/admin",
];

for (const path of SCREENS) {
  test(`${path} has no serious accessibility violations`, async ({ page }, testInfo) => {
    await page.goto(path);
    await expect(page.locator("h1").first()).toBeVisible();
    const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
    const serious = results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
    expect(serious.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`)).toEqual([]);
    const name = path === "/" ? "index" : path.replace("/prototype", "").replace(/^\//, "") || "welcome";
    await page.screenshot({ path: `../../docs/evidence/m0/${name}-${testInfo.project.name}.png`, fullPage: true });
  });
}

test.describe("board", () => {
  test("shows exactly 15 positions in the agreed hierarchy", async ({ page }) => {
    await page.goto("/prototype/board");
    const seats = page.locator("main button[data-seat]");
    const open = page.locator("main").getByRole("img", { name: /Open position/ });
    expect((await seats.count()) + (await open.count())).toBe(15);
    await expect(page.getByRole("button", { name: /^EM Legend Esther M\.\s?, top of the board, Member welcomed: confirmed/})).toBeVisible();
    await expect(page.getByRole("heading", { name: /Left branch/ })).toBeVisible();
    await expect(page.getByRole("heading", { name: /Right branch/ })).toBeVisible();
  });

  test("every seat is at least 44 by 44 px", async ({ page }) => {
    await page.goto("/prototype/board");
    const targets = page.locator("main button[data-seat]");
    for (const box of await targets.evaluateAll((els) => els.map((e) => e.getBoundingClientRect()))) {
      expect(box.width).toBeGreaterThanOrEqual(44);
      expect(box.height).toBeGreaterThanOrEqual(44);
    }
  });

  test("a seat opens the member card, Escape closes it and focus returns", async ({ page }) => {
    await page.goto("/prototype/board");
    const seat = page.getByRole("button", { name: /Kevin N\./ });
    await seat.click();
    const dialog = page.getByRole("dialog", { name: "Kevin Ngu" });
    await expect(dialog).toBeVisible();
    await expect(dialog.getByRole("link", { name: /kevin\.ngu@example\.test/ })).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(dialog).toBeHidden();
    await expect(seat).toBeFocused();
  });

  test("private contact details stay hidden unless shared", async ({ page }) => {
    await page.goto("/prototype/board");
    await page.getByRole("button", { name: /Linda A\./ }).click();
    const dialog = page.getByRole("dialog", { name: "Linda Achu" });
    await expect(dialog.getByText(/hasn’t shared contact details/)).toBeVisible();
    await expect(dialog.getByRole("link")).toHaveCount(0);
  });

  test("list view shows all 15 positions as a table", async ({ page }) => {
    await page.goto("/prototype/board");
    await page.getByRole("button", { name: "List" }).click();
    await expect(page.getByRole("table").locator("tbody tr")).toHaveCount(15);
  });
});

test.describe("navigation", () => {
  test("phone uses a bottom bar, desktop a sidebar", async ({ page }, testInfo) => {
    await page.goto("/prototype/home");
    const navs = page.getByRole("navigation", { name: "Main" });
    await expect(navs).toHaveCount(1);
    const box = await navs.boundingBox();
    if (testInfo.project.name === "phone-360") {
      expect(box?.y ?? 0).toBeGreaterThan(600);
      await page.getByRole("button", { name: "More" }).click();
      await expect(page.getByRole("dialog", { name: "More destinations" }).getByRole("link")).toHaveCount(5);
    } else {
      expect(box?.x).toBe(0);
      await expect(navs.getByRole("link")).toHaveCount(9);
      await page.getByRole("button", { name: "Collapse menu" }).click();
      await expect(page.getByRole("button", { name: "Expand menu" })).toHaveAttribute("aria-expanded", "false");
    }
  });
});
