import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test.use({ locale: "en-GB" });

test("an English browser gets English, and the choice sticks", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  await expect(page.getByRole("heading", { name: /front desk/ })).toBeVisible();
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  expect(results.violations).toEqual([]);

  // Same addresses in both languages.
  await page.getByRole("link", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/registro$/);
  await expect(
    page.getByRole("heading", { name: "Create your account" }),
  ).toBeVisible();

  await page.getByRole("button", { name: "Español" }).click();
  await expect(
    page.getByRole("heading", { name: "Crea tu cuenta" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Entra" }).click();
  await expect(page.getByRole("heading", { name: "Entra" })).toBeVisible();
});

test("a link with /en chooses English and keeps the address clean", async ({
  browser,
}) => {
  const page = await (await browser.newContext({ locale: "es-ES" })).newPage();

  await page.goto("/en/entrar");

  await expect(page).toHaveURL(/\/entrar$/);
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
});

test("the customer chat follows the customer's browser", async ({ page }) => {
  // No business needed: an unknown chat says so in the visitor's language.
  await page.goto("/w/w_doesnotexistdoesnotexist00");

  await expect(
    page.getByText("This chat is not available right now."),
  ).toBeVisible();
});
