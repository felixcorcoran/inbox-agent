import { expect, test } from "@playwright/test";

import { expectNoAccessibilityViolations, nav } from "./helpers";

test("a visitor tries the whole product from the home page, without signing up", async ({
  page,
}) => {
  await page.goto("/");
  await expectNoAccessibilityViolations(page);
  await page.getByRole("link", { name: "Probar la demo" }).click();

  // A sandbox business of their own, already set up.
  await expect(page.getByRole("heading", { name: "Bandeja" })).toBeVisible({
    timeout: 20_000,
  });
  await expect(page.getByText("Peluquería Demo").first()).toBeVisible();
  await expect(page.getByText("Demo", { exact: true })).toBeVisible();
  await expectNoAccessibilityViolations(page);

  // They write as a customer in the panel next to the inbox.
  await page.getByRole("button", { name: "Escribir como cliente" }).click();
  const chat = page.frameLocator('iframe[title="Chat del cliente"]');
  await chat.getByLabel("Tu nombre").fill("Lucía");
  await chat
    .getByLabel("Mensaje")
    .fill("¿Cuánto cuesta un corte y tenéis hueco?");
  await chat.getByRole("button", { name: "Enviar" }).click();
  await expect(chat.getByText("Te responderán aquí")).toBeVisible();
  await page.getByRole("button", { name: "Cerrar", exact: true }).click();

  // The assistant's draft shows up; approving sends it and books.
  await expect(page.getByText("Respuesta lista")).toBeVisible({
    timeout: 20_000,
  });
  await page.getByRole("link", { name: /Lucía/ }).click();
  const draft = page.getByRole("region", {
    name: "Respuesta preparada por el asistente",
  });
  await expect(draft.getByLabel("Texto de la respuesta")).toHaveValue(
    /Corte de pelo cuesta 18 €/,
  );
  await draft
    .getByRole("button", { name: "Aprobar, enviar y reservar" })
    .click();
  await expect(page.getByText("Respondida", { exact: true })).toBeVisible();
  await nav(page, "Agenda").click();
  await expect(page.getByText(/Corte de pelo · Lucía/)).toBeVisible();

  // Usage reflects it.
  await nav(page, "Uso").click();
  await expect(page.getByText(/1 de 20 respuestas preparadas/)).toBeVisible();
  await expectNoAccessibilityViolations(page);

  // Demo visitors cannot create real businesses.
  await page.goto("/app");
  await expect(page.getByText("Estás probando la demo.")).toBeVisible();
  await expect(page.getByLabel("Nombre del negocio")).toHaveCount(0);
});
