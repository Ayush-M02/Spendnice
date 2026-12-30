import type { Page } from "@playwright/test";
import { expect, test } from "@playwright/test";

import {
  backgroundOf,
  DARK,
  expectNoSidewaysScroll,
  FULL_NAME,
  SIGNED_IN,
  toast,
  watchForProblems,
} from "./support";

const ONE_PIXEL_PNG =
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==";

const PAGES = [
  ["/wallet", "Welcome back, Ananya"],
  ["/budget", "Budget"],
  ["/settings", "Settings"],
  ["/profile", "Profile"],
] as const;

const heading = (page: Page, name: string) =>
  page.getByRole("heading", { level: 1, name });
const button = (page: Page, name: string) =>
  page.getByRole("button", { name, exact: true });
const mainNav = (page: Page) => page.getByRole("navigation", { name: "Main" });

test.describe("signed out", () => {
  test("every page leads to sign-in, also with a cookie that no longer works", async ({
    page,
    context,
    baseURL,
  }) => {
    await page.goto("/settings");
    await expect(page).toHaveURL("/sign-in");

    await context.addCookies([
      {
        name: "__Host-sn_session",
        value: "ended",
        domain: new URL(baseURL ?? "").hostname,
        path: "/",
        secure: true,
      },
    ]);
    await page.goto("/wallet");
    await expect(page).toHaveURL("/sign-in");
    await expect(heading(page, "Welcome back")).toBeVisible();
  });
});

test.describe("signed in", () => {
  test.use({ storageState: SIGNED_IN });

  for (const [path, title] of PAGES) {
    test(`${path} opens cleanly and fits`, async ({ page }) => {
      const problems = watchForProblems(page);
      await page.goto(path);
      await expect(heading(page, title)).toBeVisible();
      await expectNoSidewaysScroll(page);
      expect(problems).toEqual([]);
    });
  }

  test("the first page and the sign-in page both lead to the wallet", async ({
    page,
  }) => {
    for (const path of ["/", "/sign-in"]) {
      await page.goto(path);
      await expect(page).toHaveURL("/wallet");
    }
  });

  test("the navigation and menus work with the keyboard alone", async ({
    page,
  }, testInfo) => {
    await page.goto("/wallet");
    await page.keyboard.press("Tab");
    await expect(
      page.getByRole("link", { name: "Skip to content" }),
    ).toBeFocused();

    await button(page, "Add transaction").focus();
    await page.keyboard.press("Enter");
    // On a phone, focus sometimes reaches the first item a moment late, or not at all; the
    // arrow key below moves it either way.
    await expect(
      page.getByRole("menuitem", { name: "Manual entry" }),
    ).toBeVisible();
    // Radix may drop a key pressed the moment the menu opens, so try until focus moves.
    const upload = page.getByRole("menuitem", { name: "Upload file" });
    // Statement import comes after launch.
    await expect(upload).toContainText("Coming soon");
    await expect(async () => {
      await page.keyboard.press("ArrowDown");
      await expect(upload).toBeFocused({ timeout: 500 });
    }).toPass();
    await page.keyboard.press("Enter");
    const dialog = page.getByRole("dialog", { name: "Add transaction" });
    await expect(
      dialog.getByRole("tab", { name: "Upload file" }),
    ).toHaveAttribute("aria-selected", "true");
    await expect(
      dialog.getByText("Statement upload is coming soon"),
    ).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(button(page, "Add transaction")).toBeFocused();

    await button(page, "Budget alerts").focus();
    await page.keyboard.press("Enter");
    await expect(
      page.getByRole("dialog", { name: "Budget alerts" }),
    ).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(button(page, "Budget alerts")).toBeFocused();

    if (testInfo.project.name === "phone") {
      await button(page, "More").focus();
      await page.keyboard.press("Enter");
      await page.getByRole("link", { name: "Settings" }).press("Enter");
      await expect(page.getByRole("dialog")).toBeHidden();
    } else {
      await mainNav(page)
        .getByRole("link", { name: "Settings" })
        .press("Enter");
    }
    await expect(page).toHaveURL("/settings");
    await expect(heading(page, "Settings")).toBeVisible();
  });

  test("the account in the sidebar offers only Log out, and asks first", async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name === "phone");
    await page.goto("/wallet");
    // No avatar in the top bar any more.
    await expect(
      page.getByRole("banner").getByRole("link", { name: "Profile" }),
    ).toHaveCount(0);
    await mainNav(page)
      .getByRole("button", { name: new RegExp(FULL_NAME) })
      .click();
    await expect(page.getByRole("menuitem")).toHaveText(["Log out"]);
    await page.getByRole("menuitem", { name: "Log out" }).click();
    const dialog = page.getByRole("alertdialog", {
      name: "Log out of Spendnice?",
    });
    await dialog.getByRole("button", { name: "Cancel" }).click();
    await expect(dialog).toBeHidden();
    await expect(page).toHaveURL("/wallet");
  });

  test.describe("changes", () => {
    // They share an account, so only one project may change it.
    // Each starts from the defaults, so that a retry finds what the first try did.
    test.beforeEach(async ({ page }, testInfo) => {
      test.skip(testInfo.project.name !== "desktop");
      await page.goto("/wallet");
      const status = await page.evaluate(async () => {
        const defaults = {
          theme: "system",
          email_weekly: false,
          warn_threshold_pct: 80,
        };
        const response = await fetch("/api/v1/preferences", {
          method: "PATCH",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(defaults),
        });
        const photo = await fetch("/api/v1/profile/photo", {
          method: "DELETE",
        });
        return [response.status, photo.status];
      });
      expect(status).toEqual([200, 204]);
    });

    test("the sidebar stays collapsed after a reload", async ({ page }) => {
      await page.goto("/wallet");
      await button(page, "Collapse sidebar").click();
      await page.reload();
      await expect(button(page, "Expand sidebar")).toBeVisible();
      await expect(page.getByRole("complementary")).toHaveCSS("width", "72px");
    });

    test("a theme is saved to the account and reaches a new browser", async ({
      page,
      browser,
    }) => {
      const problems = watchForProblems(page);
      await page.goto("/settings");
      await page.getByRole("radio", { name: "Dark" }).click();
      await expect(toast(page, "Theme updated")).toBeVisible();
      await expect.poll(() => backgroundOf(page)).toBe(DARK);

      // Rendered by the server, so there is no flash: check the HTML before any script runs.
      const html = await (await page.request.get("/settings")).text();
      expect(html).toMatch(/<html[^>]*data-theme="dark"/);

      const elsewhere = await (
        await browser.newContext({ storageState: SIGNED_IN })
      ).newPage();
      await elsewhere.goto("/wallet");
      await expect.poll(() => backgroundOf(elsewhere)).toBe(DARK);
      await elsewhere.context().close();
      expect(problems).toEqual([]);
    });

    test("settings are saved", async ({ page }) => {
      await page.goto("/settings");
      const digest = page.getByRole("switch", {
        name: "Weekly spending digest",
      });
      await expect(digest).not.toBeChecked();
      await digest.click();
      await expect(toast(page, "Weekly spending digest on")).toBeVisible();
      await page.getByLabel("Warn me at").selectOption("90% used");
      await expect(toast(page, "Early warning saved")).toBeVisible();

      await page.reload();
      await expect(digest).toBeChecked();
      await expect(page.getByLabel("Warn me at")).toHaveValue("90");
    });

    test("a photo can be added and removed", async ({ page }) => {
      const problems = watchForProblems(page);
      const navPhoto = mainNav(page).locator("img");
      await page.goto("/profile");
      await button(page, "Edit profile").click();
      await page.locator("input[type=file]").setInputFiles({
        name: "me.png",
        mimeType: "image/png",
        buffer: Buffer.from(ONE_PIXEL_PNG, "base64"),
      });
      await expect(toast(page, "Photo updated")).toBeVisible();
      await expect(navPhoto).toBeVisible();
      expect(
        await navPhoto.evaluate(
          (image: HTMLImageElement) => image.naturalWidth,
        ),
      ).toBe(1);

      await button(page, "Remove").click();
      await expect(toast(page, "Photo removed")).toBeVisible();
      await expect(navPhoto).toHaveCount(0);
      expect(problems).toEqual([]);
    });

    test("a changed profile shows everywhere at once", async ({ page }) => {
      await page.goto("/profile");
      await button(page, "Edit profile").click();
      await page.getByLabel("Full name").fill("Ananya Rao");
      await page.getByLabel("Phone number").fill("98765 43210");
      await page
        .getByLabel(/describes you/)
        .selectOption("Freelancer or self-employed");
      await button(page, "Save changes").click();
      await expect(page.getByText("+91 98765 43210")).toBeVisible();
      await expect(
        mainNav(page).getByRole("button", { name: /Ananya Rao/ }),
      ).toBeVisible();

      await button(page, "Edit profile").click();
      await page.getByLabel("Full name").fill(FULL_NAME);
      await button(page, "Save changes").click();
      await expect(
        mainNav(page).getByRole("button", { name: new RegExp(FULL_NAME) }),
      ).toBeVisible();
    });
  });
});
