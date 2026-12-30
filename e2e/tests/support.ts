import type { Page } from "@playwright/test";
import { expect } from "@playwright/test";

const MAILPIT_URL = process.env.E2E_MAILPIT_URL ?? "http://localhost:8025";

/** Collect anything the browser blocked or that crashed while a test runs. */
export function watchForProblems(page: Page): string[] {
  const problems: string[] = [];
  page.on("pageerror", (error) => problems.push(error.message));
  page.on("console", (message) => {
    if (/content security policy|hydrat/i.test(message.text()))
      problems.push(message.text());
  });
  return problems;
}

/** The session that `account.setup.ts` saves for tests that need to be signed in. */
export const SIGNED_IN = "test-results/signed-in.json";
export const FULL_NAME = "Ananya Iyer";

export const DARK = "rgb(12, 21, 19)";
export const backgroundOf = (page: Page) =>
  page.evaluate(() => getComputedStyle(document.body).backgroundColor);

// Exact, because a toast also has a longer copy for screen readers.
export const toast = (page: Page, title: string) =>
  page.getByText(title, { exact: true });

export async function expectNoSidewaysScroll(page: Page): Promise<void> {
  const overflow = await page.evaluate(
    () =>
      document.documentElement.scrollWidth -
      document.documentElement.clientWidth,
  );
  expect(overflow).toBe(0);
}

/** Wait for an email with this subject and return the link in it. */
export async function emailedLink(
  page: Page,
  to: string,
  subject: string,
): Promise<string> {
  let link: string | undefined;
  await expect(async () => {
    const query = encodeURIComponent(`to:"${to}" subject:"${subject}"`);
    const search = await page.request.get(
      `${MAILPIT_URL}/api/v1/search?query=${query}`,
    );
    const { messages } = (await search.json()) as {
      messages: { ID: string }[];
    };
    const id = messages[0]?.ID;
    expect(id).toBeDefined();
    const message = await page.request.get(
      `${MAILPIT_URL}/api/v1/message/${id}`,
    );
    const { Text: text } = (await message.json()) as { Text: string };
    link = /https?:\/\/\S+#token=[\w-]+/.exec(text)?.[0];
    expect(link).toBeDefined();
  }).toPass({ timeout: 20_000 });
  return link ?? "";
}
