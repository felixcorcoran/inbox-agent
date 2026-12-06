import { expect, test } from "@playwright/test";

import {
  customerWrites,
  expectNoAccessibilityViolations,
  nav,
  newOwner,
  reviewReplies,
  setUpSalon,
} from "./helpers";

test("the assistant answers at once, and books when the customer picks a time", async ({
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

  // The answer reaches the chat on its own: free times, and a question.
  await expect(lucia.getByText(/Corte cuesta 18 €. Tenemos libre/)).toBeVisible(
    { timeout: 15_000 },
  );
  await expectNoAccessibilityViolations(lucia);

  // Offering times books nothing; picking one does.
  await lucia.getByLabel("Escribe un mensaje").fill("Sí, perfecto");
  await lucia.getByRole("button", { name: "Enviar" }).click();
  // The message is in the chat at once, before the server has answered.
  await expect(lucia.getByText("Sí, perfecto")).toBeVisible({ timeout: 500 });
  await expect(lucia.getByText(/Ya tienes la cita reservada/)).toBeVisible({
    timeout: 15_000,
  });

  // The team sees the conversation, answered by the assistant, and the booking.
  await ana.getByRole("tab", { name: "Respondidas" }).click();
  await expect(ana.getByText(/Asistente: ¡Perfecto!/)).toBeVisible();
  await nav(ana, "Agenda").click();
  await expect(ana.getByText(/Corte · Lucía · con Ana/)).toBeVisible();
  await expectNoAccessibilityViolations(ana);
});

test("with review on, a reply waits for a person, who can edit it", async ({
  browser,
}) => {
  const ana = await newOwner(browser, "Peluquería Ana");
  const key = await setUpSalon(ana);
  await reviewReplies(ana);
  const lucia = await customerWrites(
    browser,
    key,
    "¿Tenéis hueco esta semana para un corte?",
  );
  await expect(lucia.getByText("Te responderán aquí")).toBeVisible();

  // The draft is ready in the inbox, marked as such.
  await expect(ana.getByText("Respuesta lista")).toBeVisible({
    timeout: 15_000,
  });
  await ana.getByRole("link", { name: /Lucía/ }).click();
  const draft = ana.getByRole("region", {
    name: "Respuesta preparada por el asistente",
  });
  await expect(draft.getByLabel("Texto de la respuesta")).toHaveValue(
    /Corte cuesta 18 €/,
  );
  await expectNoAccessibilityViolations(ana);

  // "Why?" shows what the assistant looked at.
  await draft.getByRole("button", { name: "¿Por qué?" }).click();
  await expect(draft.getByText("Consultó los huecos libres")).toBeVisible();

  await draft
    .getByLabel("Texto de la respuesta")
    .fill("¡Hola, Lucía! ¿Qué día te viene mejor?");
  await draft.getByRole("button", { name: "Aprobar y enviar" }).click();
  await expect(ana.getByText("Respondida", { exact: true })).toBeVisible();

  await expect(
    lucia.getByText("¡Hola, Lucía! ¿Qué día te viene mejor?"),
  ).toBeVisible({ timeout: 15_000 });
});
