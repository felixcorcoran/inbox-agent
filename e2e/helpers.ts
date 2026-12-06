import AxeBuilder from "@axe-core/playwright";
import { expect, type Browser, type Page } from "@playwright/test";

export async function expectNoAccessibilityViolations(page: Page) {
  // Let entry animations finish: a message fading in has low contrast for a moment.
  await page.evaluate(() =>
    Promise.all(document.getAnimations().map((a) => a.finished)),
  );
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  expect(results.violations).toEqual([]);
}

export function nav(page: Page, name: string) {
  return page
    .getByRole("navigation", { name: "Negocio" })
    .getByRole("link", { name, exact: true });
}

/** A new owner with a new business, on its inbox. */
export async function newOwner(browser: Browser, business: string) {
  const page = await (await browser.newContext()).newPage();
  await page.goto("/registro");
  await page.getByLabel("Tu nombre").fill("Ana");
  await page
    .getByLabel("Email")
    .fill(
      `ana-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@example.com`,
    );
  await page.getByLabel("Contraseña").fill("una-contraseña-larga");
  await page.getByRole("button", { name: "Crear cuenta" }).click();
  await page.getByLabel("Nombre del negocio").fill(business);
  await page.getByRole("button", { name: "Crear", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Bandeja" })).toBeVisible();
  return page;
}

/** A 30-minute cut at 18 €, Ana, open every day 10-14, and the chat on. Returns the chat key. */
export async function setUpSalon(page: Page): Promise<string> {
  await nav(page, "Ajustes").click();
  await page.getByRole("button", { name: "Activar el chat" }).click();
  const snippet = await page
    .locator("code", { hasText: "widget.js" })
    .innerText();

  await page.getByLabel("Nombre", { exact: true }).first().fill("Corte");
  await page.getByLabel("Duración").selectOption("30");
  await page.getByLabel("Precio (€)").fill("18");
  await page.getByRole("button", { name: "Añadir servicio" }).click();
  await expect(page.getByText("30 min · 18,00 €")).toBeVisible();

  await page
    .getByRole("region", { name: "Quién atiende" })
    .getByLabel("Nombre")
    .fill("Ana");
  await page
    .getByRole("region", { name: "Quién atiende" })
    .getByRole("button", { name: "Añadir", exact: true })
    .click();
  for (let i = 0; i < 7; i++)
    await page.getByRole("button", { name: "Abrir este día" }).first().click();
  await page.getByRole("button", { name: "Guardar horario" }).click();
  await expect(page.getByText("Horario guardado.")).toBeVisible();

  return /data-key="(w_[^"]+)"/.exec(snippet)![1]!;
}

/** A customer who writes from the chat. */
export async function customerWrites(
  browser: Browser,
  key: string,
  message: string,
) {
  const page = await (await browser.newContext()).newPage();
  await page.goto(`/w/${key}`);
  await page.getByLabel("Tu nombre").fill("Lucía");
  await page.getByLabel("Mensaje").fill(message);
  await page.getByRole("button", { name: "Enviar" }).click();
  await expect(page.getByText(message)).toBeVisible();
  return page;
}

/** Every reply waits for a person in the team (Ajustes → Asistente). */
export async function reviewReplies(page: Page) {
  await nav(page, "Ajustes").click();
  const review = page.getByLabel("Revisar cada respuesta antes de enviarla");
  // The box follows the saved setting, so it changes once the save is done.
  await review.click();
  await expect(review).toBeChecked();
  await nav(page, "Bandeja").click();
}
