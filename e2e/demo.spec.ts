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

  // The assistant answers in the chat on its own, then books the time picked.
  await expect(chat.getByText(/Corte de pelo cuesta 18 €/)).toBeVisible({
    timeout: 20_000,
  });
  await chat.getByLabel("Escribe un mensaje").fill("Sí, perfecto");
  await chat.getByRole("button", { name: "Enviar" }).click();
  await expect(chat.getByText(/Ya tienes la cita reservada/)).toBeVisible({
    timeout: 20_000,
  });
  await page.getByRole("button", { name: "Cerrar", exact: true }).click();

  await nav(page, "Agenda").click();
  await expect(page.getByText(/Corte de pelo · Lucía/)).toBeVisible();

  // Usage reflects it.
  await nav(page, "Uso").click();
  await expect(page.getByText(/2 de 20 respuestas preparadas/)).toBeVisible();
  await expectNoAccessibilityViolations(page);

  // Demo visitors cannot create real businesses.
  await page.goto("/app");
  await expect(page.getByText("Estás probando la demo.")).toBeVisible();
  await expect(page.getByLabel("Nombre del negocio")).toHaveCount(0);
});
