import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

const password = "una-contraseña-larga";

function uniqueEmail(name: string) {
  return `${name}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@example.com`;
}

async function signUp(page: Page, name: string) {
  await page.getByLabel("Tu nombre").fill(name);
  await page.getByLabel("Email").fill(uniqueEmail(name.toLowerCase()));
  await page.getByLabel("Contraseña").fill(password);
  await page.getByRole("button", { name: "Crear cuenta" }).click();
}

async function expectNoAccessibilityViolations(page: Page) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  expect(results.violations).toEqual([]);
}

test("people without a session are sent to sign in, and come back", async ({
  page,
}) => {
  await page.goto("/app");

  await expect(page).toHaveURL(/\/entrar\?next=%2Fapp$/);
  await expectNoAccessibilityViolations(page);
});

test("an owner invites someone, who signs up from the link and joins", async ({
  browser,
}) => {
  // Ana creates her business.
  const ana = await (await browser.newContext()).newPage();
  await ana.goto("/registro");
  await expectNoAccessibilityViolations(ana);
  await signUp(ana, "Ana");
  await expect(
    ana.getByRole("heading", { name: "Crea tu negocio" }),
  ).toBeVisible();
  await ana.getByLabel("Nombre del negocio").fill("Peluquería Ana");
  await ana.getByRole("button", { name: "Crear", exact: true }).click();
  await expect(ana.getByRole("heading", { name: "Bandeja" })).toBeVisible();
  const businessUrl = ana.url();

  // She creates an invitation link on the team page.
  await ana.getByRole("link", { name: "Equipo", exact: true }).click();
  await expect(ana.getByRole("heading", { name: "Equipo" })).toBeVisible();
  await expectNoAccessibilityViolations(ana);
  await ana.getByRole("button", { name: "Crear enlace" }).click();
  const link = await ana.locator("code").innerText();
  expect(link).toMatch(/\/invitacion#.{40,}$/);

  // Bea opens it without an account, signs up, and joins.
  const bea = await (await browser.newContext()).newPage();
  await bea.goto(link);
  await bea.getByRole("link", { name: "Crear cuenta" }).click();
  await signUp(bea, "Bea");
  await expect(bea.getByText("Peluquería Ana te invita")).toBeVisible();
  await bea.getByRole("button", { name: "Unirme" }).click();
  await expect(bea).toHaveURL(businessUrl);
  await expect(bea.getByRole("heading", { name: "Bandeja" })).toBeVisible();

  // Ana sees her in the team, and the link no longer works for anyone else.
  await ana.reload();
  await expect(ana.getByText("Bea", { exact: true })).toBeVisible();
  const carla = await (await browser.newContext()).newPage();
  await carla.goto(link);
  await carla.getByRole("link", { name: "Crear cuenta" }).click();
  await signUp(carla, "Carla");
  await expect(carla.getByText("ya se ha usado")).toBeVisible();

  // Carla cannot open Ana's business by its address either.
  await carla.goto(businessUrl);
  await expect(
    carla.getByText("Este negocio no existe o no formas parte de él."),
  ).toBeVisible();
});
