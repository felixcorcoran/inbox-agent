import { expect, test } from "@playwright/test";

import {
  customerWrites,
  expectNoAccessibilityViolations,
  nav,
  newOwner,
  setUpSalon,
} from "./helpers";

test("the assistant drafts a reply with a booking; approving sends it and books", async ({
  browser,
}) => {
  const ana = await newOwner(browser, "Peluquería Ana");
  const key = await setUpSalon(ana);
  await nav(ana, "Bandeja").click();

  const lucia = await customerWrites(
    browser,
    key,
    "¿Tenéis hueco esta semana para un corte?",
  );

  // The draft is ready in the inbox, marked as such.
  await expect(ana.getByText("Respuesta lista")).toBeVisible({
    timeout: 15_000,
  });
  await ana.getByRole("link", { name: /Lucía/ }).click();
  const draft = ana.getByRole("region", {
    name: "Respuesta preparada por el asistente",
  });
  await expect(draft).toBeVisible();
  await expect(draft.getByText("Al aprobar, se reservará:")).toBeVisible();
  await expect(draft.getByLabel("Texto de la respuesta")).toHaveValue(
    /Corte cuesta 18 €/,
  );
  await expectNoAccessibilityViolations(ana);

  // "Why?" shows what the assistant looked at.
  await draft.getByRole("button", { name: "¿Por qué?" }).click();
  await expect(draft.getByText("Consultó los huecos libres")).toBeVisible();

  await draft
    .getByRole("button", { name: "Aprobar, enviar y reservar" })
    .click();
  await expect(ana.getByText("Respondida", { exact: true })).toBeVisible();

  // The booking is in the agenda, and the customer has the answer.
  await nav(ana, "Agenda").click();
  await expect(ana.getByText(/Corte · Lucía · con Ana/)).toBeVisible();
  await expectNoAccessibilityViolations(ana);
  await expect(lucia.getByText(/Corte cuesta 18 €/)).toBeVisible({
    timeout: 15_000,
  });
});

test("a draft can be edited before sending", async ({ browser }) => {
  const ana = await newOwner(browser, "Peluquería Ana");
  const key = await setUpSalon(ana);
  await nav(ana, "Bandeja").click();
  const lucia = await customerWrites(browser, key, "Hola, ¿qué tal?");

  await ana.getByRole("link", { name: /Lucía/ }).click({ timeout: 15_000 });
  const draft = ana.getByRole("region", {
    name: "Respuesta preparada por el asistente",
  });
  await draft
    .getByLabel("Texto de la respuesta")
    .fill("¡Hola, Lucía! ¿En qué te ayudamos?");
  await draft
    .getByRole("button", { name: "Aprobar, enviar y reservar" })
    .click();

  await expect(
    lucia.getByText("¡Hola, Lucía! ¿En qué te ayudamos?"),
  ).toBeVisible({
    timeout: 15_000,
  });
});
