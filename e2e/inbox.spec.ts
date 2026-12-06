import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

import { newOwner, setUpSalon } from "./helpers";

async function expectNoAccessibilityViolations(page: Page) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  expect(results.violations).toEqual([]);
}

function nav(page: Page, name: string) {
  return page
    .getByRole("navigation", { name: "Negocio" })
    .getByRole("link", { name });
}

test("a customer writes from the chat, the owner sees it live and replies", async ({
  browser,
}) => {
  // Ana signs up, creates her business and turns the chat on.
  const ana = await (await browser.newContext()).newPage();
  await ana.goto("/registro");
  await ana.getByLabel("Tu nombre").fill("Ana");
  await ana
    .getByLabel("Email")
    .fill(
      `ana-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@example.com`,
    );
  await ana.getByLabel("Contraseña").fill("una-contraseña-larga");
  await ana.getByRole("button", { name: "Crear cuenta" }).click();
  await ana.getByLabel("Nombre del negocio").fill("Peluquería Ana");
  await ana.getByRole("button", { name: "Crear", exact: true }).click();
  await expect(ana.getByText("0 de 4 hechos")).toBeVisible();
  await expect(
    ana.getByRole("link", { name: "Activa el chat y pégalo en tu web" }),
  ).toBeVisible();

  await nav(ana, "Ajustes").click();
  // This test is about the team answering by hand: no assistant.
  await ana.getByLabel("Responder con el asistente").click();
  await expect(ana.getByLabel("Responder con el asistente")).not.toBeChecked();
  await ana.getByRole("button", { name: "Activar el chat" }).click();
  const snippet = await ana
    .locator("code", { hasText: "widget.js" })
    .innerText();
  const key = /data-key="(w_[^"]+)"/.exec(snippet)![1]!;
  await ana
    .getByLabel("Dirección de tu web")
    .fill("https://peluqueria-ana.es/");
  await ana
    .getByRole("region", { name: "Chat para tu web" })
    .getByRole("button", { name: "Añadir", exact: true })
    .click();
  await expect(
    ana.getByText("https://peluqueria-ana.es", { exact: true }),
  ).toBeVisible();

  // The chat page may only be framed by the allowed site (and the app itself).
  const chatResponse = await ana.request.get(`/w/${key}`);
  expect(chatResponse.headers()["content-security-policy"]).toBe(
    "frame-ancestors 'self' https://peluqueria-ana.es",
  );

  // Any other page may only be framed by the app itself.
  const appResponse = await ana.request.get(new URL(ana.url()).pathname);
  expect(appResponse.headers()["content-security-policy"]).toBe(
    "frame-ancestors 'self'",
  );
  expect(appResponse.headers()["x-content-type-options"]).toBe("nosniff");

  // Ana keeps the inbox open.
  await nav(ana, "Bandeja").click();
  await expect(ana.getByText("Nada pendiente")).toBeVisible();
  await expect(ana).toHaveTitle("Bandeja · Peluquería Ana · inbox-agent");

  // Lucía writes from the chat.
  const lucia = await (await browser.newContext()).newPage();
  await lucia.goto(`/w/${key}`);
  await expect(
    lucia.getByRole("heading", { name: "Peluquería Ana" }),
  ).toBeVisible();
  await expectNoAccessibilityViolations(lucia);
  await lucia.getByLabel("Tu nombre").fill("Lucía");
  await lucia
    .getByLabel("Mensaje")
    .fill("¿Tenéis hueco el jueves por la tarde?");
  await lucia.getByRole("button", { name: "Enviar" }).click();
  await expect(lucia.getByText("Te responderán aquí")).toBeVisible();

  // It shows up in Ana's inbox without reloading.
  await expect(
    ana.getByText("¿Tenéis hueco el jueves por la tarde?"),
  ).toBeVisible({
    timeout: 15_000,
  });
  // The tab says how many are waiting, for when Ana is in another tab.
  await expect(ana).toHaveTitle("(1) Bandeja · Peluquería Ana · inbox-agent");
  await expectNoAccessibilityViolations(ana);
  await ana.getByRole("link", { name: /Lucía/ }).click();
  await expect(ana).toHaveTitle("Lucía · Peluquería Ana · inbox-agent");
  await ana.getByLabel("Tu respuesta").fill("Sí, a las 17:00. ¿Te va bien?");
  await ana.getByRole("button", { name: "Enviar respuesta" }).click();
  await expect(ana.getByText("Respondida", { exact: true })).toBeVisible();
  await expectNoAccessibilityViolations(ana);

  // Lucía sees the answer in the chat.
  await expect(lucia.getByText("Sí, a las 17:00. ¿Te va bien?")).toBeVisible({
    timeout: 15_000,
  });

  // Reloading the chat keeps the conversation.
  await lucia.reload();
  await expect(
    lucia.getByText("¿Tenéis hueco el jueves por la tarde?"),
  ).toBeVisible();
});

test("the getting-started guide goes away once the business is set up", async ({
  browser,
}) => {
  const page = await newOwner(browser, "Peluquería Ana");
  await page
    .getByRole("link", {
      name: "Añade lo que ofreces, con su duración y su precio",
    })
    .click();
  await expect(page.getByRole("heading", { name: "Servicios" })).toBeVisible();

  await setUpSalon(page);
  await nav(page, "Bandeja").click();

  await expect(page.getByRole("heading", { name: "Bandeja" })).toBeVisible();
  await expect(page.getByText("Para empezar")).toBeHidden();
  await expectNoAccessibilityViolations(page);
});
