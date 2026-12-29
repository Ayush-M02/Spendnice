import { expect, test } from "@playwright/test";

import {
  expectNoSidewaysScroll,
  SIGNED_IN,
  toast,
  watchForProblems,
} from "./support";

test.use({ storageState: SIGNED_IN });

test("set the overall budget, then look back at an earlier month", async ({
  page,
}) => {
  const problems = watchForProblems(page);
  await page.goto("/budget");
  const form = page.getByRole("form", { name: "Set overall budget" });
  // Both projects share the account, so both save the same budget.
  await form.getByLabel("Amount").fill("40,000");
  await form.getByLabel("Period").selectOption("monthly");
  const saved = page.waitForResponse(
    (response) =>
      response.request().method() === "PUT" &&
      response.url().endsWith("/budgets/overall"),
  );
  await form.getByRole("button", { name: "Save budget" }).click();
  expect((await saved).status()).toBe(200);
  await expect(toast(page, "Overall budget saved")).toBeVisible();
  const glance = page.getByRole("region", { name: /at a glance$/ });
  // Budget comes first; Left shows the same amount while nothing has been spent.
  await expect(
    glance.getByText("₹40,000", { exact: true }).first(),
  ).toBeVisible();
  await expect(
    glance.getByRole("heading", { name: /^(Left|Over)$/ }),
  ).toBeVisible();
  await expectNoSidewaysScroll(page);

  await page.reload();
  await expect(form.getByLabel("Amount")).toHaveValue("40000");
  await expect(page.getByRole("button", { name: "Next month" })).toBeDisabled();

  // Before Oct 2026 there is no earlier month to step to.
  const previous = page.getByRole("link", { name: "Previous month" });
  if ((await previous.count()) > 0) {
    await previous.click();
    await expect(page).toHaveURL(/\/budget\?month=\d{4}-\d{2}$/);
    await expect(
      page.getByRole("heading", { name: /is view-only$/ }),
    ).toBeVisible();
    await expect(page.getByLabel("Amount")).toHaveCount(0);
    await page.getByRole("link", { name: "Go to this month" }).click();
    await expect(page).toHaveURL(/\/budget$/);
    await expect(form.getByLabel("Amount")).toHaveValue("40000");
  }
  expect(problems).toEqual([]);
});

test("add, edit and remove a category budget", async ({ page }, testInfo) => {
  const problems = watchForProblems(page);
  // The projects share the account and run side by side, so each has its own category.
  const [id, name] =
    testInfo.project.name === "phone"
      ? ["ent", "Entertainment"]
      : ["shop", "Shopping"];
  await page.goto("/budget?tab=category");
  // Left over from an earlier try, so a retry starts clean.
  await page.evaluate(async (categoryId) => {
    await fetch(`/api/v1/budgets/categories/${categoryId}`, {
      method: "DELETE",
    });
  }, id);
  await page.reload();
  await expect(
    page.getByRole("tab", { name: "Category-wise" }),
  ).toHaveAttribute("aria-selected", "true");

  await page
    .getByRole("button", { name: "Add category budget" })
    .first()
    .click();
  const dialog = page.getByRole("dialog", { name: "Add category budget" });
  await dialog.getByLabel("Category").selectOption(id);
  await dialog.getByLabel(/^Amount a (month|week)$/).fill("3,000");
  await dialog.getByRole("button", { name: "Add budget" }).click();
  await expect(toast(page, "Category budget added")).toBeVisible();
  const row = page.getByRole("row").filter({ hasText: name });
  await expect(row.getByText("₹3,000", { exact: true })).toBeVisible();
  await expectNoSidewaysScroll(page);

  await row.getByRole("button", { name: `Edit ${name} budget` }).click();
  const edit = page.getByRole("dialog", { name: `Edit ${name} budget` });
  await edit.getByLabel(/^Amount a (month|week)$/).fill("3,500");
  await edit.getByRole("button", { name: "Save changes" }).click();
  await expect(toast(page, "Category budget updated")).toBeVisible();
  await expect(row.getByText("₹3,500", { exact: true })).toBeVisible();

  await row.getByRole("button", { name: `Remove ${name} budget` }).click();
  await page
    .getByRole("alertdialog")
    .getByRole("button", { name: "Remove" })
    .click();
  await expect(toast(page, "Category budget removed")).toBeVisible();
  await expect(page.getByRole("row").filter({ hasText: name })).toHaveCount(0);
  expect(problems).toEqual([]);
});

test("a month that cannot be shown leads to this month", async ({ page }) => {
  await page.goto("/budget?month=2020-01");
  await expect(page).toHaveURL(/\/budget$/);
  await expect(
    page.getByRole("form", { name: "Set overall budget" }),
  ).toBeVisible();
});
