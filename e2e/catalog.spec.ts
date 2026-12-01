import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

function nav(page: Page, name: string) {
  return page
    .getByRole("navigation", { name: "Negocio" })
    .getByRole("link", { name });
}

async function expectNoAccessibilityViolations(page: Page) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  expect(results.violations).toEqual([]);
}

test("an owner sets up services, people and hours, and sees free slots", async ({
  page,
}) => {
  await page.goto("/registro");
  await page.getByLabel("Tu nombre").fill("Ana");
  await page
    .getByLabel("Email")
    .fill(
      `ana-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@example.com`,
    );
  await page.getByLabel("Contraseña").fill("una-contraseña-larga");
  await page.getByRole("button", { name: "Crear cuenta" }).click();
  await page.getByLabel("Nombre del negocio").fill("Peluquería Ana");
  await page.getByRole("button", { name: "Crear", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Bandeja" })).toBeVisible();

  // Before any setup, availability explains what is missing.
  await nav(page, "Disponibilidad").click();
  await expect(page.getByText("añade al menos un servicio")).toBeVisible();

  await nav(page, "Ajustes").click();
  await page.getByLabel("Nombre", { exact: true }).first().fill("Corte");
  await page.getByLabel("Duración").selectOption("45");
  await page.getByLabel("Precio (€)").fill("18,50");
  await page.getByRole("button", { name: "Añadir servicio" }).click();
  await expect(page.getByText("45 min · 18,50 €")).toBeVisible();

  await page
    .getByRole("region", { name: "Quién atiende" })
    .getByLabel("Nombre")
    .fill("Ana");
  await page.getByRole("button", { name: "Añadir", exact: true }).click();
  await expect(
    page.getByRole("region", { name: "Quién atiende" }).getByText("Ana"),
  ).toBeVisible();

  // Open every day, 10:00-14:00 by default, so the next days have slots.
  for (let i = 0; i < 7; i++)
    await page.getByRole("button", { name: "Abrir este día" }).first().click();
  await page.getByRole("button", { name: "Guardar horario" }).click();
  await expect(page.getByText("Horario guardado.")).toBeVisible();
  await expectNoAccessibilityViolations(page);

  await nav(page, "Disponibilidad").click();
  await expect(
    page.getByRole("listitem").filter({ hasText: "10:00" }).first(),
  ).toBeVisible();
  // 45 minutes must end by 14:00: 13:15 is the last start of the day.
  await expect(
    page.getByRole("listitem").filter({ hasText: "13:15" }).first(),
  ).toBeVisible();
  await expect(
    page.getByRole("listitem").filter({ hasText: "13:30" }),
  ).toHaveCount(0);
  await expectNoAccessibilityViolations(page);
});
